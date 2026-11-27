"""MCP-surface gap tests (MCP gap hunt) — prune."""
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


def test_flow22_prune_via_mcp_requires_typed_confirm(mcp_env):
    world, rt = mcp_env
    f = _seed_target_only_override(world)
    args = {"requester": "mann", "reason": "x", "feature": [f.name], "prune": True}
    err, txt = call("plan", args)
    assert err and "prune 1" in txt and "remove" in txt
    assert rt.store.ledger() == []          # nothing persisted
    err, _ = call("plan", {**args, "confirm_prune": "prune"})
    assert err and rt.store.ledger() == []  # wrong token
    err, txt = call("plan", {**args, "confirm_prune": "prune 1"})
    assert not err and json.loads(txt)["plan_id"]
