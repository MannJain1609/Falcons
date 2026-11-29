"""Regression test for Flow 12 bug fix: pipeline-managed overrides on apply + verify."""
from __future__ import annotations

from flagpromote import apply as apply_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")


def test_flow12_pipeline_overrides_survive_apply_and_verify(world, store, raw_oracle):
    pipe_src = world.segment(f"pipeline:src-{world.uid}", raw=True)
    pipe_tgt = world.segment(f"pipeline:tgt-{world.uid}", raw=True)
    kept_tgt = world.segment("kept_tgt_reg")

    f = world.seed(
        "pipe12_reg",
        target={
            "enabled": False,
            "value": "base",
            "overrides": [
                {"segment": {"id": pipe_tgt}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "tgt-pipe"}},
                {"segment": {"id": kept_tgt}, "priority": 2, "enabled": True, "value": {"type": "string", "value": "tgt-kept"}},
            ],
        },
    )
    world.set(
        world.source.key,
        f.id,
        enabled=True,
        value="promoted",
        overrides=[
            {"segment": {"id": pipe_src}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "src-pipe"}},
        ],
    )

    plan = build_plan(
        world.client, store, source=world.source, target=world.target,
        requester=acct("mann"), reason="flow12 fix", feature_names=[f.name],
    )
    assert plan.plan_id is not None
    approve(store, plan.plan_id, acct("siddhesh"))
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.APPLIED.value, res.message

    vr = verify_mod.verify_plan(world.client, store, plan.plan_id)
    assert vr.ok, [v.notes for v in vr.verdicts]
    assert store.get_plan(plan.plan_id)["state"] == PlanState.VERIFIED.value

    raw_oracle.assert_target_state(
        f.id, f.name, enabled=True, value="promoted",
        expected_segments={pipe_tgt: (True, "tgt-pipe"), kept_tgt: (True, "tgt-kept")},
        absent_segments={pipe_src},
    )
