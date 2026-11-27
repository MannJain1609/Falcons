"""Regression (found by the T2 stateful machine): undo plans bypassed the flow-28
one-pending-plan-per-flag+target block. FLOWS.md flow 16: undo "is a new plan through the
same approval", so flow 28 applies to it too. Flagsmith-free."""
import pytest

from fake_flagsmith import SRC_KEY, TGT_KEY, FakeFlagsmith, body
from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote.approval import approve
from flagpromote.planner import EnvRef, PlanError, build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")


@pytest.fixture
def env(tmp_path):
    fs = FakeFlagsmith()
    fid = fs.add_feature("f", source=body(True, "new"), target=body(False, "old"))
    st = Store(str(tmp_path / "u.db"))
    src, tgt = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)
    p = build_plan(fs, st, source=src, target=tgt, requester="mann", reason="r", feature_names=["f"])
    approve(st, p.plan_id, "siddhesh", approvers=APV)
    assert apply_mod.apply_plan(fs, st, p.plan_id, actor="siddhesh").state == "APPLIED"
    yield fs, st, src, tgt, p.plan_id, fid
    st.close()


def _pending(st):
    return [r["id"] for r in st._c.execute(
        "SELECT id FROM plans WHERE state IN ('PLANNED','APPROVED','APPLYING')").fetchall()]


def test_second_undo_of_same_plan_is_blocked_with_link(env):
    fs, st, src, tgt, pid, fid = env
    first = undo_mod.build_undo_plan(fs, st, pid, requester="mann", reason="r")
    with pytest.raises(PlanError, match=rf"already has a pending plan \({first.plan_id}\)"):
        undo_mod.build_undo_plan(fs, st, pid, requester="vedang", reason="r")
    assert _pending(st) == [first.plan_id]


def test_undo_blocked_while_promote_plan_pending_on_flag(env):
    fs, st, src, tgt, pid, fid = env
    fs.state[SRC_KEY][fid]["environment_default"]["value"] = {"type": "string", "value": "newer"}
    pending = build_plan(fs, st, source=src, target=tgt, requester="vedang", reason="r", feature_names=["f"])
    with pytest.raises(PlanError, match="already has a pending plan"):
        undo_mod.build_undo_plan(fs, st, pid, requester="mann", reason="r")
    assert _pending(st) == [pending.plan_id]


def test_promote_blocked_while_undo_pending(env):
    fs, st, src, tgt, pid, fid = env
    u = undo_mod.build_undo_plan(fs, st, pid, requester="mann", reason="r")
    fs.state[SRC_KEY][fid]["environment_default"]["value"] = {"type": "string", "value": "newer"}
    with pytest.raises(PlanError, match=u.plan_id):
        build_plan(fs, st, source=src, target=tgt, requester="vedang", reason="r", feature_names=["f"])
