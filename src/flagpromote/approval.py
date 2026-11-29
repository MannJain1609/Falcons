"""Out-of-band approval, rejection and withdrawal (flows 5, 7, 15, 16).

Every principal is a Flagsmith user account (`identity.Identity`); there are no free-text
names. Separation of duties (NIST AC-5) is decided by Flagsmith user id alone: the approver
must not be the requester or any editor of the plan, whatever email or label either
account shows. Whether the account is *allowed* to approve on the target environment is a
Flagsmith permission (APPROVE_CHANGE_REQUEST or environment admin), checked by the
account gate in `authz.py`, which is the only path the CLI uses. There is deliberately NO
agent "approve" tool — approval is a human action recorded here, bound to the plan hash at
the moment of approval so a later edit voids it.

Plans written before account auth carry no requester id; they can be withdrawn by any
account (so they stop blocking their flags) but never approved, rejected or applied.
"""
from __future__ import annotations

from dataclasses import dataclass
import dataclasses
import json

from .hashing import plan_hash
from .identity import Identity
from .models import FlagConfig, PlanState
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
    actor_id: int | None = None


def _account(who: object, role: str) -> Identity:
    if not isinstance(who, Identity):
        raise ApprovalError(f"the {role} must be an authenticated Flagsmith account "
                            f"(`fp login`), not {type(who).__name__}")
    return who


def separation_violation(store: Store, plan: dict, who: Identity, verb: str) -> str | None:
    """Why `who` may not `verb` (approve/reject) `plan`, or None. Pure id comparison."""
    pid = plan["id"]
    nxt = f"`fp approve {pid}`" if verb == "approve" else f"`fp reject {pid} --reason \"...\"`"
    if plan.get("requester_id") is None:
        return (f"plan {pid} was created before Flagsmith account auth and has no account-bound "
                f"requester; it cannot be {verb}d — withdraw it (`fp withdraw {pid}`) and re-plan")
    if who.user_id == plan["requester_id"]:
        return (f"separation of duties: the requester cannot {verb} their own plan {pid} "
                f"(same Flagsmith account, user id {who.user_id}); another account with approve "
                f"permission on the target environment must run {nxt}")
    if who.user_id in store.editor_ids(pid):
        return (f"separation of duties: an editor of plan {pid} cannot {verb} it "
                f"(Flagsmith user id {who.user_id}); another account with approve permission must run {nxt}")
    return None


def _strip_seg_ids(cfg: FlagConfig, skip_ids: set[int]) -> FlagConfig:
    if not skip_ids or not cfg.segment_overrides:
        return cfg
    kept = tuple(o for o in cfg.segment_overrides if o.segment_id not in skip_ids)
    return dataclasses.replace(cfg, segment_overrides=kept)


def _verify_plan_integrity(store: Store, plan: dict) -> None:
    items = [i for i in store.items(plan["id"]) if i["action"] != "refused"]
    snapshots = store.snapshots(plan["id"])
    expected = plan.get("expected_items")
    if expected is not None and len(items) != expected:
        raise ApprovalError("plan integrity check failed: item count mismatch")
    if not items:
        if snapshots:
            raise ApprovalError("plan integrity check failed: missing plan items")
        return
    try:
        skip_ids = set(json.loads(plan.get("pipeline_seg_ids") or "[]")) if plan.get("kind") != "undo" else set()
        pairs: list[tuple[FlagConfig, FlagConfig]] = []
        for it in items:
            fid, name = it["feature_id"], it["feature_name"]
            if fid not in snapshots:
                raise ApprovalError("plan integrity check failed: missing snapshot")
            after_raw = json.loads(it["after_json"])
            after_cfg = _strip_seg_ids(FlagConfig.from_future(fid, name, after_raw), skip_ids)
            snap_cfg = _strip_seg_ids(FlagConfig.from_future(fid, name, snapshots[fid]), skip_ids)
            pairs.append((after_cfg, snap_cfg))
        computed = plan_hash(pairs)
    except ApprovalError:
        raise
    except (json.JSONDecodeError, TypeError, KeyError, ValueError) as e:
        raise ApprovalError(f"plan integrity check failed: malformed stored plan ({e})") from e
    if computed != plan["plan_hash"]:
        raise ApprovalError("plan integrity check failed: stored plan does not match plan_hash")


def _load(store: Store, plan_id: str) -> dict:
    plan = store.get_plan(plan_id)
    if plan is None:
        raise ApprovalError(f"plan {plan_id} not found; run `fp ledger` to list recent plan IDs")
    return plan


def approve(store: Store, plan_id: str, approver: Identity, *, reason: str | None = None) -> Decision:
    who = _account(approver, "approver")
    with store.transaction():
        plan = _load(store, plan_id)
        cur = PlanState(plan["state"])
        # flow 9: approving an already-approved plan is idempotent (no second write).
        if cur == PlanState.APPROVED:
            prior = store.binding_approval(plan_id) or {}
            return Decision(plan_id=plan_id, state=cur.value,
                            actor=prior.get("actor", who.principal),
                            actor_id=prior.get("actor_id"),
                            bound_hash=plan["approved_hash"])
        if cur != PlanState.PLANNED:
            raise ApprovalError(
                f"cannot approve plan {plan_id} in state {cur.value} "
                f"(decided plans are immutable); inspect with `fp status {plan_id}`"
            )
        if store.is_expired(plan_id):
            raise ApprovalError(
                f"plan {plan_id} has expired; run `fp plan` again to refresh the hash"
            )
        why = separation_violation(store, plan, who, "approve")
        if why:
            raise ApprovalError(why)
        _verify_plan_integrity(store, plan)

        new = next_state(cur, "approve")
        store.record_approval(plan_id, who, "APPROVED", reason=reason, bound_hash=plan["plan_hash"])
        store.set_approved_hash(plan_id, plan["plan_hash"])
        store.set_state(plan_id, new.value)
        store.add_journal(plan_id, "APPROVED", detail=f"approved by {who.principal} (user {who.user_id})")
        return Decision(plan_id=plan_id, state=new.value, actor=who.principal,
                        actor_id=who.user_id, bound_hash=plan["plan_hash"])


def review_refusal(store: Store, plan: dict, who: Identity, verb: str) -> str | None:
    """The separation-of-duties refusal for `who` reviewing `plan`, with the self-cancel hint
    a requester needs when they try to reject their own plan; None when they may review."""
    why = separation_violation(store, plan, who, verb)
    if why and verb == "reject" and plan.get("requester_id") is not None:
        why += f"; to cancel your own plan run `fp withdraw {plan['id']}`"
    return why


def reject(store: Store, plan_id: str, approver: Identity, *, reason: str | None = None) -> Decision:
    who = _account(approver, "reviewer")
    with store.transaction():
        plan = _load(store, plan_id)
        cur = PlanState(plan["state"])
        if cur != PlanState.PLANNED:
            raise ApprovalError(
                f"cannot reject plan {plan_id} in state {cur.value}; inspect with `fp status {plan_id}`"
            )
        if not (reason and reason.strip()):
            raise ApprovalError(
                f"rejection of plan {plan_id} requires a reason (flow 7); "
                f"run `fp reject {plan_id} --reason \"...\"`"
            )
        why = review_refusal(store, plan, who, "reject")
        if why:
            raise ApprovalError(why)
        new = next_state(cur, "reject")
        store.record_approval(plan_id, who, "REJECTED", reason=reason, bound_hash=plan["plan_hash"])
        store.set_state(plan_id, new.value)
        store.add_journal(plan_id, "REJECTED",
                          detail=f"rejected by {who.principal} (user {who.user_id}): {reason or ''}")
        return Decision(plan_id=plan_id, state=new.value, actor=who.principal, actor_id=who.user_id)


def withdraw(store: Store, plan_id: str, requester: Identity, *, reason: str | None = None) -> Decision:
    who = _account(requester, "requester")
    with store.transaction():
        plan = _load(store, plan_id)
        cur = PlanState(plan["state"])
        if cur != PlanState.PLANNED:
            raise ApprovalError(
                f"cannot withdraw plan {plan_id} in state {cur.value} (only PLANNED plans can be withdrawn); "
                f"inspect with `fp status {plan_id}`"
            )
        legacy = plan.get("requester_id") is None
        if not legacy and who.user_id != plan["requester_id"] and who.user_id not in store.editor_ids(plan_id):
            raise ApprovalError(
                f"only the requester or an editor may withdraw plan {plan_id} "
                f"(requester {plan['requester']!r}, Flagsmith user id {plan['requester_id']}); "
                f"you are user id {who.user_id}; only that account can run `fp withdraw {plan_id}` "
                f"(reviewers use `fp reject {plan_id} --reason \"...\"`)"
            )
        new = next_state(cur, "withdraw")
        store.set_state(plan_id, new.value)
        note = " (pre-account-auth plan)" if legacy else ""
        store.add_journal(plan_id, "WITHDRAWN",
                          detail=f"withdrawn by {who.principal} (user {who.user_id}){note}: {reason or ''}")
        return Decision(plan_id=plan_id, state=new.value, actor=who.principal, actor_id=who.user_id)
