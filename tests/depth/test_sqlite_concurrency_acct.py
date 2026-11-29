"""T3(a): Multi-process SQLite concurrency stress tests for Flag Promote.

Simulates concurrent CLI and MCP processes contending on a single SQLite database:
  1. Concurrent Store() initialization + acquire_lock() race (8 processes)
  2. Concurrent approve() race on one PLANNED plan (8 processes)
  3. Concurrent approve() vs withdraw() race (4 + 4 processes)
  4. Concurrent apply_plan() race against an HTTP double (8 processes)
  5. Mixed concurrent writers + ledger readers (no SQLITE_BUSY tracebacks)
"""
from __future__ import annotations

import multiprocessing as mp
import sqlite3
import tempfile
from pathlib import Path

import pytest

from flagpromote import apply as apply_mod
from flagpromote.approval import ApprovalError, approve, withdraw
from flagpromote.models import FlagConfig, PlanState
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
_CTX = mp.get_context("spawn")


# ---------------------------------------------------------------------------
# Worker entry points (top-level for spawn pickling)
# ---------------------------------------------------------------------------

def _w_acquire_lock(db_path: str, env_id: int, wid: int, barrier, out_q) -> None:
    try:
        barrier.wait(timeout=15)
        s = Store(db_path)
        try:
            got = s.acquire_lock(env_id, holder=f"worker-{wid}", plan_id=f"plan-{wid}")
            out_q.put(("ok", wid, got))
        finally:
            s.close()
    except Exception as exc:
        out_q.put(("err", wid, f"{type(exc).__name__}: {exc}"))


def _w_approve(db_path: str, plan_id: str, approver: str, wid: int, barrier, out_q) -> None:
    try:
        barrier.wait(timeout=15)
        s = Store(db_path)
        try:
            d = approve(s, plan_id, acct(approver), reason="ok")
            out_q.put(("ok", wid, d.state))
        finally:
            s.close()
    except Exception as exc:
        out_q.put(("err", wid, f"{type(exc).__name__}: {exc}"))


def _w_approve_or_withdraw(
    db_path: str, plan_id: str, role: str, wid: int, barrier, out_q
) -> None:
    try:
        barrier.wait(timeout=15)
        s = Store(db_path)
        try:
            if role == "approve":
                d = approve(s, plan_id, acct("siddhesh"), reason="go")
                out_q.put(("ok", role, d.state))
            else:
                d = withdraw(s, plan_id, acct("mann"), reason="cancel")
                out_q.put(("ok", role, d.state))
        except ApprovalError as ae:
            out_q.put(("refused", role, str(ae)))
        finally:
            s.close()
    except Exception as exc:
        out_q.put(("err", role, f"{type(exc).__name__}: {exc}"))


class _FakeClient:
    """Minimal FlagsmithClient double recording writes in a multiprocess Value."""

    def __init__(self, patches_count, delay_s: float = 0.05):
        self._patches = patches_count
        self._delay_s = delay_s

    def list_segments(self):
        return []

    def get_flag(self, env_key: str, fid: int, name: str) -> FlagConfig:
        raw = self.get_flag_raw(env_key, fid)
        return FlagConfig.from_future(fid, name, raw)

    def get_flag_raw(self, env_key: str, fid: int) -> dict:
        if env_key == "src":
            return {"environment_default": {"enabled": True, "value": {"type": "string", "value": "new"}},
                    "segment_overrides": []}
        return {"environment_default": {"enabled": False, "value": {"type": "string", "value": "old"}},
                "segment_overrides": []}

    def patch_flag(self, env_key: str, fid: int, body: dict) -> dict:
        import time
        time.sleep(self._delay_s)
        with self._patches.get_lock():
            self._patches.value += 1
        return body


def _w_apply(db_path: str, plan_id: str, wid: int, barrier, patches_count, out_q) -> None:
    try:
        barrier.wait(timeout=15)
        s = Store(db_path)
        client = _FakeClient(patches_count)
        try:
            res = apply_mod.apply_plan(client, s, plan_id, actor=acct(f"actor-{wid}"))
            out_q.put(("ok", wid, res.state, res.idempotent, list(res.applied)))
        except apply_mod.ApplyError as ae:
            out_q.put(("refused", wid, str(ae)))
        finally:
            s.close()
    except Exception as exc:
        out_q.put(("err", wid, f"{type(exc).__name__}: {exc}"))


def _w_rw_mix(db_path: str, wid: int, barrier, out_q) -> None:
    try:
        barrier.wait(timeout=15)
        s = Store(db_path)
        try:
            if wid % 2 == 0:
                for i in range(15):
                    pid = s.create_plan(
                        source_env_id=1, source_env_key="src",
                        target_env_id=2, target_env_key="tgt",
                        plan_hash=f"h-{wid}-{i}", reason="mix", requester=acct("mann"),
                    )
                    s.add_journal(pid, "PLANNED", detail=f"w{wid}-{i}")
            else:
                for _ in range(25):
                    _ = s.ledger(target_env_id=2)
            out_q.put(("ok", wid))
        finally:
            s.close()
    except Exception as exc:
        out_q.put(("err", wid, f"{type(exc).__name__}: {exc}"))


def _run_workers(fn, args_list):
    q = _CTX.Queue()
    procs = [_CTX.Process(target=fn, args=(*a, q)) for a in args_list]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=30)
        assert p.exitcode == 0, f"worker exited with {p.exitcode}"
    results = []
    while not q.empty():
        results.append(q.get_nowait())
    return results


# ---------------------------------------------------------------------------
# Stress tests
# ---------------------------------------------------------------------------

def test_multiprocess_acquire_lock_single_winner(tmp_path):
    db = str(tmp_path / "lock_race.db")
    # Run multiple rounds to hit the race window reliably
    for round_idx in range(4):
        n = 8
        barrier = _CTX.Barrier(n)
        res = _run_workers(
            _w_acquire_lock,
            [(db, 100 + round_idx, i, barrier) for i in range(n)],
        )
        errs = [r for r in res if r[0] == "err"]
        assert not errs, f"round {round_idx} unexpected errors: {errs}"
        winners = [r for r in res if r[0] == "ok" and r[2] is True]
        losers = [r for r in res if r[0] == "ok" and r[2] is False]
        assert len(winners) == 1, f"expected 1 winner, got {res}"
        assert len(losers) == n - 1


def test_multiprocess_approve_idempotent_single_row(tmp_path):
    db = str(tmp_path / "approve_race.db")
    s = Store(db)
    pid = s.create_plan(
        source_env_id=1, source_env_key="src",
        target_env_id=2, target_env_key="tgt",
        plan_hash="h1", reason="r", requester=acct("mann"),
    )
    s.close()

    n = 8
    barrier = _CTX.Barrier(n)
    res = _run_workers(_w_approve, [(db, pid, "siddhesh", i, barrier) for i in range(n)])
    errs = [r for r in res if r[0] == "err"]
    assert not errs, f"concurrent approve errors: {errs}"
    assert all(r[2] == PlanState.APPROVED.value for r in res)

    s2 = Store(db)
    try:
        apvs = [a for a in s2.approvals(pid) if a["decision"] == "APPROVED"]
        jr = [j for j in s2.journal(pid) if j["status"] == "APPROVED"]
        assert len(apvs) == 1, f"duplicate approval rows under race: {apvs}"
        assert len(jr) == 1, f"duplicate journal rows under race: {jr}"
    finally:
        s2.close()


def test_multiprocess_approve_vs_withdraw_exclusive(tmp_path):
    db = str(tmp_path / "apv_wd_race.db")
    for round_idx in range(5):
        s = Store(db)
        pid = s.create_plan(
            source_env_id=1, source_env_key="src",
            target_env_id=2, target_env_key="tgt",
            plan_hash=f"h-{round_idx}", reason="r", requester=acct("mann"),
        )
        s.close()

        n = 8
        barrier = _CTX.Barrier(n)
        roles = ["approve" if i < 4 else "withdraw" for i in range(n)]
        res = _run_workers(
            _w_approve_or_withdraw,
            [(db, pid, roles[i], i, barrier) for i in range(n)],
        )
        errs = [r for r in res if r[0] == "err"]
        assert not errs, f"round {round_idx} unexpected errors: {errs}"

        s2 = Store(db)
        try:
            plan = s2.get_plan(pid)
            state = plan["state"]
            assert state in (PlanState.APPROVED.value, PlanState.WITHDRAWN.value)
            apvs = s2.approvals(pid)
            jr = s2.journal(pid)
            if state == PlanState.WITHDRAWN.value:
                assert len(apvs) == 0, f"plan WITHDRAWN yet has approvals: {apvs}"
                assert [j["status"] for j in jr] == ["WITHDRAWN"]
            else:
                assert len(apvs) == 1, f"expected 1 approval row, got {apvs}"
                assert [j["status"] for j in jr] == ["APPROVED"]
        finally:
            s2.close()


def test_multiprocess_apply_single_execution_no_sqlite_busy(tmp_path):
    from flagpromote.hashing import plan_hash
    db = str(tmp_path / "apply_race.db")
    s = Store(db)
    desired = {"environment_default": {"enabled": True, "value": {"type": "string", "value": "new"}},
               "segment_overrides": []}
    snap = {"environment_default": {"enabled": False, "value": {"type": "string", "value": "old"}},
            "segment_overrides": []}
    ph = plan_hash([(FlagConfig.from_future(10, "flag_a", desired),
                     FlagConfig.from_future(10, "flag_a", snap))])
    pid = s.create_plan(
        source_env_id=1, source_env_key="src",
        target_env_id=2, target_env_key="tgt",
        plan_hash=ph, reason="ship", requester=acct("mann"), expected_items=1,
    )
    s.add_item(pid, 10, "flag_a", "change", before=[], after=desired)
    s.save_snapshot(pid, 10, snap)
    approve(s, pid, acct("siddhesh"))
    s.close()

    n = 8
    barrier = _CTX.Barrier(n)
    patches = _CTX.Value("i", 0)
    res = _run_workers(_w_apply, [(db, pid, i, barrier, patches) for i in range(n)])
    errs = [r for r in res if r[0] == "err"]
    assert not errs, f"concurrent apply unexpected errors: {errs}"
    non_idem_applied = [r for r in res if r[0] == "ok" and r[2] == "APPLIED" and not r[3]]
    refused_lock = [r for r in res if r[0] == "refused" and "locked by apply of plan" in r[2]]
    assert len(non_idem_applied) == 1, f"expected 1 winner apply, got {res}"
    assert len(refused_lock) + len([r for r in res if r[0] == "ok" and r[3]]) == n - 1
    assert patches.value == 1, f"PATCH executed {patches.value} times instead of 1"


def test_multiprocess_readers_and_writers_wal_mix(tmp_path):
    db = str(tmp_path / "mix.db")
    n = 8
    barrier = _CTX.Barrier(n)
    res = _run_workers(_w_rw_mix, [(db, i, barrier) for i in range(n)])
    errs = [r for r in res if r[0] == "err"]
    assert not errs, f"concurrent r/w mix failed: {errs}"
    s = Store(db)
    try:
        rows = s.ledger(target_env_id=2)
        assert len(rows) == 4 * 15
    finally:
        s.close()
