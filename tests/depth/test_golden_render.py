"""T7: Golden file tests for rendered CLI text (`plan_to_text`) and MCP JSON (`plan_to_dict`).

Covers 6 canonical scenarios (flow 1 diff & plan, tag batch partial, no-op, MV mismatch
block, masked secret + reveal, undo & prune removals) with deterministic normalization of
volatile IDs/hashes. Goldens are updated ONLY when `UPDATE_GOLDENS=1` is set explicitly.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from flagpromote import render
from flagpromote.diff import diff_flag
from flagpromote.models import FlagConfig, SegmentOverride, Value, Variant
from flagpromote.planner import TARGET_NEWER_WARNING, PlanResult

GOLDENS_DIR = Path(__file__).resolve().parent / "goldens"


def _normalize(text: str) -> str:
    text = re.sub(r"plan [0-9a-f]{12}  \(hash [0-9a-f]{12}\)", "plan <PLAN_ID>  (hash <HASH12>)", text)
    text = re.sub(r"\(sensitive value\) #[0-9a-f]{8}", "(sensitive value) #<HASH8>", text)
    return text


def _normalize_json(obj: dict) -> str:
    data = json.loads(json.dumps(obj))
    if data.get("plan_id"):
        data["plan_id"] = "<PLAN_ID>"
    if data.get("plan_hash"):
        data["plan_hash"] = "<HASH64>"
    raw = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)
    raw = re.sub(r"\(sensitive value\) #[0-9a-f]{8}", "(sensitive value) #<HASH8>", raw)
    return raw + "\n"


def _assert_golden(name: str, actual: str) -> None:
    GOLDENS_DIR.mkdir(parents=True, exist_ok=True)
    path = GOLDENS_DIR / name
    if os.environ.get("UPDATE_GOLDENS") == "1":
        path.write_text(actual)
        return
    assert path.exists(), f"Missing golden file {path}; run with UPDATE_GOLDENS=1 to generate."
    assert actual == path.read_text(), f"Golden mismatch in {name}"


def _scenarios() -> list[tuple[str, PlanResult, bool]]:
    # 1. Flow 1: value + 2 segment overrides (both diff and persisted plan)
    src1 = FlagConfig(
        feature_id=101, feature_name="checkout_v2", enabled=True,
        value=Value("string", "v2"),
        segment_overrides=(
            SegmentOverride(11, 1, True, Value("string", "vip-on"), segment_name="vip"),
            SegmentOverride(12, 2, True, Value("string", "beta-on"), segment_name="beta"),
        ),
    )
    tgt1 = FlagConfig(
        feature_id=101, feature_name="checkout_v2", enabled=False,
        value=Value("string", "v1"),
        segment_overrides=(
            SegmentOverride(11, 1, False, Value("string", "vip-off"), segment_name="vip"),
        ),
    )
    d1 = diff_flag(src1, tgt1)
    d1.warnings.append(TARGET_NEWER_WARNING)
    plan1 = PlanResult(plan_id="a1b2c3d4e5f6", plan_hash="f" * 64, can_write_target=True, diffs=[d1])
    diff1 = PlanResult(plan_id=None, plan_hash="f" * 64, can_write_target=True, diffs=[d1])

    # 2. Tag batch partial (1 changing + 1 no-op + 1 kill-switch refused)
    src2 = FlagConfig(102, "batch_chg", True, Value("integer", "42"))
    tgt2 = FlagConfig(102, "batch_chg", False, Value("integer", "10"))
    d2_chg = diff_flag(src2, tgt2)
    d2_ks = diff_flag(
        FlagConfig(103, "kill_me", True, Value("string", "on")),
        FlagConfig(103, "kill_me", False, Value("string", "off")),
    )
    d2_ks.refused_reason = "kill-switch / do-not-promote tagged (pass --include to override)"
    plan2 = PlanResult(
        plan_id="b2c3d4e5f601", plan_hash="e" * 64, can_write_target=True,
        diffs=[d2_chg], noops=["batch_same"], refusals=[d2_ks],
    )

    # 3. No-op identical
    plan3 = PlanResult(
        plan_id=None, plan_hash="0" * 64, can_write_target=True,
        diffs=[], noops=["steady_flag"], message="No changes",
    )

    # 4. MV mismatch blocked
    mv_src = FlagConfig(104, "mv_exp", True, None, variants=(Variant(1, 50.0), Variant(2, 50.0)), is_multivariate=True)
    mv_tgt = FlagConfig(104, "mv_exp", True, None, variants=(Variant(1, 50.0), Variant(9, 50.0)), is_multivariate=True)
    d4 = diff_flag(mv_src, mv_tgt)
    plan4 = PlanResult(plan_id=None, plan_hash="1" * 64, can_write_target=True, diffs=[], refusals=[d4])

    # 5. Masked secrets (secret name + neutral-name embedded token + secret segment override)
    s5 = FlagConfig(
        105, "banner_copy", True, Value("string", "sk_live_canary1234567890abcdef; hello"),
        segment_overrides=(
            SegmentOverride(15, 1, True, Value("string", "ghp_0123456789abcdef0123456789abcdef"), segment_name="staff"),
        ),
    )
    t5 = FlagConfig(105, "banner_copy", False, Value("string", "tok_old_secret_value_0123456789abcdef"))
    d5 = diff_flag(s5, t5)
    plan5 = PlanResult(plan_id="c3d4e5f60123", plan_hash="d" * 64, can_write_target=True, diffs=[d5])

    # 6. Undo + --prune removals
    s6 = FlagConfig(106, "pruned_flag", True, Value("string", "base"))
    t6 = FlagConfig(
        106, "pruned_flag", True, Value("string", "base"),
        segment_overrides=(SegmentOverride(16, 1, True, Value("string", "only_tgt"), segment_name="legacy"),),
    )
    d6 = diff_flag(s6, t6, prune=True)
    plan6 = PlanResult(
        plan_id="d4e5f6012345", plan_hash="c" * 64, can_write_target=True,
        diffs=[d6],
        message="Cannot restore: Flagsmith audit-log rows, webhooks already fired, and evaluations already served.",
    )

    return [
        ("01_flow01_plan", plan1, False),
        ("01b_flow01_diff", diff1, False),
        ("02_tag_batch_partial", plan2, False),
        ("03_noop_identical", plan3, False),
        ("04_mv_mismatch_blocked", plan4, False),
        ("05_masked_secret", plan5, False),
        ("05b_revealed_secret", plan5, True),
        ("06_undo_and_prune", plan6, False),
    ]


def test_rendered_plan_and_diff_goldens():
    for name, res, reveal in _scenarios():
        txt = _normalize(render.plan_to_text(res, reveal=reveal)) + "\n"
        _assert_golden(f"{name}.txt", txt)
        js = _normalize_json(render.plan_to_dict(res, reveal=reveal))
        _assert_golden(f"{name}.json", js)


def test_flow03_diff_text_matches_plan_text_format():
    """Flow 3: standalone diff output format matches the plan renderer modulo the plan header."""
    sc = dict((n, (r, rev)) for n, r, rev in _scenarios())
    plan_txt = _normalize(render.plan_to_text(sc["01_flow01_plan"][0]))
    diff_txt = _normalize(render.plan_to_text(sc["01b_flow01_diff"][0]))
    assert plan_txt.splitlines()[1:] == diff_txt.splitlines()
