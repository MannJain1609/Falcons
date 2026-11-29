"""T3(c): Secret canary scan across CLI, MCP, ledger, error paths, and SQLite metadata."""
from __future__ import annotations

import asyncio
import contextlib
import json
import sqlite3

import pytest
from mcp.client import Client
from typer.testing import CliRunner

from flagpromote import apply as apply_mod
from flagpromote import cli, render, server, verify as verify_mod
from flagpromote.approval import approve
from flagpromote.models import AspectChange, FlagConfig, FlagDiff
from flagpromote.planner import build_plan
from flagpromote.runtime import Runtime
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
runner = CliRunner()

CANARY_NEUTRAL_VAL = "CANARY_NEUTRAL_SECRET_998877665544"
CANARY_BEFORE_VAL = "CANARY_BEFORE_SECRET_112233445566"
CANARY_NAMED_VAL = "canary-short-tok"
CANARY_SEG_VAL = "CANARY_SEG_SECRET_77665544332211"
CANARY_API_TOKEN = "CANARY_ENV_FLAGSMITH_TOKEN_XYZ123"
CANARY_MASTER_KEY = "CANARY_ENV_MASTER_KEY_ABC789"


def test_render_masks_long_secret_even_without_secret_name_and_on_before():
    # Flag name has NO secret hint ("payment_gateway"), yet value is a 24+ char token
    ch = AspectChange("value", "~", f"string:'{CANARY_BEFORE_VAL}'", f"string:'{CANARY_NEUTRAL_VAL}'")
    out_dict = render.aspect_to_dict(ch, feature="payment_gateway", reveal=False)
    serialized = json.dumps(out_dict)
    assert CANARY_NEUTRAL_VAL not in serialized, f"after secret leaked: {serialized}"
    assert CANARY_BEFORE_VAL not in serialized, f"before secret leaked: {serialized}"
    assert "(sensitive value)" in serialized

    # Even when after is short non-secret ('off'), a secret-looking before value must stay masked
    ch_rot = AspectChange("value", "~", f"string:'{CANARY_BEFORE_VAL}'", "string:'off'")
    ser_rot = json.dumps(render.aspect_to_dict(ch_rot, feature="payment_gateway", reveal=False))
    assert CANARY_BEFORE_VAL not in ser_rot, f"before secret leaked on rotation to short value: {ser_rot}"
    assert "(sensitive value)" in ser_rot

    # Segment override value on neutral feature name
    ch_seg = AspectChange(
        "segment:vip", "+", None,
        {"priority": 1, "enabled": True, "value": f"string:'{CANARY_SEG_VAL}'", "variants": None},
    )
    ser_seg = json.dumps(render.aspect_to_dict(ch_seg, feature="payment_gateway", reveal=False))
    assert CANARY_SEG_VAL not in ser_seg, f"segment secret leaked: {ser_seg}"
    assert "(sensitive value)" in ser_seg


def test_canary_scan_cli_mcp_verify_undo_ledger_and_errors(world, tmp_path, monkeypatch):
    db = str(tmp_path / "canary.db")

    # Neutral feature name (NO "secret"/"token"/"password" hint in feature name!)
    f_neutral = world.seed(
        "checkout_webhook",
        source={"enabled": True, "value": CANARY_NEUTRAL_VAL},
        target={"enabled": False, "value": CANARY_BEFORE_VAL},
    )
    # Named secret feature + segment override canary
    seg = world.segment("canary_seg", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "tier", "value": "gold"}]}])
    f_named = world.seed(
        "webhook_secret_key",
        target={"enabled": False, "value": "old"},
    )
    world.set(
        world.source.key, f_named.id, enabled=True, value=CANARY_NAMED_VAL,
        overrides=[{"segment": {"id": seg}, "priority": 1, "enabled": True,
                    "value": {"type": "string", "value": CANARY_SEG_VAL}}],
    )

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

    surfaces: list[tuple[str, str]] = []

    # 1. CLI diff + diff --json
    for args in (
        ["diff", "-f", f_neutral.name, "-f", f_named.name],
        ["diff", "-f", f_neutral.name, "-f", f_named.name, "--json"],
    ):
        r = acct_invoke(runner, cli.app, args)
        surfaces.append(("cli " + " ".join(args), r.stdout + r.stderr))

    # 2. CLI plan + plan --json (masked by default)
    r_plan = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "canary",
                                     "-f", f_neutral.name, "-f", f_named.name, "--json"])
    assert r_plan.exit_code == 2, r_plan.stdout + r_plan.stderr
    surfaces.append(("cli plan --json", r_plan.stdout + r_plan.stderr))
    pid = json.loads(r_plan.stdout)["plan_id"]

    # 3. MCP diff, plan (2nd flag via diff), plan_status, ledger
    async def mcp_probe():
        out = []
        async with Client(server.mcp) as c:
            for tool, args in (
                ("diff", {"feature": [f_neutral.name, f_named.name]}),
                ("plan_status", {"plan_id": pid, "include_journal": True}),
                ("ledger", {}),
                ("apply", {"plan_id": pid, "actor": "mann"}),   # error path
                ("verify", {"plan_id": pid}),                     # error path
            ):
                res = await c.call_tool(tool, mcp_args(args))
                txt = "".join(getattr(x, "text", "") for x in res.content)
                out.append((f"mcp {tool}", txt))
        return out

    surfaces.extend(asyncio.run(mcp_probe()))

    # 4. Approve, apply, then induce a verify CONTRADICTED path (target mutated post-apply)
    r_apv = acct_invoke(runner, cli.app, ["approve", pid, "--as", "siddhesh"])
    assert r_apv.exit_code == 0
    surfaces.append(("cli approve", r_apv.stdout + r_apv.stderr))

    r_app = acct_invoke(runner, cli.app, ["apply", pid, "--as", "siddhesh"])
    assert r_app.exit_code == 0
    surfaces.append(("cli apply", r_app.stdout + r_app.stderr))

    # Mutate target value before verify so verify produces structural mismatch notes!
    world.set(world.target.key, f_neutral.id, enabled=True, value=CANARY_BEFORE_VAL)
    r_ver = acct_invoke(runner, cli.app, ["verify", pid])
    surfaces.append(("cli verify contradicted", r_ver.stdout + r_ver.stderr))

    async def mcp_verify_contradicted():
        async with Client(server.mcp) as c:
            res = await c.call_tool("verify", mcp_args({"plan_id": pid}))
            return "".join(getattr(x, "text", "") for x in res.content)

    surfaces.append(("mcp verify contradicted", asyncio.run(mcp_verify_contradicted())))

    # 5. Undo diff (restores snapshot containing CANARY_BEFORE_VAL / CANARY_NEUTRAL_VAL)
    r_undo = acct_invoke(runner, cli.app, ["undo", pid, "--as", "mann"])
    surfaces.append(("cli undo", r_undo.stdout + r_undo.stderr))

    # 6. Status + Ledger text/json
    for args in (["status", pid], ["ledger"], ["ledger", "--json"]):
        r = acct_invoke(runner, cli.app, args)
        surfaces.append(("cli " + " ".join(args), r.stdout + r.stderr))

    # Check non-reveal surfaces for ANY canary leakage
    canaries = [CANARY_NEUTRAL_VAL, CANARY_BEFORE_VAL, CANARY_NAMED_VAL, CANARY_SEG_VAL]
    for label, text in surfaces:
        for c in canaries:
            assert c not in text, f"Canary {c!r} leaked on surface {label!r}: {text[:500]}"

    # Check SQLite metadata tables (plans, approvals, journal, locks, aborts, plan_items.before_json)
    con = sqlite3.connect(db)
    try:
        for table, cols in (
            ("plans", "id, kind, plan_hash, reason, requester, scope_tag"),
            ("approvals", "actor, decision, reason, bound_hash"),
            ("journal", "status, detail"),
            ("plan_items", "feature_name, action, refused_reason")   # before_json holds faithful values by design (lead decision 2),
        ):
            rows = con.execute(f"SELECT {cols} FROM {table}").fetchall()
            blob = json.dumps(rows)
            for c in canaries:
                assert c not in blob, f"Canary {c!r} leaked in SQLite {table}: {blob[:400]}"
    finally:
        con.close()

    # 7. Explicit --reveal MUST still show the value
    r_rev = acct_invoke(runner, cli.app, ["diff", "-f", f_neutral.name, "--reveal"])
    assert CANARY_NEUTRAL_VAL in r_rev.stdout


def test_env_api_tokens_never_leak_on_error_or_cli(world, tmp_path, monkeypatch):
    import dataclasses
    bad_settings = dataclasses.replace(
        world.client.s,
        api_token=CANARY_API_TOKEN,
        master_api_key=CANARY_MASTER_KEY,
        db_path=str(tmp_path / "tok.db"),
    )

    @contextlib.contextmanager
    def bad_rt(settings=None):
        from flagpromote.client import FlagsmithClient
        cl = FlagsmithClient(bad_settings, auth="token", max_retries=0)
        st = Store(bad_settings.db_path)
        try:
            yield Runtime(settings=bad_settings, client=cl, store=st,
                          source=world.source, target=world.target)
        finally:
            st.close()
            cl.close()

    monkeypatch.setattr("flagpromote.cli.open_runtime", bad_rt)
    monkeypatch.setattr(server, "open_runtime", bad_rt)

    # Trigger 401/403 from Flagsmith on both CLI and MCP
    for args in (["diff"], ["plan", "-r", "mann", "--reason", "x"]):
        r = acct_invoke(runner, cli.app, args)
        out = r.stdout + r.stderr
        assert CANARY_API_TOKEN not in out
        assert CANARY_MASTER_KEY not in out

    async def mcp_err():
        async with Client(server.mcp) as c:
            res = await c.call_tool("diff", mcp_args({}))
            return "".join(getattr(x, "text", "") for x in res.content)

    txt = asyncio.run(mcp_err())
    assert CANARY_API_TOKEN not in txt
    assert CANARY_MASTER_KEY not in txt
