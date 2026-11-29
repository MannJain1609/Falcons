"""CLI/MCP parity for account auth: both surfaces resolve the same account from the same token,
refuse the same callers with the same core reason, and expose the same ledger ids."""
from __future__ import annotations

import json
import os

import pytest
from typer.testing import CliRunner

from flagpromote import cli, server
from flagpromote.approval import approve
from flagpromote.identity import Identity
from flagpromote.store import Store

from authfakes import APV_TOKEN, ORG_KEY, REQ_TOKEN, SRC_ID, SRC_KEY, TGT_ID, TGT_KEY, VIEWER_TOKEN
from test_auth_mcp_unit import call

REQ = Identity(11, "requester@flagpromote.local")
APV = Identity(22, "approver@flagpromote.local")
runner = CliRunner()


def _db() -> Store:
    return Store(os.environ["FLAGPROMOTE_DB_PATH"])


def _plan() -> str:
    s = _db()
    try:
        return s.create_plan(source_env_id=SRC_ID, source_env_key=SRC_KEY, target_env_id=TGT_ID,
                             target_env_key=TGT_KEY, plan_hash="0" * 64, reason="r",
                             requester=REQ, expected_items=0)
    finally:
        s.close()


def _cli(token, *argv):
    return runner.invoke(cli.app, list(argv), env={"FP_USER_TOKEN": token})


def _mcp(token, monkeypatch, name, args):
    monkeypatch.setenv("FP_USER_TOKEN", token)
    return call(name, args)


def _core(msg: str) -> str:
    """The CLI's refusal text as the MCP server would phrase it (CLI hints -> tool names)."""
    return server._mcp_text(msg.split("refused: ")[-1].split("error: ")[-1].strip().splitlines()[-1])


def test_withdraw_by_a_stranger_is_refused_identically(fake_env, monkeypatch):
    pid = _plan()
    r = _cli(APV_TOKEN, "withdraw", pid)
    err, txt = _mcp(APV_TOKEN, monkeypatch, "withdraw", {"plan_id": pid})
    assert r.exit_code == 1 and err
    assert txt.endswith(_core(r.output))


def test_apply_without_update_permission_is_refused_identically(fake_env, monkeypatch):
    pid = _plan()
    s = _db()
    approve(s, pid, APV)
    s.close()
    r = _cli(VIEWER_TOKEN, "apply", pid)
    err, txt = _mcp(VIEWER_TOKEN, monkeypatch, "apply", {"plan_id": pid})
    assert r.exit_code == 1 and err
    assert txt.endswith(_core(r.output)) and "lacks UPDATE_FEATURE_STATE" in txt


@pytest.mark.parametrize("token,fragment", [(ORG_KEY, "organisation API key"), ("f" * 40, "rejected the token")])
def test_bad_credentials_are_refused_by_both(fake_env, monkeypatch, token, fragment):
    r = _cli(token, "status", "x")
    err, txt = _mcp(token, monkeypatch, "plan_status", {"plan_id": "x"})
    assert r.exit_code == 1 and fragment in r.output
    assert err and fragment in txt


def test_ledger_ids_match_across_surfaces(fake_env, monkeypatch):
    pid = _plan()
    s = _db()
    approve(s, pid, APV)
    s.close()
    cli_rows = json.loads(_cli(REQ_TOKEN, "ledger", "--json").stdout)
    mcp_rows = json.loads(_mcp(REQ_TOKEN, monkeypatch, "ledger", {})[1])["plans"]
    c, m = cli_rows[0], mcp_rows[0]
    assert (c["id"], c["requester_id"], c["approver_id"]) == (m["plan_id"], m["requester_id"], m["approver_id"]) \
        == (pid, 11, 22)
