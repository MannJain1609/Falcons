"""T4 live fault injection through toxiproxy (real sockets, real Flagsmith).

Needs a toxiproxy reachable at FP_TOXIPROXY_API (default http://127.0.0.1:8474) that can
reach Flagsmith at FP_TOXI_UPSTREAM (default flagsmith_api:8000); skipped otherwise.
Start it with:
  docker run -d --name fp_toxiproxy --network flagsmith_default -p 8474:8474 -p 18000:18000 \
      ghcr.io/shopify/toxiproxy:2.9.0
End state is checked with the independent oracle (environment document via raw httpx).
"""
from __future__ import annotations

import dataclasses
import os
from urllib.parse import urlsplit

import httpx
import pytest

from flagpromote import apply as apply_mod
from flagpromote.approval import approve
from flagpromote.client import FlagsmithClient
from flagpromote.planner import build_plan

API = os.environ.get("FP_TOXIPROXY_API", "http://127.0.0.1:8474")
UPSTREAM = os.environ.get("FP_TOXI_UPSTREAM", "flagsmith_api:8000")
APV = ("siddhesh", "mann", "vedang")


@pytest.fixture
def toxi(base_settings):
    try:
        httpx.get(f"{API}/version", timeout=2).raise_for_status()
    except Exception:
        pytest.skip("toxiproxy not running; live fault-injection tests skipped")
    httpx.delete(f"{API}/proxies/fp")
    httpx.post(f"{API}/proxies", json={"name": "fp", "listen": "0.0.0.0:18000",
                                        "upstream": UPSTREAM, "enabled": True}).raise_for_status()

    class T:
        def toxic(self, name, typ, stream, **attrs):
            httpx.post(f"{API}/proxies/fp/toxics", json={"name": name, "type": typ, "stream": stream,
                       "toxicity": 1.0, "attributes": attrs}).raise_for_status()

        def clear(self, name):
            httpx.delete(f"{API}/proxies/fp/toxics/{name}")

        def enabled(self, on: bool):
            httpx.post(f"{API}/proxies/fp", json={"enabled": on}).raise_for_status()

        def client(self, timeout=5.0):
            path = urlsplit(base_settings.api_url).path
            s = dataclasses.replace(base_settings, api_url=f"http://127.0.0.1:18000{path}")
            return FlagsmithClient(s, auth="token", timeout=timeout)
    try:
        yield T()
    finally:
        httpx.delete(f"{API}/proxies/fp")


def _three(world):
    return [world.seed(f"tx{i}", source={"enabled": True, "value": f"new{i}"},
                       target={"enabled": False, "value": f"old{i}"}) for i in range(3)]


def _approved(world, store, flags):
    p = build_plan(world.client, store, source=world.source, target=world.target, requester="mann",
                   reason="t4", feature_names=[f.name for f in flags])
    approve(store, p.plan_id, "siddhesh", approvers=APV)
    return p.plan_id


def _fault_on_nth_write(client, n, inject, heal):
    real, count = client.patch_flag, {"n": 0}

    def patched(*a, **kw):
        count["n"] += 1
        if count["n"] != n:
            return real(*a, **kw)
        inject()
        try:
            return real(*a, **kw)
        finally:
            heal()
    client.patch_flag = patched
    return count


def _assert_all_new(oracle, flags):
    for i, f in enumerate(flags):
        got = oracle.flag(f.id)
        assert (got["enabled"], got["value"]) == (True, f"new{i}"), f.name


def test_lost_reply_is_confirmed_by_read_back_not_resent(world, store, oracle, toxi):
    """Response to write #2 is swallowed (request reached Flagsmith); apply must read back."""
    flags = _three(world)
    pid = _approved(world, store, flags)
    c = toxi.client(timeout=3.0)
    count = _fault_on_nth_write(c, 2, lambda: toxi.toxic("eat", "timeout", "downstream", timeout=1500),
                                lambda: toxi.clear("eat"))
    res = apply_mod.apply_plan(c, store, pid, actor="siddhesh")
    assert res.state == "APPLIED", res
    assert count["n"] == 3                       # one PATCH per flag: the lost one was not re-sent
    notes = [j["detail"] for j in store.journal(pid) if j["status"] == "NOTE"]
    assert any("reply lost" in n and "confirmed" in n for n in notes)
    _assert_all_new(oracle, flags)


def test_flagsmith_unreachable_mid_batch_then_resume(world, store, oracle, toxi):
    flags = _three(world)
    pid = _approved(world, store, flags)
    c = toxi.client(timeout=3.0)
    _fault_on_nth_write(c, 2, lambda: toxi.enabled(False), lambda: None)
    res = apply_mod.apply_plan(c, store, pid, actor="siddhesh")
    assert res.state == "FAILED"
    assert store.get_plan(pid)["state"] == "FAILED"
    got = [oracle.flag(f.id)["value"] for f in flags]
    assert got[0] == "new0" and got[2] == "old2"  # truthful partial state, nothing past the outage
    toxi.enabled(True)
    res2 = apply_mod.resume_plan(toxi.client(), store, pid, actor="siddhesh")
    assert res2.state == "APPLIED", res2
    _assert_all_new(oracle, flags)


def test_slow_write_timeout_is_resolved_by_read_back(world, store, oracle, toxi):
    flags = _three(world)
    pid = _approved(world, store, flags)
    c = toxi.client(timeout=1.0)
    _fault_on_nth_write(c, 1, lambda: toxi.toxic("slow", "latency", "downstream", latency=2500),
                        lambda: toxi.clear("slow"))
    res = apply_mod.apply_plan(c, store, pid, actor="siddhesh")
    assert res.state == "APPLIED", res
    _assert_all_new(oracle, flags)
