"""Regression (found by the T2 independent-oracle live test): an approved `--prune` plan
rendered the target-only override as a `-` removal, apply reported APPLIED and verify
reported VERIFIED — but the override stayed live, because apply wrote with a
`__future__` PATCH, which merges segment overrides by id and never deletes. Flagsmith-free
(fake_flagsmith models the verified PATCH-merge / PUT-replace semantics); the live twin is
tests/depth/test_independent_oracle.py::test_flow22_prune_removes_override_in_flagsmith.
"""
from fake_flagsmith import SRC_KEY, TGT_KEY, FakeFlagsmith, body, override
from flagpromote import apply as apply_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import approve
from flagpromote.planner import EnvRef, build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")
SRC, TGT = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)


def _setup(tmp_path):
    fs = FakeFlagsmith()
    keep = fs.add_segment("keep")
    gone = fs.add_segment("gone")
    fid = fs.add_feature("f", source=body(True, "new", overrides=[override(keep, 1, True, "k-new")]),
                         target=body(False, "old", overrides=[override(keep, 1, False, "k-old"),
                                                              override(gone, 2, True, "bye")]))
    return fs, Store(str(tmp_path / "p.db")), fid, keep, gone


def _segs(fs, fid):
    return {o["segment"]["id"]: o for o in fs.state[TGT_KEY][fid]["segment_overrides"]}


def test_pruned_override_is_actually_removed(tmp_path):
    fs, st, fid, keep, gone = _setup(tmp_path)
    p = build_plan(fs, st, source=SRC, target=TGT, requester="mann", reason="r", feature_names=["f"], prune=True)
    approve(st, p.plan_id, "siddhesh", approvers=APV)
    assert apply_mod.apply_plan(fs, st, p.plan_id, actor="siddhesh").state == "APPLIED"
    segs = _segs(fs, fid)
    assert gone not in segs, "pruned override still live after APPLIED"
    assert segs[keep]["value"]["value"] == "k-new" and segs[keep]["enabled"] is True
    assert fs.state[TGT_KEY][fid]["environment_default"]["value"]["value"] == "new"


def test_non_prune_plan_still_keeps_target_only_override(tmp_path):
    fs, st, fid, keep, gone = _setup(tmp_path)
    p = build_plan(fs, st, source=SRC, target=TGT, requester="mann", reason="r", feature_names=["f"])
    approve(st, p.plan_id, "siddhesh", approvers=APV)
    assert apply_mod.apply_plan(fs, st, p.plan_id, actor="siddhesh").state == "APPLIED"
    assert gone in _segs(fs, fid)                               # flow 15 upsert semantics intact
    assert all(m == "PATCH" for m, *_ in fs.writes)              # non-prune never PUTs


def test_verify_contradicts_when_planned_removal_is_still_live(tmp_path, monkeypatch):
    fs, st, fid, keep, gone = _setup(tmp_path)
    p = build_plan(fs, st, source=SRC, target=TGT, requester="mann", reason="r", feature_names=["f"], prune=True)
    approve(st, p.plan_id, "siddhesh", approvers=APV)
    assert apply_mod.apply_plan(fs, st, p.plan_id, actor="siddhesh").state == "APPLIED"
    # someone (or a merge-only write) re-adds the pruned override before verify
    fs.state[TGT_KEY][fid]["segment_overrides"].append(override(gone, 2, True, "bye"))
    vr = verify_mod.verify_plan(fs, st, p.plan_id)
    assert vr.state == "CONTRADICTED" and not vr.ok
