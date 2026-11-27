"""MCP-surface gap tests (MCP gap hunt) — annot."""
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


def test_tool_annotations_mark_read_only_tools():
    by = {t.name: t for t in tools()}
    for n in ("health", "diff", "plan_status", "ledger"):
        assert by[n].annotations and by[n].annotations.read_only_hint is True, n
    assert not (by["apply"].annotations and by["apply"].annotations.read_only_hint)
    assert by["apply"].annotations and by["apply"].annotations.destructive_hint is True
