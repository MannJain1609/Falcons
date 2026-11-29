"""Build a promotion plan: resolve scope, read both environments, diff, apply refusal
rules, check for plan clashes and target change-requests, hash both sides, persist the
plan with per-flag target snapshots for undo.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .client import FlagsmithClient
from .diff import diff_flag
from .hashing import plan_hash
from .models import FlagConfig, FlagDiff, SegmentOverride, enrich_segment_names, strip_pipeline_overrides
from .identity import Identity
from .store import Store


class PlanError(RuntimeError):
    pass


TARGET_NEWER_WARNING = ("target was updated more recently than source (possible hotfix); "
                        "review direction before applying — never silently overwritten")


@dataclass
class PlanResult:
    plan_id: str | None
    plan_hash: str
    diffs: list[FlagDiff] = field(default_factory=list)      # flags that change
    noops: list[str] = field(default_factory=list)           # feature names, identical
    refusals: list[FlagDiff] = field(default_factory=list)   # excluded with reasons
    can_write_target: bool = True
    message: str | None = None
    not_before: str | None = None    # UTC isoformat: apply is gated until this time (scheduled apply)

    @property
    def is_noop(self) -> bool:
        return not self.diffs and not self.refusals


@dataclass
class EnvRef:
    key: str
    id: int


def _name_map(client: FlagsmithClient) -> dict[int, str]:
    return {s["id"]: s.get("name") for s in client.list_segments()}


def _rules_map(client: FlagsmithClient) -> dict[int, Any]:
    return {s["id"]: s.get("rules") for s in client.list_segments()}


def _enrich(cfg: FlagConfig, names: dict[int, str]) -> FlagConfig:
    return enrich_segment_names(cfg, names)


def _strip_pipeline_overrides(cfg: FlagConfig, prefix: str) -> tuple[FlagConfig, list[str]]:
    """Drop segment overrides whose segment name marks them pipeline-managed (flow 12)."""
    return strip_pipeline_overrides(cfg, prefix)


def _target_is_newer(client: FlagsmithClient, source_key: str, target_key: str, fid: int) -> bool:
    try:
        s = client.feature_state_meta(source_key, fid).get("updated_at")
        t = client.feature_state_meta(target_key, fid).get("updated_at")
        return bool(s and t and t > s)
    except Exception:
        return False


def _tag_labels(client: FlagsmithClient) -> dict[int, str]:
    try:
        d = client.api("GET", f"/projects/{client.s.project_id}/tags/")
        rows = d.get("results", d) if isinstance(d, dict) else d
        return {t["id"]: t.get("label", "") for t in rows}
    except Exception:
        return {}


def build_plan(
    client: FlagsmithClient,
    store: Store,
    *,
    source: EnvRef,
    target: EnvRef,
    requester: Identity | None = None,
    reason: str = "",
    feature_names: list[str] | None = None,
    tag: str | None = None,
    prune: bool = False,
    include: tuple[str, ...] = (),
    kill_switch_tags: tuple[str, ...] = ("do-not-promote", "kill-switch"),
    experiment_tags: tuple[str, ...] = ("experiment", "running-experiment"),
    pipeline_segment_prefix: str = "pipeline:",
    ttl_hours: int = 24,
    batch_cap: int = 50,
    not_before: datetime | None = None,
    persist: bool = True,
) -> PlanResult:
    nb_iso: str | None = None
    if not_before is not None:
        nb = not_before if not_before.tzinfo else not_before.replace(tzinfo=timezone.utc)
        if nb <= store.clock():
            raise PlanError(
                f"--not-before {nb.isoformat()} is not in the future "
                f"(now {store.clock().isoformat()}); schedule a later time or omit it"
            )
        nb_iso = nb.astimezone(timezone.utc).isoformat()

    src_features = {f["name"]: f for f in client.list_features(source.id)}
    tgt_features = {f["name"]: f for f in client.list_features(target.id)}
    tag_labels = _tag_labels(client)

    # --- resolve scope ---
    if feature_names:
        scope = [n for n in feature_names]
    elif tag:
        if tag not in tag_labels.values():
            raise PlanError(
                f"tag {tag!r} not found in project {client.s.project_id}; "
                "check tags in Flagsmith or omit --tag to inspect all flags"
            )
        scope = [name for name, f in src_features.items()
                 if any(tag_labels.get(tid) == tag for tid in f.get("tags", []))]
    else:
        scope = list(src_features.keys())  # diff-all

    if len(scope) > batch_cap:
        raise PlanError(
            f"scope of {len(scope)} flags exceeds batch cap {batch_cap}; "
            "narrow scope with -f/--feature or --tag"
        )

    names = _name_map(client)

    # --- pre-flight: can we write the target? (change requests, flow 13) ---
    tenv = client.get_environment(target.key)
    can_write = tenv.minimum_change_request_approvals is None
    if not can_write:
        return PlanResult(plan_id=None, plan_hash="", can_write_target=False,
                          message=(f"target env '{tenv.name}' has change requests enabled "
                                   f"(min approvals={tenv.minimum_change_request_approvals}); refuse to plan"))

    changing: list[FlagDiff] = []
    noops: list[str] = []
    refusals: list[FlagDiff] = []
    hash_pairs: list[tuple[FlagConfig, FlagConfig]] = []
    target_snapshots: dict[int, dict] = {}
    desired_bodies: dict[int, dict] = {}
    pipe_ids: set[int] = set()

    for name in scope:
        sf = src_features.get(name)
        if sf is None:
            raise PlanError(
                f"feature {name!r} not found in source environment {source.id}; "
                "run `fp diff` without -f to list available flags"
            )
        fid = sf["id"]
        feat_tags = {tag_labels.get(tid) for tid in sf.get("tags", [])}

        # refusal: running experiment (flow 11) — error-level block, never flatten.
        exp = feat_tags & set(experiment_tags)
        if exp:
            refusals.append(FlagDiff(feature_id=fid, feature_name=name,
                refused_reason=(f"blocked: attached to a running experiment (tagged {sorted(exp)}); "
                                "promoting would flatten the rollout — refused by design")))
            continue

        # refusal: kill-switch tag (flow 10), unless explicitly included
        killed = feat_tags & set(kill_switch_tags)
        if killed and name not in include:
            fd = FlagDiff(feature_id=fid, feature_name=name,
                          refused_reason=f"excluded: tagged {sorted(killed)} (use --include to promote)")
            refusals.append(fd)
            continue

        src_cfg = _enrich(client.get_flag(source.key, fid, name), names)
        if name in tgt_features:
            tgt_raw = client.get_flag_raw(target.key, fid)
            tgt_cfg = _enrich(FlagConfig.from_future(fid, name, tgt_raw), names)
        else:
            tgt_raw = {"environment_default": {"enabled": False, "value": None}, "segment_overrides": []}
            tgt_cfg = FlagConfig(feature_id=fid, feature_name=name, enabled=False, value=None)

        # flow 12: pipeline-managed overrides are skipped, never converted.
        tgt_pipe_overrides = tuple(
            o for o in tgt_cfg.segment_overrides
            if pipeline_segment_prefix and o.segment_name and o.segment_name.startswith(pipeline_segment_prefix)
        )
        for o in src_cfg.segment_overrides + tgt_cfg.segment_overrides:
            if pipeline_segment_prefix and o.segment_name and o.segment_name.startswith(pipeline_segment_prefix):
                pipe_ids.add(o.segment_id)
        src_cfg, skipped = _strip_pipeline_overrides(src_cfg, pipeline_segment_prefix)
        tgt_cfg, _ = _strip_pipeline_overrides(tgt_cfg, pipeline_segment_prefix)

        fd = diff_flag(src_cfg, tgt_cfg, prune=prune)
        for sn in skipped:
            fd.warnings.append(f"segment:{sn} is pipeline-managed; skipped (not converted)")
        # flow 14: production-ahead — note aspects where the target was changed more recently.
        if fd.has_changes and _target_is_newer(client, source.key, target.key, fid):
            fd.warnings.append(TARGET_NEWER_WARNING)
        if fd.refused_reason:
            refusals.append(fd)
            continue
        if fd.is_noop:
            noops.append(name)
            continue
        changing.append(fd)
        hash_pairs.append((src_cfg, tgt_cfg))
        target_snapshots[fid] = tgt_raw
        if prune and tgt_pipe_overrides:
            merged = tuple(sorted(src_cfg.segment_overrides + tgt_pipe_overrides,
                                  key=lambda o: (o.priority, o.segment_id)))
            desired_bodies[fid] = dataclasses.replace(src_cfg, segment_overrides=merged).to_future_body(replace=True)
        else:
            desired_bodies[fid] = src_cfg.to_future_body(replace=prune)

    ph = plan_hash(hash_pairs) if hash_pairs else ""

    if not changing:
        return PlanResult(plan_id=None, plan_hash=ph, noops=noops, refusals=refusals,
                          message="No changes" if not refusals else "No applicable changes (all refused)")

    # --- plan clash (flow 28): block if any in-scope flag has a pending plan ---
    plan_id = None
    if persist:
        if not isinstance(requester, Identity):
            raise PlanError("a persisted plan needs an authenticated Flagsmith account as requester "
                            "(`fp login`)")
        from . import render
        with store.transaction():
            for fd in changing:
                clash = store.pending_plans_for_flag(target.id, fd.feature_id)
                if clash:
                    raise PlanError(
                        f"flag {fd.feature_name!r} already has a pending plan ({clash[0]}) into target "
                        f"env {target.id}; its author can run `fp withdraw {clash[0]}`, or inspect with "
                        f"`fp status {clash[0]}`")

            plan_id = store.create_plan(
                source_env_id=source.id, source_env_key=source.key,
                target_env_id=target.id, target_env_key=target.key,
                plan_hash=ph, reason=reason, requester=requester, ttl_hours=ttl_hours,
                scope_tag=tag, prune=prune,
                pipeline_seg_ids=sorted(pipe_ids), expected_items=len(changing),
                not_before=nb_iso)
            for fd in changing:
                # faithful values at rest; masking happens only when rendering (render.py)
                faithful_before = [
                    render.aspect_to_dict(c, feature=fd.feature_name, reveal=True)
                    for c in fd.changes
                ]
                store.add_item(plan_id, fd.feature_id, fd.feature_name, "change",
                               before=faithful_before,
                               after=desired_bodies[fd.feature_id])
                store.save_snapshot(plan_id, fd.feature_id, target_snapshots[fd.feature_id])
            for fd in refusals:
                store.add_item(plan_id, fd.feature_id, fd.feature_name, "refused",
                               before=None, after=None, refused_reason=fd.refused_reason)

    return PlanResult(plan_id=plan_id, plan_hash=ph, diffs=changing, noops=noops,
                      refusals=refusals, not_before=nb_iso)
