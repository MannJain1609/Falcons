"""Lead decision 2: SQLite stores FAITHFUL values; masking happens only at render time.

A masked before_json persisted in the ledger would be a trap for any consumer that restores
from it. These tests pin: (a) apply -> undo restores the REAL canary into Flagsmith (raw API
read-back), (b) the ledger rows hold real values, (c) every rendered surface still masks,
(d) the DB file is created owner-only (0600)."""
from __future__ import annotations

import json
import os
import sqlite3
import stat

from typer.testing import CliRunner

from flagpromote import apply as apply_mod, cli, undo as undo_mod
from flagpromote.approval import approve
from flagpromote.planner import build_plan
from flagpromote.store import Store
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
CANARY_BEFORE = "CANARY_UNDO_BEFORE_SECRET_5566778899"   # target's original value
CANARY_AFTER = "CANARY_UNDO_AFTER_SECRET_1122334455"     # source value promoted
runner = CliRunner()


def _promote(world, store, name="undo_canary_cfg"):
    f = world.seed(name, source={"enabled": True, "value": CANARY_AFTER},
                   target={"enabled": False, "value": CANARY_BEFORE})
    p = build_plan(world.client, store, source=world.source, target=world.target,
                   requester=acct("mann"), reason="canary", feature_names=[f.name])
    approve(store, p.plan_id, acct("siddhesh"))
    apply_mod.apply_plan(world.client, store, p.plan_id, actor=acct("siddhesh"))
    return f, p


def test_undo_restores_the_real_canary_value_in_flagsmith(world, store, raw_oracle):
    f, p = _promote(world, store)
    raw_oracle.assert_target_state(f.id, f.name, enabled=True, value=CANARY_AFTER)

    u = undo_mod.build_undo_plan(world.client, store, p.plan_id, requester=acct("mann"), reason="revert")
    approve(store, u.plan_id, acct("vedang"))
    apply_mod.apply_plan(world.client, store, u.plan_id, actor=acct("vedang"))

    fut = raw_oracle.assert_target_state(f.id, f.name, enabled=False, value=CANARY_BEFORE)
    assert "(sensitive value)" not in json.dumps(fut)


def test_ledger_rows_hold_faithful_values_not_masks(world, store):
    f, p = _promote(world, store, "faithful_rows")
    blob = json.dumps([i["before_json"] for i in store.items(p.plan_id)])
    assert CANARY_BEFORE in blob and "(sensitive value)" not in blob
    snap = json.dumps(store.snapshots(p.plan_id))
    assert CANARY_BEFORE in snap


def test_every_rendered_surface_still_masks(world, tmp_path, monkeypatch):
    import contextlib
    from flagpromote import server
    from flagpromote.runtime import Runtime
    import asyncio
    from mcp.client import Client

    db = str(tmp_path / "r.db")
    f = world.seed("render_mask_cfg", source={"enabled": True, "value": CANARY_AFTER},
                   target={"enabled": False, "value": CANARY_BEFORE})

    @contextlib.contextmanager
    def rt_factory(settings=None):
        st = Store(db)
        try:
            yield Runtime(settings=world.client.s, client=world.client, store=st,
                          source=world.source, target=world.target)
        finally:
            st.close()

    monkeypatch.setattr("flagpromote.cli.open_runtime", rt_factory)
    monkeypatch.setattr(server, "open_runtime", rt_factory)
    out = []
    r = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "x", "-f", f.name, "--json"])
    out.append(r.stdout + r.stderr)
    pid = json.loads(r.stdout)["plan_id"]
    for args in (["approve", pid, "--as", "siddhesh"], ["apply", pid, "--as", "siddhesh"],
                 ["undo", pid, "--as", "mann"], ["status", pid], ["ledger"], ["ledger", "--json"],
                 ["diff", "-f", f.name]):
        r = acct_invoke(runner, cli.app, args)
        out.append(r.stdout + r.stderr)

    async def mcp():
        async with Client(server.mcp) as c:
            for tool, a in (("plan_status", {"plan_id": pid, "include_journal": True}),
                            ("ledger", {}), ("diff", {"feature": [f.name]})):
                res = await c.call_tool(tool, mcp_args(a))
                out.append("".join(getattr(x, "text", "") for x in res.content))
    asyncio.run(mcp())
    text = "\n".join(out)
    assert CANARY_BEFORE not in text and CANARY_AFTER not in text
    assert "(sensitive value)" in text            # the mask is actually rendered


def test_new_db_file_is_owner_only(tmp_path):
    p = tmp_path / "perm.db"
    Store(str(p)).close()
    assert stat.S_IMODE(os.stat(p).st_mode) == 0o600
    # pre-existing laxer file is tightened too
    q = tmp_path / "lax.db"
    sqlite3.connect(q).close()
    os.chmod(q, 0o644)
    Store(str(q)).close()
    assert stat.S_IMODE(os.stat(q).st_mode) == 0o600
