"""Acceptance tests for the 'never cut' spine (FLOWS.md): 3, 5, 6, 7, 8, 9, 15, 16, 23,
25. Flow 1 and 37 live in test_flow01_walking_skeleton. All run against real Flagsmith."""
import dataclasses

import pytest

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import ApprovalError, approve, reject, withdraw
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")


def _plan_one(world, store, seeded, requester="mann"):
    return build_plan(world.client, store, source=world.source, target=world.target,
                      requester=requester, reason="promote", feature_names=[seeded.name])


# --- flow 3: standalone diff, only differing flags, no plan created ----------
def test_flow03_standalone_diff_only_differences(world, store):
    diff_me = world.seed("diffme", source={"enabled": True, "value": "a"},
                         target={"enabled": False, "value": "b"})
    same = world.seed("same", source={"enabled": True, "value": "x"},
                      target={"enabled": True, "value": "x"})
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester="mann", reason="diff",
                     feature_names=[diff_me.name, same.name], persist=False)
    changed = {d.feature_name for d in res.diffs}
    assert diff_me.name in changed
    assert same.name not in changed          # identical flag not shown
    assert same.name in res.noops
    assert res.plan_id is None               # diff creates no approvable plan


# --- flow 5: self-approval & editor-approval refused -------------------------
def test_flow05_self_and_editor_approval_refused(world, store):
    f = world.seed("sd", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = _plan_one(world, store, f, requester="sid")

    with pytest.raises(ApprovalError, match="requester cannot approve"):
        approve(store, plan.plan_id, "sid", approvers=("sid", "mann"))

    store.add_editor(plan.plan_id, "mann")
    with pytest.raises(ApprovalError, match="editor"):
        approve(store, plan.plan_id, "mann", approvers=("sid", "mann"))


# --- flow 6: allowlist scoped per target environment -------------------------
def test_flow06_allowlist_scoped_per_env(world, store):
    f = world.seed("scoped", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = _plan_one(world, store, f)
    settings = dataclasses.replace(
        world.client.s,
        env_approvers={world.target.id: ("siddhesh",), world.source.id: ("alice",)})

    # alice may approve for the source env, but NOT for this plan's target env
    with pytest.raises(ApprovalError, match="allowlist"):
        approve(store, plan.plan_id, "alice",
                approvers=settings.approvers_for(world.target.id))
    d = approve(store, plan.plan_id, "siddhesh",
                approvers=settings.approvers_for(world.target.id))
    assert d.state == PlanState.APPROVED.value


# --- flow 7: reject (reason required) vs withdraw (author); nothing written --
def test_flow07_reject_requires_reason_and_writes_nothing(world, store):
    f = world.seed("rej", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = _plan_one(world, store, f)

    with pytest.raises(ApprovalError, match="reason"):
        reject(store, plan.plan_id, "siddhesh", approvers=APV)   # no reason
    d = reject(store, plan.plan_id, "siddhesh", approvers=APV, reason="not now")
    assert d.state == PlanState.REJECTED.value
    # nothing was written to Flagsmith
    live = world.client.get_flag(world.target.key, f.id, f.name)
    assert live.enabled is False and live.value.value == "o"


def test_flow07_withdraw_is_author_only(world, store):
    f = world.seed("wd", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = _plan_one(world, store, f, requester="mann")
    with pytest.raises(ApprovalError, match="requester or an editor"):
        withdraw(store, plan.plan_id, "someone-else")
    d = withdraw(store, plan.plan_id, "mann")
    assert d.state == PlanState.WITHDRAWN.value


# --- flow 8: hash binding, both sides ----------------------------------------
def test_flow08_target_drift_voids_naming_flag(world, store):
    f = world.seed("td", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    plan = _plan_one(world, store, f)
    approve(store, plan.plan_id, "siddhesh", approvers=APV)
    # target drifts to a third state after approval
    world.set(world.target.key, f.id, enabled=True, value="DRIFT")
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    assert res.state == PlanState.VOIDED.value
    assert "target changed" in res.message and f.name in res.message


def test_flow08_source_drift_voids_naming_flag(world, store):
    f = world.seed("sdft", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    plan = _plan_one(world, store, f)
    approve(store, plan.plan_id, "siddhesh", approvers=APV)
    world.set(world.source.key, f.id, enabled=True, value="CHANGED")  # source moves
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    assert res.state == PlanState.VOIDED.value
    assert "source changed" in res.message and f.name in res.message


# --- flow 9: decided-plan immutability + TTL ---------------------------------
def test_flow09_approve_twice_idempotent_then_immutable(world, store):
    f = world.seed("imm", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = _plan_one(world, store, f)
    d1 = approve(store, plan.plan_id, "siddhesh", approvers=APV)
    d2 = approve(store, plan.plan_id, "siddhesh", approvers=APV)  # idempotent
    assert d1.state == d2.state == PlanState.APPROVED.value
    assert len([a for a in store.approvals(plan.plan_id) if a["decision"] == "APPROVED"]) == 1


def test_flow09_approve_after_reject_refused(world, store):
    f = world.seed("ar", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = _plan_one(world, store, f)
    reject(store, plan.plan_id, "siddhesh", approvers=APV, reason="no")
    with pytest.raises(ApprovalError, match="immutable|state REJECTED"):
        approve(store, plan.plan_id, "vedang", approvers=APV)


def test_flow09_expired_plan_cannot_be_approved(world, tmp_path):
    clock = {"t": __import__("datetime").datetime(2026, 1, 1, tzinfo=__import__("datetime").timezone.utc)}
    s = Store(str(tmp_path / "ttl.db"), clock=lambda: clock["t"])
    try:
        f = world.seed("ttl", source={"enabled": True, "value": "n"},
                       target={"enabled": False, "value": "o"})
        plan = build_plan(world.client, s, source=world.source, target=world.target,
                          requester="mann", reason="x", feature_names=[f.name], ttl_hours=24)
        clock["t"] += __import__("datetime").timedelta(hours=25)  # past TTL
        with pytest.raises(ApprovalError, match="expired"):
            approve(s, plan.plan_id, "siddhesh", approvers=APV)
    finally:
        s.close()


# --- flow 15: upsert — target-only override survives a PATCH promote ---------
def test_flow15_target_only_override_survives(world, store):
    sid = world.segment("prem", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "premium"}]}])
    f = world.seed("ups", source={"enabled": False, "value": "new"})
    # target: different default + an override the plan never mentions
    world.set(world.target.key, f.id, enabled=False, value="old",
              overrides=[{"segment": {"id": sid}, "priority": 1, "enabled": True,
                          "value": {"type": "string", "value": "vip"}}])
    plan = _plan_one(world, store, f)
    approve(store, plan.plan_id, "siddhesh", approvers=APV)
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    assert res.state == PlanState.APPLIED.value, res.message
    live = world.client.get_flag(world.target.key, f.id, f.name)
    assert live.value.value == "new"                       # default promoted
    assert any(o.segment_id == sid for o in live.segment_overrides)  # override survived


# --- flow 16: undo restores overrides and states the honesty limits ----------
def test_flow16_undo_restores_and_is_honest(world, store):
    sid = world.segment("vip", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "tier", "value": "gold"}]}])
    f = world.seed("undoseg", target={"enabled": False, "value": "base"})
    # source adds an override + flips default
    world.set(world.source.key, f.id, enabled=True, value="promo",
              overrides=[{"segment": {"id": sid}, "priority": 1, "enabled": True,
                          "value": {"type": "string", "value": "goldval"}}])
    plan = _plan_one(world, store, f)
    approve(store, plan.plan_id, "siddhesh", approvers=APV)
    apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    after = world.client.get_flag(world.target.key, f.id, f.name)
    assert after.enabled is True and any(o.segment_id == sid for o in after.segment_overrides)

    undo_plan = undo_mod.build_undo_plan(world.client, store, plan.plan_id,
                                         requester="mann", reason="revert")
    assert "Cannot restore" in undo_plan.message
    approve(store, undo_plan.plan_id, "vedang", approvers=APV)
    apply_mod.apply_plan(world.client, store, undo_plan.plan_id, actor="vedang")
    restored = world.client.get_flag(world.target.key, f.id, f.name)
    assert restored.enabled is False and restored.value.value == "base"
    assert not restored.segment_overrides                  # added override removed


# --- flow 23: an unrelated target edit does NOT void the plan ----------------
def test_flow23_unrelated_edit_does_not_void(world, store):
    a = world.seed("scopeA", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    b = world.seed("scopeB", target={"enabled": False, "value": "untouched"})
    plan = _plan_one(world, store, a)
    approve(store, plan.plan_id, "siddhesh", approvers=APV)
    world.set(world.target.key, b.id, enabled=True, value="edited-out-of-scope")
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    assert res.state == PlanState.APPLIED.value, res.message


# --- flow 25: no-op plan, and already-desired-after-approval still verifies ---
def test_flow25_identical_envs_make_no_plan(world, store):
    world.seed("noop", source={"enabled": True, "value": "same"},
               target={"enabled": True, "value": "same"})
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester="mann", reason="x",
                     feature_names=[world.ns("noop")])
    assert res.plan_id is None
    assert res.message == "No changes"


def test_flow25_becomes_noop_after_approval_still_verifies(world, store):
    f = world.seed("becomes", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    plan = _plan_one(world, store, f)
    approve(store, plan.plan_id, "siddhesh", approvers=APV)
    # someone manually brings target to the desired state before apply
    world.set(world.target.key, f.id, enabled=True, value="new")
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    assert res.state == PlanState.APPLIED.value, res.message
    assert f.name in res.noop                               # recorded as already-desired
    vr = verify_mod.verify_plan(world.client, store, plan.plan_id)
    assert vr.ok
