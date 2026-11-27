"""Pure tests for canonical plan/flag hashing (flow 23 hash-binding)."""
from flagpromote.hashing import flag_fingerprint, flag_hash, plan_hash
from flagpromote.models import FlagConfig, SegmentOverride, Value, Variant


def _flag(enabled=True, value="on", overrides=()):
    return FlagConfig(feature_id=1, feature_name="f", enabled=enabled,
                      value=Value("string", value), segment_overrides=tuple(overrides))


def test_hash_is_stable_and_order_independent():
    o1 = SegmentOverride(segment_id=5, priority=1, enabled=True, value=Value("string", "a"))
    o2 = SegmentOverride(segment_id=9, priority=2, enabled=False, value=Value("string", "b"))
    a = _flag(overrides=(o1, o2))
    b = _flag(overrides=(o2, o1))  # same content, different order
    assert flag_hash(a) == flag_hash(b)


def test_hash_changes_when_enabled_flips():
    assert flag_hash(_flag(enabled=True)) != flag_hash(_flag(enabled=False))


def test_hash_changes_when_value_changes():
    assert flag_hash(_flag(value="on")) != flag_hash(_flag(value="off"))


def test_variant_weight_rounding_is_tolerant():
    a = FlagConfig(1, "f", True, None, variants=(Variant(10, 33.333333),))
    b = FlagConfig(1, "f", True, None, variants=(Variant(10, 33.3333334),))  # <1e-6 diff
    assert flag_fingerprint(a) == flag_fingerprint(b)


def test_variant_weight_real_change_detected():
    a = FlagConfig(1, "f", True, None, variants=(Variant(10, 30.0),))
    b = FlagConfig(1, "f", True, None, variants=(Variant(10, 70.0),))
    assert flag_hash(a) != flag_hash(b)


def test_plan_hash_order_independent_across_flags():
    s1, t1 = _flag(value="a"), _flag(value="x")
    s2, t2 = _flag(value="b"), _flag(value="y")
    assert plan_hash([(s1, t1), (s2, t2)]) == plan_hash([(s2, t2), (s1, t1)])


def test_plan_hash_detects_target_drift():
    s, t = _flag(value="a"), _flag(value="x")
    t_drifted = _flag(value="DRIFT")
    assert plan_hash([(s, t)]) != plan_hash([(s, t_drifted)])
