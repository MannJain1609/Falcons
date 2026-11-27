"""Pure tests for the diff engine (flows 3, 4, 19, 20, 21)."""
from flagpromote.diff import diff_flag
from flagpromote.models import FlagConfig, SegmentOverride, Value, Variant


def _f(enabled=True, value=None, variants=(), overrides=(), fid=1):
    return FlagConfig(feature_id=fid, feature_name="f", enabled=enabled,
                      value=Value("string", value) if value is not None else None,
                      variants=tuple(variants), segment_overrides=tuple(overrides))


def test_identical_is_noop():
    d = diff_flag(_f(True, "on"), _f(True, "on"))
    assert d.is_noop
    assert not d.has_changes


def test_enabled_change_detected():
    d = diff_flag(_f(True, "on"), _f(False, "on"))
    assert d.has_changes
    enabled = next(c for c in d.changes if c.aspect == "enabled")
    assert enabled.kind == "~" and enabled.before is False and enabled.after is True


def test_value_change_detected():
    d = diff_flag(_f(True, "new"), _f(True, "old"))
    val = next(c for c in d.changes if c.aspect == "value")
    assert val.kind == "~"


def test_value_type_mismatch_blocks():
    src = FlagConfig(1, "f", True, Value("integer", "5"))
    tgt = FlagConfig(1, "f", True, Value("string", "five"))
    d = diff_flag(src, tgt)
    assert d.refused_reason and "type mismatch" in d.refused_reason


def test_mv_option_set_mismatch_blocks():
    src = FlagConfig(1, "f", True, None, variants=(Variant(10, 50.0), Variant(11, 50.0)))
    tgt = FlagConfig(1, "f", True, None, variants=(Variant(10, 50.0), Variant(99, 50.0)))
    d = diff_flag(src, tgt)
    assert d.refused_reason and "option sets differ" in d.refused_reason


def test_mv_weight_change_detected():
    src = FlagConfig(1, "f", True, None, variants=(Variant(10, 70.0), Variant(11, 30.0)))
    tgt = FlagConfig(1, "f", True, None, variants=(Variant(10, 50.0), Variant(11, 50.0)))
    d = diff_flag(src, tgt)
    assert any(c.aspect == "variants" and c.kind == "~" for c in d.changes)


def test_segment_override_added():
    over = SegmentOverride(segment_id=5, priority=1, enabled=True, value=Value("string", "x"),
                           segment_name="premium")
    d = diff_flag(_f(True, "on", overrides=(over,)), _f(True, "on"))
    add = next(c for c in d.changes if c.aspect == "segment:premium")
    assert add.kind == "+"


def test_target_only_override_kept_as_warning_without_prune():
    over = SegmentOverride(segment_id=5, priority=1, enabled=True, value=Value("string", "x"),
                           segment_name="premium")
    d = diff_flag(_f(True, "on"), _f(True, "on", overrides=(over,)))
    assert any("target-only override" in w for w in d.warnings)
    assert not any(c.kind == "-" for c in d.changes)


def test_target_only_override_removed_with_prune():
    over = SegmentOverride(segment_id=5, priority=1, enabled=True, value=Value("string", "x"),
                           segment_name="premium")
    d = diff_flag(_f(True, "on"), _f(True, "on", overrides=(over,)), prune=True)
    assert any(c.aspect == "segment:premium" and c.kind == "-" for c in d.changes)
