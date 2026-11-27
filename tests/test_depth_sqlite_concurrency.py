"""T3(a): SQLite concurrency on one flagpromote.db shared by several processes (CLI
approvers, MCP server, apply), Flagsmith-free.

Root cause under test: store.py opened a bare `sqlite3.connect(db_path)` — no WAL, the
5 s default busy timeout, and a check-then-insert apply lock — so a write held longer
than 5 s by another process surfaced as `sqlite3.OperationalError: database is locked`,
and two racing applies could crash with IntegrityError instead of a clean "locked".
"""
import multiprocessing as mp
import os
import sqlite3
import sys
import time

import pytest

from flagpromote.store import Store


def _hold_write_lock(db, seconds, ready):
    c = sqlite3.connect(db, isolation_level=None)
    c.execute("BEGIN IMMEDIATE")
    c.execute("INSERT INTO journal (plan_id, status, at) VALUES ('holder', 'HOLD', 'x')")
    ready.set()
    time.sleep(seconds)
    c.execute("COMMIT")
    c.close()


def test_write_waits_for_a_long_writer_instead_of_failing(tmp_path):
    db = str(tmp_path / "busy.db")
    Store(db).close()
    ready = mp.Event()
    p = mp.Process(target=_hold_write_lock, args=(db, 6.5, ready))
    p.start()
    try:
        assert ready.wait(10)
        st = Store(db)
        try:
            st.add_journal("p1", "APPROVED", detail="must wait, not raise")   # raised 'database is locked'
            assert [j["status"] for j in st.journal("p1")] == ["APPROVED"]
        finally:
            st.close()
    finally:
        p.join(15)


def _churn(db, i, n, q):
    errs = []
    st = Store(db)
    for k in range(n):
        try:
            pid = st.create_plan(source_env_id=1, source_env_key="s", target_env_id=2,
                                 target_env_key="t", plan_hash="h", reason="r", requester=f"w{i}")
            st.add_item(pid, k, "f", "change", {}, {})
            st.record_approval(pid, "siddhesh", "APPROVED", bound_hash="h")
            st.set_state(pid, "APPROVED")
            if st.acquire_lock(2, holder=f"w{i}", plan_id=pid):
                st.add_journal(pid, "FLAG_APPLIED", feature_id=k, detail="f")
                st.release_lock(2)
            st.add_journal(pid, "APPLY_DONE")
        except Exception as e:  # noqa: BLE001 - we count every failure class
            errs.append(f"{type(e).__name__}: {e}")
    st.close()
    q.put(errs)


def test_multiprocess_apply_approve_stress_has_no_errors(tmp_path):
    db = str(tmp_path / "stress.db")
    Store(db).close()
    q = mp.Queue()
    procs = [mp.Process(target=_churn, args=(db, i, 150, q)) for i in range(10)]
    for p in procs:
        p.start()
    errs = []
    for _ in procs:
        errs += q.get(timeout=300)
    for p in procs:
        p.join(30)
    assert errs == [], f"{len(errs)} failures, e.g. {sorted(set(errs))[:3]}"
    st = Store(db)
    try:
        n = st._c.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
        assert n == 10 * 150
        assert st._c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        st.close()


class _RacingConn:
    """Proxy that lets a second process-equivalent grab the lock between this store's
    SELECT and INSERT (the TOCTOU window in a check-then-insert lock)."""
    def __init__(self, real, on_insert):
        self._real, self._on_insert, self._fired = real, on_insert, False

    def execute(self, sql, *a):
        if "INSERT" in sql and "locks" in sql and not self._fired:
            self._fired = True
            self._on_insert()
        return self._real.execute(sql, *a)

    def __getattr__(self, name):
        return getattr(self._real, name)


def test_racing_lock_acquire_returns_false_not_integrity_error(tmp_path):
    db = str(tmp_path / "lock.db")
    a, b = Store(db), Store(db)
    try:
        a._c = _RacingConn(a._c, lambda: b.acquire_lock(2, holder="b", plan_id="pb"))
        assert a.acquire_lock(2, holder="a", plan_id="pa") is False
        assert b.get_lock(2)["holder"] == "b"
    finally:
        a.close(); b.close()
