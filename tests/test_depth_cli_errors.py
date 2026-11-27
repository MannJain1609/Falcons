"""Regression (T3e parity / T10 error rubric): `fp apply` and `fp verify` let
ApplyError/VerifyError escape as an unhandled exception (traceback, no actionable text)
where MCP returned a clear isError. Flagsmith-free."""
import json

from typer.testing import CliRunner

from fake_flagsmith import FakeFlagsmith, body
from flagpromote import cli, server
from test_depth_t3_surfaces import mcp_call


def test_cli_and_mcp_refuse_the_same_bad_requests(tmp_path, monkeypatch):
    fs = FakeFlagsmith()
    fs.add_feature("a", source=body(True, "A"), target=body(False, "a"))
    db = str(tmp_path / "r.db")
    fs.patch_open_runtime(monkeypatch, cli, db)
    fs.patch_open_runtime(monkeypatch, server, db)
    pid = json.loads(mcp_call("plan", {"requester": "mann", "reason": "r", "feature": ["a"]})[1])["plan_id"]
    # apply before approval: both refuse, nothing written
    res = CliRunner().invoke(cli.app, ["apply", pid, "--as", "siddhesh"])
    err, txt = mcp_call("apply", {"plan_id": pid, "actor": "siddhesh"})
    assert res.exit_code == 1 and err and fs.writes == []
    assert "must be APPROVED" in txt and "must be APPROVED" in res.output
    # unknown feature
    res = CliRunner().invoke(cli.app, ["plan", "-r", "x", "--reason", "r", "-f", "nope"])
    err, txt = mcp_call("plan", {"requester": "x", "reason": "r", "feature": ["nope"]})
    assert res.exit_code == 1 and err and "not found" in txt and "not found" in res.output




def test_cli_verify_and_apply_unknown_plan_are_clean_errors(tmp_path, monkeypatch):
    fs = FakeFlagsmith()
    fs.patch_open_runtime(monkeypatch, cli, str(tmp_path / "e.db"))
    for verb in (["apply", "nope", "--as", "siddhesh"], ["verify", "nope"]):
        r = CliRunner().invoke(cli.app, verb)
        assert r.exit_code == 1, (verb, r.exception)
        assert r.exception is None or isinstance(r.exception, SystemExit)
        assert "not found" in r.output and "Traceback" not in r.output
