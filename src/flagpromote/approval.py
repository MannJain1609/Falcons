"""Out-of-band approval, rejection and withdrawal (flows 5, 6, 7, 15, 16).

Separation of duties (NIST AC-5): the approver must be a named person on the allowlist
and must not be the requester or any editor of the plan. There is deliberately NO agent
"approve" tool — approval is a human action recorded here, bound to the plan hash at the
moment of approval so a later edit voids it.
"""
from __future__ import annotations

from dataclasses import dataclass
import dataclasses
import json
import unicodedata

from .hashing import plan_hash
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


# Visible-looking-blank letters/symbols that are not in C*/Z*/M* but render as nothing.
_INVISIBLE_FILLERS = {"\u2800", "\u3164", "\u115f", "\u1160", "\uffa0", "\u180e"}


def _canon_actor(name: str) -> str:
    """Identity canonicalisation for separation-of-duties comparisons only (the allowlist
    stays exact): NFKC + casefold, then drop every control/format/unassigned (C*),
    separator (Z*) and combining-mark (M*) codepoint plus blank filler glyphs."""
    folded = unicodedata.normalize("NFKC", name).casefold()
    return "".join(
        ch for ch in folded
        if unicodedata.category(ch)[0] not in ("C", "Z", "M") and ch not in _INVISIBLE_FILLERS
    )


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


def approve(store: Store, plan_id: str, approver: str, *, approvers: tuple[str, ...],
            reason: str | None = None) -> Decision:
    with store.transaction():
        plan = _load(store, plan_id)
        cur = PlanState(plan["state"])
        # flow 9: approving an already-approved plan is idempotent (no second write).
        if cur == PlanState.APPROVED:
            prior = next((a for a in store.approvals(plan_id) if a["decision"] == "APPROVED"), None)
            return Decision(plan_id=plan_id, state=cur.value,
                            actor=(prior or {}).get("actor", approver),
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

        if approver not in approvers:
            raise ApprovalError(
                f"{approver!r} is not on the approver allowlist {list(approvers)} for plan {plan_id}; "
                f"run `fp approve {plan_id} --as <approver>` with an allowlisted reviewer"
            )
        canon_apv = _canon_actor(approver)
        if canon_apv == _canon_actor(plan["requester"]):
            raise ApprovalError(
                f"separation of duties: the requester cannot approve their own plan {plan_id} "
                f"(requester {plan['requester']!r}); have an allowlisted reviewer run "
                f"`fp approve {plan_id} --as <approver>`"
            )
        if canon_apv in {_canon_actor(e) for e in store.editors(plan_id)}:
            raise ApprovalError(
                f"separation of duties: an editor of plan {plan_id} cannot approve it; "
                f"have another allowlisted reviewer run `fp approve {plan_id} --as <approver>`"
            )
        _verify_plan_integrity(store, plan)

        new = next_state(cur, "approve")
        store.record_approval(plan_id, approver, "APPROVED", reason=reason, bound_hash=plan["plan_hash"])
        store.set_approved_hash(plan_id, plan["plan_hash"])
        store.set_state(plan_id, new.value)
        store.add_journal(plan_id, "APPROVED", detail=f"approved by {approver}")
        return Decision(plan_id=plan_id, state=new.value, actor=approver, bound_hash=plan["plan_hash"])


def reject(store: Store, plan_id: str, approver: str, *, approvers: tuple[str, ...],
           reason: str | None = None) -> Decision:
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
                f"run `fp reject {plan_id} --as {approver} --reason \"...\"`"
            )
        if approver not in approvers:
            raise ApprovalError(
                f"{approver!r} is not on the approver allowlist {list(approvers)} for plan {plan_id}; "
                f"run `fp reject {plan_id} --as <approver> --reason \"...\"` with an allowlisted reviewer"
            )
        canon_apv = _canon_actor(approver)
        if canon_apv == _canon_actor(plan["requester"]) or canon_apv in {_canon_actor(e) for e in store.editors(plan_id)}:
            raise ApprovalError(
                f"the requester/an editor cannot reject their own plan {plan_id} (reject is a "
                f"reviewer decision); run `fp withdraw {plan_id} --as {approver}` to cancel it"
            )
        new = next_state(cur, "reject")
        store.record_approval(plan_id, approver, "REJECTED", reason=reason, bound_hash=plan["plan_hash"])
        store.set_state(plan_id, new.value)
        store.add_journal(plan_id, "REJECTED", detail=f"rejected by {approver}: {reason or ''}")
        return Decision(plan_id=plan_id, state=new.value, actor=approver)


def withdraw(store: Store, plan_id: str, requester: str, *, reason: str | None = None) -> Decision:
    with store.transaction():
        plan = _load(store, plan_id)
        cur = PlanState(plan["state"])
        if cur != PlanState.PLANNED:
            raise ApprovalError(
                f"cannot withdraw plan {plan_id} in state {cur.value} (only PLANNED plans can be withdrawn); "
                f"inspect with `fp status {plan_id}`"
            )
        canon = _canon_actor(requester)
        if canon != _canon_actor(plan["requester"]) and canon not in {_canon_actor(e) for e in store.editors(plan_id)}:
            raise ApprovalError(
                f"only the requester or an editor may withdraw plan {plan_id} "
                f"(requester {plan['requester']!r}); run `fp withdraw {plan_id} --as {plan['requester']}`"
            )
        new = next_state(cur, "withdraw")
        store.set_state(plan_id, new.value)
        store.add_journal(plan_id, "WITHDRAWN", detail=f"withdrawn by {requester}: {reason or ''}")
        return Decision(plan_id=plan_id, state=new.value, actor=requester)
