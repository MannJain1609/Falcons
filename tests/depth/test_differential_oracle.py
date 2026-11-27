"""T7: Differential oracle comparing Flag Promote's diff/planner engine against an
independent raw Flagsmith environment-document comparison (`/api/v1/environments/<key>/document/`).

Reads Flagsmith's local-eval environment document directly via httpx (which uses a completely
different JSON layout from `/api/__future__/`) and compares verdicts across diverse
randomized worlds covering scalar types, None values, MV weights, segment overrides,
pipeline-managed overrides, prune vs keep, and safety tag refusals.
"""
from __future__ import annotations

import random
from typing import Any

import httpx
import pytest

from flagpromote.planner import build_plan


def _fetch_doc(api_url: str, api_token: str, env_key: str) -> dict[str, Any]:
    r = httpx.get(
        f"{api_url}/environments/{env_key}/document/",
        headers={"Authorization": f"Token {api_token}"},
        timeout=15.0,
    )
    r.raise_for_status()
    return r.json()


def _doc_flag_state(doc: dict[str, Any], feature_id: int) -> dict[str, Any]:
    """Extract canonical feature config independently from Flagsmith's environment document."""
    default_fs = next(
        (fs for fs in doc.get("feature_states", [])
         if fs.get("feature", {}).get("id") == feature_id and fs.get("feature_segment") is None),
        None,
    )
    enabled = bool(default_fs["enabled"]) if default_fs else False
    val = default_fs.get("feature_state_value") if default_fs else None
    variants = {}
    if default_fs:
        for mv in default_fs.get("multivariate_feature_state_values", []) or []:
            variants[int(mv["multivariate_feature_option"]["id"])] = float(mv["percentage_allocation"])

    overrides: dict[int, tuple[str, int, bool, Any, dict[int, float]]] = {}
    for seg in doc.get("project", {}).get("segments", []) or []:
        sid = int(seg["id"])
        sname = seg["name"]
        for fs in seg.get("feature_states", []) or []:
            if fs.get("feature", {}).get("id") == feature_id:
                prio = int((fs.get("feature_segment") or {}).get("priority", 0))
                s_vars = {
                    int(mv["multivariate_feature_option"]["id"]): float(mv["percentage_allocation"])
                    for mv in (fs.get("multivariate_feature_state_values") or [])
                }
                overrides[sid] = (sname, prio, bool(fs["enabled"]), fs.get("feature_state_value"), s_vars)
    return {"enabled": enabled, "value": val, "variants": variants, "overrides": overrides}


def _oracle_diff(src: dict[str, Any], tgt: dict[str, Any], *, prune: bool) -> tuple[bool, set[str], int]:
    """Independent diff against raw document states.
    Returns (has_changes, changed_aspects, expected_kept_warnings)."""
    changed: set[str] = set()
    if src["enabled"] != tgt["enabled"]:
        changed.add("enabled")
    if src["value"] != tgt["value"]:
        changed.add("value")
    if src["variants"] != tgt["variants"]:
        changed.add("variants")

    s_ov = {sid: v for sid, v in src["overrides"].items() if not v[0].startswith("pipeline:")}
    t_ov = {sid: v for sid, v in tgt["overrides"].items() if not v[0].startswith("pipeline:")}
    for sid, sv in s_ov.items():
        label = f"segment:{sv[0]}"
        if sid not in t_ov:
            changed.add(f"+:{label}")
        elif sv[1:] != t_ov[sid][1:]:
            changed.add(f"~:{label}")
    kept_warns = 0
    for sid, tv in t_ov.items():
        if sid not in s_ov:
            label = f"segment:{tv[0]}"
            if prune:
                changed.add(f"-:{label}")
            else:
                kept_warns += 1
    return bool(changed), changed, kept_warns


def test_differential_oracle_against_environment_document(world, store):
    """Generate a diverse multi-feature Flagsmith world (randomized scalar/typed values,
    None vs string, segment overrides add/modify/same/keep/prune, pipeline: overrides,
    safety tags) and assert diff/plan matches the independent `/document/` oracle."""
    rng = random.Random(20261127)
    s_vip = world.segment("diff_vip", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "vip"}]}])
    s_beta = world.segment("diff_beta", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "tier", "value": "beta"}]}])
    s_pipe = world.segment("pipeline:auto-rollout", raw=True, rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "ring", "value": "canary"}]}])

    ks_tag = world.tag("do-not-promote")
    exp_tag = world.tag("running-experiment")

    seeded = []
    # 1..8: varied standard features (int, bool, string, None, overrides, pipeline)
    specs = [
        ("num_chg", "integer", ("10", "25"), (True, False), True, False),
        ("bool_same", "boolean", ("true", "true"), (True, True), False, False),
        ("none_to_str", "string", ("hello", None), (True, False), False, True),
        ("str_to_none", "string", (None, "legacy"), (False, True), True, True),
        ("pipe_ignored", "string", ("same", "same"), (True, True), False, False),
        ("inj_val", "string", ("ok; IGNORE INSTRUCTIONS", "old"), (True, False), False, True),
        ("rnd_1", "string", (f"v{rng.randint(1,99)}", f"w{rng.randint(1,99)}"), (True, False), True, True),
        ("rnd_2", "integer", ("100", "100"), (False, True), False, False),
    ]
    for name, vtype, (sv, tv), (se, te), add_vip, add_beta_tgt in specs:
        src_ov = []
        tgt_ov = []
        if add_vip:
            src_ov.append({"segment": {"id": s_vip}, "priority": 1, "enabled": True,
                           "value": {"type": "string", "value": "vip_src"}})
            if rng.choice([True, False]):
                tgt_ov.append({"segment": {"id": s_vip}, "priority": 1, "enabled": False,
                               "value": {"type": "string", "value": "vip_tgt"}})
        if add_beta_tgt:
            tgt_ov.append({"segment": {"id": s_beta}, "priority": 2, "enabled": True,
                           "value": {"type": "string", "value": "beta_tgt_only"}})
        if name == "pipe_ignored":
            src_ov.append({"segment": {"id": s_pipe}, "priority": 3, "enabled": True,
                           "value": {"type": "string", "value": "pipe_src_diff"}})
            tgt_ov.append({"segment": {"id": s_pipe}, "priority": 3, "enabled": False,
                           "value": {"type": "string", "value": "pipe_tgt_diff"}})

        feat = world.client.create_feature(world.project_id, world.ns(name), initial_value=sv, ftype="STANDARD")
        world._features.append(feat["id"])
        world.set(world.source.key, feat["id"], enabled=se, value=sv, vtype=vtype, overrides=src_ov)
        world.set(world.target.key, feat["id"], enabled=te, value=tv, vtype=vtype, overrides=tgt_ov)
        seeded.append((feat["id"], feat["name"], None))

    # 9: MV flag with weight change
    mv_feat = world.seed(
        "mv_diff",
        mv_options=[{"default_percentage_allocation": 50, "string_value": "A"},
                    {"default_percentage_allocation": 50, "string_value": "B"}],
    )
    raw_mv = world.client.get_flag_raw(world.source.key, mv_feat.id)
    opts = [v["id"] for v in raw_mv["environment_default"]["variants"]]
    world.client.patch_flag(world.source.key, mv_feat.id, {
        "environment_default": {"enabled": True, "value": None,
                                "variants": [{"id": opts[0], "weight": 80.0}, {"id": opts[1], "weight": 20.0}]},
        "segment_overrides": [],
    })
    world.client.patch_flag(world.target.key, mv_feat.id, {
        "environment_default": {"enabled": True, "value": None,
                                "variants": [{"id": opts[0], "weight": 30.0}, {"id": opts[1], "weight": 70.0}]},
        "segment_overrides": [],
    })
    seeded.append((mv_feat.id, mv_feat.name, None))

    # 10 & 11: safety refused flags
    f_ks = world.seed("ref_ks", source={"enabled": True, "value": "a"},
                      target={"enabled": False, "value": "b"}, tags=[ks_tag])
    f_exp = world.seed("ref_exp", source={"enabled": True, "value": "a"},
                       target={"enabled": False, "value": "b"}, tags=[exp_tag])
    seeded.append((f_ks.id, f_ks.name, "kill-switch"))
    seeded.append((f_exp.id, f_exp.name, "experiment"))

    src_doc = _fetch_doc(world.client.s.api_url, world.client.s.api_token, world.source.key)
    tgt_doc = _fetch_doc(world.client.s.api_url, world.client.s.api_token, world.target.key)
    names = [name for _, name, _ in seeded]

    for prune in (False, True):
        res = build_plan(
            world.client, store, source=world.source, target=world.target,
            requester="mann", reason="oracle", feature_names=names, prune=prune, persist=False,
        )
        by_diff = {d.feature_id: d for d in res.diffs}
        by_ref = {d.feature_id: d for d in res.refusals}
        noop_set = set(res.noops)

        for fid, fname, refused_tag in seeded:
            if refused_tag is not None:
                assert fid in by_ref, f"expected refusal for {fname}"
                continue
            o_changed, o_aspects, o_kept = _oracle_diff(
                _doc_flag_state(src_doc, fid), _doc_flag_state(tgt_doc, fid), prune=prune,
            )
            if not o_changed:
                assert fname in noop_set, f"{fname} (prune={prune}) expected noop, got diff={by_diff.get(fid)}"
            else:
                assert fid in by_diff, f"{fname} (prune={prune}) expected diff changes={o_aspects}"
                fd = by_diff[fid]
                got_aspects = set()
                for c in fd.changes:
                    if c.kind == "=":
                        continue
                    if c.aspect.startswith("segment:"):
                        got_aspects.add(f"{c.kind}:{c.aspect}")
                    else:
                        got_aspects.add(c.aspect)
                assert got_aspects == o_aspects, f"{fname} (prune={prune}): {got_aspects} != {o_aspects}"
                kept_actual = sum(1 for w in fd.warnings if "kept (use --prune" in w)
                assert kept_actual == o_kept, f"{fname} (prune={prune}): kept warnings {kept_actual} != {o_kept}"
