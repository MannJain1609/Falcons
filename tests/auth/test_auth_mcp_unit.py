"""MCP server account auth (respx-faked Flagsmith): the server acts as the account whose token
is in FP_USER_TOKEN; no tool takes a free-text identity, and there is still no approve tool."""
from __future__ import annotations

import asyncio
import json
import os

import pytest
from mcp.client import Client

from flagpromote import server
from flagpromote.approval import approve
from flagpromote.identity import Identity
from flagpromote.store import Store

from authfakes import APV_TOKEN, ORG_KEY, REQ_TOKEN, SRC_ID, SRC_KEY, TGT_ID, TGT_KEY, VIEWER_TOKEN

REQ = Identity(11, "requester@flagpromote.local")
APV = Identity(22, "approver@flagpromote.local")
IDENTITY_PARAMS = {"requester", "actor", "approver", "as", "as_", "user", "requested_by"}


def call(name, args=None):
    async def go():
        async with Client(server.mcp) as c:
            r = await c.call_tool(name, args or {})
            return r.is_error, "".join(getattr(x, "text", "") for x in r.content)
    return asyncio.run(go())


def tools():
    async def go():
        async with Client(server.mcp) as c:
            return (await c.list_tools()).tools
    return asyncio.run(go())


def _plan(requester: Identity = REQ) -> str:
    s = Store(os.environ["FLAGPROMOTE_DB_PATH"])
    try:
        return s.create_plan(source_env_id=SRC_ID, source_env_key=SRC_KEY, target_env_id=TGT_ID,
                             target_env_key=TGT_KEY, plan_hash="0" * 64, reason="r",
                             requester=requester, expected_items=0)
    finally:
        s.close()


def _approve(pid: str) -> None:
    s = Store(os.environ["FLAGPROMOTE_DB_PATH"])
    try:
        approve(s, pid, APV)
    finally:
        s.close()


@pytest.fixture
def as_token(fake_env, monkeypatch):
    def set_(tok: str | None):
        if tok is None:
            monkeypatch.delenv("FP_USER_TOKEN", raising=False)
        else:
            monkeypatch.setenv("FP_USER_TOKEN", tok)
    return set_


def test_no_tool_takes_a_free_text_identity_and_there_is_no_approve_tool():
    ts = tools()
    for t in ts:
        if t.name == "ledger":      # its requester/actor are read-only search filters by email
            continue
        props = set((t.input_schema or {}).get("properties", {}))
        assert not props & IDENTITY_PARAMS, (t.name, props)
    names = {t.name for t in ts}
    assert not {n for n in names if "approve" in n or "reject" in n}
    assert {"plan", "apply", "withdraw", "undo", "set_flag", "delete_flag", "recreate_flags"} <= names


def test_withdraw_acts_as_the_token_owner(as_token):
    pid = _plan()
    as_token(APV_TOKEN)
    err, txt = call("withdraw", {"plan_id": pid})
    assert err and "only the requester or an editor" in txt
    as_token(REQ_TOKEN)
    err, txt = call("withdraw", {"plan_id": pid})
    out = json.loads(txt)
    assert not err and out["state"] == "WITHDRAWN"
    assert out["acting_as"] == {"user_id": 11, "email": "requester@flagpromote.local"}


def test_a_stray_requester_argument_cannot_change_who_acts(as_token):
    pid = _plan()
    as_token(APV_TOKEN)
    err, txt = call("withdraw", {"plan_id": pid, "requester": "requester@flagpromote.local"})
    assert err and "you are user id 22" in txt


def test_apply_tool_runs_the_account_gate(as_token):
    pid = _plan()
    _approve(pid)
    as_token(VIEWER_TOKEN)
    err, txt = call("apply", {"plan_id": pid})
    assert err and "lacks UPDATE_FEATURE_STATE" in txt


def test_apply_of_unapproved_plan_points_at_fp_approve_without_as(as_token):
    pid = _plan()
    as_token(APV_TOKEN)
    err, txt = call("apply", {"plan_id": pid})
    assert err and "must be APPROVED" in txt
    assert "fp approve" in txt and "--as" not in txt and "allowlist" not in txt


def test_org_key_is_refused_with_an_actionable_error(as_token):
    as_token(ORG_KEY)
    err, txt = call("plan_status", {"plan_id": "x"})
    assert err and "organisation API key" in txt and "FP_USER_TOKEN" in txt
    assert ORG_KEY not in txt


def test_not_logged_in_is_an_actionable_error(as_token):
    as_token(None)
    err, txt = call("ledger", {})
    assert err and "not logged in" in txt and "FP_USER_TOKEN" in txt


def test_health_needs_no_account(as_token):
    as_token(None)
    err, txt = call("health")
    assert not err and json.loads(txt)["status"] == "ok"


def test_ledger_and_status_expose_user_ids(as_token):
    pid = _plan()
    _approve(pid)
    as_token(VIEWER_TOKEN)
    st = json.loads(call("plan_status", {"plan_id": pid})[1])
    assert st["requester_id"] == 11 and st["approvals"][0]["actor_id"] == 22
    led = json.loads(call("ledger", {"user_id": 22})[1])
    assert [p["plan_id"] for p in led["plans"]] == [pid]
    assert led["plans"][0]["approver_id"] == 22 and led["plans"][0]["requester_id"] == 11
    assert json.loads(call("ledger", {"user_id": 99})[1])["count"] == 0
