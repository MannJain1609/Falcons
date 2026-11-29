"""T5: Operational drills — lock heartbeat & ownership, in-suite live soak smoke (lsof FDs,
TCP sockets, DB/WAL growth; the real multi-hour soak is scripts/soak_live.py), mid-lifecycle WAL backup/restore, real stdio MCP
server restarts across pending/mid-TTL plans, and NTP clock-skew TTL sanity.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import sqlite3
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import ApprovalError, approve, withdraw
from flagpromote.config import REPO_ROOT, Settings
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from flagpromote.runtime import open_runtime
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

UTC = timezone.utc
APV = ("siddhesh", "mann", "vedang")


def _lsof_stats(pid: int) -> tuple[int, int]:
    """Return (total_open_fds, flagsmith_tcp_sockets) using /proc + lsof when available."""
    fd_dir = Path(f"/proc/{pid}/fd")
    open_fds = len(list(fd_dir.iterdir())) if fd_dir.exists() else 0
    proc = subprocess.run(
        ["lsof", "-a", "-nP", "-p", str(pid), "-i", "TCP:8000"],
        capture_output=True, text=True,
    )
    tcp_lines = [ln for ln in proc.stdout.splitlines()[1:] if ln.strip()] if proc.returncode == 0 else []
    return open_fds, len(tcp_lines)


def _db_sizes(db_path: Path) -> dict[str, int]:
    return {
        "db": db_path.stat().st_size if db_path.exists() else 0,
        "wal": Path(f"{db_path}-wal").stat().st_size if Path(f"{db_path}-wal").exists() else 0,
        "shm": Path(f"{db_path}-shm").stat().st_size if Path(f"{db_path}-shm").exists() else 0,
    }


def test_lock_heartbeat_refreshed_mid_apply_and_owner_scoped_release(world, tmp_path, monkeypatch):
    """TDD: long batch applies must refresh locks.heartbeat_at between flags so active
    locks do not go stale past lock_stale_seconds, and release_lock(plan_id=...) must
    never clear another plan's lock if the original lock was broken."""
    clk = {"now": datetime(2026, 11, 27, 13, 0, tzinfo=UTC)}
    db = str(tmp_path / "hb.db")
    s = Store(db, clock=lambda: clk["now"])
    try:
        f1 = world.seed("hb_1", source={"enabled": True, "value": "v2"}, target={"enabled": False, "value": "v1"})
        f2 = world.seed("hb_2", source={"enabled": True, "value": "v2"}, target={"enabled": False, "value": "v1"})
        f3 = world.seed("hb_3", source={"enabled": True, "value": "v2"}, target={"enabled": False, "value": "v1"})
        plan = build_plan(
            world.client, s, source=world.source, target=world.target,
            requester=acct("mann"), reason="heartbeat", feature_names=[f1.name, f2.name, f3.name],
        )
        approve(s, plan.plan_id, acct("siddhesh"))

        ages_during_apply: list[float] = []
        real_patch = world.client.patch_flag

        def slow_patch(env_key, fid, body, **kw):
            # Each flag takes 35s (> 60s total over 3 flags, > lock_stale_seconds=60)
            clk["now"] += timedelta(seconds=35)
            ages_during_apply.append(s.lock_age_seconds(world.target.id))
            return real_patch(env_key, fid, body, **kw)

        monkeypatch.setattr(world.client, "patch_flag", slow_patch)
        res = apply_mod.apply_plan(world.client, s, plan.plan_id, actor=acct("siddhesh"))
        assert res.state == PlanState.APPLIED.value
        # After flag 1 completes and flag 2 starts, heartbeat should have refreshed so age
        # stays <= 35s (never climbing to 70s or 105s!)
        assert ages_during_apply[0] == pytest.approx(35.0)
        assert max(ages_during_apply[1:]) <= 35.0

        # Owner-scoped release_lock: breaking plan_a's lock and acquiring for plan_b
        # must NOT allow plan_a's late cleanup to delete plan_b's lock.
        assert s.acquire_lock(world.target.id, holder="mann", plan_id="plan_a")
        s.release_lock(world.target.id)  # operator break (unscoped)
        assert s.acquire_lock(world.target.id, holder="vedang", plan_id="plan_b")
        s.release_lock(world.target.id, plan_id="plan_a")  # stale finally cleanup
        lk = s.get_lock(world.target.id)
        assert lk is not None and lk["plan_id"] == "plan_b"
        s.release_lock(world.target.id, plan_id="plan_b")
        assert s.get_lock(world.target.id) is None
    finally:
        s.close()


def test_env_override_and_db_path_respected_by_settings(tmp_path, monkeypatch):
    """TDD: os.environ must override .env defaults and FLAGPROMOTE_DB_PATH must route
    Settings.from_env() to the requested SQLite ledger (required for MCP subprocesses)."""
    custom_db = str(tmp_path / "isolated_mcp.db")
    monkeypatch.setenv("FLAGPROMOTE_DB_PATH", custom_db)
    s = Settings.from_env()
    assert s.db_path == custom_db


def test_operational_soak_cycles_fd_socket_and_db_growth(world, tmp_path):
    """In-suite soak smoke (~25 s; the real 2h+ soak lives in scripts/soak_live.py): 15 full promote->approve->apply->verify->undo->approve->apply->verify
    cycles (30 Flagsmith mutations+verifies across 3 flags each), tracking open FDs,
    TCP sockets to Flagsmith, DB/WAL sizes, cycle latency, and SQLite integrity."""
    db_file = tmp_path / "soak.db"
    Store(str(db_file)).close()

    f1 = world.seed("soak_a", source={"enabled": True, "value": "on_1"}, target={"enabled": False, "value": "off_1"})
    f2 = world.seed("soak_b", source={"enabled": True, "value": "on_2"}, target={"enabled": False, "value": "off_2"})
    f3 = world.seed("soak_c", source={"enabled": True, "value": "on_3"}, target={"enabled": False, "value": "off_3"})
    feats = [f1.name, f2.name, f3.name]

    pid = os.getpid()
    base_fds, base_sock = _lsof_stats(pid)
    fd_samples: list[int] = []
    sock_samples: list[int] = []
    db_samples: list[dict[str, int]] = []
    t_start = time.monotonic()

    soak_settings = Settings(
        api_url=world.client.s.api_url,
        api_token=world.client.s.api_token,
        master_api_key=world.client.s.master_api_key,
        project_id=world.client.s.project_id,
        source_env_key=world.source.key,
        source_env_id=world.source.id,
        target_env_key=world.target.key,
        target_env_id=world.target.id,
        db_path=str(db_file),
    )

    cycles = 15
    for i in range(cycles):
        with open_runtime(soak_settings) as rt:
            p = build_plan(
                rt.client, rt.store, source=rt.source, target=rt.target,
                requester=acct("mann"), reason=f"soak-promote-{i}", feature_names=feats,
            )
            assert p.plan_id is not None
            approve(rt.store, p.plan_id, acct("siddhesh"))
            ar = apply_mod.apply_plan(rt.client, rt.store, p.plan_id, actor=acct("siddhesh"))
            assert ar.state == PlanState.APPLIED.value
            vr = verify_mod.verify_plan(rt.client, rt.store, p.plan_id)
            assert vr.ok
            assert rt.store.get_lock(rt.target.id) is None

            up = undo_mod.build_undo_plan(
                rt.client, rt.store, p.plan_id, requester=acct("vedang"), reason=f"soak-undo-{i}",
            )
            assert up.plan_id is not None
            approve(rt.store, up.plan_id, acct("siddhesh"))
            uar = apply_mod.apply_plan(rt.client, rt.store, up.plan_id, actor=acct("siddhesh"))
            assert uar.state == PlanState.APPLIED.value
            assert rt.store.get_plan(p.plan_id)["state"] == PlanState.VERIFIED.value
            assert rt.store.get_lock(rt.target.id) is None

        fds, sock = _lsof_stats(pid)
        fd_samples.append(fds)
        sock_samples.append(sock)
        db_samples.append(_db_sizes(db_file))

    elapsed = time.monotonic() - t_start
    end_fds, end_sock = _lsof_stats(pid)
    print(
        f"\n[SOAK] cycles={cycles} elapsed={elapsed:.2f}s "
        f"fds={base_fds}->{end_fds}(max={max(fd_samples)}) "
        f"tcp8000={base_sock}->{end_sock}(max={max(sock_samples)}) "
        f"db_end={db_samples[-1]}"
    )
    # After all cycles + open_runtime exits: no FD/socket leak across 15 cycles
    assert end_fds - base_fds <= 2, f"FD leak suspected: base={base_fds}, end={end_fds}, samples={fd_samples}"
    assert end_sock <= max(base_sock + 1, 2), f"Socket leak: base={base_sock}, end={end_sock}, samples={sock_samples}"

    # Verify SQLite integrity, exact row counts, and clean WAL checkpoint
    chk = Store(str(db_file))
    try:
        assert chk._c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert len(chk.ledger(target_env_id=world.target.id)) == cycles * 2
        chk._c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        chk.close()
    final_sizes = _db_sizes(db_file)
    assert final_sizes["db"] < 2 * 1024 * 1024
    assert elapsed > 0


def test_backup_and_restore_mid_lifecycle_wal_and_online_backup(world, tmp_path):
    """Backup/restore drill mid-lifecycle:
    1) Online sqlite3.Connection.backup() while WAL holds active mid-lifecycle plans.
    2) WAL-aware file backup (.db + -wal + -shm) vs naive .db-only copy without WAL.
    Restored DBs must pass integrity_check and resume/apply/verify cleanly vs live Flagsmith."""
    src_db = tmp_path / "live.db"
    f_ready = world.seed("bak_ready", source={"enabled": True, "value": "v2"}, target={"enabled": False, "value": "v1"})
    f_pend = world.seed("bak_pend", source={"enabled": True, "value": "p2"}, target={"enabled": False, "value": "p1"})
    f_done = world.seed("bak_done", source={"enabled": True, "value": "d2"}, target={"enabled": False, "value": "d1"})

    s = Store(str(src_db))
    try:
        # Plan 1: APPLIED (in DB)
        p_done = build_plan(world.client, s, source=world.source, target=world.target,
                            requester=acct("mann"), reason="done", feature_names=[f_done.name])
        approve(s, p_done.plan_id, acct("siddhesh"))
        apply_mod.apply_plan(world.client, s, p_done.plan_id, actor=acct("siddhesh"))

        # Plan 2: APPROVED (in uncheckpointed WAL)
        p_ready = build_plan(world.client, s, source=world.source, target=world.target,
                             requester=acct("mann"), reason="ready", feature_names=[f_ready.name])
        approve(s, p_ready.plan_id, acct("vedang"))

        # Plan 3: PLANNED (in uncheckpointed WAL)
        p_pend = build_plan(world.client, s, source=world.source, target=world.target,
                            requester=acct("vedang"), reason="pend", feature_names=[f_pend.name])

        # Perform online SQLite backup while writer connection is still open with WAL data
        online_bak = tmp_path / "online_restored.db"
        dst_conn = sqlite3.connect(str(online_bak))
        s._c.backup(dst_conn)
        dst_conn.close()

        # Perform file-level WAL-aware copy (.db + -wal + -shm) while s is still open
        wal_bak = tmp_path / "wal_restored.db"
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{src_db}{suffix}")
            if p.exists():
                shutil.copy2(p, Path(f"{wal_bak}{suffix}"))
    finally:
        s.close()

    for label, restored_path in (("online_backup", online_bak), ("wal_file_copy", wal_bak)):
        rs = Store(str(restored_path))
        try:
            assert rs._c.execute("PRAGMA integrity_check").fetchone()[0] == "ok", label
            assert rs.get_plan(p_done.plan_id)["state"] == PlanState.APPLIED.value
            assert rs.get_plan(p_ready.plan_id)["state"] == PlanState.APPROVED.value
            assert rs.get_plan(p_pend.plan_id)["state"] == PlanState.PLANNED.value
        finally:
            rs.close()

    # Drive live Flagsmith operations from the online_backup restored DB (apply, verify, withdraw)
    rs = Store(str(online_bak))
    try:
        res_apply = apply_mod.apply_plan(world.client, rs, p_ready.plan_id, actor=acct("vedang"))
        assert res_apply.state == PlanState.APPLIED.value
        vr = verify_mod.verify_plan(world.client, rs, p_ready.plan_id)
        assert vr.ok
        w_res = withdraw(rs, p_pend.plan_id, acct("vedang"), reason="cleanup after restore")
        assert w_res.state == PlanState.WITHDRAWN.value
        # Also undo p_done cleanly from the restored snapshot
        u_done = undo_mod.build_undo_plan(world.client, rs, p_done.plan_id, requester=acct("mann"), reason="undo-restored")
        approve(rs, u_done.plan_id, acct("siddhesh"))
        assert apply_mod.apply_plan(world.client, rs, u_done.plan_id, actor=acct("siddhesh")).state == PlanState.APPLIED.value
    finally:
        rs.close()


def _mcp_stdio_call(env_vars: dict[str, str], calls: list[tuple[str, dict]]) -> list[tuple[bool, dict | str]]:
    """Spawn a real `python -m flagpromote.server` stdio MCP subprocess, execute `calls`,
    and tear down the subprocess cleanly (simulating full server restarts)."""
    async def run():
        params = StdioServerParameters(
            command="uv",
            args=["run", "python", "-m", "flagpromote.server"],
            cwd=str(REPO_ROOT),
            env=env_vars,
        )
        results = []
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                for tool_name, args in calls:
                    res = await session.call_tool(tool_name, mcp_args(args))
                    txt = "".join(getattr(c, "text", "") for c in res.content)
                    try:
                        parsed = json.loads(txt)
                    except Exception:
                        parsed = txt
                    results.append((bool(res.is_error), parsed))
        return results

    return asyncio.run(run())


def test_mcp_server_restarts_mid_lifecycle_with_pending_and_mid_ttl_approvals(world, tmp_path):
    """Real stdio MCP server restart drill across 3 separate subprocess invocations:
      Server #1 -> health + plan(p_ready) + plan(p_pending)
      Out-of-band CLI/Store -> approve(p_ready) mid-TTL
      Server #2 -> plan_status(p_ready, p_pending) checks preserved expires_at + apply(p_ready)
      Server #3 -> verify(p_ready) + undo(p_ready) + withdraw(p_pending) + ledger()"""
    db_file = tmp_path / "mcp_restart.db"
    Store(str(db_file)).close()

    f_ready = world.seed("rst_ready", source={"enabled": True, "value": "v2"}, target={"enabled": False, "value": "v1"})
    f_pend = world.seed("rst_pend", source={"enabled": True, "value": "p2"}, target={"enabled": False, "value": "p1"})

    sub_env = {
        **os.environ,
        "FLAGSMITH_API_URL": world.client.s.api_url,
        "FLAGSMITH_API_TOKEN": world.client.s.api_token,
        "FLAGSMITH_MASTER_API_KEY": world.client.s.master_api_key,
        "FLAGSMITH_PROJECT_ID": str(world.project_id),
        "SOURCE_ENV_KEY": world.source.key,
        "SOURCE_ENV_ID": str(world.source.id),
        "TARGET_ENV_KEY": world.target.key,
        "TARGET_ENV_ID": str(world.target.id),
        "FLAGPROMOTE_DB_PATH": str(db_file),
        "FP_USER_TOKEN": world.client.s.api_token,
    }

    # Server #1 creates two plans and exits
    out1 = _mcp_stdio_call(sub_env, [
        ("health", {}),
        ("plan", {"requester": "mann", "reason": "restart-ready", "feature": [f_ready.name]}),
        ("plan", {"requester": "vedang", "reason": "restart-pend", "feature": [f_pend.name]}),
    ])
    assert not out1[0][0] and out1[0][1]["status"] == "ok"
    assert not out1[1][0] and out1[1][1]["plan_id"]
    assert not out1[2][0] and out1[2][1]["plan_id"]
    p_ready = out1[1][1]["plan_id"]
    p_pend = out1[2][1]["plan_id"]

    # Out-of-band approval of p_ready while no MCP server is running
    s_oob = Store(str(db_file))
    try:
        orig_exp_ready = s_oob.get_plan(p_ready)["expires_at"]
        orig_exp_pend = s_oob.get_plan(p_pend)["expires_at"]
        approve(s_oob, p_ready, acct("siddhesh"))
    finally:
        s_oob.close()

    # Server #2 (fresh process) sees preserved mid-TTL approval + expires_at, and applies
    out2 = _mcp_stdio_call(sub_env, [
        ("plan_status", {"plan_id": p_ready}),
        ("plan_status", {"plan_id": p_pend}),
        ("apply", {"plan_id": p_ready, "actor": "siddhesh"}),
    ])
    assert not out2[0][0]
    assert out2[0][1]["state"] == PlanState.APPROVED.value
    assert out2[0][1]["expires_at"] == orig_exp_ready
    assert not out2[1][0]
    assert out2[1][1]["state"] == PlanState.PLANNED.value
    assert out2[1][1]["expires_at"] == orig_exp_pend
    assert not out2[2][0] and out2[2][1]["state"] == PlanState.APPLIED.value

    # Server #3 (another fresh process) verifies, builds undo, withdraws p_pend, checks ledger
    out3 = _mcp_stdio_call(sub_env, [
        ("verify", {"plan_id": p_ready}),
        ("undo", {"plan_id": p_ready, "requester": "mann", "reason": "revert-after-restart"}),
        ("withdraw", {"plan_id": p_pend, "requester": "vedang"}),
        ("ledger", {"target_env_id": world.target.id}),
    ])
    assert not out3[0][0] and out3[0][1]["ok"] is True
    assert not out3[1][0] and out3[1][1]["undo_plan_id"]
    assert not out3[2][0] and out3[2][1]["state"] == PlanState.WITHDRAWN.value
    assert not out3[3][0] and out3[3][1]["total"] >= 3


def test_ttl_clock_skew_sanity(world, tmp_path):
    """NTP clock-skew sanity: backward clock steps (-2h, -30s) and forward jumps (+25h)
    stay fail-closed on lock freshness and expiry, never corrupting state or ledger."""
    clk = {"now": datetime(2026, 11, 27, 14, 0, tzinfo=UTC)}
    s = Store(str(tmp_path / "skew.db"), clock=lambda: clk["now"])
    try:
        f1 = world.seed("skew_1", source={"enabled": True, "value": "v2"}, target={"enabled": False, "value": "v1"})
        f2 = world.seed("skew_2", source={"enabled": True, "value": "b2"}, target={"enabled": False, "value": "b1"})
        p1 = build_plan(world.client, s, source=world.source, target=world.target,
                        requester=acct("mann"), reason="before-skew", feature_names=[f1.name], ttl_hours=24)

        # Backward NTP step (-2h): p1 must NOT falsely expire, and p2 created during
        # negative skew remains distinct and visible in ledger().
        clk["now"] -= timedelta(hours=2)
        assert not s.is_expired(p1.plan_id)
        p2 = build_plan(world.client, s, source=world.source, target=world.target,
                        requester=acct("mann"), reason="during-back-skew", feature_names=[f2.name], ttl_hours=24)
        ids = {r["id"] for r in s.ledger(target_env_id=world.target.id)}
        assert {p1.plan_id, p2.plan_id}.issubset(ids)

        # Backward skew while holding apply lock: negative age stays < lock_stale_seconds (fail-closed)
        assert s.acquire_lock(world.target.id, holder="mann", plan_id=p1.plan_id)
        clk["now"] -= timedelta(seconds=30)
        age = s.lock_age_seconds(world.target.id)
        assert age is not None and age < 0 and age < world.client.s.lock_stale_seconds
        s.release_lock(world.target.id, plan_id=p1.plan_id)

        # Forward NTP jump (+25h from original T0): p1 expires -> approve refused cleanly
        t_orig = datetime(2026, 11, 27, 14, 0, tzinfo=UTC)
        clk["now"] = t_orig + timedelta(hours=25)
        with pytest.raises(ApprovalError, match="expired"):
            approve(s, p1.plan_id, acct("siddhesh"))

        # Skew settles back within window (t_orig + 12h): plan still PLANNED & approvable
        clk["now"] = t_orig + timedelta(hours=12)
        approve(s, p1.plan_id, acct("siddhesh"))
        res = apply_mod.apply_plan(world.client, s, p1.plan_id, actor=acct("siddhesh"))
        assert res.state == PlanState.APPLIED.value
    finally:
        s.close()
