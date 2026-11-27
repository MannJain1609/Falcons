"""T11: Regression & verification suite from the two chartered exploratory sessions
(Charter 1: Adversarial Requester, Charter 2: Operational Chaos).
"""
from __future__ import annotations

import pytest

from flagpromote import apply as apply_mod, approval, undo as undo_mod
from flagpromote.approval import ApprovalError, approve, reject
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")


@pytest.mark.parametrize(
    ("invisible_requester", "invisible_editor"),
    [
        ("\u200bmann", "\u200bvedang"),     # ZERO WIDTH SPACE
        ("mann\u200d", "vedang\u200d"),     # ZERO WIDTH JOINER
        ("\ufeffmann", "\ufeffvedang"),     # BOM / ZERO WIDTH NO-BREAK SPACE
        ("ma\u00adnn", "ved\u00adang"),     # SOFT HYPHEN
        ("mann\u200c", "vedang\u200c"),     # ZERO WIDTH NON-JOINER
        ("ma\x00nn", "ved\x00ang"),         # NUL control character
    ],
)
def test_charter1_invisible_unicode_format_chars_cannot_bypass_sod(
    tmp_path, invisible_requester: str, invisible_editor: str
):
    """Regression for Charter 1 finding: Unicode Cf/Cc invisible chars in requester/editor
    must not bypass separation-of-duties when an allowlisted reviewer approves/rejects."""
    s = Store(str(tmp_path / "zw.db"))
    try:
        pid = s.create_plan(
            source_env_id=1,
            source_env_key="s",
            target_env_id=2,
            target_env_key="t",
            plan_hash="0" * 64,
            reason="sneaky",
            requester=invisible_requester,
            expected_items=0,
        )
        with pytest.raises(ApprovalError, match="requester cannot approve"):
            approve(s, pid, "mann", approvers=APV)
        with pytest.raises(ApprovalError, match="withdraw"):
            reject(s, pid, "mann", approvers=APV, reason="nope")

        # Same guard must hold for editors containing invisible characters
        pid2 = s.create_plan(
            source_env_id=1,
            source_env_key="s",
            target_env_id=2,
            target_env_key="t",
            plan_hash="0" * 64,
            reason="sneaky-ed",
            requester="mann",
            expected_items=0,
        )
        s.add_editor(pid2, invisible_editor)
        with pytest.raises(ApprovalError, match="editor"):
            approve(s, pid2, "vedang", approvers=APV)
    finally:
        s.close()


def test_charter1_include_cannot_bypass_running_experiment_and_undo_of_undo(world, store):
    exp_tag = world.tag("running-experiment")
    f_exp = world.seed("c1_exp", source={"enabled": True, "value": "x"},
                       target={"enabled": False, "value": "y"}, tags=[exp_tag])
    r_exp = build_plan(
        world.client, store, source=world.source, target=world.target,
        requester="mann", reason="bypass", feature_names=[f_exp.name],
        include=(f_exp.name,), persist=True,
    )
    assert r_exp.plan_id is None and any(d.feature_name == f_exp.name for d in r_exp.refusals)

    # Undo of undo restores original promoted value cleanly
    f = world.seed("c1_u2", source={"enabled": True, "value": "v2"},
                   target={"enabled": False, "value": "v1"})
    p1 = build_plan(world.client, store, source=world.source, target=world.target,
                    requester="mann", reason="ship", feature_names=[f.name])
    approve(store, p1.plan_id, "siddhesh", approvers=APV)
    apply_mod.apply_plan(world.client, store, p1.plan_id, actor="siddhesh")

    u1 = undo_mod.build_undo_plan(world.client, store, p1.plan_id, requester="mann", reason="u1")
    approve(store, u1.plan_id, "vedang", approvers=APV)
    apply_mod.apply_plan(world.client, store, u1.plan_id, actor="vedang")

    u2 = undo_mod.build_undo_plan(world.client, store, u1.plan_id, requester="vedang", reason="u2")
    approve(store, u2.plan_id, "siddhesh", approvers=APV)
    apply_mod.apply_plan(world.client, store, u2.plan_id, actor="siddhesh")

    live = world.client.get_flag(world.target.key, f.id, f.name)
    assert live.enabled is True and live.value.value == "v2"
    assert store.get_plan(p1.plan_id)["state"] == PlanState.UNDONE.value
    assert store.get_plan(u1.plan_id)["state"] == PlanState.UNDONE.value
    assert store.get_plan(u2.plan_id)["state"] == PlanState.APPLIED.value


def test_charter2_deleted_feature_before_apply_and_abort_resume(world, store, monkeypatch):
    f_del = world.seed("c2_del", source={"enabled": True, "value": "on"},
                       target={"enabled": False, "value": "off"})
    p_del = build_plan(world.client, store, source=world.source, target=world.target,
                       requester="mann", reason="del", feature_names=[f_del.name])
    approve(store, p_del.plan_id, "siddhesh", approvers=APV)
    world.client.api("DELETE", f"/projects/{world.project_id}/features/{f_del.id}/")

    with pytest.raises(apply_mod.ApplyError, match="unreadable"):
        apply_mod.apply_plan(world.client, store, p_del.plan_id, actor="siddhesh")
    assert store.get_lock(world.target.id) is None

    # Cooperative abort mid-batch followed by resume
    f1 = world.seed("c2_a1", source={"enabled": True, "value": "1"},
                    target={"enabled": False, "value": "0"})
    f2 = world.seed("c2_a2", source={"enabled": True, "value": "2"},
                    target={"enabled": False, "value": "0"})
    p_ab = build_plan(world.client, store, source=world.source, target=world.target,
                      requester="mann", reason="abort", feature_names=[f1.name, f2.name])
    approve(store, p_ab.plan_id, "siddhesh", approvers=APV)

    orig_patch = world.client.patch_flag

    def _abort_after_first(ek, fid, body, **kw):
        res = orig_patch(ek, fid, body, **kw)
        if fid == f1.id:
            store.request_abort(p_ab.plan_id, requested_by="vedang")
        return res

    monkeypatch.setattr(world.client, "patch_flag", _abort_after_first)
    res_ab = apply_mod.apply_plan(world.client, store, p_ab.plan_id, actor="siddhesh")
    monkeypatch.undo()
    assert res_ab.state == PlanState.FAILED.value
    assert res_ab.applied == [f1.name]
    assert store.get_lock(world.target.id) is None

    res_res = apply_mod.resume_plan(world.client, store, p_ab.plan_id, actor="siddhesh")
    assert res_res.state == PlanState.APPLIED.value
    assert set(res_res.applied) == {f1.name, f2.name}
    assert store.get_lock(world.target.id) is None
