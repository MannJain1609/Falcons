"""Flow 32 — cooperative abort. A requested abort stops the apply *between* flags (never
mid-flag), journals what was done and left untouched, releases the lock, and leaves a
partial that can be resumed or undone."""
from flagpromote import apply as apply_mod
from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")


def test_flow32_abort_stops_after_current_flag(world, store):
    a = world.seed("ab_a", source={"enabled": True, "value": "A"},
                   target={"enabled": False, "value": "a"})
    b = world.seed("ab_b", source={"enabled": True, "value": "B"},
                   target={"enabled": False, "value": "b"})
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="ship", feature_names=[a.name, b.name])
    approve(store, plan.plan_id, acct("siddhesh"))

    # an operator requests abort before apply runs; the first flag still commits, then
    # the checkpoint before the second flag stops the run.
    store.request_abort(plan.plan_id, requested_by=acct("siddhesh"))
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))

    assert res.state == PlanState.FAILED.value
    assert res.applied == [a.name]                       # stopped after the first flag
    assert "aborted after 1" in res.message and "resume" in res.message
    # first flag committed, second untouched
    assert world.client.get_flag(world.target.key, a.id, a.name).value.value == "A"
    assert world.client.get_flag(world.target.key, b.id, b.name).value.value == "b"
    # journalled, abort flag cleared, and lock released (fail-safe)
    assert any(j["status"] == "ABORTED" for j in store.journal(plan.plan_id))
    assert store.is_abort_requested(plan.plan_id) is False
    assert store.get_lock(world.target.id) is None

    # the partial is resumable: resume finishes the remaining flag
    rres = apply_mod.resume_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert rres.state == PlanState.APPLIED.value, rres.message
    assert world.client.get_flag(world.target.key, b.id, b.name).value.value == "B"
