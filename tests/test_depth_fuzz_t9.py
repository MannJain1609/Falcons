"""T9 — property/fuzz tests for the parsers and renderers that see untrusted data.

Oracle class: independent properties (round-trip, metamorphic, never-leak), not literals.
Offline; no Flagsmith needed.
"""
from __future__ import annotations

import json

from hypothesis import HealthCheck, assume, given, settings, strategies as st

from flagpromote.diff import diff_flag
from flagpromote.hashing import flag_fingerprint, flag_hash
from flagpromote.models import FlagConfig, SegmentOverride, Value, Variant
from flagpromote.render import compact_json, diff_to_dict, diff_to_text

SETTINGS = settings(max_examples=300, deadline=None,
                    suppress_health_check=[HealthCheck.too_slow])

any_text = st.text(min_size=0, max_size=40)
values = st.one_of(
    st.none(),
    st.builds(Value, type=st.just("string"), value=any_text),
    st.builds(Value, type=st.just("integer"), value=st.integers(-10**12, 10**12).map(str)),
    st.builds(Value, type=st.just("boolean"), value=st.sampled_from(["true", "false"])),
)
variants = st.lists(st.builds(Variant, id=st.integers(1, 50),
                              weight=st.floats(0, 100, allow_nan=False)),
                    max_size=3, unique_by=lambda v: v.id).map(tuple)
overrides = st.lists(
    st.builds(SegmentOverride, segment_id=st.integers(1, 30), priority=st.integers(0, 30),
              enabled=st.booleans(), value=values, variants=variants),
    max_size=4, unique_by=lambda o: o.segment_id,
).map(lambda os: tuple(sorted(os, key=lambda o: (o.priority, o.segment_id))))


@st.composite
def flags(draw, name=None):
    v = draw(variants)
    return FlagConfig(feature_id=7, feature_name=name or draw(st.text(min_size=1, max_size=20)),
                      enabled=draw(st.booleans()), value=draw(values), variants=v,
                      segment_overrides=draw(overrides), is_multivariate=bool(v))


def _reparse(f: FlagConfig, extra: dict | None = None) -> FlagConfig:
    body = f.to_future_body(replace=True)
    body = json.loads(json.dumps(body))          # what comes back over the wire
    if extra:
        body.update(extra)
        body["environment_default"].update(extra)
    return FlagConfig.from_future(f.feature_id, f.feature_name, body)


@SETTINGS
@given(flags())
def test_future_body_round_trip_preserves_fingerprint_and_hash(f):
    g = _reparse(f)
    assert flag_fingerprint(g) == flag_fingerprint(f)
    assert flag_hash(g) == flag_hash(f)
    assert diff_flag(f, g).is_noop and diff_flag(f, g, prune=True).is_noop


@SETTINGS
@given(flags(), st.dictionaries(st.text(min_size=1, max_size=8).filter(
    lambda k: k not in {"environment_default", "segment_overrides", "enabled", "value",
                        "variants"}), st.integers() | any_text, max_size=3))
def test_unknown_server_fields_are_ignored(f, extra):
    """Metamorphic: a newer Flagsmith adding fields must not change the parsed config."""
    assert flag_hash(_reparse(f, extra)) == flag_hash(f)


@SETTINGS
@given(flags(), flags(), st.booleans(), st.booleans())
def test_renderers_total_and_json_safe(a, b, prune, reveal):
    b = FlagConfig(**{**b.__dict__, "feature_id": a.feature_id, "feature_name": a.feature_name})
    fd = diff_flag(a, b, prune=prune)
    d = diff_to_dict(fd, reveal=reveal)
    json.loads(compact_json(d))
    assert isinstance(diff_to_text(fd, reveal=reveal), str)
    # metamorphic: diff(a,b) empty iff fingerprints equal (modulo prune semantics)
    if flag_fingerprint(a) == flag_fingerprint(b):
        assert fd.is_noop


secretish = st.from_regex(r"[A-Za-z0-9._\-]{24,40}", fullmatch=True)


@SETTINGS
@given(secretish, secretish, st.text(min_size=1, max_size=12), st.booleans())
def test_secret_shaped_values_never_rendered_unless_revealed(s1, s2, name, as_override):
    assume(s1 != s2 and s1 not in s2 and s2 not in s1)
    """flow 33: a secret-shaped value never appears on any surface, either side, any aspect."""
    def flag(val):
        ov = (SegmentOverride(segment_id=3, priority=0, enabled=True,
                              value=Value("string", val)),) if as_override else ()
        return FlagConfig(feature_id=1, feature_name=name, enabled=True,
                          value=None if as_override else Value("string", val),
                          segment_overrides=ov)
    for src, tgt in ((flag(s1), flag(s2)), (flag(s1), FlagConfig(1, name, True, None))):
        fd = diff_flag(src, tgt, prune=True)
        surfaces = compact_json(diff_to_dict(fd)) + diff_to_text(fd)
        assert s1 not in surfaces and s2 not in surfaces
        assert s1 in compact_json(diff_to_dict(fd, reveal=True))
