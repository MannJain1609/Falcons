"""Cleanup: token-efficiency shapes of MCP tool output (judged criterion)."""
import json
import time

from typer.testing import CliRunner

from flagpromote import cli, render
from flagpromote.planner import build_plan
from test_mcp_withdraw_acct import call, mcp_env  # noqa: F401
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

runner = CliRunner()


def _compact(txt: str) -> bool:
    return txt == json.dumps(json.loads(txt), separators=(",", ":"), ensure_ascii=False)


def _has_none_key(o, skip=()):
    if isinstance(o, dict):
        return any((v is None and k not in skip) or _has_none_key(v, skip) for k, v in o.items())
    if isinstance(o, list):
        return any(_has_none_key(x, skip) for x in o)
    return False


def test_plan_output_is_compact_and_omits_null_fields(mcp_env):
    world, rt = mcp_env
    f = world.seed("cmp", source={"enabled": True, "value": "a"},
                   target={"enabled": False, "value": "b"})
    err, txt = call("plan", {"requester": "mann", "reason": "x", "feature": [f.name]})
    assert not err and _compact(txt)
    out = json.loads(txt)
    for k in ("refused_reason", '"note"', "partial", '"message"'):
        assert k not in txt
    # a null before/after is meaningful (aspect absent on one side) and stays; nothing else is null
    assert not _has_none_key({k: v for k, v in out.items() if k != "changes"})
    assert "warnings" not in out["changes"][0]
    for tool, args in (("health", {}), ("diff", {"feature": [f.name]}), ("ledger", {})):
        err, t = call(tool, args)
        assert not err and _compact(t), tool


def test_plan_status_is_summary_with_opt_in_journal(mcp_env):
    world, rt = mcp_env
    f = world.seed("ps", source={"enabled": True, "value": "a"},
                   target={"enabled": False, "value": "b"})
    pid = json.loads(call("plan", {"requester": "mann", "reason": "x", "feature": [f.name]})[1])["plan_id"]
    assert not call("withdraw", {"plan_id": pid, "requester": "mann"})[0]
    err, txt = call("plan_status", {"plan_id": pid})
    s = json.loads(txt)
    assert not err and _compact(txt)
    assert s["state"] == "WITHDRAWN" and s["flags"] == 1 and s["journal_events"] >= 1
    assert s["last_event"]["status"] == "WITHDRAWN"
    assert "journal" not in s
    full = json.loads(call("plan_status", {"plan_id": pid, "include_journal": True})[1])
    assert len(full["journal"]) == s["journal_events"]


def test_ledger_default_limit_20_and_override(mcp_env):
    world, rt = mcp_env
    for i in range(22):
        rt.store.create_plan(source_env_id=1, source_env_key="s", target_env_id=world.target.id,
                             target_env_key=world.target.key, plan_hash=f"h{i}", reason="r",
                             requester=acct("mann"))
    out = json.loads(call("ledger", {})[1])
    assert out["count"] == 20 and len(out["plans"]) == 20 and out["total"] >= 22
    out = json.loads(call("ledger", {"limit": 5})[1])
    assert out["count"] == 5 and len(out["plans"]) == 5
    assert "refused_reason" not in json.dumps(out) and "null" not in json.dumps(out)


def test_target_newer_warning_collapsed_once_per_plan(mcp_env):
    world, rt = mcp_env
    a = world.seed("newa", source={"enabled": True, "value": "s"})
    b = world.seed("newb", source={"enabled": True, "value": "s"})
    time.sleep(1.1)
    world.set(world.target.key, a.id, enabled=False, value="hot")
    world.set(world.target.key, b.id, enabled=False, value="hot")
    err, txt = call("plan", {"requester": "mann", "reason": "x", "feature": [a.name, b.name]})
    out = json.loads(txt)
    assert txt.count("more recently") == 1
    w = out["warnings"]["target_newer"]
    assert sorted(w["flags"]) == sorted([a.name, b.name]) and "hotfix" in w["text"]
    # the CLI text view collapses it too
    res = build_plan(world.client, rt.store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="x", feature_names=[a.name, b.name], persist=False)
    assert render.plan_to_text(res).count("more recently") == 1
    # planner-level per-flag warnings are untouched (existing contract)
    assert all(any("more recently" in x for x in d.warnings) for d in res.diffs)
