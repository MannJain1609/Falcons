"""Hardening acceptance tests (FLOWS.md Part B, 'cut first under pressure'):

  * flow 26 — a second concurrent apply fails, naming the lock holder
  * flow 28 — a second plan on a flag already pending into the same target is blocked
  * flow 33 — secret-looking values render masked everywhere; --reveal is explicit
  * flow 34 — a partial promotion shows an up-front "PARTIAL" banner
  * flow 35 — a dashboard edit landing inside the per-flag write window is caught
  * flow 38 — CI exit codes: 0 none / 2 changes / 1 error
"""
import pytest
from typer.testing import CliRunner

from flagpromote import apply as apply_mod
from flagpromote import cli, render
from flagpromote.apply import ApplyError
from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.planner import PlanError, build_plan
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
runner = CliRunner()


def _plan_one(world, store, seeded, requester=acct("mann")):
    return build_plan(world.client, store, source=world.source, target=world.target,
                      requester=requester, reason="promote", feature_names=[seeded.name])


# --- flow 26: apply lock names the holder ------------------------------------
def test_flow26_second_apply_blocked_naming_holder(world, store):
    f = world.seed("lock26", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = _plan_one(world, store, f)
    approve(store, plan.plan_id, acct("siddhesh"))
    # simulate another apply already holding the target-env lock
    assert store.acquire_lock(world.target.id, holder="other-op", plan_id="PLAN-OTHER")
    try:
        with pytest.raises(ApplyError, match="locked by apply of plan PLAN-OTHER"):
            apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    finally:
        store.release_lock(world.target.id)


# --- flow 28: two plans, one flag -> block -----------------------------------
def test_flow28_plan_clash_blocks_second(world, store):
    f = world.seed("clash28", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    p1 = _plan_one(world, store, f)
    assert p1.plan_id is not None
    with pytest.raises(PlanError, match="already has a pending plan"):
        _plan_one(world, store, f, requester=acct("vedang"))
    # withdrawing the first frees the flag
    from flagpromote.approval import withdraw
    withdraw(store, p1.plan_id, acct("mann"))
    p2 = _plan_one(world, store, f, requester=acct("vedang"))
    assert p2.plan_id is not None


# --- flow 33: secret masking + explicit reveal -------------------------------
def test_flow33_secret_value_masked_then_revealed(world, store):
    # the feature name carries a secret hint ("token") -> value is masked
    f = world.seed("api_token", source={"enabled": True, "value": "sk-ABCDEF1234567890secretlongvalue"},
                   target={"enabled": False, "value": "old"})
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="x", feature_names=[f.name], persist=False)
    masked = render.plan_to_text(res)
    assert "(sensitive value)" in masked
    assert "secretlongvalue" not in masked
    revealed = render.plan_to_text(res, reveal=True)
    assert "secretlongvalue" in revealed


# --- flow 34: partial-promotion banner ---------------------------------------
def test_flow34_partial_banner(world, store):
    ks = world.tag("do-not-promote")
    inc = world.seed("inc34", source={"enabled": True, "value": "n"},
                     target={"enabled": False, "value": "o"})
    exc = world.seed("exc34", source={"enabled": True, "value": "n"},
                     target={"enabled": False, "value": "o"}, tags=[ks])
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="x",
                     feature_names=[inc.name, exc.name], persist=False)
    assert len(res.diffs) == 1 and len(res.refusals) == 1
    assert "PARTIAL: 1 excluded, 1 included" in render.plan_to_text(res)
    assert render.plan_to_dict(res)["partial"] == "PARTIAL: 1 excluded, 1 included"


# --- flow 35: read-before-write window caught --------------------------------
def test_flow35_edit_inside_write_window_halts(world, store, monkeypatch):
    f = world.seed("race35", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    plan = _plan_one(world, store, f)
    approve(store, plan.plan_id, acct("siddhesh"))

    real_raw = world.client.get_flag_raw
    tgt_reads = {"n": 0}

    def racing_raw(env_key, fid, **kw):
        body = real_raw(env_key, fid, **kw)
        if env_key == world.target.key:
            tgt_reads["n"] += 1
            # 1st target read = pre-apply drift recheck (clean); 2nd = the per-flag
            # re-read right before the PATCH — simulate a dashboard edit landing here
            if tgt_reads["n"] >= 2:
                body = dict(body)
                body["environment_default"] = {"enabled": True, "value": {"type": "string", "value": "RACED"}}
        return body

    monkeypatch.setattr(world.client, "get_flag_raw", racing_raw)
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.FAILED.value
    assert "changed during apply" in res.message
    assert any(j["status"] == "FLAG_DRIFT" for j in store.journal(plan.plan_id))


# --- flow 38: CI exit codes --------------------------------------------------
def test_flow38_plan_noop_exit_0(cli_env):
    world, _ = cli_env
    same = world.seed("same38", source={"enabled": True, "value": "x"},
                      target={"enabled": True, "value": "x"})
    r = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "x", "-f", same.name])
    assert r.exit_code == 0


def test_flow38_plan_error_exit_1(cli_env):
    world, _ = cli_env
    r = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "x",
                                "-f", world.ns("does-not-exist")])
    assert r.exit_code == 1
