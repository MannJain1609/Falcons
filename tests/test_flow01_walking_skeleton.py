"""Flow 1 (walking skeleton): plan -> approve -> apply -> verify -> undo, end to end
against the real local Flagsmith. This is the spine the whole product hangs off."""
from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.planner import build_plan


def test_flow01_promote_verify_undo(world, store):
    approvers = world.client.s.approvers  # ("siddhesh","mann","vedang")

    # source has the new config; target is behind
    greeting = world.seed("greeting",
                          source={"enabled": True, "value": "hello-prod"},
                          target={"enabled": False, "value": "hello-old"})
    fid = greeting.id

    # --- plan ---
    plan = build_plan(world.client, store,
                      source=world.source, target=world.target,
                      requester="mann", reason="promote greeting to target",
                      feature_names=[greeting.name])
    assert plan.plan_id is not None
    assert len(plan.diffs) == 1 and plan.diffs[0].feature_name == greeting.name
    assert store.get_plan(plan.plan_id)["state"] == PlanState.PLANNED.value

    # --- approve (separation of duties: requester mann != approver siddhesh) ---
    decision = approve(store, plan.plan_id, "siddhesh", approvers=approvers)
    assert decision.state == PlanState.APPROVED.value
    assert store.get_plan(plan.plan_id)["approved_hash"] == plan.plan_hash

    # --- apply ---
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    assert res.state == PlanState.APPLIED.value, res.message
    assert res.applied == [greeting.name]

    # target now equals source
    live = world.client.get_flag(world.target.key, fid, greeting.name)
    assert live.enabled is True
    assert live.value is not None and live.value.value == "hello-prod"

    # --- verify ---
    vr = verify_mod.verify_plan(world.client, store, plan.plan_id)
    assert vr.ok, [v.notes for v in vr.verdicts]
    assert store.get_plan(plan.plan_id)["state"] == PlanState.VERIFIED.value

    # --- undo: restore target to its pre-apply state ---
    undo_plan = undo_mod.build_undo_plan(world.client, store, plan.plan_id,
                                         requester="mann", reason="revert")
    assert undo_plan.plan_id is not None
    approve(store, undo_plan.plan_id, "vedang", approvers=approvers)
    ures = apply_mod.apply_plan(world.client, store, undo_plan.plan_id, actor="vedang")
    assert ures.state == PlanState.APPLIED.value, ures.message

    restored = world.client.get_flag(world.target.key, fid, greeting.name)
    assert restored.enabled is False
    assert restored.value is not None and restored.value.value == "hello-old"

    # the verified original stays VERIFIED (terminal); the undo is its own plan,
    # linked back via parent_plan_id, now APPLIED
    assert store.get_plan(plan.plan_id)["state"] == PlanState.VERIFIED.value
    assert store.get_plan(undo_plan.plan_id)["parent_plan_id"] == plan.plan_id
    assert store.get_plan(undo_plan.plan_id)["state"] == PlanState.APPLIED.value


def test_flow01_undo_before_verify_marks_parent_undone(world, store):
    """Undo of a still-APPLIED (not yet verified) plan flips the original to UNDONE."""
    approvers = world.client.s.approvers
    f = world.seed("knob", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester="mann", reason="promote", feature_names=[f.name])
    approve(store, plan.plan_id, "siddhesh", approvers=approvers)
    apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    assert store.get_plan(plan.plan_id)["state"] == PlanState.APPLIED.value

    undo_plan = undo_mod.build_undo_plan(world.client, store, plan.plan_id,
                                         requester="mann", reason="revert")
    approve(store, undo_plan.plan_id, "vedang", approvers=approvers)
    apply_mod.apply_plan(world.client, store, undo_plan.plan_id, actor="vedang")

    assert store.get_plan(plan.plan_id)["state"] == PlanState.UNDONE.value
    restored = world.client.get_flag(world.target.key, f.id, f.name)
    assert restored.enabled is False and restored.value.value == "old"


def test_flow01_idempotent_reapply(world, store):
    approvers = world.client.s.approvers
    retries = world.seed("retries", source={"enabled": True, "value": "3"},
                         target={"enabled": False, "value": "1"})
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester="mann", reason="bump", feature_names=[retries.name])
    approve(store, plan.plan_id, "siddhesh", approvers=approvers)
    apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")

    again = apply_mod.apply_plan(world.client, store, plan.plan_id, actor="siddhesh")
    assert again.idempotent is True
    assert again.state in (PlanState.APPLIED.value, PlanState.VERIFIED.value)
