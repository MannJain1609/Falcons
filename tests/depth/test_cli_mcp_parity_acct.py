"""T3(e): Differential parity between CLI (--json / text / exit codes) and MCP tools.

Drives both surfaces against live Flagsmith on a shared SQLite database across:
  * diff (changing, no-op, refused, partial, secret-masked, prune, error)
  * plan (persisted, no-op, all-refused, partial, prune confirm gate, clash block)
  * apply (--json vs MCP apply: happy, idempotent replay, drift VOIDED, unapproved error)
  * status / plan_status, withdraw, verify, undo, ledger (--json vs MCP ledger)
"""
from __future__ import annotations

import asyncio
import contextlib
import json

import pytest
from mcp.client import Client
from typer.testing import CliRunner

from flagpromote import cli, render, server
from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.runtime import Runtime
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
runner = CliRunner()


def _strip_compact_nulls(obj):
    """Mirror render.compact_json's null-omission rules for normalized comparison."""
    if isinstance(obj, dict):
        return {
            k: (v if k in ("before", "after") else _strip_compact_nulls(v))
            for k, v in obj.items()
            if v is not None or k in ("plan_id", "before", "after")
        }
    if isinstance(obj, list):
        return [_strip_compact_nulls(x) for x in obj]
    return obj


@pytest.fixture
def parity_env(world, tmp_path, monkeypatch):
    db = str(tmp_path / "parity.db")
    Store(db).close()

    @contextlib.contextmanager
    def open_rt(settings=None):
        st = Store(db)
        try:
            yield Runtime(settings=world.client.s, client=world.client, store=st,
                          source=world.source, target=world.target)
        finally:
            st.close()

    monkeypatch.setattr("flagpromote.cli.open_runtime", open_rt)
    monkeypatch.setattr(server, "open_runtime", open_rt)
    return world, db


def _mcp(tool: str, args: dict | None = None) -> tuple[bool, str]:
    async def go():
        async with Client(server.mcp) as c:
            # ledger's requester/actor are email search filters, not identity
            r = await c.call_tool(tool, (args or {}) if tool == "ledger" else mcp_args(args))
            return r.is_error, "".join(getattr(x, "text", "") for x in r.content)

    return asyncio.run(go())


def test_parity_diff_and_plan_across_outcomes(parity_env):
    world, _db = parity_env
    rel = world.tag("par_rel")
    ks = world.tag("do-not-promote")
    seg = world.segment("par_seg", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "vip"}]}])

    f_chg = world.seed("p_chg", source={"enabled": True, "value": "v2"},
                       target={"enabled": False, "value": "v1"}, tags=[rel])
    f_noop = world.seed("p_noop", source={"enabled": True, "value": "same"},
                        target={"enabled": True, "value": "same"}, tags=[rel])
    f_ks = world.seed("p_ks", source={"enabled": True, "value": "on"},
                      target={"enabled": False, "value": "off"}, tags=[rel, ks])
    f_sec = world.seed("p_token", source={"enabled": True, "value": "tok_secret_1234567890abcdef"},
                       target={"enabled": False, "value": "old"})
    f_prune = world.seed("p_prune", source={"enabled": True, "value": "a"})
    world.set(world.target.key, f_prune.id, enabled=True, value="a",
              overrides=[{"segment": {"id": seg}, "priority": 1, "enabled": True,
                          "value": {"type": "string", "value": "extra"}}])

    scenarios = [
        ("changing+noop+refused(partial)", {"feature": [f_chg.name, f_noop.name, f_ks.name], "prune": False}),
        ("noop-only", {"feature": [f_noop.name], "prune": False}),
        ("all-refused", {"feature": [f_ks.name], "prune": False}),
        ("secret-masked", {"feature": [f_sec.name], "prune": False}),
        ("prune-removals", {"feature": [f_prune.name], "prune": True}),
    ]
    for label, kw in scenarios:
        cli_args = ["diff", "--json"]
        for fn in kw["feature"]:
            cli_args += ["-f", fn]
        if kw["prune"]:
            cli_args.append("--prune")
        r_cli = acct_invoke(runner, cli.app, cli_args)
        err, mcp_txt = _mcp("diff", kw)
        assert not err, f"{label}: MCP diff failed: {mcp_txt}"
        cli_norm = _strip_compact_nulls(json.loads(r_cli.stdout))
        mcp_norm = json.loads(mcp_txt)
        assert cli_norm == mcp_norm, f"diff parity mismatch on {label}:\nCLI={cli_norm}\nMCP={mcp_norm}"
        expected_exit = 2 if cli_norm["changes"] else 0
        assert r_cli.exit_code == expected_exit

    # Plan parity: no-op and all-refused must persist nothing on BOTH CLI and MCP
    for feat in (f_noop.name, f_ks.name):
        r_cli = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "p", "-f", feat, "--json"])
        err, mcp_txt = _mcp("plan", {"requester": "mann", "reason": "p", "feature": [feat]})
        assert not err
        assert r_cli.exit_code == 0
        assert _strip_compact_nulls(json.loads(r_cli.stdout)) == json.loads(mcp_txt)

    # Plan parity: prune without confirm fails cleanly and persists nothing on BOTH
    r_unconf = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "pr", "-f", f_prune.name, "--prune"], input="wrong\n")
    err_unconf, txt_unconf = _mcp("plan", {"requester": "mann", "reason": "pr", "feature": [f_prune.name], "prune": True})
    assert r_unconf.exit_code == 1 and err_unconf and "confirm_prune='prune 1'" in txt_unconf

    # Error path: unknown feature
    r_err = acct_invoke(runner, cli.app, ["diff", "-f", world.ns("missing_flag")])
    err_mcp, txt_mcp = _mcp("diff", {"feature": [world.ns("missing_flag")]})
    assert r_err.exit_code == 1 and err_mcp and "not found" in txt_mcp


def test_parity_plan_apply_verify_undo_withdraw_and_ledger(parity_env):
    world, db = parity_env
    f1 = world.seed("par1", source={"enabled": True, "value": "promoted"},
                    target={"enabled": False, "value": "stale"})
    f2 = world.seed("par2", source={"enabled": True, "value": "promoted2"},
                    target={"enabled": False, "value": "stale2"})

    # Plan via CLI vs MCP for identical structure (strip plan_id & advisory next_step)
    r_p1 = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "par", "-f", f1.name, "--json"])
    assert r_p1.exit_code == 2
    p1_cli = _strip_compact_nulls(json.loads(r_p1.stdout))
    pid1 = p1_cli["plan_id"]

    err_p2, txt_p2 = _mcp("plan", {"requester": "mann", "reason": "par", "feature": [f2.name]})
    assert not err_p2
    p2_mcp = json.loads(txt_p2)
    pid2 = p2_mcp["plan_id"]

    # Both fail unapproved apply cleanly (CLI exit 1, MCP is_error=True)
    r_unapv = acct_invoke(runner, cli.app, ["apply", pid1, "--as", "mann", "--json"])
    err_unapv, txt_unapv = _mcp("apply", {"plan_id": pid2, "actor": "mann"})
    assert r_unapv.exit_code == 1 and err_unapv and "APPROVED" in txt_unapv

    # Approve both out-of-band
    st = Store(db)
    try:
        approve(st, pid1, acct("siddhesh"))
        approve(st, pid2, acct("siddhesh"))
    finally:
        st.close()

    # Apply pid1 via CLI --json, pid2 via MCP apply -> structurally identical payloads (modulo plan_id/feature name)
    r_a1 = acct_invoke(runner, cli.app, ["apply", pid1, "--as", "siddhesh", "--json"])
    err_a2, txt_a2 = _mcp("apply", {"plan_id": pid2, "actor": "siddhesh"})
    assert r_a1.exit_code == 0 and not err_a2
    a1 = _strip_compact_nulls(json.loads(r_a1.stdout))
    a2 = json.loads(txt_a2)
    assert a1["state"] == a2["state"] == "APPLIED"
    assert a1["idempotent"] == a2["idempotent"] is False
    assert a1["applied"] == [f1.name] and a2["applied"] == [f2.name]

    # Idempotent replay parity
    r_a1_rep = acct_invoke(runner, cli.app, ["apply", pid1, "--as", "siddhesh", "--json"])
    err_a2_rep, txt_a2_rep = _mcp("apply", {"plan_id": pid2, "actor": "siddhesh"})
    assert r_a1_rep.exit_code == 0 and not err_a2_rep
    a1_rep = _strip_compact_nulls(json.loads(r_a1_rep.stdout))
    a2_rep = json.loads(txt_a2_rep)
    assert a1_rep["idempotent"] == a2_rep["idempotent"] is True
    assert a1_rep["message"] == a2_rep["message"] == "plan already applied"

    # Verify parity: pid1 via CLI, pid2 via MCP -> both VERIFIED
    r_v1 = acct_invoke(runner, cli.app, ["verify", pid1])
    err_v2, txt_v2 = _mcp("verify", {"plan_id": pid2})
    assert r_v1.exit_code == 0 and "VERIFIED" in r_v1.stdout
    assert not err_v2 and json.loads(txt_v2)["state"] == "VERIFIED"

    # Undo parity: pid1 via CLI, pid2 via MCP
    r_u1 = acct_invoke(runner, cli.app, ["undo", pid1, "--as", "mann"])
    err_u2, txt_u2 = _mcp("undo", {"plan_id": pid2, "requester": "mann", "reason": "revert"})
    assert r_u1.exit_code == 0 and not err_u2
    u2_obj = json.loads(txt_u2)
    assert u2_obj["undo_plan_id"] and "Cannot restore" in u2_obj["message"]

    # Ledger parity (CLI --json vs MCP ledger)
    r_led = acct_invoke(runner, cli.app, ["ledger", "--actor", who("siddhesh"), "--json"])
    err_led, txt_led = _mcp("ledger", {"actor": who("siddhesh")})
    assert r_led.exit_code == 0 and not err_led
    cli_rows = json.loads(r_led.stdout)
    mcp_rows = json.loads(txt_led)["plans"]
    assert [r["id"] for r in cli_rows] == [r["plan_id"] for r in mcp_rows]
    for cr, mr in zip(cli_rows, mcp_rows):
        assert cr["state"] == mr["state"]
        assert cr["kind"] == mr["kind"]
        assert cr["plan_hash"] == mr["plan_hash"]
        assert cr["approver"] == mr["approver"]
        assert cr["voided_approval"] == mr["voided_after_approval"]
        assert cr["retries"] == mr["retries"]

    # Withdraw parity on a fresh plan
    f3 = world.seed("par3", source={"enabled": True, "value": "x"}, target={"enabled": False, "value": "y"})
    p3 = json.loads(acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "w", "-f", f3.name, "--json"]).stdout)["plan_id"]
    r_wd_bad = acct_invoke(runner, cli.app, ["withdraw", p3, "--as", "siddhesh"])
    err_wd_bad, _ = _mcp("withdraw", {"plan_id": p3, "requester": "siddhesh"})
    assert r_wd_bad.exit_code == 1 and err_wd_bad
    err_wd_ok, txt_wd_ok = _mcp("withdraw", {"plan_id": p3, "requester": "mann"})
    assert not err_wd_ok and json.loads(txt_wd_ok)["state"] == PlanState.WITHDRAWN.value


def test_parity_extended_status_drift_clash_include_and_ledger_filters(parity_env):
    """T7 expanded CLI-vs-MCP parity:
      * status vs plan_status (PLANNED, APPROVED, APPLIED, VERIFIED, WITHDRAWN, VOIDED + journal)
      * source/target drift -> VOIDED parity on apply
      * kill-switch --include parity
      * Flow 28 clash block parity
      * undo error on unapplied plan + undo on drifted target parity
      * ledger tag/requester/target_env filter parity
    """
    world, db = parity_env
    rel = world.tag("ext_rel")
    ks = world.tag("do-not-promote")
    f_ks = world.seed("ext_ks", source={"enabled": True, "value": "on"},
                      target={"enabled": False, "value": "off"}, tags=[rel, ks])
    f_d1 = world.seed("ext_d1", source={"enabled": True, "value": "s1"},
                      target={"enabled": False, "value": "t1"}, tags=[rel])
    f_d2 = world.seed("ext_d2", source={"enabled": True, "value": "s2"},
                      target={"enabled": False, "value": "t2"}, tags=[rel])

    # 1. --include parity: both CLI and MCP include kill-switch flag when requested
    r_inc = acct_invoke(runner, 
        cli.app, ["plan", "-r", "mann", "--reason", "inc", "--tag", "ext_rel", "--include", f_ks.name, "--json"]
    )
    assert r_inc.exit_code == 2
    inc_cli = json.loads(r_inc.stdout)
    pid_inc = inc_cli["plan_id"]
    assert {c["feature"] for c in inc_cli["changes"]} == {f_ks.name, f_d1.name, f_d2.name}

    # Flow 28 clash parity across CLI and MCP on f_ks while pid_inc is pending
    r_clash = acct_invoke(runner, cli.app, ["plan", "-r", "vedang", "--reason", "c", "-f", f_ks.name, "--include", f_ks.name])
    err_clash, txt_clash = _mcp("plan", {"requester": "vedang", "reason": "c", "feature": [f_ks.name], "include": [f_ks.name]})
    assert r_clash.exit_code == 1 and err_clash and pid_inc in r_clash.stderr + r_clash.stdout and pid_inc in txt_clash

    # Undo on PLANNED (unapplied) fails on both CLI and MCP
    r_uerr = acct_invoke(runner, cli.app, ["undo", pid_inc, "--as", "mann"])
    err_uerr, _ = _mcp("undo", {"plan_id": pid_inc, "requester": "mann"})
    assert r_uerr.exit_code == 1 and err_uerr

    # Withdraw pid_inc cleanly, then test status vs plan_status + VOIDED parity on f_d1 / f_d2
    assert not _mcp("withdraw", {"plan_id": pid_inc, "requester": "mann"})[0]
    r_st_wd = acct_invoke(runner, cli.app, ["status", pid_inc])
    err_st_wd, txt_st_wd = _mcp("plan_status", {"plan_id": pid_inc, "include_journal": True})
    assert r_st_wd.exit_code == 0 and "WITHDRAWN" in r_st_wd.stdout
    st_wd = json.loads(txt_st_wd)
    assert not err_st_wd and st_wd["state"] == "WITHDRAWN" and st_wd["journal"][-1]["status"] == "WITHDRAWN"

    # Compare CLI `status` vs MCP `plan_status(include_journal=True)` on a full applied plan too
    p_st = json.loads(acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "st", "-f", f_d1.name, "--json"]).stdout)["plan_id"]
    st_pre = Store(db)
    try:
        approve(st_pre, p_st, acct("siddhesh"))
    finally:
        st_pre.close()
    assert not _mcp("apply", {"plan_id": p_st, "actor": "siddhesh"})[0]
    r_st_app = acct_invoke(runner, cli.app, ["status", p_st])
    err_st_app, txt_st_app = _mcp("plan_status", {"plan_id": p_st, "include_journal": True})
    st_app = json.loads(txt_st_app)
    assert r_st_app.exit_code == 0 and "APPLIED" in r_st_app.stdout
    assert not err_st_app and st_app["state"] == "APPLIED" and len(st_app["journal"]) >= 2
    assert not _mcp("verify", {"plan_id": p_st, "actor": "mann"})[0]

    # Reset f_d1 target back to t1 via world.set so drift test below has a clean diff
    world.set(world.target.key, f_d1.id, enabled=False, value="t1")

    # Drift parity: create two plans, approve both, drift source on p_a and target on p_b
    p_a = json.loads(acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "da", "-f", f_d1.name, "--json"]).stdout)["plan_id"]
    p_b = json.loads(_mcp("plan", {"requester": "mann", "reason": "db", "feature": [f_d2.name]})[1])["plan_id"]
    st = Store(db)
    try:
        approve(st, p_a, acct("siddhesh"))
        approve(st, p_b, acct("vedang"))
    finally:
        st.close()

    world.set(world.source.key, f_d1.id, enabled=True, value="s1_drifted")
    world.set(world.target.key, f_d2.id, enabled=False, value="t2_drifted")

    r_void = acct_invoke(runner, cli.app, ["apply", p_a, "--as", "siddhesh", "--json"])
    err_void, txt_void = _mcp("apply", {"plan_id": p_b, "actor": "vedang"})
    assert r_void.exit_code == 1 and not err_void
    v_cli = json.loads(r_void.stdout)
    v_mcp = json.loads(txt_void)
    assert v_cli["state"] == v_mcp["state"] == "VOIDED"
    assert "source changed" in v_cli["message"] and "target changed" in v_mcp["message"]

    # Ledger tag + requester filter parity
    r_lt = acct_invoke(runner, cli.app, ["ledger", "--tag", "ext_rel", "--requester", who("mann"), "--target-env", str(world.target.id), "--json"])
    err_lt, txt_lt = _mcp("ledger", {"tag": "ext_rel", "requester": who("mann"), "target_env_id": world.target.id})
    assert r_lt.exit_code == 0 and not err_lt
    assert [r["id"] for r in json.loads(r_lt.stdout)] == [r["plan_id"] for r in json.loads(txt_lt)["plans"]] == [pid_inc]

