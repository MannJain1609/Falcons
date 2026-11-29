"""Metamorphic property tests (offline Hypothesis + live Flagsmith raw oracle).

Relations verified:
  M1. diff(A, A) is always empty (is_noop=True, has_changes=False)
  M2. plan(A -> B) determinism & permutation invariance of plan_hash / flag_hash
  M3. Unrelated target flag additions do not alter plan_hash for a scoped plan
  M4. diff(A, B, prune=True) vs diff(B, A, prune=True) mirror symmetry (+ <-> -, ~ swapped)
  M5. Live Flagsmith: apply(plan) => subsequent diff over scope is noop modulo kept/skipped
  M6. Live Flagsmith: apply twice == apply once (idempotent) & raw state unchanged
  M7. Live Flagsmith: undo o apply => pre-apply target snapshot restored field-for-field
"""
from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote.approval import approve
from flagpromote.diff import diff_flag
from flagpromote.hashing import flag_hash, plan_hash
from flagpromote.models import FlagConfig, PlanState, SegmentOverride, Value, Variant
from flagpromote.planner import build_plan
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")


@st.composite
def st_value(draw, force_type: str | None = None):
    if draw(st.booleans()) and force_type is None:
        return None
    vtype = force_type or draw(st.sampled_from(["string", "integer", "boolean"]))
    if vtype == "string":
        raw = draw(st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789_-", min_size=0, max_size=24))
    elif vtype == "integer":
        raw = str(draw(st.integers(min_value=-1000, max_value=1000)))
    else:
        raw = draw(st.sampled_from(["true", "false"]))
    return Value(type=vtype, value=raw)


@st.composite
def st_flag(draw, *, fid: int = 1, fname: str = "meta_f", force_type: str | None = None,
            variant_ids: tuple[int, ...] = (), seg_ids: tuple[int, ...] = ()):
    enabled = draw(st.booleans())
    if variant_ids:
        val = None
        raw_w = [draw(st.integers(min_value=1, max_value=100)) for _ in variant_ids]
        tot = sum(raw_w)
        variants = tuple(Variant(vid, round(100.0 * w / tot, 4)) for vid, w in zip(variant_ids, raw_w))
    else:
        val = draw(st_value(force_type=force_type))
        variants = ()
    chosen_segs = draw(st.lists(st.sampled_from(seg_ids), unique=True, max_size=len(seg_ids))) if seg_ids else []
    overrides = []
    for idx, sid in enumerate(chosen_segs):
        ov_val = None if variants else draw(st_value(force_type=force_type))
        overrides.append(
            SegmentOverride(
                segment_id=sid,
                priority=draw(st.integers(min_value=1, max_value=10)),
                enabled=draw(st.booleans()),
                value=ov_val,
                variants=variants if variants and draw(st.booleans()) else (),
                segment_name=f"seg-{sid}",
            )
        )
    overrides.sort(key=lambda o: (o.priority, o.segment_id))
    return FlagConfig(
        feature_id=fid,
        feature_name=fname,
        enabled=enabled,
        value=val,
        variants=variants,
        segment_overrides=tuple(overrides),
        is_multivariate=bool(variants),
    )


@given(f=st_flag(seg_ids=(1, 2, 3), variant_ids=(10, 11)))
@settings(max_examples=200, deadline=None)
def test_metamorphic_m1_diff_self_is_empty(f: FlagConfig):
    d = diff_flag(f, f, prune=True)
    assert d.is_noop and not d.has_changes and not d.refused_reason and not d.warnings


@given(
    pairs=st.lists(
        st.tuples(st_flag(seg_ids=(1, 2)), st_flag(seg_ids=(1, 2))),
        min_size=1, max_size=5,
    ),
    data=st.data(),
)
@settings(max_examples=200, deadline=None)
def test_metamorphic_m2_hash_determinism_and_permutation_invariance(pairs, data):
    h1 = plan_hash(pairs)
    h2 = plan_hash(pairs)
    assert h1 == h2
    permuted = data.draw(st.permutations(pairs))
    assert plan_hash(permuted) == h1
    s, _ = pairs[0]
    if len(s.segment_overrides) > 1:
        rev_s = FlagConfig(
            feature_id=s.feature_id + 100,
            feature_name=s.feature_name,
            enabled=s.enabled,
            value=s.value,
            variants=s.variants,
            segment_overrides=tuple(reversed(s.segment_overrides)),
        )
        assert flag_hash(s) == flag_hash(rev_s)


@given(
    vtype=st.sampled_from(["string", "integer", "boolean"]),
    data=st.data(),
)
@settings(max_examples=200, deadline=None)
def test_metamorphic_m4_mirror_diff_symmetry(vtype: str, data):
    a = data.draw(st_flag(force_type=vtype, seg_ids=(1, 2, 3)))
    b = data.draw(st_flag(force_type=vtype, seg_ids=(1, 2, 3)))
    dab = diff_flag(a, b, prune=True)
    dba = diff_flag(b, a, prune=True)
    assert dab.refused_reason is None and dba.refused_reason is None

    map_ab = {c.aspect: c for c in dab.changes}
    map_ba = {c.aspect: c for c in dba.changes}
    assert set(map_ab) == set(map_ba)
    for asp, cab in map_ab.items():
        cba = map_ba[asp]
        if cab.kind == "+":
            assert cba.kind == "-" and cab.after == cba.before
        elif cab.kind == "-":
            assert cba.kind == "+" and cab.before == cba.after
        elif cab.kind == "~":
            assert cba.kind == "~" and cab.before == cba.after and cab.after == cba.before
        else:
            assert cba.kind == "=" and cab.before == cba.after


def test_metamorphic_m3_m5_m6_m7_live_flagsmith(world, store, raw_oracle):
    """Live metamorphic properties over multi-flag worlds including kept, pruned, and pipeline overrides."""
    s_keep = world.segment("meta_keep")
    s_add = world.segment("meta_add")
    s_pipe = world.segment(f"pipeline:meta-{world.uid}", raw=True)

    f1 = world.seed(
        "m_one",
        source={"enabled": True, "value": "s1", "overrides": [
            {"segment": {"id": s_add}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "add-v"}},
            {"segment": {"id": s_pipe}, "priority": 2, "enabled": False, "value": {"type": "string", "value": "skip"}},
        ]},
        target={"enabled": False, "value": "t1", "overrides": [
            {"segment": {"id": s_keep}, "priority": 3, "enabled": True, "value": {"type": "string", "value": "kept"}},
        ]},
    )
    f2 = world.seed("m_two", source={"enabled": False, "value": "42", "vtype": "integer"}, target={"enabled": True, "value": "7", "vtype": "integer"})

    # M2 + M3: plan determinism & unrelated flag invariance
    p_a = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="m2a", feature_names=[f1.name, f2.name], persist=False)
    p_b = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="m2b", feature_names=[f2.name, f1.name], persist=False)
    assert p_a.plan_hash == p_b.plan_hash

    world.seed("m_unrelated_target", target={"enabled": True, "value": "noise"})
    p_c = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="m3", feature_names=[f1.name, f2.name])
    assert p_c.plan_hash == p_a.plan_hash

    pre_snap_1 = raw_oracle.get_future(world.target.key, f1.id)
    pre_snap_2 = raw_oracle.get_future(world.target.key, f2.id)

    approve(store, p_c.plan_id, acct("siddhesh"))
    r1 = apply_mod.apply_plan(world.client, store, p_c.plan_id, actor=acct("siddhesh"))
    assert r1.state == PlanState.APPLIED.value

    # M5: apply => re-diff over scope has 0 diffs (f1 only keeps target-only override warning; f2 is noop)
    post_diff = build_plan(world.client, store, source=world.source, target=world.target,
                           requester=acct("mann"), reason="rediff", feature_names=[f1.name, f2.name], persist=False)
    assert not post_diff.diffs
    assert set(post_diff.noops) == {f1.name, f2.name}

    # M6: apply twice == apply once (idempotent, raw Flagsmith identical)
    after_first_1 = raw_oracle.get_future(world.target.key, f1.id)
    after_first_2 = raw_oracle.get_future(world.target.key, f2.id)
    r2 = apply_mod.apply_plan(world.client, store, p_c.plan_id, actor=acct("siddhesh"))
    assert r2.idempotent is True
    assert raw_oracle.get_future(world.target.key, f1.id) == after_first_1
    assert raw_oracle.get_future(world.target.key, f2.id) == after_first_2

    # M7: undo o apply => raw Flagsmith snapshot restored field-for-field
    uplan = undo_mod.build_undo_plan(world.client, store, p_c.plan_id, requester=acct("mann"), reason="m7")
    approve(store, uplan.plan_id, acct("vedang"))
    ur = apply_mod.apply_plan(world.client, store, uplan.plan_id, actor=acct("vedang"))
    assert ur.state == PlanState.APPLIED.value
    assert raw_oracle.get_future(world.target.key, f1.id) == pre_snap_1
    assert raw_oracle.get_future(world.target.key, f2.id) == pre_snap_2
