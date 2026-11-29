"""Ledger schema migration (backward compatible) and Flagsmith user ids in the ledger."""
from __future__ import annotations

import sqlite3

import pytest

from flagpromote.identity import Identity
from flagpromote.store import Store

# The plans/approvals schema as shipped before account auth (main @ b14b156).
OLD_SCHEMA = """
CREATE TABLE plans (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'promote', parent_plan_id TEXT,
    source_env_id INTEGER, source_env_key TEXT, target_env_id INTEGER, target_env_key TEXT,
    state TEXT NOT NULL, plan_hash TEXT NOT NULL, approved_hash TEXT, reason TEXT,
    requester TEXT NOT NULL, scope_tag TEXT, prune INTEGER NOT NULL DEFAULT 0,
    pipeline_seg_ids TEXT NOT NULL DEFAULT '[]', expected_items INTEGER,
    editors TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
    not_before TEXT);
CREATE TABLE plan_items (plan_id TEXT NOT NULL, feature_id INTEGER NOT NULL,
    feature_name TEXT NOT NULL, action TEXT NOT NULL, before_json TEXT, after_json TEXT,
    refused_reason TEXT, PRIMARY KEY (plan_id, feature_id));
CREATE TABLE snapshots (plan_id TEXT NOT NULL, feature_id INTEGER NOT NULL,
    full_future_json TEXT NOT NULL, PRIMARY KEY (plan_id, feature_id));
CREATE TABLE approvals (id INTEGER PRIMARY KEY AUTOINCREMENT, plan_id TEXT NOT NULL,
    actor TEXT NOT NULL, decision TEXT NOT NULL, reason TEXT, bound_hash TEXT, at TEXT NOT NULL);
CREATE TABLE journal (id INTEGER PRIMARY KEY AUTOINCREMENT, plan_id TEXT NOT NULL,
    feature_id INTEGER, status TEXT NOT NULL, detail TEXT, at TEXT NOT NULL);
CREATE TABLE locks (target_env_id INTEGER PRIMARY KEY, holder TEXT NOT NULL, plan_id TEXT,
    heartbeat_at TEXT NOT NULL);
CREATE TABLE aborts (plan_id TEXT PRIMARY KEY, requested_by TEXT, at TEXT NOT NULL);
"""

REQ = Identity(user_id=11, email="requester@flagpromote.local")
APV = Identity(user_id=22, email="approver@flagpromote.local")


def _plan(s: Store, requester: Identity = REQ, **kw) -> str:
    return s.create_plan(source_env_id=1, source_env_key="src", target_env_id=2,
                         target_env_key="tgt", plan_hash="h" * 64, reason="r",
                         requester=requester, **kw)


def test_pre_auth_database_is_migrated_in_place_and_keeps_its_rows(tmp_path):
    db = str(tmp_path / "old.db")
    c = sqlite3.connect(db)
    c.executescript(OLD_SCHEMA)
    c.execute("INSERT INTO plans (id, state, plan_hash, requester, created_at, expires_at) "
              "VALUES ('legacy1', 'APPLIED', 'x', 'mann', '2026-11-01T00:00:00+00:00', "
              "'2026-11-02T00:00:00+00:00')")
    c.execute("INSERT INTO approvals (plan_id, actor, decision, at) "
              "VALUES ('legacy1', 'siddhesh', 'APPROVED', '2026-11-01T01:00:00+00:00')")
    c.commit(); c.close()

    s = Store(db)
    try:
        p = s.get_plan("legacy1")
        assert p["requester"] == "mann" and p["requester_id"] is None
        assert p["applied_by"] is None and p["applied_by_id"] is None
        assert s.editor_ids("legacy1") == []
        assert s.approvals("legacy1")[0]["actor_id"] is None
        row = s.ledger()[0]
        assert row["approver"] == "siddhesh" and row["approver_id"] is None
    finally:
        s.close()
    # reopening an already-migrated database is a no-op
    Store(db).close()


def test_fresh_database_has_identity_columns(store):
    cols = {r["name"] for r in store._c.execute("PRAGMA table_info(plans)")}
    assert {"requester_id", "editor_ids", "applied_by", "applied_by_id"} <= cols
    acols = {r["name"] for r in store._c.execute("PRAGMA table_info(approvals)")}
    assert "actor_id" in acols


def test_create_plan_records_requester_email_and_id(store):
    pid = _plan(store)
    p = store.get_plan(pid)
    assert p["requester"] == REQ.email and p["requester_id"] == 11


@pytest.mark.parametrize("not_an_account", ["mann", None, 11])
def test_store_refuses_non_identity_principals(store, not_an_account):
    with pytest.raises(TypeError, match="Identity"):
        _plan(store, requester=not_an_account)
    pid = _plan(store)
    for call in (lambda: store.add_editor(pid, not_an_account),
                 lambda: store.set_applied_by(pid, not_an_account),
                 lambda: store.record_approval(pid, not_an_account, "APPROVED"),
                 lambda: store.request_abort(pid, not_an_account)):
        with pytest.raises(TypeError, match="Identity"):
            call()


def test_approval_actor_id_and_ledger_ids(store):
    pid = _plan(store)
    store.record_approval(pid, APV, "APPROVED", bound_hash="h" * 64)
    store.set_applied_by(pid, APV)
    row = store.ledger()[0]
    assert row["requester"] == REQ.email and row["requester_id"] == 11
    assert row["approver"] == APV.email and row["approver_id"] == 22
    assert row["applied_by"] == APV.email and row["applied_by_id"] == 22
    assert store.binding_approval(pid)["actor_id"] == 22


def test_binding_approval_is_the_latest_approved_row(store):
    pid = _plan(store)
    assert store.binding_approval(pid) is None
    store.record_approval(pid, APV, "REJECTED", reason="no")
    assert store.binding_approval(pid) is None
    store.record_approval(pid, APV, "APPROVED")
    store.record_approval(pid, Identity(33, "c@x"), "APPROVED")
    assert store.binding_approval(pid)["actor_id"] == 33


def test_ledger_filter_by_user_id_matches_requester_or_approver(store):
    p1 = _plan(store)
    store.record_approval(p1, APV, "APPROVED")
    p2 = _plan(store, requester=APV)
    assert {r["id"] for r in store.ledger(user_id=11)} == {p1}
    assert {r["id"] for r in store.ledger(user_id=22)} == {p1, p2}
    assert store.ledger(user_id=77) == []


def test_editor_ids_are_recorded_once_each(store):
    pid = _plan(store)
    store.add_editor(pid, Identity(55, "editor@x"))
    store.add_editor(pid, Identity(55, "editor@x"))
    store.add_editor(pid, Identity(56, "other@x"))
    assert store.editor_ids(pid) == [55, 56]
    assert store.editors(pid) == ["editor@x", "other@x"]


def test_abort_records_who_by_id(store):
    pid = _plan(store)
    store.request_abort(pid, APV)
    row = store._c.execute("SELECT requested_by, requested_by_id FROM aborts WHERE plan_id=?", (pid,)).fetchone()
    assert (row["requested_by"], row["requested_by_id"]) == (APV.email, 22)
