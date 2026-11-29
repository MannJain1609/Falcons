"""Core-robustness acceptance tests on the planner: tag batch (2), multivariate (4),
kill-switch (10), running experiment (11), pipeline-managed overrides (12),
production-ahead direction (14). Live against Flagsmith."""
import pytest

from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")


# --- flow 2: tag batch — expands, separates no-op/refused, one approval, cap ---
def test_flow02_tag_batch(world, store):
    rel = world.tag("release-42")
    a = world.seed("b_a", source={"enabled": True, "value": "1"},
                   target={"enabled": False, "value": "0"}, tags=[rel])
    b = world.seed("b_b", source={"enabled": True, "value": "2"},
                   target={"enabled": False, "value": "0"}, tags=[rel])
    noop = world.seed("b_noop", source={"enabled": True, "value": "same"},
                      target={"enabled": True, "value": "same"}, tags=[rel])
    ks = world.tag("kill-switch")
    killed = world.seed("b_killed", source={"enabled": True, "value": "x"},
                        target={"enabled": False, "value": "y"}, tags=[rel, ks])

    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="batch", tag="release-42")
    changing = {d.feature_name for d in res.diffs}
    assert {a.name, b.name} <= changing
    assert noop.name in res.noops
    assert any(d.feature_name == killed.name for d in res.refusals)

    # one approval covers the whole batch
    d = approve(store, res.plan_id, acct("siddhesh"))
    assert d.state == PlanState.APPROVED.value


def test_flow02_batch_cap(world, store):
    world.seed("capped", source={"enabled": True, "value": "1"},
               target={"enabled": False, "value": "0"})
    with pytest.raises(Exception, match="batch cap"):
        build_plan(world.client, store, source=world.source, target=world.target,
                   requester=acct("mann"), reason="x", feature_names=[world.ns("capped")], batch_cap=0)


# --- flow 4: multivariate ----------------------------------------------------
def _mv(a, b):
    return [{"type": "unicode", "string_value": "A", "default_percentage_allocation": a},
            {"type": "unicode", "string_value": "B", "default_percentage_allocation": b}]


def test_flow04_mv_matching_option_set_copies_weights(world, store):
    f = world.seed("mv_match", mv_options=_mv(60, 40))
    # shift weights in source only
    src = world.client.get_flag_raw(world.source.key, f.id)
    variants = src["environment_default"].get("variants", [])
    if variants:
        variants[0]["weight"] = 90.0
        variants[1]["weight"] = 10.0
        world.client.patch_flag(world.source.key, f.id,
                                {"environment_default": {"enabled": True, "value": None, "variants": variants}})
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="mv", feature_names=[f.name])
    assert any("variants" in c.aspect for d in res.diffs for c in d.changes)


def test_flow04_mv_mismatched_option_sets_block(world, store, monkeypatch):
    # A genuine cross-env option-set mismatch is impractical to create via the API
    # (option ids are project-wide), so inject disjoint variant ids into the target's
    # raw read — the path the planner actually uses for the target — and assert the
    # diff engine blocks the promotion.
    f = world.seed("mv_mismatch", mv_options=_mv(50, 50))
    real_raw = world.client.get_flag_raw

    def fake_raw(env_key, fid, **kw):
        body = real_raw(env_key, fid, **kw)
        if env_key == world.target.key:
            body = dict(body)
            ed = dict(body.get("environment_default") or {})
            ed["variants"] = [{"id": 999001, "weight": 50.0}, {"id": 999002, "weight": 50.0}]
            body["environment_default"] = ed
        return body

    monkeypatch.setattr(world.client, "get_flag_raw", fake_raw)
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="mv", feature_names=[f.name], persist=False)
    assert any("option sets differ" in (d.refused_reason or "") for d in res.refusals)


# --- flow 10: kill-switch exclusion + --include ------------------------------
def test_flow10_kill_switch_excluded_then_included(world, store):
    ks = world.tag("do-not-promote")
    f = world.seed("ks", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"}, tags=[ks])
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="x", feature_names=[f.name], persist=False)
    assert any(d.feature_name == f.name for d in res.refusals)
    assert not res.diffs

    res2 = build_plan(world.client, store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="x", feature_names=[f.name],
                      include=(f.name,), persist=False)
    assert any(d.feature_name == f.name for d in res2.diffs)


# --- flow 11: running experiment blocked -------------------------------------
def test_flow11_running_experiment_blocked(world, store):
    exp = world.tag("experiment")
    f = world.seed("exp", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"}, tags=[exp])
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="x", feature_names=[f.name], persist=False)
    r = next(d for d in res.refusals if d.feature_name == f.name)
    assert "experiment" in r.refused_reason and "flatten" in r.refused_reason


# --- flow 12: pipeline-managed override skipped ------------------------------
def test_flow12_pipeline_override_skipped(world, store):
    seg_name = f"pipeline:rollout-{world.uid}"
    sid = world.segment(seg_name, raw=True, rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "premium"}]}])
    f = world.seed("pm", target={"enabled": False, "value": "base"})
    world.set(world.source.key, f.id, enabled=True, value="promo",
              overrides=[{"segment": {"id": sid}, "priority": 1, "enabled": True,
                          "value": {"type": "string", "value": "x"}}])
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="x", feature_names=[f.name], persist=False)
    d = next(dd for dd in res.diffs if dd.feature_name == f.name)
    assert any("pipeline-managed" in w for w in d.warnings)
    # the pipeline segment is NOT part of the promoted change set
    assert not any("pipeline:" in c.aspect for c in d.changes)


# --- flow 14: production-ahead direction warning -----------------------------
def test_flow14_target_newer_warns(world, store):
    f = world.seed("ahead", source={"enabled": True, "value": "old-src"})
    # write target AFTER source so target's updated_at is newer
    import time
    time.sleep(1.1)
    world.set(world.target.key, f.id, enabled=False, value="hotfix")
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="x", feature_names=[f.name], persist=False)
    d = next(dd for dd in res.diffs if dd.feature_name == f.name)
    assert any("more recently" in w for w in d.warnings)
