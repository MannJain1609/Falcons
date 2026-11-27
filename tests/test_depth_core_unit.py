"""Flagsmith-free depth tests for statemachine.py, hashing.py and diff.py (T2).

Written to kill the mutants that survived the original fast suite (see
research/test-depth-report.md). Oracles are independent of the code under test: the
transition table below is transcribed from FLOWS.md, and the golden digests pin the hash
format so a plan approved under one release still validates after an upgrade (golden
values change only by declared intent, never to silence a failure).
"""
import itertools

import pytest

from flagpromote.diff import diff_flag
from flagpromote.hashing import flag_fingerprint, flag_hash, plan_hash
from flagpromote.models import FlagConfig, PlanState, SegmentOverride, Value, Variant
from flagpromote.statemachine import IllegalTransition, can, is_terminal, next_state

P = PlanState
# FLOWS.md "Plan state machine", transcribed by hand (the independent oracle).
SPEC = {
    ("approve", P.PLANNED): P.APPROVED,
    ("reject", P.PLANNED): P.REJECTED,
    ("withdraw", P.PLANNED): P.WITHDRAWN,
    ("edit", P.PLANNED): P.PLANNED,
    ("edit", P.APPROVED): P.PLANNED,
    ("void", P.PLANNED): P.VOIDED,
    ("void", P.APPROVED): P.VOIDED,
    ("start_apply", P.APPROVED): P.APPLYING,
    ("applied", P.APPLYING): P.APPLIED,
    ("failed", P.APPLYING): P.FAILED,
    ("verified", P.APPLIED): P.VERIFIED,
    ("contradicted", P.APPLIED): P.CONTRADICTED,
    ("undone", P.APPLIED): P.UNDONE,
    ("undone", P.FAILED): P.UNDONE,
}
EVENTS = sorted({e for e, _ in SPEC})


@pytest.mark.parametrize("event,state", list(itertools.product(EVENTS, list(P))))
def test_transition_table_matches_flows_spec_exhaustively(event, state):
    want = SPEC.get((event, state))
    assert can(state, event) is (want is not None)
    if want is None:
        with pytest.raises(IllegalTransition, match=f"cannot {event} from {state.value}"):
            next_state(state, event)
    else:
        assert next_state(state, event) is want


def test_unknown_event_message_names_event():
    with pytest.raises(IllegalTransition, match=r"unknown event 'teleport'"):
        next_state(P.PLANNED, "teleport")
    assert can(P.PLANNED, "teleport") is False


def test_terminal_set_is_exactly_flows_terminals():
    terminal = {s for s in P if is_terminal(s)}
    assert terminal == {P.REJECTED, P.WITHDRAWN, P.VOIDED, P.VERIFIED, P.CONTRADICTED, P.UNDONE}
    for s in terminal:  # terminal states are immutable: no event leaves them
        assert not any(can(s, e) for e in EVENTS)


# ------------------------------------------------------------------ hashing
def _rich():
    return FlagConfig(feature_id=7, feature_name="checkout", enabled=True, value=Value("string", "v2"),
                      variants=(Variant(11, 60.0), Variant(10, 40.0)),
                      segment_overrides=(SegmentOverride(5, 2, False, Value("integer", "3"), (Variant(10, 25.0),)),
                                         SegmentOverride(9, 1, True, None)))


def _bare():
    return FlagConfig(feature_id=7, feature_name="checkout", enabled=False, value=None)


def test_golden_flag_and_plan_digests_are_stable():
    assert flag_hash(_rich()) == "c84f27561c6de3972f9cee9768164275d38c54e139bad7585c869cb9f0375f7e"
    assert flag_hash(_bare()) == "e151bcc759c0c8fcd758a239221f2fe6218c4dcc6c9205edf8b94c5502e0ecc7"
    assert plan_hash([(_rich(), _bare())]) == "70af8263b8e174c3ccb6fb2afd8c87ac0a815c418ff6bf643c114393a334b9a7"
    assert plan_hash([]) == "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945"


def test_fingerprint_shape_exact():
    fp = flag_fingerprint(_rich())
    assert fp == {
        "feature_name": "checkout", "enabled": True, "value": ["string", "v2"],
        "variants": [[10, 40.0], [11, 60.0]],
        "segment_overrides": [
            {"segment_id": 9, "priority": 1, "enabled": True, "value": None, "variants": []},
            {"segment_id": 5, "priority": 2, "enabled": False, "value": ["integer", "3"],
             "variants": [[10, 25.0]]},
        ],
    }


def test_fingerprint_excludes_feature_id_and_segment_name():
    import dataclasses
    a = _rich()
    b = dataclasses.replace(a, feature_id=999, segment_overrides=tuple(
        dataclasses.replace(o, segment_name="renamed") for o in a.segment_overrides))
    assert flag_hash(a) == flag_hash(b)


@pytest.mark.parametrize("field,mut", [
    ("feature_name", lambda o: o),
    ("enabled", lambda o: o), ("value", lambda o: o), ("variants", lambda o: o)])
def test_each_flag_level_field_changes_the_hash(field, mut):
    import dataclasses
    base = _rich()
    changed = {"feature_name": "other", "enabled": False, "value": Value("string", "v3"),
               "variants": (Variant(11, 50.0), Variant(10, 50.0))}[field]
    assert flag_hash(base) != flag_hash(dataclasses.replace(base, **{field: changed}))


@pytest.mark.parametrize("field,changed", [
    ("priority", 7), ("enabled", True), ("value", Value("integer", "4")),
    ("variants", (Variant(10, 26.0),)), ("segment_id", 6)])
def test_each_override_field_changes_the_hash(field, changed):
    import dataclasses
    base = _rich()
    o = dataclasses.replace(base.segment_overrides[0], **{field: changed})
    alt = dataclasses.replace(base, segment_overrides=(o, base.segment_overrides[1]))
    assert flag_hash(base) != flag_hash(alt)


def test_value_type_is_part_of_the_hash():
    import dataclasses
    a = dataclasses.replace(_bare(), value=Value("string", "1"))
    b = dataclasses.replace(_bare(), value=Value("integer", "1"))
    assert flag_hash(a) != flag_hash(b)


def test_plan_hash_binds_direction_source_vs_target():
    assert plan_hash([(_rich(), _bare())]) != plan_hash([(_bare(), _rich())])


def test_plan_hash_distinguishes_flag_sets():
    import dataclasses
    other = dataclasses.replace(_bare(), feature_name="other")
    assert plan_hash([(_rich(), _bare())]) != plan_hash([(_rich(), _bare()), (other, other)])


# --------------------------------------------------------------------- diff
def _f(enabled=True, value=None, vtype="string", variants=(), overrides=(), fid=1, name="f"):
    return FlagConfig(feature_id=fid, feature_name=name, enabled=enabled,
                      value=Value(vtype, value) if value is not None else None,
                      variants=tuple(variants), segment_overrides=tuple(overrides))


def _aspects(d):
    return {c.aspect: c for c in d.changes}


def test_diff_records_ids_names_and_value_repr():
    d = diff_flag(_f(True, "new", fid=42, name="checkout"), _f(False, "old", fid=42, name="checkout"))
    assert (d.feature_id, d.feature_name) == (42, "checkout")
    v = _aspects(d)["value"]
    assert (v.kind, v.before, v.after) == ("~", "string:'old'", "string:'new'")
    e = _aspects(d)["enabled"]
    assert (e.kind, e.before, e.after) == ("~", False, True)


def test_diff_none_values_render_as_empty_set_and_are_equal():
    d = diff_flag(_f(True, None), _f(True, None))
    v = _aspects(d)["value"]
    assert (v.kind, v.before, v.after) == ("=", "∅", "∅")
    d2 = diff_flag(_f(True, "x"), _f(True, None))
    assert _aspects(d2)["value"].kind == "~" and _aspects(d2)["value"].before == "∅"
    d3 = diff_flag(_f(True, None), _f(True, "x"))
    assert _aspects(d3)["value"].kind == "~" and _aspects(d3)["value"].after == "∅"


def test_same_value_different_type_is_blocked_not_equal():
    d = diff_flag(_f(True, "1", vtype="integer"), _f(True, "1", vtype="string"))
    assert d.refused_reason == "value type mismatch (source=integer, target=string); promotion blocked"
    assert d.changes == []


def test_type_mismatch_ignored_when_one_side_value_is_null():
    src = FlagConfig(1, "f", True, Value("integer", None))
    tgt = FlagConfig(1, "f", True, Value("string", "x"))
    assert diff_flag(src, tgt).refused_reason is None
    assert diff_flag(tgt, src).refused_reason is None


def test_mv_mismatch_reason_exact_and_returns_no_changes():
    src = _f(variants=(Variant(10, 50.0), Variant(11, 50.0)))
    tgt = _f(variants=(Variant(10, 50.0), Variant(99, 50.0)))
    d = diff_flag(src, tgt)
    assert d.refused_reason == ("multivariate option sets differ between environments "
                                "(source=[10, 11], target=[10, 99]); promotion blocked")
    assert d.changes == []


def test_mv_one_side_empty_is_not_a_mismatch_and_reports_weights():
    src = _f(variants=(Variant(10, 70.0),))
    d = diff_flag(src, _f())
    assert d.refused_reason is None
    var = _aspects(d)["variants"]
    assert (var.kind, var.before, var.after) == ("~", {}, {10: 70.0})
    d2 = diff_flag(_f(), src)
    assert _aspects(d2)["variants"].before == {10: 70.0} and _aspects(d2)["variants"].after == {}


def test_mv_identical_weights_is_equal_aspect():
    v = (Variant(10, 50.0), Variant(11, 50.0))
    d = diff_flag(_f(variants=v), _f(variants=v))
    assert _aspects(d)["variants"].kind == "=" and d.is_noop


def test_no_variants_aspect_for_plain_flags():
    assert "variants" not in _aspects(diff_flag(_f(True, "a"), _f(True, "b")))


def _ov(sid=5, prio=1, enabled=True, value="x", variants=(), name="premium"):
    return SegmentOverride(segment_id=sid, priority=prio, enabled=enabled,
                           value=Value("string", value) if value is not None else None,
                           variants=tuple(variants), segment_name=name)


def test_override_added_summary_exact():
    d = diff_flag(_f(overrides=(_ov(),)), _f())
    c = _aspects(d)["segment:premium"]
    assert (c.kind, c.before) == ("+", None)
    assert c.after == {"priority": 1, "enabled": True, "value": "string:'x'", "variants": None}


@pytest.mark.parametrize("field,val", [("prio", 2), ("enabled", False), ("value", "y"),
                                       ("variants", (Variant(10, 30.0),)), ("value", None)])
def test_override_change_detected_on_every_field(field, val):
    src = _ov(**{field: val})
    d = diff_flag(_f(overrides=(src,)), _f(overrides=(_ov(),)))
    c = _aspects(d)["segment:premium"]
    assert c.kind == "~"
    assert c.before["priority"] == 1 and c.after == {
        "priority": src.priority, "enabled": src.enabled,
        "value": "∅" if src.value is None else f"string:{src.value.value!r}",
        "variants": {v.id: v.weight for v in src.variants} or None}


def test_override_identical_is_equal_aspect():
    d = diff_flag(_f(overrides=(_ov(),)), _f(overrides=(_ov(),)))
    c = _aspects(d)["segment:premium"]
    assert c.kind == "=" and c.before == c.after and d.is_noop


def test_override_label_falls_back_to_segment_id():
    d = diff_flag(_f(overrides=(_ov(sid=77, name=None),)), _f())
    assert "segment:77" in _aspects(d)


def test_target_only_override_warning_text_and_prune_note():
    d = diff_flag(_f(), _f(overrides=(_ov(),)))
    assert d.warnings == ["target-only override on segment:premium kept (use --prune to remove)"]
    assert "segment:premium" not in _aspects(d)
    dp = diff_flag(_f(), _f(overrides=(_ov(),)), prune=True)
    c = _aspects(dp)["segment:premium"]
    assert (c.kind, c.after, c.note) == ("-", None, "removed by --prune")
    assert c.before["value"] == "string:'x'"
    assert dp.warnings == []


def test_prune_defaults_to_false():
    assert not any(c.kind == "-" for c in diff_flag(_f(), _f(overrides=(_ov(),))).changes)
