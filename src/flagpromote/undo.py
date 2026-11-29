"""Undo an applied plan (flow 37-family: full-snapshot restore).

Undo is not a special write path — it is an ordinary plan of kind "undo" whose desired
target state for each flag is the *pre-apply snapshot* captured when the original plan was
built. It therefore goes through the same approval and apply machinery (separation of
duties still applies), and apply restores each flag with a single `__future__` PUT so
deletions (e.g. a segment override that was added) are reversed exactly, not merged.

Building the undo plan does not mutate the original; the original flips to UNDONE only
once the undo plan is successfully applied (handled in apply.apply_plan).
"""
from __future__ import annotations

import json

from .client import FlagsmithClient
from .diff import diff_flag
from .hashing import plan_hash
from .models import FlagConfig, PlanState
from .planner import PlanError, PlanResult
from .identity import Identity
from .store import Store

_UNDOABLE = {PlanState.APPLIED, PlanState.FAILED, PlanState.VERIFIED, PlanState.CONTRADICTED}


def build_undo_plan(client: FlagsmithClient, store: Store, applied_plan_id: str, *,
                    requester: Identity, reason: str, ttl_hours: int = 24) -> PlanResult:
    orig = store.get_plan(applied_plan_id)
    if orig is None:
        raise PlanError(f"plan {applied_plan_id} not found; run `fp ledger` to list recent plan IDs")
    if orig["kind"] == "delete":
        raise PlanError(
            f"plan {applied_plan_id} deleted flags; a config-write undo cannot recreate a "
            "deleted feature. Restore it with `fp flag recreate` / the `recreate_flags` tool")
    cur = PlanState(orig["state"])
    if cur not in _UNDOABLE:
        raise PlanError(
            f"cannot undo plan {applied_plan_id} in state {cur.value} (must be APPLIED or VERIFIED); "
            f"inspect with `fp status {applied_plan_id}`"
        )

    snapshots = store.snapshots(applied_plan_id)
    if not snapshots:
        raise PlanError("no snapshots recorded for this plan; nothing to restore")

    # only restore flags that were actually written
    applied_fids = {j["feature_id"] for j in store.journal(applied_plan_id)
                    if j["status"] == "FLAG_APPLIED" and j["feature_id"] is not None}
    item_names = {i["feature_id"]: i["feature_name"] for i in store.items(applied_plan_id)}

    target_key = orig["target_env_key"]
    target_id = orig["target_env_id"]

    restore_items: list[tuple[int, str, dict, dict]] = []  # (fid, name, restore_body, live_now_raw)
    hash_pairs: list[tuple[FlagConfig, FlagConfig]] = []
    diffs: list = []
    noops: list[str] = []
    for fid, snap in snapshots.items():
        if applied_fids and fid not in applied_fids:
            continue
        name = item_names.get(fid, str(fid))
        live_now = client.get_flag_raw(target_key, fid)
        restore_cfg = FlagConfig.from_future(fid, name, snap)
        live_cfg = FlagConfig.from_future(fid, name, live_now)
        restore_items.append((fid, name, snap, live_now))
        hash_pairs.append((restore_cfg, live_cfg))
        fd = diff_flag(restore_cfg, live_cfg, prune=True)   # exact restore: removals included
        if fd.refused_reason or fd.has_changes:
            diffs.append(fd)
        else:
            noops.append(name)

    if not restore_items:
        return PlanResult(plan_id=None, plan_hash="", message="nothing applied to undo")

    ph = plan_hash(hash_pairs)
    with store.transaction():
        for fid, name, _snap, _live in restore_items:
            clash = store.pending_plans_for_flag(target_id, fid)
            if clash:
                raise PlanError(
                    f"flag {name!r} already has a pending plan ({clash[0]}) into this "
                    f"target; the first author may withdraw it to free the flag"
                )
        plan_id = store.create_plan(
            source_env_id=orig["source_env_id"], source_env_key=orig["source_env_key"],
            target_env_id=target_id, target_env_key=target_key,
            plan_hash=ph, reason=f"undo of {applied_plan_id}: {reason}",
            requester=requester, ttl_hours=ttl_hours,
            kind="undo", parent_plan_id=applied_plan_id,
            expected_items=len(restore_items))

        for fid, name, snap, live_now in restore_items:
            # normalise the snapshot through FlagConfig so the PUT body is clean (e.g. no
            # empty `variants: []`, which Flagsmith rejects on a non-multivariate feature)
            restore_body = FlagConfig.from_future(fid, name, snap).to_future_body(replace=True)
            store.add_item(plan_id, fid, name, "restore", before=None, after=restore_body)
            store.save_snapshot(plan_id, fid, live_now)  # pre-undo state (for drift guard / undo-of-undo)

        store.add_journal(plan_id, "PLANNED", detail=f"undo of {applied_plan_id}, {len(restore_items)} flag(s)")
    honesty = ("restores environment default, segment overrides and MV weights from the "
               "pre-apply snapshot. Cannot restore: audit-log rows, already-fired webhooks, "
               "or evaluations already served to end users.")
    return PlanResult(plan_id=plan_id, plan_hash=ph, diffs=diffs, noops=noops,
                      message=(f"undo plan {plan_id} created for {len(restore_items)} flag(s); "
                               f"approve to restore. {honesty}"))
