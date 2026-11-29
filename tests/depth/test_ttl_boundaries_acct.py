"""T3(f): Plan TTL boundary tests using Store's injected clock.

Covers exact expiry boundaries (TTL - 1s, TTL, TTL + 1us, TTL + 1s) across:
  * approve()
  * apply_plan() (approved before TTL, applied after TTL; plus idempotent replay)
  * resume_plan() (crash recovery still succeeds after TTL)
  * verify_plan() & build_undo_plan() (post-apply verify/undo unaffected; undo gets fresh TTL)
  * withdraw() (still allowed after TTL to free Flow 28 clash)
  * ttl_hours = 0 boundary
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import ApprovalError, approve, withdraw
from flagpromote.models import PlanState
from flagpromote.planner import PlanError, build_plan
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

UTC = timezone.utc
APV = ("siddhesh", "mann", "vedang")


def _mk_clocked_store(tmp_path, name: str = "ttl.db", ttl_start=datetime(2026, 11, 27, 12, 0, tzinfo=UTC)):
    clk = {"now": ttl_start}
    s = Store(str(tmp_path / name), clock=lambda: clk["now"])
    return s, clk


def test_ttl_exact_boundaries_on_approve_and_apply(world, tmp_path):
    s, clk = _mk_clocked_store(tmp_path, "ttl_apv_app.db")
    try:
        f = world.seed("ttl_b1", source={"enabled": True, "value": "v2"},
                       target={"enabled": False, "value": "v1"})
        plan = build_plan(
            world.client, s, source=world.source, target=world.target,
            requester=acct("mann"), reason="ttl", feature_names=[f.name], ttl_hours=6,
        )
        t0 = clk["now"]

        # TTL - 1s -> valid
        clk["now"] = t0 + timedelta(hours=6) - timedelta(seconds=1)
        assert not s.is_expired(plan.plan_id)

        # TTL exact -> still valid (`>` check in Store.is_expired)
        clk["now"] = t0 + timedelta(hours=6)
        assert not s.is_expired(plan.plan_id)

        # TTL + 1us -> expired; approve refused, state remains PLANNED
        clk["now"] = t0 + timedelta(hours=6, microseconds=1)
        assert s.is_expired(plan.plan_id)
        with pytest.raises(ApprovalError, match="expired"):
            approve(s, plan.plan_id, acct("siddhesh"))
        assert s.get_plan(plan.plan_id)["state"] == PlanState.PLANNED.value

        # Rewind to TTL - 1s and approve
        clk["now"] = t0 + timedelta(hours=6) - timedelta(seconds=1)
        approve(s, plan.plan_id, acct("siddhesh"))

        # Advance past TTL -> approved plan CANNOT be applied once expired
        clk["now"] = t0 + timedelta(hours=6, seconds=1)
        with pytest.raises(apply_mod.ApplyError, match="expired"):
            apply_mod.apply_plan(world.client, s, plan.plan_id, actor=acct("siddhesh"))
        assert world.client.get_flag(world.target.key, f.id, f.name).value.value == "v1"

        # Exactly at TTL -> apply succeeds
        clk["now"] = t0 + timedelta(hours=6)
        res = apply_mod.apply_plan(world.client, s, plan.plan_id, actor=acct("siddhesh"))
        assert res.state == PlanState.APPLIED.value

        # Advance well past TTL -> idempotent replay, verify, and undo still work;
        # undo plan gets its own fresh TTL window from current clock.
        clk["now"] = t0 + timedelta(hours=100)
        rep = apply_mod.apply_plan(world.client, s, plan.plan_id, actor=acct("siddhesh"))
        assert rep.idempotent is True and rep.state == PlanState.APPLIED.value

        vr = verify_mod.verify_plan(world.client, s, plan.plan_id)
        assert vr.ok

        uplan = undo_mod.build_undo_plan(
            world.client, s, plan.plan_id, requester=acct("mann"), reason="revert", ttl_hours=12
        )
        assert not s.is_expired(uplan.plan_id)
        clk["now"] += timedelta(hours=12, seconds=1)
        assert s.is_expired(uplan.plan_id)
    finally:
        s.close()


def test_ttl_resume_allowed_after_expiry_and_withdraw_frees_expired_clash(world, tmp_path):
    s, clk = _mk_clocked_store(tmp_path, "ttl_res_wd.db")
    try:
        f = world.seed("ttl_r", source={"enabled": True, "value": "A"},
                       target={"enabled": False, "value": "a"})
        p1 = build_plan(
            world.client, s, source=world.source, target=world.target,
            requester=acct("mann"), reason="r1", feature_names=[f.name], ttl_hours=2,
        )
        # Advance past TTL: plan still blocks clash until withdrawn, and withdraw succeeds
        clk["now"] += timedelta(hours=3)
        assert s.is_expired(p1.plan_id)
        with pytest.raises(PlanError, match="already has a pending plan"):
            build_plan(world.client, s, source=world.source, target=world.target,
                       requester=acct("vedang"), reason="r2", feature_names=[f.name])
        withdraw(s, p1.plan_id, acct("mann"), reason="expired")
        assert s.get_plan(p1.plan_id)["state"] == PlanState.WITHDRAWN.value

        # Fresh plan with ttl_hours=0: valid at exact creation timestamp, expired at +1s
        p2 = build_plan(
            world.client, s, source=world.source, target=world.target,
            requester=acct("mann"), reason="zero", feature_names=[f.name], ttl_hours=0,
        )
        assert not s.is_expired(p2.plan_id)
        approve(s, p2.plan_id, acct("siddhesh"))
        # Crash mid-apply, then TTL expires -> resume still completes safely
        s.set_state(p2.plan_id, PlanState.APPLYING.value)
        clk["now"] += timedelta(seconds=1)
        assert s.is_expired(p2.plan_id)
        r_res = apply_mod.resume_plan(world.client, s, p2.plan_id, actor=acct("siddhesh"))
        assert r_res.state == PlanState.APPLIED.value
        assert world.client.get_flag(world.target.key, f.id, f.name).value.value == "A"
    finally:
        s.close()
