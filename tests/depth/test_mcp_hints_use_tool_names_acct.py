"""Delta-review item E: MCP callers must be pointed at MCP tool names, not `fp ...` CLI
commands they cannot run (human-only verbs like approve may still name the CLI)."""
from __future__ import annotations

import asyncio
import re

from mcp.client import Client

from flagpromote import server
import pytest
from flagpromote.config import Settings
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")


def _call(tool, args):
    async def go():
        async with Client(server.mcp) as c:
            try:
                res = await c.call_tool(tool, mcp_args(args))
            except Exception as e:  # ToolError surfaces as an exception or an isError result
                return str(e)
            return "".join(getattr(x, "text", "") for x in res.content)
    return asyncio.run(go())


def test_not_found_hints_name_mcp_tools(tmp_path, monkeypatch):
    monkeypatch.setenv("FLAGPROMOTE_DB_PATH", str(tmp_path / "h.db"))
    monkeypatch.setenv("FP_USER_TOKEN", Settings.from_env().api_token)
    for tool, args in (("apply", {"plan_id": "nope", "actor": "mann"}),
                       ("verify", {"plan_id": "nope"}),
                       ("undo", {"plan_id": "nope", "requester": "mann"}),
                       ("withdraw", {"plan_id": "nope", "requester": "mann"})):
        text = _call(tool, args)
        assert "nope" in text, (tool, text)
        assert not re.search(r"`fp (ledger|status|diff|plan|withdraw|apply)\b", text), (tool, text)
        assert "`ledger` tool" in text or "`plan_status` tool" in text, (tool, text)


def test_human_only_approval_hint_still_names_the_cli():
    t = server._mcp_text("run `fp approve p1 --as <approver>` with an allowlisted reviewer")
    assert "`fp approve p1 --as <approver>`" in t
    assert server._mcp_text("run `fp withdraw p1 --as mann`") == "use the `withdraw` tool with plan_id p1"
    assert server._mcp_text("inspect with `fp status p1`") == "inspect with the `plan_status` tool (plan_id p1)"
