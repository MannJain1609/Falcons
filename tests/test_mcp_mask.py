"""MCP-surface gap tests (MCP gap hunt) — mask."""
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


def test_flow33_segment_override_value_masked_for_secret_feature():
    secret = "sk-ABCDEF1234567890secretlongvalue"
    ch = AspectChange("segment:vip", "+", None,
                      {"priority": 1, "enabled": True, "value": f"string:'{secret}'",
                       "variants": None})
    masked = json.dumps(render.aspect_to_dict(ch, feature="api_token", reveal=False))
    assert secret not in masked and "(sensitive value)" in masked
    assert secret in json.dumps(render.aspect_to_dict(ch, feature="api_token", reveal=True))
