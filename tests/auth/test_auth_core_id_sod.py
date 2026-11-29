"""Core separation of duties is decided by Flagsmith user id alone.

There are no names: every principal is an `Identity`, two identities with the same user id
are the same person whatever email they show, and anything that is not an `Identity` is
refused outright."""
from __future__ import annotations

import pytest

from flagpromote.approval import ApprovalError, approve, reject, separation_violation, withdraw
from flagpromote.identity import Identity
from flagpromote.store import Store

H = "0" * 64
REQ = Identity(11, "requester@x")
APV = Identity(22, "approver@x")
ED = Identity(55, "editor@x")


def _plan(store: Store, requester: Identity = REQ) -> str:
    return store.create_plan(source_env_id=1, source_env_key="s", target_env_id=2,
                             target_env_key="t", plan_hash=H, reason="r",
                             requester=requester, expected_items=0)


def _legacy(store: Store) -> str:
    pid = _plan(store)
    store._c.execute("UPDATE plans SET requester_id=NULL, requester='mann' WHERE id=?", (pid,))
    return pid


def test_same_account_under_another_email_cannot_approve(store):
    pid = _plan(store)
    with pytest.raises(ApprovalError, match=r"separation of duties: the requester cannot approve.*user id 11"):
        approve(store, pid, Identity(11, "alias@elsewhere"))
    assert store.get_plan(pid)["state"] == "PLANNED"
    assert store.approvals(pid) == []


def test_editor_account_cannot_approve_even_renamed(store):
    pid = _plan(store)
    store.add_editor(pid, ED)
    with pytest.raises(ApprovalError, match="an editor of plan"):
        approve(store, pid, Identity(55, "renamed@x"))


def test_distinct_account_approves_and_id_is_recorded(store):
    pid = _plan(store)
    d = approve(store, pid, APV, reason="looks good")
    assert (d.state, d.actor, d.actor_id) == ("APPROVED", "approver@x", 22)
    a = store.approvals(pid)[0]
    assert a["actor"] == "approver@x" and a["actor_id"] == 22 and a["reason"] == "looks good"
    assert "user 22" in store.journal(pid)[-1]["detail"]


def test_same_email_different_account_is_a_different_person(store):
    pid = _plan(store)
    assert approve(store, pid, Identity(99, "requester@x")).state == "APPROVED"


def test_reapprove_is_idempotent_and_keeps_the_first_approver(store):
    pid = _plan(store)
    approve(store, pid, APV)
    again = approve(store, pid, Identity(77, "late@x"))
    assert (again.state, again.actor_id) == ("APPROVED", 22)
    assert len(store.approvals(pid)) == 1


@pytest.mark.parametrize("not_an_account", ["siddhesh", None, 22, {"user_id": 22}])
def test_non_identity_principals_are_refused(store, not_an_account):
    pid = _plan(store)
    for fn, kw in ((approve, {}), (reject, {"reason": "no"}), (withdraw, {})):
        with pytest.raises(ApprovalError, match="authenticated Flagsmith account"):
            fn(store, pid, not_an_account, **kw)
    assert store.get_plan(pid)["state"] == "PLANNED"


def test_reject_by_same_account_refused_with_withdraw_hint(store):
    pid = _plan(store)
    with pytest.raises(ApprovalError, match=r"cannot reject.*fp withdraw"):
        reject(store, pid, Identity(11, "alias@x"), reason="no")
    d = reject(store, pid, APV, reason="no")
    assert d.state == "REJECTED" and store.approvals(pid)[0]["actor_id"] == 22


def test_reject_requires_a_reason(store):
    pid = _plan(store)
    with pytest.raises(ApprovalError, match="requires a reason"):
        reject(store, pid, APV, reason="   ")


def test_withdraw_is_authorised_by_account_not_email(store):
    pid = _plan(store)
    with pytest.raises(ApprovalError, match=r"only the requester or an editor.*you are user id 22"):
        withdraw(store, pid, Identity(22, "requester@x"))      # right email, wrong account
    d = withdraw(store, pid, Identity(11, "new-email@x"))
    assert (d.state, d.actor_id) == ("WITHDRAWN", 11)


def test_editor_account_may_withdraw(store):
    pid = _plan(store)
    store.add_editor(pid, ED)
    assert withdraw(store, pid, ED).state == "WITHDRAWN"


def test_legacy_plan_cannot_be_decided_but_can_be_withdrawn_by_anyone(store):
    pid = _legacy(store)
    for fn, kw in ((approve, {}), (reject, {"reason": "x"})):
        with pytest.raises(ApprovalError, match="created before Flagsmith account auth"):
            fn(store, pid, APV, **kw)
    d = withdraw(store, pid, APV)
    assert d.state == "WITHDRAWN"
    assert "pre-account-auth" in store.journal(pid)[-1]["detail"]


def test_separation_violation_is_none_for_an_unrelated_account(store):
    pid = _plan(store)
    store.add_editor(pid, ED)
    plan = store.get_plan(pid)
    assert separation_violation(store, plan, APV, "approve") is None
    assert separation_violation(store, plan, REQ, "approve")
    assert separation_violation(store, plan, ED, "reject")
