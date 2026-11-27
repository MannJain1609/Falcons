"""Flagsmith-free unit tests for approval.py (T2: kill surviving mutants).

Every approval rule was previously exercised only through live-Flagsmith tests, so the
fast suite gave approval.py zero mutation coverage. These tests create plan rows directly
in a Store and assert on the exact persisted side effects (state, approvals table, journal,
approved_hash) — not just on the returned Decision.
"""
from datetime import datetime, timedelta, timezone

import pytest

from flagpromote.approval import ApprovalError, Decision, approve, reject, withdraw
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")
T0 = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self, t=T0):
        self.t = t

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def st(tmp_path, clock):
    s = Store(str(tmp_path / "a.db"), clock=clock)
    yield s
    s.close()


def _plan(st, requester="mann", h="H" * 64, ttl=24):
    return st.create_plan(source_env_id=1, source_env_key="s", target_env_id=2,
                          target_env_key="t", plan_hash=h, reason="r", requester=requester,
                          ttl_hours=ttl)


# ---------------------------------------------------------------- approve
def test_approve_happy_path_persists_everything(st):
    pid = _plan(st)
    d = approve(st, pid, "siddhesh", approvers=APV, reason="lgtm")
    assert d == Decision(plan_id=pid, state="APPROVED", actor="siddhesh", bound_hash="H" * 64)
    p = st.get_plan(pid)
    assert p["state"] == "APPROVED"
    assert p["approved_hash"] == "H" * 64
    rows = st.approvals(pid)
    assert len(rows) == 1
    assert (rows[0]["actor"], rows[0]["decision"], rows[0]["reason"], rows[0]["bound_hash"]) == \
        ("siddhesh", "APPROVED", "lgtm", "H" * 64)
    j = st.journal(pid)
    assert [(e["status"], e["detail"]) for e in j] == [("APPROVED", "approved by siddhesh")]


def test_approve_twice_is_idempotent_and_reports_first_approver(st):
    pid = _plan(st)
    approve(st, pid, "siddhesh", approvers=APV)
    d2 = approve(st, pid, "vedang", approvers=APV)
    assert d2.state == "APPROVED"
    assert d2.actor == "siddhesh"           # the binding approver, not the second caller
    assert d2.bound_hash == "H" * 64
    assert len(st.approvals(pid)) == 1      # no second write
    assert len(st.journal(pid)) == 1


def test_idempotent_approve_ignores_rejected_rows_when_finding_prior(st):
    pid = _plan(st)
    st.record_approval(pid, "mann", "REJECTED", reason="x", bound_hash="h")  # odd history
    approve(st, pid, "siddhesh", approvers=APV)
    assert approve(st, pid, "vedang", approvers=APV).actor == "siddhesh"


@pytest.mark.parametrize("state", ["REJECTED", "WITHDRAWN", "VOIDED", "APPLYING", "APPLIED",
                                   "FAILED", "VERIFIED", "CONTRADICTED", "UNDONE"])
def test_approve_refused_in_every_non_planned_state(st, state):
    pid = _plan(st)
    st.set_state(pid, state)
    with pytest.raises(ApprovalError, match=f"cannot approve a plan in state {state}"):
        approve(st, pid, "siddhesh", approvers=APV)
    assert st.approvals(pid) == [] and st.journal(pid) == []
    assert st.get_plan(pid)["state"] == state


def test_approve_unknown_plan(st):
    with pytest.raises(ApprovalError, match="plan nope not found"):
        approve(st, "nope", "siddhesh", approvers=APV)


def test_approve_requester_refused_and_nothing_written(st):
    pid = _plan(st, requester="mann")
    with pytest.raises(ApprovalError, match="requester cannot approve their own plan"):
        approve(st, pid, "mann", approvers=APV)
    p = st.get_plan(pid)
    assert p["state"] == "PLANNED" and p["approved_hash"] is None and st.approvals(pid) == []


def test_approve_editor_refused(st):
    pid = _plan(st, requester="mann")
    st.add_editor(pid, "vedang")
    with pytest.raises(ApprovalError, match="an editor of the plan cannot approve it"):
        approve(st, pid, "vedang", approvers=APV)
    assert st.get_plan(pid)["state"] == "PLANNED"
    # a non-editor may still approve
    assert approve(st, pid, "siddhesh", approvers=APV).state == "APPROVED"


def test_approve_not_on_allowlist(st):
    pid = _plan(st)
    with pytest.raises(ApprovalError, match=r"'eve' is not on the approver allowlist"):
        approve(st, pid, "eve", approvers=APV)
    assert st.get_plan(pid)["state"] == "PLANNED"


def test_allowlist_checked_before_requester_rule(st):
    # requester not on the allowlist: the message must name the allowlist, not SoD
    pid = _plan(st, requester="eve")
    with pytest.raises(ApprovalError, match="allowlist"):
        approve(st, pid, "eve", approvers=APV)


def test_expired_plan_cannot_be_approved_boundary(st, clock):
    pid = _plan(st, ttl=24)
    clock.t = T0 + timedelta(hours=24)                 # exactly at expiry: still valid
    assert not st.is_expired(pid)
    clock.t = T0 + timedelta(hours=24, microseconds=1)  # one tick past: expired
    with pytest.raises(ApprovalError, match="expired"):
        approve(st, pid, "siddhesh", approvers=APV)
    assert st.get_plan(pid)["state"] == "PLANNED"


def test_expired_check_precedes_allowlist(st, clock):
    pid = _plan(st, ttl=1)
    clock.t = T0 + timedelta(hours=2)
    with pytest.raises(ApprovalError, match="expired"):
        approve(st, pid, "eve", approvers=APV)


def test_approve_binds_current_plan_hash_not_a_stale_one(st):
    pid = _plan(st, h="A" * 64)
    st._c.execute("UPDATE plans SET plan_hash=? WHERE id=?", ("B" * 64, pid)); st._c.commit()
    d = approve(st, pid, "siddhesh", approvers=APV)
    assert d.bound_hash == "B" * 64 and st.get_plan(pid)["approved_hash"] == "B" * 64


# ---------------------------------------------------------------- reject
def test_reject_happy_path(st):
    pid = _plan(st)
    d = reject(st, pid, "siddhesh", approvers=APV, reason="not now")
    assert d == Decision(plan_id=pid, state="REJECTED", actor="siddhesh", bound_hash=None)
    assert st.get_plan(pid)["state"] == "REJECTED"
    assert st.get_plan(pid)["approved_hash"] is None
    a = st.approvals(pid)
    assert [(r["actor"], r["decision"], r["reason"], r["bound_hash"]) for r in a] == \
        [("siddhesh", "REJECTED", "not now", "H" * 64)]
    assert [(e["status"], e["detail"]) for e in st.journal(pid)] == \
        [("REJECTED", "rejected by siddhesh: not now")]


@pytest.mark.parametrize("reason", [None, "", "   ", "\t\n"])
def test_reject_requires_non_blank_reason(st, reason):
    pid = _plan(st)
    with pytest.raises(ApprovalError, match="rejection requires a reason"):
        reject(st, pid, "siddhesh", approvers=APV, reason=reason)
    assert st.get_plan(pid)["state"] == "PLANNED"


def test_reject_not_on_allowlist(st):
    pid = _plan(st)
    with pytest.raises(ApprovalError, match="not on the approver allowlist"):
        reject(st, pid, "eve", approvers=APV, reason="x")


@pytest.mark.parametrize("who", ["mann", "vedang"])
def test_reject_by_requester_or_editor_refused_points_to_withdraw(st, who):
    pid = _plan(st, requester="mann")
    st.add_editor(pid, "vedang")
    with pytest.raises(ApprovalError, match="use `withdraw`"):
        reject(st, pid, who, approvers=APV, reason="x")
    assert st.get_plan(pid)["state"] == "PLANNED"


@pytest.mark.parametrize("state", ["APPROVED", "REJECTED", "WITHDRAWN", "APPLIED"])
def test_reject_only_from_planned(st, state):
    pid = _plan(st)
    st.set_state(pid, state)
    with pytest.raises(ApprovalError, match=f"cannot reject a plan in state {state}"):
        reject(st, pid, "siddhesh", approvers=APV, reason="x")


def test_reject_unknown_plan(st):
    with pytest.raises(ApprovalError, match="not found"):
        reject(st, "nope", "siddhesh", approvers=APV, reason="x")


# ---------------------------------------------------------------- withdraw
def test_withdraw_by_requester(st):
    pid = _plan(st, requester="mann")
    d = withdraw(st, pid, "mann", reason="changed my mind")
    assert d == Decision(plan_id=pid, state="WITHDRAWN", actor="mann")
    assert st.get_plan(pid)["state"] == "WITHDRAWN"
    assert st.approvals(pid) == []           # withdraw is not a review decision
    assert [(e["status"], e["detail"]) for e in st.journal(pid)] == \
        [("WITHDRAWN", "withdrawn by mann: changed my mind")]


def test_withdraw_without_reason_journals_empty_reason(st):
    pid = _plan(st, requester="mann")
    withdraw(st, pid, "mann")
    assert st.journal(pid)[0]["detail"] == "withdrawn by mann: "


def test_withdraw_by_editor_allowed(st):
    pid = _plan(st, requester="mann")
    st.add_editor(pid, "vedang")
    assert withdraw(st, pid, "vedang").state == "WITHDRAWN"


def test_withdraw_by_stranger_refused(st):
    pid = _plan(st, requester="mann")
    with pytest.raises(ApprovalError, match="only the requester or an editor may withdraw"):
        withdraw(st, pid, "siddhesh")
    assert st.get_plan(pid)["state"] == "PLANNED"


@pytest.mark.parametrize("state", ["APPROVED", "REJECTED", "VOIDED", "APPLIED"])
def test_withdraw_only_from_planned(st, state):
    pid = _plan(st, requester="mann")
    st.set_state(pid, state)
    with pytest.raises(ApprovalError, match=f"cannot withdraw a plan in state {state}"):
        withdraw(st, pid, "mann")


def test_withdraw_unknown_plan(st):
    with pytest.raises(ApprovalError, match="not found"):
        withdraw(st, "nope", "mann")
