"""SQLite persistence for plans, items, snapshots, approvals, journal and apply locks.

Time is injected via `clock` so TTL/expiry are testable. All state that must survive a
restart lives here (crash-resume reads the journal). This is Flag Promote's own ledger —
it does not depend on Flagsmith's audit log (empty on OSS, Phase 0).
"""
from __future__ import annotations

import contextlib
import json
import os
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .identity import Identity

UTC = timezone.utc


def _now() -> datetime:
    return datetime.now(UTC)


def _account(who: object, role: str) -> Identity:
    """Every actor the ledger records is a Flagsmith account; free-text names are refused."""
    if not isinstance(who, Identity):
        raise TypeError(f"the {role} must be a Flagsmith account (Identity), not {type(who).__name__}")
    return who


SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL DEFAULT 'promote',
    parent_plan_id TEXT,
    source_env_id INTEGER, source_env_key TEXT,
    target_env_id INTEGER, target_env_key TEXT,
    state TEXT NOT NULL,
    plan_hash TEXT NOT NULL,
    approved_hash TEXT,
    reason TEXT,
    requester TEXT NOT NULL,
    requester_id INTEGER,
    scope_tag TEXT,
    prune INTEGER NOT NULL DEFAULT 0,
    pipeline_seg_ids TEXT NOT NULL DEFAULT '[]',
    expected_items INTEGER,
    editors TEXT NOT NULL DEFAULT '[]',
    editor_ids TEXT NOT NULL DEFAULT '[]',
    applied_by TEXT,
    applied_by_id INTEGER,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    not_before TEXT
);
CREATE TABLE IF NOT EXISTS plan_items (
    plan_id TEXT NOT NULL,
    feature_id INTEGER NOT NULL,
    feature_name TEXT NOT NULL,
    action TEXT NOT NULL,
    before_json TEXT, after_json TEXT,
    refused_reason TEXT,
    PRIMARY KEY (plan_id, feature_id)
);
CREATE TABLE IF NOT EXISTS snapshots (
    plan_id TEXT NOT NULL,
    feature_id INTEGER NOT NULL,
    full_future_json TEXT NOT NULL,
    PRIMARY KEY (plan_id, feature_id)
);
CREATE TABLE IF NOT EXISTS approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    actor_id INTEGER,
    decision TEXT NOT NULL,
    reason TEXT,
    bound_hash TEXT,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL,
    feature_id INTEGER,
    status TEXT NOT NULL,
    detail TEXT,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS locks (
    target_env_id INTEGER PRIMARY KEY,
    holder TEXT NOT NULL,
    plan_id TEXT,
    heartbeat_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS aborts (
    plan_id TEXT PRIMARY KEY,
    requested_by TEXT,
    requested_by_id INTEGER,
    at TEXT NOT NULL
);
"""

_REQUIRED_PLAN_COLS = {"scope_tag", "prune", "pipeline_seg_ids", "expected_items", "not_before",
                       "requester_id", "editor_ids", "applied_by", "applied_by_id"}
_REQUIRED_APPROVAL_COLS = {"actor_id", "requested_by_id"}   # approvals + aborts


class Store:
    def __init__(self, db_path: str, clock: Callable[[], datetime] = _now):
        self.db_path = db_path
        self.clock = clock
        self._tx_depth = 0
        self._c = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
        self._restrict_permissions()
        self._c.row_factory = sqlite3.Row
        self._init_db()

    def _restrict_permissions(self) -> None:
        """The ledger holds faithful (unmasked) values: keep the file owner-only (0600)."""
        if self.db_path == ":memory:" or not os.path.exists(self.db_path):
            return
        try:
            os.chmod(self.db_path, 0o600)
        except OSError:
            pass

    def _init_db(self) -> None:
        self._c.execute("PRAGMA busy_timeout=30000")
        for attempt in range(20):
            try:
                if self.db_path != ":memory:":
                    mode = self._c.execute("PRAGMA journal_mode").fetchone()[0]
                    if str(mode).lower() != "wal":
                        self._c.execute("PRAGMA journal_mode=WAL")
                    self._c.execute("PRAGMA synchronous=NORMAL")
                cols = {r["name"] for r in self._c.execute("PRAGMA table_info(plans)")}
                acols = {r["name"] for r in self._c.execute("PRAGMA table_info(approvals)")}
                acols |= {r["name"] for r in self._c.execute("PRAGMA table_info(aborts)")}
                tables = {
                    r["name"]
                    for r in self._c.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
                needed_tables = {"plans", "plan_items", "snapshots", "approvals", "journal", "locks", "aborts"}
                if (not needed_tables.issubset(tables) or not _REQUIRED_PLAN_COLS.issubset(cols)
                        or not _REQUIRED_APPROVAL_COLS.issubset(acols)):
                    with self.transaction():
                        for stmt in SCHEMA.strip().split(";"):
                            s = stmt.strip()
                            if s:
                                self._c.execute(s)
                        self._migrate()
                return
            except sqlite3.OperationalError as e:
                if "locked" in str(e).lower() and attempt < 19:
                    time.sleep(0.05 * (attempt + 1))
                    continue
                raise

    def _migrate(self) -> None:
        # additive, idempotent: bring older databases up to the current column set
        cols = {r["name"] for r in self._c.execute("PRAGMA table_info(plans)")}
        if "scope_tag" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN scope_tag TEXT")
        if "prune" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN prune INTEGER NOT NULL DEFAULT 0")
        if "pipeline_seg_ids" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN pipeline_seg_ids TEXT NOT NULL DEFAULT '[]'")
        if "expected_items" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN expected_items INTEGER")
        if "not_before" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN not_before TEXT")
        # Flagsmith-account identity (NULL on rows written before account auth)
        if "requester_id" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN requester_id INTEGER")
        if "editor_ids" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN editor_ids TEXT NOT NULL DEFAULT '[]'")
        if "applied_by" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN applied_by TEXT")
        if "applied_by_id" not in cols:
            self._c.execute("ALTER TABLE plans ADD COLUMN applied_by_id INTEGER")
        acols = {r["name"] for r in self._c.execute("PRAGMA table_info(approvals)")}
        if "actor_id" not in acols:
            self._c.execute("ALTER TABLE approvals ADD COLUMN actor_id INTEGER")
        bcols = {r["name"] for r in self._c.execute("PRAGMA table_info(aborts)")}
        if "requested_by_id" not in bcols:
            self._c.execute("ALTER TABLE aborts ADD COLUMN requested_by_id INTEGER")

    @contextlib.contextmanager
    def transaction(self):
        """Serialize writers across processes via BEGIN IMMEDIATE (re-entrant)."""
        if self._tx_depth > 0:
            yield
            return
        self._c.execute("BEGIN IMMEDIATE")
        self._tx_depth += 1
        try:
            yield
        except BaseException:
            self._tx_depth -= 1
            if self._c.in_transaction:
                self._c.execute("ROLLBACK")
            raise
        else:
            self._tx_depth -= 1
            if self._c.in_transaction:
                self._c.execute("COMMIT")

    def close(self) -> None:
        self._c.close()

    # -- plans -------------------------------------------------------------
    def create_plan(self, *, source_env_id: int, source_env_key: str,
                    target_env_id: int, target_env_key: str, plan_hash: str,
                    reason: str, requester: Identity, ttl_hours: int = 24,
                    kind: str = "promote", parent_plan_id: str | None = None,
                    scope_tag: str | None = None, prune: bool = False,
                    pipeline_seg_ids: list[int] | tuple[int, ...] = (),
                    expected_items: int | None = None,
                    not_before: str | None = None) -> str:
        who = _account(requester, "requester")
        pid = uuid.uuid4().hex[:12]
        now = self.clock()
        seg_json = json.dumps(sorted(set(int(x) for x in pipeline_seg_ids)))
        with self.transaction():
            self._c.execute(
                "INSERT INTO plans (id, kind, parent_plan_id, source_env_id, source_env_key, "
                "target_env_id, target_env_key, state, plan_hash, reason, requester, requester_id, "
                "scope_tag, prune, pipeline_seg_ids, expected_items, created_at, expires_at, not_before) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (pid, kind, parent_plan_id, source_env_id, source_env_key, target_env_id,
                 target_env_key, "PLANNED", plan_hash, reason, who.principal, who.user_id, scope_tag,
                 int(bool(prune)), seg_json, expected_items,
                 now.isoformat(), (now + timedelta(hours=ttl_hours)).isoformat(), not_before))
        return pid

    def get_plan(self, plan_id: str) -> dict[str, Any] | None:
        row = self._c.execute("SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()
        return dict(row) if row else None

    def set_state(self, plan_id: str, state: str) -> None:
        with self.transaction():
            self._c.execute("UPDATE plans SET state=? WHERE id=?", (state, plan_id))

    def set_approved_hash(self, plan_id: str, h: str) -> None:
        with self.transaction():
            self._c.execute("UPDATE plans SET approved_hash=? WHERE id=?", (h, plan_id))

    def add_editor(self, plan_id: str, actor: Identity) -> None:
        who = _account(actor, "editor")
        with self.transaction():
            p = self.get_plan(plan_id)
            editors = set(json.loads(p["editors"])) | {who.principal}
            ids = set(json.loads(p["editor_ids"] or "[]")) | {who.user_id}
            self._c.execute("UPDATE plans SET editors=?, editor_ids=? WHERE id=?",
                            (json.dumps(sorted(editors)), json.dumps(sorted(ids)), plan_id))

    def editors(self, plan_id: str) -> list[str]:
        p = self.get_plan(plan_id)
        return json.loads(p["editors"]) if p else []

    def editor_ids(self, plan_id: str) -> list[int]:
        p = self.get_plan(plan_id)
        return json.loads(p["editor_ids"] or "[]") if p else []

    def set_applied_by(self, plan_id: str, actor: Identity) -> None:
        who = _account(actor, "applier")
        with self.transaction():
            self._c.execute("UPDATE plans SET applied_by=?, applied_by_id=? WHERE id=?",
                            (who.principal, who.user_id, plan_id))

    def is_expired(self, plan_id: str) -> bool:
        p = self.get_plan(plan_id)
        if not p:
            return True
        return self.clock() > datetime.fromisoformat(p["expires_at"])

    def pending_plans_for_flag(self, target_env_id: int, feature_id: int,
                               exclude: str | None = None) -> list[str]:
        rows = self._c.execute(
            "SELECT p.id FROM plans p JOIN plan_items i ON p.id=i.plan_id "
            "WHERE p.target_env_id=? AND i.feature_id=? AND i.action!='refused' "
            "AND p.state IN ('PLANNED','APPROVED','APPLYING') AND p.id!=?",
            (target_env_id, feature_id, exclude or "")).fetchall()
        return [r["id"] for r in rows]

    def due_plans(self, *, target_env_id: int | None = None) -> list[dict[str, Any]]:
        """Scheduled-apply worklist: APPROVED plans that carry a `not_before` whose time
        has arrived and that have not yet expired. Timestamps are stored as UTC isoformat
        so lexical comparison matches chronological order. Oldest schedule first."""
        now = self.clock().isoformat()
        q = ("SELECT * FROM plans WHERE state='APPROVED' AND not_before IS NOT NULL "
             "AND not_before<=? AND expires_at>=?")
        args: list[Any] = [now, now]
        if target_env_id is not None:
            q += " AND target_env_id=?"; args.append(target_env_id)
        q += " ORDER BY not_before ASC"
        return [dict(r) for r in self._c.execute(q, args).fetchall()]

    # -- items / snapshots -------------------------------------------------
    def add_item(self, plan_id: str, feature_id: int, feature_name: str, action: str,
                 before: Any, after: Any, refused_reason: str | None = None) -> None:
        with self.transaction():
            self._c.execute(
                "INSERT OR REPLACE INTO plan_items (plan_id, feature_id, feature_name, action, "
                "before_json, after_json, refused_reason) VALUES (?,?,?,?,?,?,?)",
                (plan_id, feature_id, feature_name, action,
                 json.dumps(before), json.dumps(after), refused_reason))

    def items(self, plan_id: str) -> list[dict[str, Any]]:
        rows = self._c.execute("SELECT * FROM plan_items WHERE plan_id=?", (plan_id,)).fetchall()
        return [dict(r) for r in rows]

    def save_snapshot(self, plan_id: str, feature_id: int, full_future_json: dict) -> None:
        with self.transaction():
            self._c.execute(
                "INSERT OR REPLACE INTO snapshots (plan_id, feature_id, full_future_json) VALUES (?,?,?)",
                (plan_id, feature_id, json.dumps(full_future_json)))

    def snapshots(self, plan_id: str) -> dict[int, dict]:
        rows = self._c.execute("SELECT feature_id, full_future_json FROM snapshots WHERE plan_id=?",
                               (plan_id,)).fetchall()
        return {r["feature_id"]: json.loads(r["full_future_json"]) for r in rows}

    # -- approvals / journal ----------------------------------------------
    def record_approval(self, plan_id: str, actor: Identity, decision: str,
                        reason: str | None = None, bound_hash: str | None = None) -> None:
        who = _account(actor, "approver")
        with self.transaction():
            self._c.execute(
                "INSERT INTO approvals (plan_id, actor, actor_id, decision, reason, bound_hash, at) "
                "VALUES (?,?,?,?,?,?,?)",
                (plan_id, who.principal, who.user_id, decision, reason, bound_hash, self.clock().isoformat()))

    def approvals(self, plan_id: str) -> list[dict[str, Any]]:
        rows = self._c.execute("SELECT * FROM approvals WHERE plan_id=? ORDER BY id", (plan_id,)).fetchall()
        return [dict(r) for r in rows]

    def add_journal(self, plan_id: str, status: str, feature_id: int | None = None,
                    detail: str | None = None) -> None:
        with self.transaction():
            self._c.execute(
                "INSERT INTO journal (plan_id, feature_id, status, detail, at) VALUES (?,?,?,?,?)",
                (plan_id, feature_id, status, detail, self.clock().isoformat()))

    def journal(self, plan_id: str) -> list[dict[str, Any]]:
        rows = self._c.execute("SELECT * FROM journal WHERE plan_id=? ORDER BY id", (plan_id,)).fetchall()
        return [dict(r) for r in rows]

    # -- locks -------------------------------------------------------------
    def acquire_lock(self, target_env_id: int, holder: str, plan_id: str) -> bool:
        with self.transaction():
            cur = self._c.execute(
                "INSERT OR IGNORE INTO locks (target_env_id, holder, plan_id, heartbeat_at) "
                "VALUES (?,?,?,?)",
                (target_env_id, holder, plan_id, self.clock().isoformat()),
            )
            return cur.rowcount == 1

    def get_lock(self, target_env_id: int) -> dict[str, Any] | None:
        row = self._c.execute("SELECT * FROM locks WHERE target_env_id=?", (target_env_id,)).fetchone()
        return dict(row) if row else None

    def heartbeat_lock(self, target_env_id: int, plan_id: str) -> None:
        with self.transaction():
            self._c.execute(
                "UPDATE locks SET heartbeat_at=? WHERE target_env_id=? AND plan_id=?",
                (self.clock().isoformat(), target_env_id, plan_id),
            )

    def release_lock(self, target_env_id: int, *, plan_id: str | None = None) -> None:
        with self.transaction():
            if plan_id is not None:
                self._c.execute(
                    "DELETE FROM locks WHERE target_env_id=? AND plan_id=?",
                    (target_env_id, plan_id),
                )
            else:
                self._c.execute("DELETE FROM locks WHERE target_env_id=?", (target_env_id,))

    def lock_age_seconds(self, target_env_id: int) -> float | None:
        """Seconds since the held lock last heartbeat, or None if no lock is held (flow 27)."""
        lk = self.get_lock(target_env_id)
        if not lk:
            return None
        return (self.clock() - datetime.fromisoformat(lk["heartbeat_at"])).total_seconds()

    # -- cooperative abort (flow 32) --------------------------------------
    def request_abort(self, plan_id: str, requested_by: Identity) -> None:
        who = _account(requested_by, "abort requester")
        with self.transaction():
            self._c.execute("INSERT OR REPLACE INTO aborts (plan_id, requested_by, requested_by_id, at) "
                            "VALUES (?,?,?,?)",
                            (plan_id, who.principal, who.user_id, self.clock().isoformat()))

    def is_abort_requested(self, plan_id: str) -> bool:
        return self._c.execute("SELECT 1 FROM aborts WHERE plan_id=?", (plan_id,)).fetchone() is not None

    def clear_abort(self, plan_id: str) -> None:
        with self.transaction():
            self._c.execute("DELETE FROM aborts WHERE plan_id=?", (plan_id,))

    # -- ledger ------------------------------------------------------------
    def ledger(self, *, target_env_id: int | None = None, requester: str | None = None,
               actor: str | None = None, tag: str | None = None,
               since: str | None = None, until: str | None = None,
               user_id: int | None = None) -> list[dict[str, Any]]:
        """Queryable plan ledger (flow 21). Filter by target env, requester, actor
        (requester OR an approver on the plan), scope tag, and created-at date range.
        Each row is enriched with its binding approver, any voided-approval event, the
        linked undo plan id, and retry count — the audit fields a reviewer needs."""
        q = "SELECT * FROM plans WHERE 1=1"
        args: list[Any] = []
        if target_env_id is not None:
            q += " AND target_env_id=?"; args.append(target_env_id)
        if requester is not None:
            q += " AND requester=?"; args.append(requester)
        if tag is not None:
            q += " AND scope_tag=?"; args.append(tag)
        if since is not None:
            q += " AND created_at>=?"; args.append(since)
        if until is not None:
            q += " AND created_at<=?"; args.append(until)
        if actor is not None:
            q += (" AND (requester=? OR id IN "
                  "(SELECT plan_id FROM approvals WHERE actor=?))")
            args += [actor, actor]
        if user_id is not None:
            q += (" AND (requester_id=? OR id IN "
                  "(SELECT plan_id FROM approvals WHERE actor_id=?))")
            args += [user_id, user_id]
        q += " ORDER BY created_at DESC"
        rows = [dict(r) for r in self._c.execute(q, args).fetchall()]
        for r in rows:
            r["approver"], r["approver_id"] = self._binding_approver(r["id"])
            r["voided_approval"] = self._was_voided_after_approval(r["id"])
            r["undo_plan_id"] = self._undo_link(r["id"])
            r["retries"] = sum(1 for j in self.journal(r["id"]) if j["status"] == "FLAG_FAILED")
        return rows

    def _binding_approver(self, plan_id: str) -> tuple[str | None, int | None]:
        row = self._c.execute(
            "SELECT actor, actor_id FROM approvals WHERE plan_id=? AND decision='APPROVED' "
            "ORDER BY id DESC LIMIT 1", (plan_id,)).fetchone()
        return (row["actor"], row["actor_id"]) if row else (None, None)

    def binding_approval(self, plan_id: str) -> dict[str, Any] | None:
        """The APPROVED decision the plan's approved_hash is bound to (latest wins)."""
        row = self._c.execute(
            "SELECT * FROM approvals WHERE plan_id=? AND decision='APPROVED' "
            "ORDER BY id DESC LIMIT 1", (plan_id,)).fetchone()
        return dict(row) if row else None

    def _was_voided_after_approval(self, plan_id: str) -> bool:
        has_approval = self._c.execute(
            "SELECT 1 FROM approvals WHERE plan_id=? AND decision='APPROVED' LIMIT 1",
            (plan_id,)).fetchone() is not None
        voided = self._c.execute(
            "SELECT 1 FROM journal WHERE plan_id=? AND status='VOIDED' LIMIT 1",
            (plan_id,)).fetchone() is not None
        return has_approval and voided

    def _undo_link(self, plan_id: str) -> str | None:
        row = self._c.execute(
            "SELECT id FROM plans WHERE parent_plan_id=? ORDER BY created_at DESC LIMIT 1",
            (plan_id,)).fetchone()
        return row["id"] if row else None
