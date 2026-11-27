"""Out-of-band approval, rejection and withdrawal (flows 5, 6, 7, 15, 16).

Separation of duties (NIST AC-5): the approver must be a named person on the allowlist
and must not be the requester or any editor of the plan. There is deliberately NO agent
"approve" tool — approval is a human action recorded here, bound to the plan hash at the
moment of approval so a later edit voids it.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import PlanState
from .statemachine import next_state
from .store import Store


class ApprovalError(RuntimeError):
    pass


@dataclass
class Decision:
    plan_id: str
    state: str
    actor: str
    bound_hash: str | None = None


def _load(store: Store, plan_id: str) -> dict:
    plan = store.get_plan(plan_id)
    if plan is None:
        raise ApprovalError(f"plan {plan_id} not found")
    return plan


def approve(store: Store, plan_id: str, approver: str, *, approvers: tuple[str, ...],
            reason: str | None = None) -> Decision:
    plan = _load(store, plan_id)
    cur = PlanState(plan["state"])
    # flow 9: approving an already-approved plan is idempotent (no second write).
    if cur == PlanState.APPROVED:
        prior = next((a for a in store.approvals(plan_id) if a["decision"] == "APPROVED"), None)
        return Decision(plan_id=plan_id, state=cur.value,
                        actor=(prior or {}).get("actor", approver),
                        bound_hash=plan["approved_hash"])
    if cur != PlanState.PLANNED:
        raise ApprovalError(f"cannot approve a plan in state {cur.value} "
                            "(decided plans are immutable)")
    if store.is_expired(plan_id):
        raise ApprovalError("plan has expired; re-plan to refresh the hash")

    if approver not in approvers:
        raise ApprovalError(f"{approver!r} is not on the approver allowlist {list(approvers)}")
    if approver == plan["requester"]:
        raise ApprovalError("separation of duties: the requester cannot approve their own plan")
    if approver in store.editors(plan_id):
        raise ApprovalError("separation of duties: an editor of the plan cannot approve it")

    new = next_state(cur, "approve")
    store.record_approval(plan_id, approver, "APPROVED", reason=reason, bound_hash=plan["plan_hash"])
    store.set_approved_hash(plan_id, plan["plan_hash"])
    store.set_state(plan_id, new.value)
    store.add_journal(plan_id, "APPROVED", detail=f"approved by {approver}")
    return Decision(plan_id=plan_id, state=new.value, actor=approver, bound_hash=plan["plan_hash"])


def reject(store: Store, plan_id: str, approver: str, *, approvers: tuple[str, ...],
           reason: str | None = None) -> Decision:
    plan = _load(store, plan_id)
    cur = PlanState(plan["state"])
    if cur != PlanState.PLANNED:
        raise ApprovalError(f"cannot reject a plan in state {cur.value}")
    if not (reason and reason.strip()):
        raise ApprovalError("rejection requires a reason (flow 7)")
    if approver not in approvers:
        raise ApprovalError(f"{approver!r} is not on the approver allowlist {list(approvers)}")
    if approver == plan["requester"] or approver in store.editors(plan_id):
        raise ApprovalError("the requester/an editor cannot reject their own plan (reject is a "
                            "reviewer decision); use `withdraw` to cancel it")
    new = next_state(cur, "reject")
    store.record_approval(plan_id, approver, "REJECTED", reason=reason, bound_hash=plan["plan_hash"])
    store.set_state(plan_id, new.value)
    store.add_journal(plan_id, "REJECTED", detail=f"rejected by {approver}: {reason or ''}")
    return Decision(plan_id=plan_id, state=new.value, actor=approver)


def withdraw(store: Store, plan_id: str, requester: str, *, reason: str | None = None) -> Decision:
    plan = _load(store, plan_id)
    cur = PlanState(plan["state"])
    if cur != PlanState.PLANNED:
        raise ApprovalError(f"cannot withdraw a plan in state {cur.value}")
    if requester != plan["requester"] and requester not in store.editors(plan_id):
        raise ApprovalError("only the requester or an editor may withdraw a plan")
    new = next_state(cur, "withdraw")
    store.set_state(plan_id, new.value)
    store.add_journal(plan_id, "WITHDRAWN", detail=f"withdrawn by {requester}: {reason or ''}")
    return Decision(plan_id=plan_id, state=new.value, actor=requester)
