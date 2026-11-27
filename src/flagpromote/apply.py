"""Apply an approved plan to the target environment (flows 8, 17, 18, 26, 35, 37).

Guarantees:
  * exactly one apply per target env at a time (SQLite lock, flow 26);
  * the plan's content is re-hashed live and must still match the approved hash,
    else the plan is VOIDED and nothing is written (flow 8);
  * each flag is re-read immediately before its write and must still match the
    pre-apply snapshot, else the apply halts (flow 35);
  * each flag is written in one atomic `__future__` call (PATCH to promote, PUT to
    restore for undo plans) and journalled; a failure halts the run, leaving earlier
    flags applied and the plan FAILED (flow 18) — partial state is recorded, not lost;
  * re-applying an APPLIED plan is a no-op that returns the recorded result (flow 37).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .client import FlagsmithClient, FlagsmithError
from .hashing import flag_fingerprint, plan_hash
from .models import FlagConfig, PlanState
from .statemachine import can, next_state
from .store import Store


class ApplyError(RuntimeError):
    pass


@dataclass
class ApplyResult:
    plan_id: str
    state: str
    applied: list[str] = field(default_factory=list)   # feature names written
    failed: str | None = None                           # feature name that failed
    message: str | None = None
    idempotent: bool = False


def _cfg(fid: int, name: str, raw: dict) -> FlagConfig:
    return FlagConfig.from_future(fid, name, raw)


def apply_plan(client: FlagsmithClient, store: Store, plan_id: str, actor: str) -> ApplyResult:
    plan = store.get_plan(plan_id)
    if plan is None:
        raise ApplyError(f"plan {plan_id} not found")

    cur = PlanState(plan["state"])

    # flow 37: idempotent replay — already applied, write nothing.
    if cur in (PlanState.APPLIED, PlanState.VERIFIED, PlanState.CONTRADICTED):
        applied = [j["detail"] for j in store.journal(plan_id) if j["status"] == "FLAG_APPLIED"]
        return ApplyResult(plan_id=plan_id, state=cur.value, applied=applied,
                           idempotent=True, message="plan already applied")

    if cur != PlanState.APPROVED:
        raise ApplyError(f"cannot apply a plan in state {cur.value} (must be APPROVED)")
    if store.is_expired(plan_id):
        raise ApplyError("plan expired before apply; re-plan")

    is_undo = plan["kind"] == "undo"
    target_env_id = plan["target_env_id"]
    target_key = plan["target_env_key"]
    source_key = plan["source_env_key"]

    # flow 26: single-writer lock on the target environment.
    if not store.acquire_lock(target_env_id, holder=actor, plan_id=plan_id):
        held = store.get_lock(target_env_id)
        raise ApplyError(f"target env {target_env_id} is locked by apply of plan "
                         f"{held['plan_id']} (holder {held['holder']}); try again later")

    try:
        items = [i for i in store.items(plan_id) if i["action"] != "refused"]
        snapshots = store.snapshots(plan_id)

        # --- flow 8: live re-hash of both sides; must equal the approved hash ---
        pairs: list[tuple[FlagConfig, FlagConfig]] = []
        for it in items:
            fid, name = it["feature_id"], it["feature_name"]
            desired_raw = _json(it["after_json"])
            if is_undo:
                source_cfg = _cfg(fid, name, desired_raw)       # frozen restore target
            else:
                source_cfg = client.get_flag(source_key, fid, name)  # live source
            target_cfg = client.get_flag(target_key, fid, name)      # live target
            pairs.append((source_cfg, target_cfg))

        live_hash = plan_hash(pairs)
        if live_hash != plan["approved_hash"]:
            store.set_state(plan_id, next_state(cur, "void").value)
            store.add_journal(plan_id, "VOIDED",
                              detail="live hash != approved hash; source or target drifted after approval")
            return ApplyResult(plan_id=plan_id, state=PlanState.VOIDED.value,
                               message="aborted: the environments changed after approval; re-plan")

        # --- apply ---
        store.set_state(plan_id, next_state(cur, "start_apply").value)
        store.add_journal(plan_id, "APPLY_START", detail=f"by {actor}; {len(items)} flag(s)")

        applied: list[str] = []
        for it in items:
            fid, name = it["feature_id"], it["feature_name"]
            desired_raw = _json(it["after_json"])

            # flow 35: re-read this flag right before writing; it must still match
            # the pre-apply snapshot or we refuse to clobber a concurrent change.
            pre = snapshots.get(fid)
            if pre is not None:
                live_now = client.get_flag_raw(target_key, fid)
                if flag_fingerprint(_cfg(fid, name, live_now)) != flag_fingerprint(_cfg(fid, name, pre)):
                    store.add_journal(plan_id, "FLAG_DRIFT", feature_id=fid,
                                      detail=f"{name} changed during apply window; halting")
                    store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
                    return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value,
                                       applied=applied, failed=name,
                                       message=f"halted: {name} changed during apply; {len(applied)} flag(s) already applied")

            try:
                if is_undo:
                    client.put_flag(target_key, fid, desired_raw)   # full restore
                else:
                    client.patch_flag(target_key, fid, desired_raw)  # atomic promote
            except FlagsmithError as e:
                store.add_journal(plan_id, "FLAG_FAILED", feature_id=fid, detail=f"{name}: {e}")
                store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
                return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value,
                                   applied=applied, failed=name,
                                   message=f"halted on {name}: {e}; {len(applied)} flag(s) already applied")

            applied.append(name)
            store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)

        store.set_state(plan_id, next_state(PlanState.APPLYING, "applied").value)
        store.add_journal(plan_id, "APPLY_DONE", detail=f"{len(applied)} flag(s) applied")

        # a successful undo flips its parent to UNDONE (best-effort; only if legal)
        if is_undo and plan["parent_plan_id"]:
            parent = store.get_plan(plan["parent_plan_id"])
            if parent is not None:
                pstate = PlanState(parent["state"])
                if can(pstate, "undone"):
                    store.set_state(parent["id"], next_state(pstate, "undone").value)
                    store.add_journal(parent["id"], "UNDONE", detail=f"restored by undo plan {plan_id}")

        return ApplyResult(plan_id=plan_id, state=PlanState.APPLIED.value, applied=applied)
    finally:
        store.release_lock(target_env_id)


def _json(s):
    import json
    if s is None:
        return None
    return json.loads(s) if isinstance(s, str) else s
