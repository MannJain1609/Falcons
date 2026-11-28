"""Cleanup: an undo request renders what it will restore (flow 16), CLI and MCP."""
import json

from typer.testing import CliRunner

from flagpromote import cli
from flagpromote.approval import approve
from flagpromote.apply import apply_plan
from flagpromote.planner import build_plan
from test_mcp_withdraw import call, mcp_env  # noqa: F401  (fixture reuse)

runner = CliRunner()
APV = ("siddhesh", "mann", "vedang")


def _applied(world, store, name):
    f = world.seed(name, source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    p = build_plan(world.client, store, source=world.source, target=world.target,
                   requester="mann", reason="x", feature_names=[f.name])
    approve(store, p.plan_id, "siddhesh", approvers=APV)
    apply_plan(world.client, store, p.plan_id, actor="mann")
    return f, p.plan_id


def test_cli_undo_prints_restore_diff(cli_env):
    world, rt = cli_env
    f, pid = _applied(world, rt.store, "udcli")
    r = runner.invoke(cli.app, ["undo", pid, "--as", "mann"])
    assert r.exit_code == 0, r.stdout
    assert f.name in r.stdout and '"new"' in r.stdout and '"old"' in r.stdout
    assert "undo plan" in r.stdout


def test_mcp_undo_returns_restore_diff(mcp_env):
    world, rt = mcp_env
    f, pid = _applied(world, rt.store, "udmcp")
    err, txt = call("undo", {"plan_id": pid, "requester": "mann"})
    out = json.loads(txt)
    assert not err and out["undo_plan_id"]
    ch = {c["feature"]: c for c in out["changes"]}[f.name]
    val = next(a for a in ch["changes"] if a["aspect"] == "value")
    assert "new" in str(val["before"]) and "old" in str(val["after"])
