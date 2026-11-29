"""Scheduled apply: a plan may carry a `not_before` time; apply is gated until then and
fires automatically once due. Approval still happens up front, and the both-sides re-hash
at fire time still voids on drift.

Pure tests exercise the store `due_plans` worklist and `build_plan` validation with an
injected clock (no Flagsmith). The live test drives the full approve -> gated -> run_due
path against the real OSS Flagsmith, mirroring the TTL boundary tests.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from flagpromote import apply as apply_mod
from flagpromote import scheduler as scheduler_mod
from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.planner import EnvRef, PlanError, build_plan
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

UTC = timezone.utc
APV = ("siddhesh", "mann", "vedang")
T0 = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


def _clocked_store(tmp_path, name="sched.db", start=T0):
    clk = {"now": start}
    return Store(str(tmp_path / name), clock=lambda: clk["now"]), clk


# --- pure: due_plans worklist ------------------------------------------------

def test_due_plans_respects_schedule_state_and_expiry(tmp_path):
    s, clk = _clocked_store(tmp_path)
    try:
        future = (T0 + timedelta(hours=2)).isoformat()
        pid = s.create_plan(source_env_id=1, source_env_key="s", target_env_id=2,
                            target_env_key="t", plan_hash="h", reason="r",
                            requester=acct("mann"), ttl_hours=24, not_before=future)
        # still PLANNED -> never due
        assert s.due_plans() == []
        s.set_state(pid, PlanState.APPROVED.value)
        # approved but before the schedule -> not due
        assert s.due_plans() == []
        # exactly at the schedule -> due
        clk["now"] = T0 + timedelta(hours=2)
        assert [p["id"] for p in s.due_plans()] == [pid]
        # scoped to the right target env only
        assert s.due_plans(target_env_id=2) and s.due_plans(target_env_id=999) == []
        # past TTL -> dropped from the worklist (never fire a stale schedule)
        clk["now"] = T0 + timedelta(hours=25)
        assert s.due_plans() == []
    finally:
        s.close()


def test_due_plans_ignores_unscheduled_approved_plans(tmp_path):
    """run-due must only fire explicitly scheduled plans, never every approved plan."""
    s, _ = _clocked_store(tmp_path, "sched_unsched.db")
    try:
        pid = s.create_plan(source_env_id=1, source_env_key="s", target_env_id=2,
                            target_env_key="t", plan_hash="h", reason="r",
                            requester=acct("mann"), ttl_hours=24)  # no not_before
        s.set_state(pid, PlanState.APPROVED.value)
        assert s.due_plans() == []
    finally:
        s.close()


def test_build_plan_rejects_past_schedule(tmp_path):
    """Validation happens before any Flagsmith read, so a dummy client is never touched."""
    s, _ = _clocked_store(tmp_path, "sched_past.db")
    try:
        with pytest.raises(PlanError, match="not in the future"):
            build_plan(object(), s, source=EnvRef("s", 1), target=EnvRef("t", 2),
                       requester=acct("mann"), reason="r", feature_names=["x"],
                       not_before=T0 - timedelta(minutes=1))
    finally:
        s.close()


# --- live: full gated apply then scheduled fire ------------------------------

def test_scheduled_plan_is_gated_then_fires_when_due(world, tmp_path):
    s, clk = _clocked_store(tmp_path, "sched_live.db")
    try:
        f = world.seed("sched_banner", source={"enabled": True, "value": "IN-live"},
                       target={"enabled": False, "value": "off"})
        go_live = T0 + timedelta(hours=2)
        plan = build_plan(world.client, s, source=world.source, target=world.target,
                          requester=acct("mann"), reason="india banner", feature_names=[f.name],
                          not_before=go_live)
        assert plan.not_before == go_live.isoformat()

        approve(s, plan.plan_id, acct("siddhesh"))

        # before the schedule: a manual apply is refused, nothing is written
        with pytest.raises(apply_mod.ApplyError, match="scheduled"):
            apply_mod.apply_plan(world.client, s, plan.plan_id, actor=acct("siddhesh"))
        assert world.client.get_flag(world.target.key, f.id, f.name).value.value == "off"
        assert scheduler_mod.run_due(world.client, s, actor=acct("scheduler")) == []

        # at go-live: the worker fires it unattended, target now matches source
        clk["now"] = go_live
        outcomes = scheduler_mod.run_due(world.client, s, actor=acct("scheduler"))
        assert [o.state for o in outcomes] == [PlanState.APPLIED.value]
        assert s.get_plan(plan.plan_id)["state"] == PlanState.APPLIED.value
        assert world.client.get_flag(world.target.key, f.id, f.name).value.value == "IN-live"

        # idempotent: a second pass finds nothing due
        assert scheduler_mod.run_due(world.client, s, actor=acct("scheduler")) == []
    finally:
        s.close()


def test_scheduled_plan_voids_on_drift_at_fire_time(world, tmp_path):
    """Approve now, source changes before the schedule -> the fire-time re-hash voids it
    instead of shipping config nobody approved."""
    s, clk = _clocked_store(tmp_path, "sched_drift.db")
    try:
        f = world.seed("sched_drift", source={"enabled": True, "value": "approved"},
                       target={"enabled": False, "value": "off"})
        go_live = T0 + timedelta(hours=1)
        plan = build_plan(world.client, s, source=world.source, target=world.target,
                          requester=acct("mann"), reason="drifty", feature_names=[f.name],
                          not_before=go_live)
        approve(s, plan.plan_id, acct("siddhesh"))

        # source edited after approval, before go-live
        world.set(world.source.key, f.id, enabled=True, value="changed-after-approval")

        clk["now"] = go_live
        outcomes = scheduler_mod.run_due(world.client, s, actor=acct("scheduler"))
        assert [o.state for o in outcomes] == [PlanState.VOIDED.value]
        # target untouched
        assert world.client.get_flag(world.target.key, f.id, f.name).value.value == "off"
    finally:
        s.close()
