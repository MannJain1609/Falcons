"""Regression test for Flow 28 clash check in undo.build_undo_plan.

Found by T2's Hypothesis RuleBasedStateMachine: calling build_undo_plan twice
(or while another plan is pending for the same flag) created two competing
pending plans for the same (target_env_id, feature_id).
"""
from __future__ import annotations

import pytest

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote.approval import approve, withdraw
from flagpromote.planner import PlanError, build_plan
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")


def test_undo_blocks_duplicate_pending_undo_plan_per_flow28(world, store):
    f = world.seed("undo_clash", source={"enabled": True, "value": "v2"},
                   target={"enabled": False, "value": "v1"})
    p = build_plan(world.client, store, source=world.source, target=world.target,
                   requester=acct("mann"), reason="ship", feature_names=[f.name])
    approve(store, p.plan_id, acct("siddhesh"))
    apply_mod.apply_plan(world.client, store, p.plan_id, actor=acct("siddhesh"))

    u1 = undo_mod.build_undo_plan(world.client, store, p.plan_id,
                                  requester=acct("mann"), reason="revert 1")
    assert u1.plan_id is not None

    # Second undo while u1 is still pending MUST block (Flow 28)
    with pytest.raises(PlanError, match="already has a pending plan"):
        undo_mod.build_undo_plan(world.client, store, p.plan_id,
                                 requester=acct("vedang"), reason="revert 2")

    # Withdrawing u1 frees the flag for a fresh undo plan
    withdraw(store, u1.plan_id, acct("mann"))
    u2 = undo_mod.build_undo_plan(world.client, store, p.plan_id,
                                  requester=acct("vedang"), reason="revert 2")
    assert u2.plan_id is not None
