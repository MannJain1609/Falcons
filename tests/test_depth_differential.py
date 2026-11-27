"""T7 — differential oracle: diff_flag (what the human approves) vs. flag_fingerprint
(what hashing / apply / verify compare). An independent reference says the two must
agree on "is there anything to change"."""
from __future__ import annotations

from hypothesis import example, given, settings, strategies as st, HealthCheck

from flagpromote.diff import diff_flag
from flagpromote.hashing import flag_fingerprint
from flagpromote.models import FlagConfig, SegmentOverride, Value, Variant

weights = st.floats(0, 100, allow_nan=False)
val = st.one_of(st.none(), st.builds(Value, type=st.just("string"),
                                     value=st.sampled_from(["a", "b", "", None])))


@st.composite
def pair(draw):
    ids = draw(st.lists(st.integers(1, 4), max_size=2, unique=True))
    def flag():
        return FlagConfig(
            feature_id=1, feature_name="f", enabled=draw(st.booleans()), value=draw(val),
            variants=tuple(Variant(i, draw(weights)) for i in ids),
            segment_overrides=tuple(sorted(
                (SegmentOverride(segment_id=s, priority=draw(st.integers(0, 2)),
                                 enabled=draw(st.booleans()), value=draw(val))
                 for s in draw(st.lists(st.integers(1, 3), max_size=3, unique=True))),
                key=lambda o: (o.priority, o.segment_id))),
            is_multivariate=bool(ids))
    return flag(), flag()


def _reference_noop(src: FlagConfig, tgt: FlagConfig, prune: bool) -> bool:
    s, t = flag_fingerprint(src), flag_fingerprint(tgt)
    if not prune:          # target-only overrides are kept, so they are not a change
        sids = {o["segment_id"] for o in s["segment_overrides"]}
        t["segment_overrides"] = [o for o in t["segment_overrides"] if o["segment_id"] in sids]
    return s == t


@settings(max_examples=500, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(pair(), st.booleans())
def test_diff_noop_iff_fingerprints_agree(p, prune):
    src, tgt = p
    fd = diff_flag(src, tgt, prune=prune)
    if fd.refused_reason:
        return
    assert fd.is_noop == _reference_noop(src, tgt, prune), (fd.changes, prune)


def test_sub_micro_weight_difference_is_not_shown_as_a_change():
    """Found by this oracle: diff compared raw weights while hashing/apply/verify round to
    1e-6, so the approver saw a '~ variants' change that apply then skipped as a no-op."""
    a = FlagConfig(1, "f", True, None, (Variant(1, 50.0),), (), True)
    b = FlagConfig(1, "f", True, None, (Variant(1, 50.0000001),), (), True)
    assert flag_fingerprint(a) == flag_fingerprint(b)
    assert diff_flag(a, b).is_noop
    ov = lambda w: (SegmentOverride(2, 0, True, None, (Variant(1, w),)),)
    assert diff_flag(FlagConfig(1, "f", True, None, segment_overrides=ov(10.0)),
                     FlagConfig(1, "f", True, None, segment_overrides=ov(10.0000001))).is_noop
