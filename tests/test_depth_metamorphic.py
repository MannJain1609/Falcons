"""Metamorphic relations over generated worlds (T2), Flagsmith-free.

  MR1 apply  => re-diff(source, target) is empty except kept target-only overrides
  MR2 undo . apply => target restored field-level to the pre-apply snapshot
  MR3 plan twice (no change in between) => identical plan hash
  MR4 diff(A, A) => no changes, for any A
The world model is fake_flagsmith.FakeFlagsmith (PATCH merges overrides by segment id,
PUT replaces), so these exercise the real planner/apply/undo end to end.
"""
import copy
import tempfile, os

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from fake_flagsmith import SRC_KEY, TGT_KEY, FakeFlagsmith
from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote.approval import approve
from flagpromote.diff import diff_flag
from flagpromote.hashing import flag_fingerprint
from flagpromote.models import FlagConfig
from flagpromote.planner import EnvRef, build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")
SEGS = [1001, 1002, 1003]
SET = settings(max_examples=120, deadline=None, suppress_health_check=[HealthCheck.too_slow])

vals = st.one_of(st.none(), st.text(min_size=0, max_size=6))


@st.composite
def flag_body(draw):
    ov_segs = draw(st.lists(st.sampled_from(SEGS), unique=True, max_size=3))
    prios = draw(st.permutations(list(range(1, len(ov_segs) + 1))))
    ovs = []
    for sid, pr in zip(ov_segs, prios):
        v = draw(vals)
        ovs.append({"segment": {"id": sid}, "priority": pr, "enabled": draw(st.booleans()),
                    "value": None if v is None else {"type": "string", "value": v}})
    v = draw(vals)
    return {"environment_default": {"enabled": draw(st.booleans()),
                                    "value": None if v is None else {"type": "string", "value": v}},
            "segment_overrides": ovs}


def _world(src_bodies, tgt_bodies):
    fs = FakeFlagsmith()
    for sid in SEGS:
        fs.segments[sid] = {"id": sid, "name": f"s{sid}", "rules": []}
    names = []
    for i, (s, t) in enumerate(zip(src_bodies, tgt_bodies)):
        fs.add_feature(f"f{i}", source=s, target=t)
        names.append(f"f{i}")
    d = tempfile.mkdtemp()
    return fs, Store(os.path.join(d, "m.db")), names


def _cfg(fs, env, fid, name):
    return fs.get_flag(env, fid, name)


def _prio_compatible(src, tgt):
    # Flagsmith rejects duplicate override priorities after a merge; keep generated
    # worlds inside what the real API accepts (target-only overrides get distinct prios).
    sp = {o["priority"] for o in src["segment_overrides"]}
    ss = {o["segment"]["id"] for o in src["segment_overrides"]}
    return all(o["priority"] not in sp for o in tgt["segment_overrides"] if o["segment"]["id"] not in ss)


bodies = st.lists(st.tuples(flag_body(), flag_body()), min_size=1, max_size=3)


@SET
@given(bodies)
def test_mr1_apply_then_rediff_empty_except_kept(pairs):
    pairs = [p for p in pairs if _prio_compatible(*p)]
    if not pairs:
        return
    fs, store, names = _world([p[0] for p in pairs], [p[1] for p in pairs])
    src, tgt = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)
    res = build_plan(fs, store, source=src, target=tgt, requester="mann", reason="r", feature_names=names)
    if res.plan_id:
        approve(store, res.plan_id, "siddhesh", approvers=APV)
        out = apply_mod.apply_plan(fs, store, res.plan_id, actor="siddhesh")
        assert out.state == "APPLIED", out.message
    for fid, f in fs.features.items():
        d = diff_flag(_cfg(fs, SRC_KEY, fid, f["name"]), _cfg(fs, TGT_KEY, fid, f["name"]))
        if d.refused_reason:
            continue
        assert not d.has_changes, [(c.aspect, c.kind) for c in d.changes if c.kind != "="]
        assert all(w.startswith("target-only override") for w in d.warnings)
    store.close()


@SET
@given(bodies)
def test_mr2_undo_after_apply_restores_snapshot_field_level(pairs):
    pairs = [p for p in pairs if _prio_compatible(*p)]
    if not pairs:
        return
    fs, store, names = _world([p[0] for p in pairs], [p[1] for p in pairs])
    before = {fid: flag_fingerprint(_cfg(fs, TGT_KEY, fid, f["name"])) for fid, f in fs.features.items()}
    src, tgt = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)
    res = build_plan(fs, store, source=src, target=tgt, requester="mann", reason="r", feature_names=names)
    if not res.plan_id:
        return
    approve(store, res.plan_id, "siddhesh", approvers=APV)
    assert apply_mod.apply_plan(fs, store, res.plan_id, actor="siddhesh").state == "APPLIED"
    u = undo_mod.build_undo_plan(fs, store, res.plan_id, requester="mann", reason="r")
    approve(store, u.plan_id, "vedang", approvers=APV)
    assert apply_mod.apply_plan(fs, store, u.plan_id, actor="vedang").state == "APPLIED"
    after = {fid: flag_fingerprint(_cfg(fs, TGT_KEY, fid, f["name"])) for fid, f in fs.features.items()}
    assert after == before
    store.close()


@SET
@given(bodies)
def test_mr3_plan_twice_identical_hash(pairs):
    fs, store, names = _world([p[0] for p in pairs], [p[1] for p in pairs])
    src, tgt = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)
    a = build_plan(fs, store, source=src, target=tgt, requester="mann", reason="r", feature_names=names, persist=False)
    b = build_plan(fs, store, source=src, target=tgt, requester="vedang", reason="other",
                   feature_names=list(reversed(names)), persist=False)
    assert a.plan_hash == b.plan_hash
    store.close()


@SET
@given(flag_body())
def test_mr4_diff_of_identical_configs_is_empty(b):
    a = FlagConfig.from_future(1, "f", copy.deepcopy(b))
    a2 = FlagConfig.from_future(1, "f", copy.deepcopy(b))
    for prune in (False, True):
        d = diff_flag(a, a2, prune=prune)
        assert d.is_noop and not d.has_changes and d.warnings == [] and d.refused_reason is None
