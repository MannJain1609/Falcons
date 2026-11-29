"""MCP-surface gap tests (MCP gap hunt) — withdraw."""
import asyncio
import contextlib
import json

import pytest

from mcp.client import Client

from flagpromote import render, server
from flagpromote.models import AspectChange
from flagpromote.runtime import Runtime
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")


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
            r = await c.call_tool(name, mcp_args(args or {}))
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


def test_withdraw_and_undo_exposed_but_never_approve_or_reject(mcp_env):
    names = {t.name for t in tools()}
    assert {"withdraw", "undo"} <= names
    assert not {n for n in names if "approve" in n or "reject" in n}


def test_withdraw_via_mcp_frees_flag_and_blocks_strangers(mcp_env):
    world, rt = mcp_env
    f = world.seed("wd", source={"enabled": True, "value": "a"},
                   target={"enabled": False, "value": "b"})
    pid = json.loads(call("plan", {"requester": "mann", "reason": "x", "feature": [f.name]})[1])["plan_id"]
    err, _ = call("withdraw", {"plan_id": pid, "requester": "vedang"})
    assert err
    err, txt = call("withdraw", {"plan_id": pid, "requester": "mann"})
    assert not err and "WITHDRAWN" in txt
    assert rt.store.get_plan(pid)["state"] == "WITHDRAWN"


def test_undo_via_mcp_creates_pending_undo_plan(mcp_env):
    from flagpromote.approval import approve
    world, rt = mcp_env
    f = world.seed("undo-me", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    pid = json.loads(call("plan", {"requester": "mann", "reason": "x", "feature": [f.name]})[1])["plan_id"]
    approve(rt.store, pid, acct("siddhesh"))
    assert not call("apply", {"plan_id": pid, "actor": "mann"})[0]
    err, txt = call("undo", {"plan_id": pid, "requester": "mann"})
    out = json.loads(txt)
    assert not err and out["undo_plan_id"] and "awaiting" in out["next_step"]
    assert rt.store.get_plan(out["undo_plan_id"])["state"] == "PLANNED"
    err, txt = call("undo", {"plan_id": "nope", "requester": "mann"})
    assert err and "nope" in txt
