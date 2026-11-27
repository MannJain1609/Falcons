"""MCP-surface gap tests (MCP gap hunt) — errors."""
import asyncio
import contextlib
import json

import pytest

from mcp.client import Client

from flagpromote import render, server
from flagpromote.models import AspectChange
from flagpromote.runtime import Runtime
from flagpromote.store import Store


@pytest.fixture
def mcp_env(world, tmp_path, monkeypatch):
    db = str(tmp_path / "mcp.db")
    main_store = Store(db)
    rt = Runtime(settings=world.client.s, client=world.client, store=main_store,
                 source=world.source, target=world.target)

    @contextlib.contextmanager
    def fake(settings=None):
        # MCP runs sync tools on a worker thread; sqlite needs a per-thread connection
        st = Store(db)
        try:
            yield Runtime(settings=world.client.s, client=world.client, store=st,
                          source=world.source, target=world.target)
        finally:
            st.close()

    monkeypatch.setattr(server, "open_runtime", fake)
    yield world, rt
    main_store.close()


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


def _seed_target_only_override(world):
    sid = world.segment("prune_seg", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "premium"}]}])
    f = world.seed("prunable", source={"enabled": True, "value": "new"})
    world.set(world.target.key, f.id, enabled=False, value="old",
              overrides=[{"segment": {"id": sid}, "priority": 1, "enabled": True,
                          "value": {"type": "string", "value": "vip"}}])
    return f


def test_apply_unapproved_is_iserror_with_actionable_text(mcp_env):
    world, rt = mcp_env
    f = world.seed("needs-approval", source={"enabled": True, "value": "a"},
                   target={"enabled": False, "value": "b"})
    _, txt = call("plan", {"requester": "mann", "reason": "x", "feature": [f.name]})
    pid = json.loads(txt)["plan_id"]
    err, txt = call("apply", {"plan_id": pid, "actor": "mann"})
    assert err and "APPROVED" in txt and "approve" in txt.lower()
    err, txt = call("verify", {"plan_id": "nope"})
    assert err and "nope" in txt


def test_plan_errors_are_iserror(mcp_env):
    err, txt = call("plan", {"requester": "mann", "reason": "x", "feature": ["does-not-exist"]})
    assert err and "not found" in txt
