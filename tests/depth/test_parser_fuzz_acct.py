"""T9: Parser, normaliser, hash canonicaliser, renderer, and stored plan-JSON fuzzing.

Combines Hypothesis property fuzzers with explicit regression tests for crashes
surfaced by our coverage-guided Atheris fuzzer (`scripts/fuzz_parsers_atheris.py`).
"""
from __future__ import annotations

import json
import math
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st
import pytest

from flagpromote import approval, hashing, models, render
from flagpromote.apply import ApplyError, apply_plan
from flagpromote.client import FlagsmithClient
from flagpromote.config import Settings
from flagpromote.diff import diff_flag
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")


# ---------------------------------------------------------------------------
# Hypothesis strategies for Flagsmith __future__ payloads & models
# ---------------------------------------------------------------------------

_val_types = st.one_of(st.none(), st.sampled_from(["string", "integer", "boolean"]))
_scalar_vals = st.one_of(
    st.none(),
    st.text(
        alphabet=st.characters(blacklist_categories=("Cs",)),
        min_size=0,
        max_size=80,
    ),
)

_value_dicts = st.one_of(
    st.none(),
    st.fixed_dictionaries({"type": _val_types, "value": _scalar_vals}),
)

_variant_lists = st.one_of(
    st.none(),
    st.lists(
        st.tuples(
            st.integers(min_value=1, max_value=999),
            st.one_of(
                st.sampled_from([0.0, -0.0, 25.0, 50.0, 100.0]),
                st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
            ),
        ),
        min_size=0,
        max_size=4,
        unique_by=lambda t: t[0],
    ).map(lambda pairs: [{"id": vid, "weight": w} for vid, w in pairs]),
)


@st.composite
def future_payloads(draw) -> dict[str, Any]:
    ed_is_none = draw(st.booleans()) and draw(st.integers(0, 9)) == 0
    if ed_is_none:
        ed = None
    else:
        ed = {
            "enabled": draw(st.booleans()),
            "value": draw(_value_dicts),
            "variants": draw(_variant_lists),
        }
    segs_is_none = draw(st.booleans()) and draw(st.integers(0, 9)) == 0
    if segs_is_none:
        segs = None
    else:
        sids = draw(st.lists(st.integers(min_value=1, max_value=50), max_size=5, unique=True))
        segs = []
        for sid in sids:
            segs.append({
                "segment": {"id": sid},
                "priority": draw(st.one_of(st.none(), st.integers(min_value=0, max_value=20))),
                "enabled": draw(st.booleans()),
                "value": draw(_value_dicts),
                "variants": draw(_variant_lists),
            })
    return {"environment_default": ed, "segment_overrides": segs}


# ---------------------------------------------------------------------------
# Concrete regression tests for bugs caught by T9 parser fuzzing
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "payload",
    [
        {"environment_default": {"enabled": True, "value": None, "variants": None}, "segment_overrides": []},
        {"environment_default": {"enabled": True, "value": None}, "segment_overrides": None},
        {"environment_default": {"enabled": True, "value": None}, "segment_overrides": [
            {"segment": {"id": 1}, "priority": 0, "enabled": True, "value": None, "variants": None}
        ]},
        {"environment_default": {"enabled": True, "value": None}, "segment_overrides": [
            {"segment": {"id": 1}, "priority": None, "enabled": True, "value": None}
        ]},
        {"environment_default": {"enabled": True, "value": {"type": None, "value": "hi"}}, "segment_overrides": []},
    ],
    ids=[
        "env_variants_null",
        "segment_overrides_null",
        "override_variants_null",
        "override_priority_null",
        "value_type_null",
    ],
)
def test_from_future_handles_explicit_null_fields(payload: dict[str, Any]):
    cfg = models.FlagConfig.from_future(1, "null_field_flag", payload)
    roundtrip = models.FlagConfig.from_future(1, "null_field_flag", cfg.to_future_body(replace=True))
    assert hashing.flag_hash(cfg) == hashing.flag_hash(roundtrip)
    assert diff_flag(cfg, roundtrip, prune=True).is_noop
    if cfg.value is not None:
        assert cfg.value.type in ("string", "integer", "boolean")


def test_negative_zero_variant_weight_hashes_identically_to_positive_zero():
    c_pos = models.FlagConfig(1, "mv", True, None, variants=(models.Variant(1, 0.0),))
    c_neg = models.FlagConfig(1, "mv", True, None, variants=(models.Variant(1, -0.0),))
    assert diff_flag(c_pos, c_neg).is_noop
    assert hashing.flag_hash(c_pos) == hashing.flag_hash(c_neg)


def test_non_finite_variant_weight_rejected():
    with pytest.raises(ValueError):
        models.Variant.from_api({"id": 1, "weight": math.nan})
    with pytest.raises(ValueError):
        models.Variant.from_api({"id": 1, "weight": math.inf})


@pytest.mark.parametrize(
    "bad_after_json",
    [
        "{not-json",
        "[]",
        '"just a string"',
        '{"environment_default": "bad"}',
        '{"environment_default": {"enabled": true, "value": 123}, "segment_overrides": "bad"}',
        '{"environment_default": {"enabled": true, "value": null}, "segment_overrides": [123]}',
    ],
)
def test_corrupted_plan_json_raises_typed_integrity_error_in_approval_and_apply(tmp_path, bad_after_json: str):
    st = Store(str(tmp_path / "corrupt.db"))
    try:
        pid = st.create_plan(
            source_env_id=1,
            source_env_key="src",
            target_env_id=2,
            target_env_key="tgt",
            plan_hash="0" * 64,
            reason="corrupt",
            requester=acct("mann"),
            expected_items=1,
        )
        st.save_snapshot(pid, 1, {"environment_default": {"enabled": False, "value": None}, "segment_overrides": []})
        st._c.execute(
            "INSERT INTO plan_items (plan_id, feature_id, feature_name, action, before_json, after_json) "
            "VALUES (?,?,?,?,?,?)",
            (pid, 1, "f", "change", "{}", bad_after_json),
        )
        st._c.commit()

        with pytest.raises(approval.ApprovalError, match="integrity"):
            approval.approve(st, pid, acct("vedang"))

        # Force plan into APPROVED with matching approved_hash to also verify apply_plan integrity path
        st._c.execute("UPDATE plans SET state='APPROVED', approved_hash=plan_hash WHERE id=?", (pid,))
        st._c.commit()
        settings = Settings(
            api_url="http://localhost:9999/api/v1",
            api_token="t",
            master_api_key="m",
            project_id=1,
            source_env_key="src",
            source_env_id=1,
            target_env_key="tgt",
            target_env_id=2,
            db_path=tmp_path / "corrupt.db",
        )
        client = FlagsmithClient(settings)
        try:
            with pytest.raises(ApplyError, match="integrity"):
                apply_plan(client, st, pid, acct("vedang"))
            assert st.get_plan(pid)["state"] == "VOIDED"
        finally:
            client.close()
    finally:
        st.close()


# ---------------------------------------------------------------------------
# Hypothesis property fuzzers across parsers, hashing, diff, and render
# ---------------------------------------------------------------------------

@given(src_raw=future_payloads(), tgt_raw=future_payloads(), prune=st.booleans())
@settings(max_examples=200, deadline=None)
def test_fuzz_future_parser_hashing_and_diff_invariants(
    src_raw: dict[str, Any], tgt_raw: dict[str, Any], prune: bool
):
    src = models.FlagConfig.from_future(42, "fuzz_feat", src_raw)
    tgt = models.FlagConfig.from_future(42, "fuzz_feat", tgt_raw)

    # Round-trip through to_future_body preserves hash and yields zero diff
    src_rt = models.FlagConfig.from_future(42, "fuzz_feat", src.to_future_body(replace=True))
    assert hashing.flag_hash(src) == hashing.flag_hash(src_rt)
    assert diff_flag(src, src_rt, prune=True).is_noop

    # Diffing arbitrary parsed configs never crashes and emits valid JSON via render
    d = diff_flag(src, tgt, prune=prune)
    encoded = render.compact_json(render.diff_to_dict(d, reveal=False))
    decoded = json.loads(encoded)
    assert decoded["feature"] == "fuzz_feat"

    # Identical hash implies noop diff (when not MV-blocked or type-blocked)
    if hashing.flag_hash(src) == hashing.flag_hash(tgt):
        assert diff_flag(src, tgt, prune=True).is_noop


@given(
    name=st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=60),
    val=st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=300),
)
@settings(max_examples=250, deadline=None)
def test_fuzz_render_scalar_unwrap_secret_mask_and_compact_json(name: str, val: str):
    _ = render._unwrap_scalar(val)
    _ = render._looks_secret(name, val)
    masked = render.mask(val)
    assert masked.startswith("(sensitive value) #")
    payload = render.compact_json({"plan_id": "p", "before": val, "after": {"v": val}})
    parsed = json.loads(payload)
    assert parsed["before"] == val and parsed["after"]["v"] == val
