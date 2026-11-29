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
from datetime import datetime
import json
import time

import httpx

from .client import FlagsmithClient, FlagsmithError
from .hashing import flag_fingerprint, plan_hash
from .identity import Identity
from .models import FlagConfig, PlanState, SegmentOverride, enrich_segment_names, strip_pipeline_overrides
from .statemachine import can, next_state
from .store import Store
from .tags import GOVERNANCE_TAGS


class ApplyError(RuntimeError):
    pass


def _require_account(actor: object) -> None:
    if not isinstance(actor, Identity):
        raise ApplyError("apply needs an authenticated Flagsmith account as actor (`fp login`)")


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


def _norm_cfg(client: FlagsmithClient, seg_cache: dict[str, dict[int, str] | None],
              cfg: FlagConfig, *, is_undo: bool) -> FlagConfig:
    if not is_undo and cfg.segment_overrides:
        if "names" not in seg_cache:
            # not swallowed: a failed read must surface (as the planner does), never silently
            # disable pipeline-override stripping and risk a spurious VOID
            seg_cache["names"] = {s["id"]: s.get("name") for s in client.list_segments()}
        cfg, _ = strip_pipeline_overrides(enrich_segment_names(cfg, seg_cache["names"] or {}))
    return cfg


def _norm_fp(client: FlagsmithClient, seg_cache: dict[str, dict[int, str] | None],
             cfg: FlagConfig, *, is_undo: bool) -> dict:
    return flag_fingerprint(_norm_cfg(client, seg_cache, cfg, is_undo=is_undo))


def _verify_approved_integrity(
    client: FlagsmithClient,
    store: Store,
    plan_id: str,
    plan: dict,
    cur: PlanState,
    items: list[dict],
    snapshots: dict[int, dict],
    seg_cache: dict[str, dict[int, str] | None],
    *,
    is_undo: bool,
    void_on_fail: bool = True,
) -> None:
    def _fail(msg: str) -> None:
        if void_on_fail and can(cur, "void"):
            store.set_state(plan_id, next_state(cur, "void").value)
            store.add_journal(plan_id, "VOIDED", detail=msg)
        raise ApplyError(msg)

    if not plan.get("approved_hash") or plan["approved_hash"] != plan["plan_hash"]:
        _fail("plan integrity check failed: approved_hash does not match plan_hash")
    expected_items = plan.get("expected_items")
    if expected_items is not None and len(items) != expected_items:
        _fail("plan integrity check failed: stored item count does not match")
    if items:
        pairs: list[tuple[FlagConfig, FlagConfig]] = []
        try:
            for it in items:
                fid, name = it["feature_id"], it["feature_name"]
                if fid not in snapshots:
                    _fail(f"plan integrity check failed: missing snapshot for {name}")
                desired_cfg = _norm_cfg(client, seg_cache, _cfg(fid, name, _json(it["after_json"])), is_undo=is_undo)
                snap_cfg = _norm_cfg(client, seg_cache, _cfg(fid, name, snapshots[fid]), is_undo=is_undo)
                pairs.append((desired_cfg, snap_cfg))
            computed = plan_hash(pairs)
        except ApplyError:
            raise
        except (json.JSONDecodeError, TypeError, KeyError, ValueError) as e:
            _fail(f"plan integrity check failed: malformed stored plan ({e})")
        if computed != plan["approved_hash"]:
            _fail("plan integrity check failed: stored plan does not match approved_hash")
    elif snapshots:
        _fail("plan integrity check failed: orphaned snapshots with no items")


def _write_flag(client: FlagsmithClient, store: Store, plan_id: str, target_key: str,
                is_undo: bool, it: dict, desired_raw: dict, snapshots: dict,
                seg_cache: dict[str, dict[int, str] | None] | None = None,
                *, replace: bool = False, allow_already_desired: bool = False) -> tuple[str, str]:
    """Flow 35: re-read a flag immediately before writing it; refuse to clobber a
    concurrent change. Then write it atomically (PATCH promote / PUT restore or prune).
    On transport ambiguity (httpx.HTTPError), read target state BEFORE retrying so a
    landed write with a lost reply is never re-sent blindly; persistent transport
    failures record FLAG_UNKNOWN (flow 32).
    Returns ('applied'|'drift'|'error', detail) and journals the outcome."""
    fid, name = it["feature_id"], it["feature_name"]
    sc = seg_cache if seg_cache is not None else {}
    desired_fp = _norm_fp(client, sc, _cfg(fid, name, desired_raw), is_undo=is_undo)
    pre = snapshots.get(fid)
    pre_fp = _norm_fp(client, sc, _cfg(fid, name, pre), is_undo=is_undo) if pre is not None else None
    live_now = None
    if pre is not None:
        try:
            live_now = client.get_flag_raw(target_key, fid)
        except (FlagsmithError, httpx.HTTPError) as e:
            store.add_journal(plan_id, "FLAG_FAILED", feature_id=fid,
                              detail=f"{name}: unreadable before write ({e})")
            return "error", f"{name}: {e}"
        live_fp = _norm_fp(client, sc, _cfg(fid, name, live_now), is_undo=is_undo)
        if live_fp != pre_fp:
            if allow_already_desired and live_fp == desired_fp:
                store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
                return "applied", name
            store.add_journal(plan_id, "FLAG_DRIFT", feature_id=fid,
                              detail=f"{name} changed during apply window; halting")
            return "drift", name
    body = desired_raw
    if replace and not is_undo and live_now is not None and live_now.get("segment_overrides"):
        if "names" not in sc:
            try:
                sc["names"] = {s["id"]: s.get("name") for s in client.list_segments()}
            except Exception:
                sc["names"] = {}
        names = sc["names"] or {}
        live_pipe = [
            SegmentOverride.from_api(o).to_api()
            for o in live_now.get("segment_overrides", [])
            if (names.get(int(o["segment"]["id"])) or "").startswith("pipeline:")
        ]
        if live_pipe:
            non_pipe = [
                o for o in desired_raw.get("segment_overrides", [])
                if not (names.get(int(o["segment"]["id"])) or "").startswith("pipeline:")
            ]
            body = {**desired_raw, "segment_overrides": sorted(
                non_pipe + live_pipe, key=lambda o: (int(o.get("priority", 0)), int(o["segment"]["id"]))
            )}

    max_retries = max(0, int(getattr(client, "max_retries", 0) or 0))
    sleep_fn = getattr(client, "_sleep", time.sleep)
    for attempt in range(max_retries + 1):
        try:
            if is_undo or replace:
                client.put_flag(target_key, fid, body)   # full replace (undo restore or --prune)
            else:
                client.patch_flag(target_key, fid, body)  # atomic promote (upsert)
            store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
            return "applied", name
        except FlagsmithError as e:
            store.add_journal(plan_id, "FLAG_FAILED", feature_id=fid, detail=f"{name}: {e}")
            return "error", f"{name}: {e}"
        except httpx.HTTPError as e:
            if attempt < max_retries:
                sleep_fn(0.1 * (2 ** attempt))
                try:
                    cur_raw = client.get_flag_raw(target_key, fid)
                except (FlagsmithError, httpx.HTTPError):
                    continue
                cur_fp = _norm_fp(client, sc, _cfg(fid, name, cur_raw), is_undo=is_undo)
                if cur_fp == desired_fp:
                    store.add_journal(
                        plan_id, "RETRY_READ", feature_id=fid,
                        detail=f"{name}: write confirmed landed via read-first after {type(e).__name__}",
                    )
                    store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
                    return "applied", name
                if pre_fp is not None and cur_fp != pre_fp:
                    store.add_journal(plan_id, "FLAG_DRIFT", feature_id=fid,
                                      detail=f"{name} drifted during retry window; halting")
                    return "drift", name
                continue
            store.add_journal(
                plan_id, "FLAG_UNKNOWN", feature_id=fid,
                detail=f"{name}: transport error ({e}); outcome unknown",
            )
            return "error", f"{name}: unknown outcome ({e})"
    # unreachable, defensive fallback
    store.add_journal(plan_id, "FLAG_UNKNOWN", feature_id=fid, detail=f"{name}: outcome unknown")
    return "error", f"{name}: unknown outcome"


def _flip_parent_if_undone(store: Store, plan: dict, plan_id: str) -> None:
    """A successful undo flips its parent to UNDONE (best-effort; only if legal)."""
    if plan["kind"] == "undo" and plan["parent_plan_id"]:
        parent = store.get_plan(plan["parent_plan_id"])
        if parent is not None:
            pstate = PlanState(parent["state"])
            if can(pstate, "undone"):
                store.set_state(parent["id"], next_state(pstate, "undone").value)
                store.add_journal(parent["id"], "UNDONE", detail=f"restored by undo plan {plan_id}")


def _apply_delete(client: FlagsmithClient, store: Store, plan_id: str, plan: dict,
                  cur: PlanState, items: list[dict], snapshots: dict[int, dict],
                  actor: Identity) -> ApplyResult:
    """Execute an approved delete plan. The production reference env is the plan's source/target
    (same env). While still APPROVED we re-check each flag's guards live — unchanged since plan,
    still disabled in prod, still no segment overrides, still no governance tag — and VOID the
    whole plan on any violation (nothing deleted). Then we DELETE each feature project-wide."""
    ref_key = plan["source_env_key"]
    target_env_id = plan["target_env_id"]
    gov = set(GOVERNANCE_TAGS)
    labels = {t["id"]: t.get("label", "") for t in client.list_tags(client.s.project_id)}

    voids: list[str] = []
    for it in items:
        fid, name = it["feature_id"], it["feature_name"]
        try:
            live = client.get_flag_raw(ref_key, fid)
        except (FlagsmithError, httpx.HTTPError) as e:
            voids.append(f"{name}: unreadable before delete ({e})")
            continue
        snap = snapshots.get(fid)
        if snap is not None and flag_fingerprint(_cfg(fid, name, live)) != flag_fingerprint(_cfg(fid, name, snap)):
            voids.append(f"{name}: changed since the plan was approved")
            continue
        if (live.get("environment_default") or {}).get("enabled"):
            voids.append(f"{name}: now enabled in production")
            continue
        if live.get("segment_overrides"):
            voids.append(f"{name}: now has segment overrides")
            continue
        try:
            feat = client.get_feature(fid)
        except (FlagsmithError, httpx.HTTPError) as e:
            voids.append(f"{name}: feature definition unreadable ({e})")
            continue
        hit = sorted({labels.get(t) for t in (feat.get("tags") or [])} & gov)
        if hit:
            voids.append(f"{name}: now carries governance tag {hit}")

    if voids:
        store.set_state(plan_id, next_state(cur, "void").value)
        msg = "; ".join(voids)
        store.add_journal(plan_id, "VOIDED", detail=msg)
        return ApplyResult(plan_id=plan_id, state=PlanState.VOIDED.value,
                           message=f"aborted — delete guard re-check failed ({msg}); re-plan to proceed")

    store.set_state(plan_id, next_state(cur, "start_apply").value)
    store.add_journal(plan_id, "APPLY_START", detail=f"delete by {actor.principal} (user {actor.user_id}); {len(items)} flag(s)")
    store.set_applied_by(plan_id, actor)
    deleted: list[str] = []
    for it in items:
        fid, name = it["feature_id"], it["feature_name"]
        store.heartbeat_lock(target_env_id, plan_id)
        try:
            client.delete_feature(fid)
        except (FlagsmithError, httpx.HTTPError) as e:
            store.add_journal(plan_id, "FLAG_FAILED", feature_id=fid, detail=f"{name}: {e}")
            store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
            return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=deleted,
                               failed=name,
                               message=f"halted deleting {name}: {e}; {len(deleted)} already deleted")
        store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
        deleted.append(name)
        store.heartbeat_lock(target_env_id, plan_id)

    store.set_state(plan_id, next_state(PlanState.APPLYING, "applied").value)
    store.add_journal(plan_id, "APPLY_DONE", detail=f"deleted {len(deleted)} flag(s)")
    return ApplyResult(plan_id=plan_id, state=PlanState.APPLIED.value, applied=deleted,
                       message=(f"deleted {len(deleted)} flag(s) from all environments; recreate from "
                                "the restore snapshot with `recreate_flags` on this plan"))


def _resume_delete(client: FlagsmithClient, store: Store, plan_id: str, plan: dict,
                   items: list[dict], actor: Identity) -> ApplyResult:
    """Recover a delete plan crashed mid-apply: re-delete any feature not yet journalled.
    A feature that is already gone (404) counts as deleted — the DELETE is idempotent."""
    target_env_id = plan["target_env_id"]
    done = {j["feature_id"] for j in store.journal(plan_id) if j["status"] == "FLAG_APPLIED"}
    deleted = [it["feature_name"] for it in items if it["feature_id"] in done]
    store.add_journal(plan_id, "RESUME",
                      detail=f"by {actor.principal} (user {actor.user_id}); recovered {len(deleted)}, {len(items) - len(deleted)} to delete")
    for it in items:
        fid, name = it["feature_id"], it["feature_name"]
        if fid in done:
            continue
        store.heartbeat_lock(target_env_id, plan_id)
        try:
            client.get_feature(fid)
        except FlagsmithError as e:
            if e.status == 404:   # already deleted before the crash
                store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
                deleted.append(name)
                continue
            store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
            return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=deleted,
                               failed=name, message=f"resume halted: {name} unreadable ({e})")
        except httpx.HTTPError as e:
            store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
            return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=deleted,
                               failed=name, message=f"resume halted: {name} unreadable ({e})")
        try:
            client.delete_feature(fid)
        except (FlagsmithError, httpx.HTTPError) as e:
            store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
            return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=deleted,
                               failed=name, message=f"resume halted deleting {name}: {e}")
        store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
        deleted.append(name)
    store.set_state(plan_id, next_state(PlanState.APPLYING, "applied").value)
    store.add_journal(plan_id, "APPLY_DONE", detail=f"resumed; deleted {len(deleted)} flag(s)")
    return ApplyResult(plan_id=plan_id, state=PlanState.APPLIED.value, applied=deleted)


def apply_plan(client: FlagsmithClient, store: Store, plan_id: str, actor: Identity) -> ApplyResult:
    _require_account(actor)
    plan = store.get_plan(plan_id)
    if plan is None:
        raise ApplyError(f"plan {plan_id} not found; run `fp ledger` to list recent plan IDs")

    cur = PlanState(plan["state"])

    # flow 37: idempotent replay — already applied, write nothing.
    if cur in (PlanState.APPLIED, PlanState.VERIFIED, PlanState.CONTRADICTED):
        applied = [j["detail"] for j in store.journal(plan_id) if j["status"] == "FLAG_APPLIED"]
        return ApplyResult(plan_id=plan_id, state=cur.value, applied=applied,
                           idempotent=True, message="plan already applied")

    if cur == PlanState.APPLYING:
        held = store.get_lock(plan["target_env_id"])
        if held:
            raise ApplyError(f"target env {plan['target_env_id']} is locked by apply of plan "
                             f"{held['plan_id']} (holder {held['holder']}); wait or run `fp unlock {plan['target_env_id']}` if stale")
    if cur != PlanState.APPROVED:
        raise ApplyError(
            f"cannot apply plan {plan_id} in state {cur.value} (must be APPROVED); "
            f"another account must run `fp approve {plan_id}`; check `fp status {plan_id}`"
        )
    if store.is_expired(plan_id):
        raise ApplyError(f"plan {plan_id} expired before apply; run `fp plan` again")

    # scheduled apply: an approved plan may carry an earliest-apply time. The approval
    # already happened; this only defers the *write* until the scheduled moment. The
    # both-sides re-hash below still runs at fire time, so a drift between now and then
    # voids rather than clobbers. `fp run-due` / `fp scheduler` fire these automatically.
    nb = plan.get("not_before")
    if nb:
        now = store.clock()
        nb_dt = datetime.fromisoformat(nb)
        if now < nb_dt:
            raise ApplyError(
                f"plan {plan_id} is scheduled: not before {nb} "
                f"(in {_fmt_delta((nb_dt - now).total_seconds())}); it will apply automatically "
                f"once due (`fp run-due` / `fp scheduler`), or wait and apply then"
            )

    is_undo = plan["kind"] == "undo"
    is_prune = bool(plan.get("prune"))
    target_env_id = plan["target_env_id"]
    target_key = plan["target_env_key"]
    source_key = plan["source_env_key"]

    # flow 26: single-writer lock on the target environment.
    if not store.acquire_lock(target_env_id, holder=actor.principal, plan_id=plan_id):
        held = store.get_lock(target_env_id)
        raise ApplyError(f"target env {target_env_id} is locked by apply of plan "
                         f"{held['plan_id']} (holder {held['holder']}); wait or run `fp unlock {target_env_id}` if stale")

    try:
        plan = store.get_plan(plan_id) or plan
        cur = PlanState(plan["state"])
        if cur in (PlanState.APPLIED, PlanState.VERIFIED, PlanState.CONTRADICTED):
            applied = [j["detail"] for j in store.journal(plan_id) if j["status"] == "FLAG_APPLIED"]
            return ApplyResult(plan_id=plan_id, state=cur.value, applied=applied,
                               idempotent=True, message="plan already applied")
        if cur != PlanState.APPROVED:
            raise ApplyError(f"cannot apply a plan in state {cur.value} (must be APPROVED)")
        items = [i for i in store.items(plan_id) if i["action"] != "refused"]
        snapshots = store.snapshots(plan_id)
        seg_cache: dict[str, dict[int, str] | None] = {}
        _verify_approved_integrity(
            client, store, plan_id, plan, cur, items, snapshots, seg_cache, is_undo=is_undo
        )

        # delete plans do not write config; they DELETE the project-level feature. Route them
        # to a dedicated writer that re-checks the delete guards live (flow 8) then deletes.
        if plan["kind"] == "delete":
            return _apply_delete(client, store, plan_id, plan, cur, items, snapshots, actor)

        # --- flows 8 / 25: re-read both sides live and classify each flag ---
        # Compare against the state approved (source side = desired; target side =
        # the pre-apply snapshot). Name the side and the flags that drifted (flow 8);
        # a target already in the desired state is a no-op, not a drift (flow 25).
        source_drift: list[str] = []
        target_drift: list[str] = []
        already_desired: list[str] = []
        write_set: list[tuple[dict, dict]] = []   # (item, desired_raw)
        for it in items:
            fid, name = it["feature_id"], it["feature_name"]
            desired_raw = _json(it["after_json"])
            desired_fp = _norm_fp(client, seg_cache, _cfg(fid, name, desired_raw), is_undo=is_undo)
            try:
                if not is_undo:
                    live_src_fp = _norm_fp(client, seg_cache, client.get_flag(source_key, fid, name), is_undo=False)
                    if live_src_fp != desired_fp:
                        source_drift.append(name)
                        continue
                live_tgt_fp = _norm_fp(client, seg_cache, client.get_flag(target_key, fid, name), is_undo=is_undo)
            except (FlagsmithError, httpx.HTTPError) as e:
                raise ApplyError(f"Flagsmith unreadable during pre-apply check: {e}") from e
            if live_tgt_fp == desired_fp:
                already_desired.append(name)
                continue
            pre = snapshots.get(fid)
            plan_tgt_fp = _norm_fp(client, seg_cache, _cfg(fid, name, pre), is_undo=is_undo) if pre is not None else None
            if plan_tgt_fp is not None and live_tgt_fp != plan_tgt_fp:
                target_drift.append(name)
                continue
            write_set.append((it, desired_raw))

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
                          detail=f"by {actor.principal} (user {actor.user_id}); {len(write_set)} to write, "
                                 f"{len(already_desired)} already desired")
        store.set_applied_by(plan_id, actor)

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
            store.heartbeat_lock(target_env_id, plan_id)
            outcome, detail = _write_flag(client, store, plan_id, target_key, is_undo,
                                          it, desired_raw, snapshots, seg_cache,
                                          replace=(is_undo or is_prune))
            store.heartbeat_lock(target_env_id, plan_id)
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
        store.release_lock(target_env_id, plan_id=plan_id)


def resume_plan(client: FlagsmithClient, store: Store, plan_id: str, actor: Identity) -> ApplyResult:
    """Flow 24: recover a plan stuck APPLYING (process crashed between a PATCH and its
    journal row). For each not-yet-journalled flag we re-read the target:
      * equal to the intended config  -> it was written before the crash; mark applied;
      * equal to the pre-apply snapshot -> never written; re-check its hash and write it;
      * different from both             -> ambiguous change; stop (fail closed);
      * unreadable                      -> stop.
    """
    _require_account(actor)
    plan = store.get_plan(plan_id)
    if plan is None:
        raise ApplyError(f"plan {plan_id} not found; run `fp ledger` to list recent plan IDs")
    cur = PlanState(plan["state"])
    if cur in (PlanState.APPLIED, PlanState.VERIFIED, PlanState.CONTRADICTED):
        applied = [j["detail"] for j in store.journal(plan_id) if j["status"] == "FLAG_APPLIED"]
        return ApplyResult(plan_id=plan_id, state=cur.value, applied=applied,
                           idempotent=True, message="plan already applied")
    # APPLYING = crashed mid-apply; FAILED = halted mid-batch or aborted (flows 18, 32).
    if cur not in (PlanState.APPLYING, PlanState.FAILED):
        raise ApplyError(
            f"resume only recovers plan {plan_id} when left APPLYING or FAILED (state is {cur.value}); "
            f"inspect with `fp status {plan_id}`"
        )

    is_undo = plan["kind"] == "undo"
    is_prune = bool(plan.get("prune"))
    target_env_id = plan["target_env_id"]
    target_key = plan["target_env_key"]

    if not store.acquire_lock(target_env_id, holder=actor.principal, plan_id=plan_id):
        held = store.get_lock(target_env_id)
        raise ApplyError(f"target env {target_env_id} is locked by apply of plan "
                         f"{held['plan_id']} (holder {held['holder']}); wait or run `fp unlock {target_env_id}` if stale")
    try:
        items = [i for i in store.items(plan_id) if i["action"] != "refused"]
        snapshots = store.snapshots(plan_id)
        seg_cache: dict[str, dict[int, str] | None] = {}
        _verify_approved_integrity(
            client, store, plan_id, plan, cur, items, snapshots, seg_cache,
            is_undo=is_undo, void_on_fail=False,
        )
        if plan["kind"] == "delete":
            return _resume_delete(client, store, plan_id, plan, items, actor)
        done = {j["feature_id"] for j in store.journal(plan_id) if j["status"] == "FLAG_APPLIED"}

        applied: list[str] = []
        pending: list[tuple[dict, dict]] = []
        for it in items:
            fid, name = it["feature_id"], it["feature_name"]
            desired_raw = _json(it["after_json"])
            desired_fp = _norm_fp(client, seg_cache, _cfg(fid, name, desired_raw), is_undo=is_undo)
            if fid in done:
                applied.append(name)
                continue
            try:
                live_fp = _norm_fp(client, seg_cache, client.get_flag(target_key, fid, name), is_undo=is_undo)
            except (FlagsmithError, httpx.HTTPError) as e:
                store.add_journal(plan_id, "RESUME_STOP", feature_id=fid, detail=f"{name}: unreadable ({e})")
                store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
                return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=applied,
                                   failed=name, message=f"resume halted: {name} unreadable; stop")
            if live_fp == desired_fp:
                store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
                applied.append(name)
            elif (pre := snapshots.get(fid)) is not None and live_fp == _norm_fp(client, seg_cache, _cfg(fid, name, pre), is_undo=is_undo):
                pending.append((it, desired_raw))
            else:
                store.add_journal(plan_id, "RESUME_STOP", feature_id=fid,
                                  detail=f"{name}: diverged from both intended and snapshot; stop")
                store.set_state(plan_id, next_state(PlanState.APPLYING, "failed").value)
                return ApplyResult(plan_id=plan_id, state=PlanState.FAILED.value, applied=applied,
                                   failed=name, message=f"resume halted: {name} changed unexpectedly; stop")

        store.add_journal(plan_id, "RESUME", detail=f"by {actor.principal} (user {actor.user_id}); recovered {len(applied)}, {len(pending)} to write")
        store.set_applied_by(plan_id, actor)
        for it, desired_raw in pending:
            store.heartbeat_lock(target_env_id, plan_id)
            outcome, detail = _write_flag(client, store, plan_id, target_key, is_undo,
                                          it, desired_raw, snapshots, seg_cache,
                                          replace=(is_undo or is_prune),
                                          allow_already_desired=True)
            store.heartbeat_lock(target_env_id, plan_id)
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
        store.release_lock(target_env_id, plan_id=plan_id)


def _fmt_delta(seconds: float) -> str:
    """Human-readable 'in Xh Ym' / 'Ym Zs' for a positive time delta."""
    s = int(max(0, seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m {sec}s"
    return f"{sec}s"


def _json(s):
    if s is None:
        return None
    return json.loads(s) if isinstance(s, str) else s
