"""Flows 24 and 27 — crash recovery and stuck-lock recovery.

  * flow 24 — `resume` on a plan left APPLYING re-reads each flag: one already written
    before the crash is recovered as applied, one still at its snapshot is written now;
    a flag that diverged from both intended and snapshot stops the resume (fail closed).
  * flow 27 — `unlock` shows holder/age/last-journal, breaks a stale lock after a typed
    confirm, and refuses a fresh-heartbeat lock unless `--force` is given.
"""
import datetime as dt

from typer.testing import CliRunner

from flagpromote import apply as apply_mod
from flagpromote import cli
from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
UTC = dt.timezone.utc
runner = CliRunner()


def _approved_two_flag_plan(world, store):
    a = world.seed("rs_a", source={"enabled": True, "value": "A"},
                   target={"enabled": False, "value": "a"})
    b = world.seed("rs_b", source={"enabled": True, "value": "B"},
                   target={"enabled": False, "value": "b"})
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="ship", feature_names=[a.name, b.name])
    approve(store, plan.plan_id, acct("siddhesh"))
    return plan, a, b


# --- flow 24: happy resume ---------------------------------------------------
def test_flow24_resume_recovers_and_completes(world, store):
    plan, a, b = _approved_two_flag_plan(world, store)
    # simulate a crash mid-apply: state is APPLYING, flag a was PATCHed to its desired
    # config but its journal row was lost; flag b was never touched.
    store.set_state(plan.plan_id, PlanState.APPLYING.value)
    world.set(world.target.key, a.id, enabled=True, value="A")   # desired, un-journalled

    res = apply_mod.resume_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.APPLIED.value, res.message
    assert set(res.applied) == {a.name, b.name}
    # a was recovered (not rewritten); b was written during resume
    assert world.client.get_flag(world.target.key, b.id, b.name).value.value == "B"
    assert any(j["status"] == "FLAG_APPLIED" and j["feature_id"] == a.id
               for j in store.journal(plan.plan_id))


# --- flow 24: a diverged flag stops the resume -------------------------------
def test_flow24_resume_stops_on_divergence(world, store):
    plan, a, b = _approved_two_flag_plan(world, store)
    store.set_state(plan.plan_id, PlanState.APPLYING.value)
    # flag a drifted to a THIRD state — neither intended nor the snapshot
    world.set(world.target.key, a.id, enabled=True, value="THIRD")

    res = apply_mod.resume_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.FAILED.value
    assert res.failed == a.name
    assert "stop" in res.message
    assert any(j["status"] == "RESUME_STOP" for j in store.journal(plan.plan_id))


# --- flow 27: fresh lock needs --force; stale lock breaks after confirm ------
def test_flow27_unlock_fresh_needs_force(cli_env):
    world, rt = cli_env
    assert rt.store.acquire_lock(world.target.id, holder="busy-op", plan_id="P-LIVE")

    # fresh heartbeat -> refused without --force, and the report names the holder
    r = acct_invoke(runner, cli.app, ["unlock", str(world.target.id)], input="unlock\n")
    assert r.exit_code == 1
    assert "busy-op" in r.stdout and "fresh" in (r.stdout + r.stderr)
    assert rt.store.get_lock(world.target.id) is not None   # not broken

    # --force breaks it after the typed confirm
    r = acct_invoke(runner, cli.app, ["unlock", str(world.target.id), "--force"], input="unlock\n")
    assert r.exit_code == 0 and "unlocked" in r.stdout
    assert rt.store.get_lock(world.target.id) is None


def test_flow27_unlock_stale_lock_breaks_freely(cli_env):
    world, rt = cli_env
    rt.store.acquire_lock(world.target.id, holder="dead-op", plan_id="P-DEAD")
    # backdate the heartbeat well past the stale threshold
    old = (dt.datetime.now(UTC) - dt.timedelta(hours=1)).isoformat()
    rt.store._c.execute("UPDATE locks SET heartbeat_at=? WHERE target_env_id=?",
                        (old, world.target.id))
    rt.store._c.commit()

    r = acct_invoke(runner, cli.app, ["unlock", str(world.target.id)], input="unlock\n")
    assert r.exit_code == 0, r.stdout + r.stderr
    assert rt.store.get_lock(world.target.id) is None
    # the break is itself ledgered against the plan
    assert any(j["status"] == "LOCK_BROKEN" for j in rt.store.journal("P-DEAD"))
