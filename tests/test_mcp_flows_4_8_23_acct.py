"""MCP-level coverage for flows 4 (MV option-set mismatch blocks) and 8/23 (hash
staleness: in-scope target edit refuses apply; an unrelated edit does not)."""
import json

from flagpromote.approval import approve
from test_mcp_withdraw_acct import call, mcp_env  # noqa: F401
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")


def _mv(*weights):
    return [{"string_value": f"opt{i}", "default_percentage_allocation": w, "type": "unicode"}
            for i, w in enumerate(weights)]


def test_flow04_mv_option_set_mismatch_blocks_via_mcp(mcp_env, monkeypatch):
    world, rt = mcp_env
    f = world.seed("mvblock", mv_options=_mv(50, 50))
    world.mismatch_mv_options(monkeypatch)
    for tool, args in (("diff", {"feature": [f.name]}),
                       ("plan", {"requester": "mann", "reason": "mv", "feature": [f.name]})):
        err, txt = call(tool, args)
        out = json.loads(txt)
        assert not err
        if tool == "plan":
            assert out["plan_id"] is None
        assert out["changes"] == []
        assert "option sets differ" in out["refusals"][0]["reason"]
    assert rt.store.ledger() == []          # nothing persisted, nothing to approve


def _approved_plan(world, rt, name):
    f = world.seed(name, source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    pid = json.loads(call("plan", {"requester": "mann", "reason": "x", "feature": [f.name]})[1])["plan_id"]
    approve(rt.store, pid, acct("siddhesh"))
    return f, pid


def test_flow08_target_edit_after_plan_refuses_apply_via_mcp(mcp_env):
    world, rt = mcp_env
    f, pid = _approved_plan(world, rt, "stale")
    world.set(world.target.key, f.id, enabled=True, value="hotfix-by-someone")   # API edit
    err, txt = call("apply", {"plan_id": pid, "actor": "mann"})
    out = json.loads(txt)   # a drift refusal is a VOIDED outcome, not a tool error
    assert not err and out["state"] == "VOIDED" and "target changed" in out["message"]
    assert not out.get("applied")
    assert rt.store.get_plan(pid)["state"] == "VOIDED"
    live = world.client.get_flag(world.target.key, f.id, f.name)
    assert live.value.value == "hotfix-by-someone"      # nothing overwritten


def test_flow23_unrelated_edit_does_not_void_plan_via_mcp(mcp_env):
    world, rt = mcp_env
    f, pid = _approved_plan(world, rt, "scoped")
    other = world.seed("bystander", source={"enabled": True, "value": "x"},
                       target={"enabled": False, "value": "y"})
    world.set(world.target.key, other.id, enabled=True, value="edited-elsewhere")
    err, txt = call("apply", {"plan_id": pid, "actor": "mann"})
    assert not err and json.loads(txt)["state"] == "APPLIED"
    assert world.client.get_flag(world.target.key, f.id, f.name).value.value == "new"
