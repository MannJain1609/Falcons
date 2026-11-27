"""T8 — live contract tests: the response shapes Flag Promote's parsers rely on, checked
against the running Flagsmith (not against our own fake). Live; skipped without Flagsmith."""
from __future__ import annotations

from flagpromote.models import FlagConfig


def _req(d: dict, path: str, typ):
    cur = d
    for k in path.split("."):
        assert isinstance(cur, dict) and k in cur, f"missing {path!r} in Flagsmith response"
        cur = cur[k]
    assert cur is None or isinstance(cur, typ), f"{path}: {type(cur).__name__} is not {typ}"
    return cur


def test_future_get_shape_matches_parser(world):
    seg = world.segment("ct_seg", rules=[{"type": "ALL", "rules": [{"type": "ANY", "rules": [],
              "conditions": [{"property": "plan", "operator": "EQUAL", "value": "pro"}]}]}])
    f = world.seed("ct_flag", source={"enabled": True, "value": "v1", "overrides": [
        {"segment": {"id": seg}, "priority": 0, "enabled": True,
         "value": {"type": "string", "value": "seg"}}]})
    raw = world.client.get_flag_raw(world.source.key, f.id)
    _req(raw, "environment_default.enabled", bool)
    _req(raw, "environment_default.value", dict)
    _req(raw, "environment_default.value.type", str)
    ovs = _req(raw, "segment_overrides", list)
    assert len(ovs) == 1
    _req(ovs[0], "segment.id", int)
    _req(ovs[0], "priority", int)
    _req(ovs[0], "enabled", bool)
    cfg = FlagConfig.from_future(f.id, f.name, raw)
    assert cfg.enabled and cfg.value.value == "v1"
    assert cfg.segment_overrides[0].segment_id == seg


def test_list_segments_returns_every_segment(world):
    """Segment names drive flow 12 (pipeline: overrides skipped) and verify's trait
    synthesis; a truncated first page would silently promote pipeline-managed overrides."""
    ids = {world.segment(f"ct_many_{i}") for i in range(12)}
    got = {s["id"] for s in world.client.list_segments()}
    assert ids <= got, f"{len(ids - got)} of 12 new segments missing from list_segments()"


def test_feature_list_next_link_is_sliceable(world):
    """list_features follows `next` by slicing off settings.api_url; that only works if
    Flagsmith echoes the same base URL."""
    world.seed("ct_p1")
    world.seed("ct_p2")
    s = world.client.s
    page = world.client.api("GET", f"/projects/{s.project_id}/features/"
                                   f"?environment={world.source.id}&page_size=1")
    nxt = page.get("next")
    assert nxt, "expected a next link with page_size=1"
    assert nxt.startswith(s.api_url), "next link base differs from FLAGSMITH_API_URL"


def test_transient_identity_and_featurestate_meta_shapes(world):
    f = world.seed("ct_eval", target={"enabled": True, "value": "x"})
    flags = world.client.evaluate_transient(world.target.key, traits=[])
    row = {r["feature"]["name"]: r for r in flags}.get(f.name)
    assert row is not None and isinstance(row["enabled"], bool)
    meta = world.client.feature_state_meta(world.target.key, f.id)
    assert isinstance(meta.get("updated_at"), str)
