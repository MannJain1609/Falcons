"""Live depth tests: every write-path flow asserted against the INDEPENDENT oracle
(environment document + SDK endpoints via raw httpx; see depth/conftest.py).

T1 found 0 of 99 tests used an independent oracle: write and read-back both went through
FlagsmithClient. Each test here asserts concrete end state in Flagsmith as an SDK would
see it, including what must NOT have changed.
"""
import json

import pytest

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote.approval import ApprovalError, approve, reject, withdraw
from flagpromote.client import FlagsmithError
from flagpromote.planner import build_plan

APV = ("siddhesh", "mann", "vedang")
PREMIUM = [{"type": "ALL", "rules": [], "conditions": [
    {"operator": "EQUAL", "property": "plan", "value": "premium"}]}]


def _ov(sid, prio, enabled, value):
    return {"segment": {"id": sid}, "priority": prio, "enabled": enabled,
            "value": {"type": "string", "value": value}}


def _plan(world, store, *names, requester="mann", **kw):
    return build_plan(world.client, store, source=world.source, target=world.target,
                      requester=requester, reason="depth", feature_names=list(names), **kw)


def _approve_apply(world, store, pid, approver="siddhesh"):
    approve(store, pid, approver, approvers=APV)
    return apply_mod.apply_plan(world.client, store, pid, actor=approver)


def test_flow01_apply_lands_default_and_override_as_sdk_sees_it(world, store, oracle):
    sid = world.segment("prem", rules=PREMIUM)
    f = world.seed("happy", source={"enabled": True, "value": "v2", "overrides": [_ov(sid, 1, True, "v2-prem")]},
                   target={"enabled": False, "value": "v1"})
    before = oracle.flag(f.id)
    assert before["enabled"] is False and before["value"] == "v1" and before["overrides"] == {}
    res = _approve_apply(world, store, _plan(world, store, f.name).plan_id)
    assert res.state == "APPLIED"
    after = oracle.flag(f.id)
    assert after["enabled"] is True and after["value"] == "v2"
    assert after["overrides"] == {sid: {"priority": 1, "enabled": True, "value": "v2-prem"}}
    served = oracle.sdk_flags(world.target.key)[f.name]
    assert served == {"enabled": True, "value": "v2"}
    assert oracle.identity_flag(world.target.key, f.name, {"plan": "premium"}) == {"enabled": True, "value": "v2-prem"}


def test_flow16_undo_restores_snapshot_field_level(world, store, oracle):
    sid = world.segment("prem", rules=PREMIUM)
    f = world.seed("undo", source={"enabled": True, "value": "new", "overrides": [_ov(sid, 1, True, "p-new")]},
                   target={"enabled": False, "value": "old"})
    before = oracle.flag(f.id)
    p = _plan(world, store, f.name)
    assert _approve_apply(world, store, p.plan_id).state == "APPLIED"
    assert oracle.flag(f.id) != before
    u = undo_mod.build_undo_plan(world.client, store, p.plan_id, requester="mann", reason="r")
    assert _approve_apply(world, store, u.plan_id, approver="vedang").state == "APPLIED"
    assert oracle.flag(f.id) == before          # added override removed, default restored
    assert oracle.sdk_flags(world.target.key)[f.name] == {"enabled": False, "value": "old"}


@pytest.mark.parametrize("decision", ["reject", "withdraw", "self_approve", "unapproved_apply"])
def test_refusals_write_nothing(world, store, oracle, decision):
    f = world.seed(f"ref_{decision}", source={"enabled": True, "value": "n"}, target={"enabled": False, "value": "o"})
    before = oracle.flag(f.id)
    p = _plan(world, store, f.name)
    if decision == "reject":
        reject(store, p.plan_id, "siddhesh", approvers=APV, reason="no")
    elif decision == "withdraw":
        withdraw(store, p.plan_id, "mann")
    elif decision == "self_approve":
        with pytest.raises(ApprovalError):
            approve(store, p.plan_id, "mann", approvers=APV)
    if decision != "unapproved_apply":
        with pytest.raises(apply_mod.ApplyError):
            apply_mod.apply_plan(world.client, store, p.plan_id, actor="siddhesh")
    else:
        with pytest.raises(apply_mod.ApplyError, match="must be APPROVED"):
            apply_mod.apply_plan(world.client, store, p.plan_id, actor="siddhesh")
    assert oracle.flag(f.id) == before


def test_flow08_target_drift_void_preserves_hotfix(world, store, oracle):
    f = world.seed("drift", source={"enabled": True, "value": "new"}, target={"enabled": False, "value": "old"})
    p = _plan(world, store, f.name)
    approve(store, p.plan_id, "siddhesh", approvers=APV)
    world.set(world.target.key, f.id, enabled=True, value="hotfix")
    assert apply_mod.apply_plan(world.client, store, p.plan_id, actor="siddhesh").state == "VOIDED"
    o = oracle.flag(f.id)
    assert (o["enabled"], o["value"]) == (True, "hotfix")


def test_flow15_target_only_override_survives_apply(world, store, oracle):
    keep = world.segment("keep", rules=PREMIUM)
    f = world.seed("upsert", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old", "overrides": [_ov(keep, 1, True, "kept")]})
    assert _approve_apply(world, store, _plan(world, store, f.name).plan_id).state == "APPLIED"
    o = oracle.flag(f.id)
    assert o["value"] == "new" and o["overrides"] == {keep: {"priority": 1, "enabled": True, "value": "kept"}}


def test_flow22_prune_removes_override_in_flagsmith(world, store, oracle):
    gone = world.segment("gone", rules=PREMIUM)
    f = world.seed("prune", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old", "overrides": [_ov(gone, 1, True, "x")]})
    res = _approve_apply(world, store, _plan(world, store, f.name, prune=True).plan_id)
    o = oracle.flag(f.id)
    # documents real behaviour: PATCH merges overrides, so a pruned override must be gone
    assert res.state == "APPLIED"
    assert gone not in o["overrides"], f"--prune plan applied but override still live: {o['overrides']}"


def test_flow02_10_batch_applies_changes_and_leaves_kill_switch(world, store, oracle):
    tag = world.tag(f"rel-{world.uid}")
    ks = world.tag("do-not-promote")
    a = world.seed("ba", source={"enabled": True, "value": "A"}, target={"enabled": False, "value": "a"}, tags=[tag])
    b = world.seed("bb", source={"enabled": True, "value": "B"}, target={"enabled": False, "value": "b"}, tags=[tag])
    k = world.seed("bk", source={"enabled": True, "value": "K"}, target={"enabled": False, "value": "k"}, tags=[tag, ks])
    p = build_plan(world.client, store, source=world.source, target=world.target, requester="mann",
                   reason="batch", tag=f"rel-{world.uid}")
    assert _approve_apply(world, store, p.plan_id).state == "APPLIED"
    served = oracle.sdk_flags(world.target.key)
    assert served[a.name] == {"enabled": True, "value": "A"}
    assert served[b.name] == {"enabled": True, "value": "B"}
    assert served[k.name] == {"enabled": False, "value": "k"}      # kill-switch untouched


def test_flow18_mid_batch_failure_partial_state_is_real(world, store, oracle, monkeypatch):
    a = world.seed("pa", source={"enabled": True, "value": "A"}, target={"enabled": False, "value": "a"})
    b = world.seed("pb", source={"enabled": True, "value": "B"}, target={"enabled": False, "value": "b"})
    p = _plan(world, store, a.name, b.name)
    approve(store, p.plan_id, "siddhesh", approvers=APV)
    real = world.client.patch_flag

    def flaky(env_key, fid, body, **kw):
        if fid == b.id:
            raise FlagsmithError(500, {"detail": "boom"}, "PATCH", "x")
        return real(env_key, fid, body, **kw)

    monkeypatch.setattr(world.client, "patch_flag", flaky)
    res = apply_mod.apply_plan(world.client, store, p.plan_id, actor="siddhesh")
    assert res.state == "FAILED"
    applied_ids = {j["feature_id"] for j in store.journal(p.plan_id) if j["status"] == "FLAG_APPLIED"}
    served = oracle.sdk_flags(world.target.key)
    # journal truthful vs real state: journalled-applied flags are live, the rest untouched
    for f, new, old in ((a, "A", "a"), (b, "B", "b")):
        assert served[f.name]["value"] == (new if f.id in applied_ids else old)


def test_flow25_37_noop_and_reapply_write_nothing(world, store, oracle):
    f = world.seed("idem", source={"enabled": True, "value": "x"}, target={"enabled": False, "value": "y"})
    p = _plan(world, store, f.name)
    assert _approve_apply(world, store, p.plan_id).state == "APPLIED"
    snap = oracle.document()["feature_states"]
    again = apply_mod.apply_plan(world.client, store, p.plan_id, actor="siddhesh")
    assert again.idempotent
    assert oracle.document()["feature_states"] == snap
    assert _plan(world, store, f.name).plan_id is None   # now identical -> no plan


def test_mcp_apply_lands_in_flagsmith(world, base_settings, tmp_path, monkeypatch, oracle):
    from test_mcp_withdraw import call
    import contextlib
    from flagpromote import server
    from flagpromote.runtime import Runtime
    from flagpromote.store import Store
    db = str(tmp_path / "m.db")

    @contextlib.contextmanager
    def fake(settings=None):
        st = Store(db)
        try:
            yield Runtime(settings=world.client.s, client=world.client, store=st, source=world.source, target=world.target)
        finally:
            st.close()

    monkeypatch.setattr(server, "open_runtime", fake)
    f = world.seed("mcp", source={"enabled": True, "value": "via-mcp"}, target={"enabled": False, "value": "o"})
    pid = json.loads(call("plan", {"requester": "mann", "reason": "x", "feature": [f.name]})[1])["plan_id"]
    st = Store(db); approve(st, pid, "siddhesh", approvers=APV); st.close()
    err, txt = call("apply", {"plan_id": pid, "actor": "mann"})
    assert not err and json.loads(txt)["state"] == "APPLIED"
    assert oracle.sdk_flags(world.target.key)[f.name] == {"enabled": True, "value": "via-mcp"}


def test_cli_apply_lands_in_flagsmith(cli_env, oracle):
    from typer.testing import CliRunner
    from flagpromote import cli
    world, rt = cli_env
    f = world.seed("cli", source={"enabled": True, "value": "via-cli"}, target={"enabled": False, "value": "o"})
    r = CliRunner().invoke(cli.app, ["plan", "-r", "mann", "--reason", "x", "-f", f.name, "--json"])
    pid = json.loads(r.stdout)["plan_id"]
    assert CliRunner().invoke(cli.app, ["approve", pid, "--as", "siddhesh"]).exit_code == 0
    assert CliRunner().invoke(cli.app, ["apply", pid, "--as", "siddhesh"]).exit_code == 0
    assert oracle.sdk_flags(world.target.key)[f.name] == {"enabled": True, "value": "via-cli"}
