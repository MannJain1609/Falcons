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

import httpx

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
    noop: list[str] = field(default_factory=list)      # already in desired state (flow 25)
    failed: str | None = None                           # feature name that failed
    message: str | None = None
    idempotent: bool = False


def _cfg(fid: int, name: str, raw: dict) -> FlagConfig:
    return FlagConfig.from_future(fid, name, raw)


def _has_planned_removals(it: dict) -> bool:
    """True if the approved plan item contains `-` (prune) segment-override removals."""
    changes = _json(it.get("before_json")) or []
    return any(isinstance(c, dict) and c.get("kind") == "-" for c in changes)


def _write_flag(client: FlagsmithClient, store: Store, plan_id: str, target_key: str,
                is_undo: bool, it: dict, desired_raw: dict, snapshots: dict) -> tuple[str, str]:
    """Flow 35: re-read a flag immediately before writing it; refuse to clobber a
    concurrent change. Then write it atomically (PATCH promote / PUT restore).
    Returns ('applied'|'drift'|'error', detail) and journals the outcome."""
    fid, name = it["feature_id"], it["feature_name"]
    pre = snapshots.get(fid)
    if pre is not None:
        try:
            live_now = client.get_flag_raw(target_key, fid)
        except (FlagsmithError, httpx.HTTPError) as e:
            store.add_journal(plan_id, "FLAG_FAILED", feature_id=fid,
                              detail=f"{name}: unreadable before write, not written ({e})")
            return "error", f"{name}: unreadable before write ({e})"
        if flag_fingerprint(_cfg(fid, name, live_now)) != flag_fingerprint(_cfg(fid, name, pre)):
            store.add_journal(plan_id, "FLAG_DRIFT", feature_id=fid,
                              detail=f"{name} changed during apply window; halting")
            return "drift", name
    try:
        if is_undo or _has_planned_removals(it):
            # full restore / approved --prune: PUT the complete desired state. A PATCH
            # merges overrides by id and can never delete one (flow 22). The body is the
            # whole flag (default + every override), never a partial PUT.
            client.put_flag(target_key, fid, desired_raw)
        else:
            client.patch_flag(target_key, fid, desired_raw)  # atomic promote
    except FlagsmithError as e:
        store.add_journal(plan_id, "FLAG_FAILED", feature_id=fid, detail=f"{name}: {e}")
        return "error", f"{name}: {e}"
    except httpx.HTTPError as e:
        # Lost reply (flow 19/24/37): the write may or may not have landed. Read the flag
        # back and journal the truth instead of guessing or re-sending blind.
        desired_fp = flag_fingerprint(_cfg(fid, name, desired_raw))
        try:
            live_fp = flag_fingerprint(client.get_flag(target_key, fid, name))
        except (FlagsmithError, httpx.HTTPError) as e2:
            store.add_journal(plan_id, "FLAG_UNKNOWN", feature_id=fid,
                              detail=f"{name}: reply lost ({e}) and unreadable ({e2}); run resume")
            return "error", f"{name}: outcome unknown (reply lost); run resume"
        if live_fp == desired_fp:
            store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid,
                              detail=name)
            store.add_journal(plan_id, "NOTE", feature_id=fid,
                              detail=f"{name}: reply lost ({e}); write confirmed by read-back")
            return "applied", name
        store.add_journal(plan_id, "FLAG_FAILED", feature_id=fid,
                          detail=f"{name}: reply lost ({e}); read-back shows not written")
        return "error", f"{name}: not written (reply lost)"
    store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
    return "applied", name


def _integrity_ok(store: Store, plan: dict, items: list[dict], snapshots: dict) -> bool:
    """Hash binding (CONTEXT rule 3): the stored plan content (desired bodies + pre-apply
    snapshots) must still hash to exactly what the approver approved. Catches a plan row
    edited or extended after approval before anything is written."""
    approved = plan.get("approved_hash")
    if not approved or approved != plan.get("plan_hash"):
        return False
    pairs = []
    for it in items:
        pre = snapshots.get(it["feature_id"])
        if pre is None:
            return False
        pairs.append((_cfg(it["feature_id"], it["feature_name"], _json(it["after_json"])),
                      _cfg(it["feature_id"], it["feature_name"], pre)))
    return bool(pairs) and plan_hash(pairs) == approved


def _void_tampered(store: Store, plan_id: str, cur: PlanState) -> ApplyResult:
    msg = ("integrity check failed: stored plan content no longer matches the approved hash "
           "(plan row edited after approval?); nothing written — re-plan and re-approve")
    if can(cur, "void"):
        store.set_state(plan_id, next_state(cur, "void").value)
    store.add_journal(plan_id, "INTEGRITY_FAILED", detail=msg)
    return ApplyResult(plan_id=plan_id, state=store.get_plan(plan_id)["state"], message=msg)


def _classify(client, items, snapshots, is_undo, source_key, target_key,
              source_drift, target_drift, already_desired, write_set) -> None:
    """flows 8 / 25: re-read both sides live and sort each flag into drift / no-op / write."""
    for it in items:
        fid, name = it["feature_id"], it["feature_name"]
        desired_raw = _json(it["after_json"])
        desired_fp = flag_fingerprint(_cfg(fid, name, desired_raw))
        if not is_undo:
            if flag_fingerprint(client.get_flag(source_key, fid, name)) != desired_fp:
                source_drift.append(name)
                continue
        live_tgt_fp = flag_fingerprint(client.get_flag(target_key, fid, name))
        if live_tgt_fp == desired_fp:
            already_desired.append(name)
            continue
        pre = snapshots.get(fid)
        plan_tgt_fp = flag_fingerprint(_cfg(fid, name, pre)) if pre is not None else None
        if plan_tgt_fp is not None and live_tgt_fp != plan_tgt_fp:
            target_drift.append(name)
            continue
        write_set.append((it, desired_raw))


def _flip_parent_if_undone(store: Store, plan: dict, plan_id: str) -> None:
    """A successful undo flips its parent to UNDONE (best-effort; only if legal)."""
    if plan["kind"] == "undo" and plan["parent_plan_id"]:
        parent = store.get_plan(plan["parent_plan_id"])
        if parent is not None:
            pstate = PlanState(parent["state"])
            if can(pstate, "undone"):
                store.set_state(parent["id"], next_state(pstate, "undone").value)
                store.add_journal(parent["id"], "UNDONE", detail=f"restored by undo plan {plan_id}")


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
        if not _integrity_ok(store, plan, items, snapshots):
            return _void_tampered(store, plan_id, cur)

        # --- flows 8 / 25: re-read both sides live and classify each flag ---
        # Compare against the state approved (source side = desired; target side =
        # the pre-apply snapshot). Name the side and the flags that drifted (flow 8);
        # a target already in the desired state is a no-op, not a drift (flow 25).
        source_drift: list[str] = []
        target_drift: list[str] = []
        already_desired: list[str] = []
        write_set: list[tuple[dict, dict]] = []   # (item, desired_raw)
        try:
            _classify(client, items, snapshots, is_undo, source_key, target_key,
                      source_drift, target_drift, already_desired, write_set)
        except (FlagsmithError, httpx.HTTPError) as e:
            raise ApplyError(f"Flagsmith unreachable while checking for drift ({e}); "
                             "nothing written — retry the apply later") from e
        if source_drift or target_drift:
            store.set_state(plan_id, next_state(cur, "void").value)
            parts = []
            if source_drift:
                parts.append(f"source changed: {source_drift}")
            if target_drift:
                parts.append(f"target changed: {target_drift}")
            msg = "; ".join(parts)
            store.add_journal(plan_id, "VOIDED", detail=msg)
            return ApplyResult(plan_id=plan_id, state=PlanState.VOIDED.value,
                               message=f"aborted ({msg}); re-plan to pick up the delta")

        # --- apply ---
        store.set_state(plan_id, next_state(cur, "start_apply").value)
        store.add_journal(plan_id, "APPLY_START",
                          detail=f"by {actor}; {len(write_set)} to write, {len(already_desired)} already desired")

        applied: list[str] = []
        for i, (it, desired_raw) in enumerate(write_set):
            # flow 32: cooperative abort checkpoint — stop *between* flags, never
            # mid-flag, leaving a resumable/undoable partial.
            if store.is_abort_requested(plan_id) and applied:
                remaining = [w[0]["feature_name"] for w in write_set[i:]]
                store.add_journal(plan_id, "ABORTED",
                                  detail=f"aborted after {len(applied)}; untouched: {remaining}")
                store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
                store.clear_abort(plan_id)
                return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=applied,
                                   message=(f"aborted after {len(applied)} flag(s); {len(remaining)} untouched — "
                                            "resume to continue or undo to roll back"))
            outcome, detail = _write_flag(client, store, plan_id, target_key, is_undo,
                                          it, desired_raw, snapshots)
            if outcome == "applied":
                applied.append(detail)
                continue
            # drift or error: halt, leaving earlier flags applied (flows 18, 35)
            store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
            failed = detail.split(":", 1)[0] if outcome == "error" else detail
            how = "changed during apply" if outcome == "drift" else detail
            return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value,
                               applied=applied, failed=failed,
                               message=f"halted: {how}; {len(applied)} flag(s) already applied")

        for name in already_desired:
            store.add_journal(plan_id, "FLAG_NOOP", detail=f"{name}: already in desired state")

        store.set_state(plan_id, next_state(PlanState.APPLYING, "applied").value)
        store.add_journal(plan_id, "APPLY_DONE",
                          detail=f"{len(applied)} applied, {len(already_desired)} already desired")
        _flip_parent_if_undone(store, plan, plan_id)

        return ApplyResult(plan_id=plan_id, state=PlanState.APPLIED.value,
                           applied=applied, noop=already_desired)
    finally:
        store.release_lock(target_env_id)


def resume_plan(client: FlagsmithClient, store: Store, plan_id: str, actor: str) -> ApplyResult:
    """Flow 24: recover a plan stuck APPLYING (process crashed between a PATCH and its
    journal row). For each not-yet-journalled flag we re-read the target:
      * equal to the intended config  -> it was written before the crash; mark applied;
      * equal to the pre-apply snapshot -> never written; re-check its hash and write it;
      * different from both             -> ambiguous change; stop (fail closed);
      * unreadable                      -> stop.
    """
    plan = store.get_plan(plan_id)
    if plan is None:
        raise ApplyError(f"plan {plan_id} not found")
    cur = PlanState(plan["state"])
    if cur in (PlanState.APPLIED, PlanState.VERIFIED, PlanState.CONTRADICTED):
        applied = [j["detail"] for j in store.journal(plan_id) if j["status"] == "FLAG_APPLIED"]
        return ApplyResult(plan_id=plan_id, state=cur.value, applied=applied,
                           idempotent=True, message="plan already applied")
    # APPLYING = crashed mid-apply; FAILED = halted mid-batch or aborted (flows 18, 32).
    if cur not in (PlanState.APPLYING, PlanState.FAILED):
        raise ApplyError(f"resume only recovers a plan left APPLYING or FAILED (state is {cur.value})")

    is_undo = plan["kind"] == "undo"
    target_env_id = plan["target_env_id"]
    target_key = plan["target_env_key"]

    if not store.acquire_lock(target_env_id, holder=actor, plan_id=plan_id):
        held = store.get_lock(target_env_id)
        raise ApplyError(f"target env {target_env_id} is locked by apply of plan "
                         f"{held['plan_id']} (holder {held['holder']}); try again later")
    try:
        items = [i for i in store.items(plan_id) if i["action"] != "refused"]
        snapshots = store.snapshots(plan_id)
        if not _integrity_ok(store, plan, items, snapshots):
            return _void_tampered(store, plan_id, cur)
        done = {j["feature_id"] for j in store.journal(plan_id) if j["status"] == "FLAG_APPLIED"}

        applied: list[str] = []
        pending: list[tuple[dict, dict]] = []
        for it in items:
            fid, name = it["feature_id"], it["feature_name"]
            desired_raw = _json(it["after_json"])
            desired_fp = flag_fingerprint(_cfg(fid, name, desired_raw))
            if fid in done:
                applied.append(name)
                continue
            try:
                live_fp = flag_fingerprint(client.get_flag(target_key, fid, name))
            except (FlagsmithError, httpx.HTTPError) as e:
                store.add_journal(plan_id, "RESUME_STOP", feature_id=fid, detail=f"{name}: unreadable ({e})")
                store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
                return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=applied,
                                   failed=name, message=f"resume halted: {name} unreadable; stop")
            if live_fp == desired_fp:
                store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
                applied.append(name)
            elif (pre := snapshots.get(fid)) is not None and live_fp == flag_fingerprint(_cfg(fid, name, pre)):
                pending.append((it, desired_raw))
            else:
                store.add_journal(plan_id, "RESUME_STOP", feature_id=fid,
                                  detail=f"{name}: diverged from both intended and snapshot; stop")
                store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
                return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=applied,
                                   failed=name, message=f"resume halted: {name} changed unexpectedly; stop")

        store.add_journal(plan_id, "RESUME", detail=f"by {actor}; recovered {len(applied)}, {len(pending)} to write")
        for it, desired_raw in pending:
            outcome, detail = _write_flag(client, store, plan_id, target_key, is_undo,
                                          it, desired_raw, snapshots)
            if outcome == "applied":
                applied.append(detail)
                continue
            store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
            failed = detail.split(":", 1)[0] if outcome == "error" else detail
            how = "changed during apply" if outcome == "drift" else detail
            return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=applied,
                               failed=failed, message=f"resume halted: {how}; {len(applied)} applied")

        store.set_state(plan_id, next_state(PlanState.APPLYING, "applied").value)
        store.add_journal(plan_id, "APPLY_DONE", detail=f"resumed; {len(applied)} applied")
        _flip_parent_if_undone(store, plan, plan_id)
        return ApplyResult(plan_id=plan_id, state=PlanState.APPLIED.value, applied=applied)
    finally:
        store.release_lock(target_env_id)


def _json(s):
    import json
    if s is None:
        return None
    return json.loads(s) if isinstance(s, str) else s
