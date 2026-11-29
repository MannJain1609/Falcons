"""Property tests: separation of duties depends on Flagsmith user ids and nothing else."""
from __future__ import annotations

import string

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from flagpromote.approval import ApprovalError, approve, separation_violation, withdraw
from flagpromote.identity import Identity, StoredToken, is_org_api_key, load_token
from flagpromote.store import Store

ids = st.integers(min_value=1, max_value=10**9)
emails = st.builds(lambda a, b: f"{a}@{b}.test",
                   st.text(string.ascii_letters + string.digits + "._+-\u200b\u00a0", min_size=1, max_size=12),
                   st.text(string.ascii_lowercase, min_size=1, max_size=8))
accounts = st.builds(Identity, ids, emails)
SETTINGS = settings(max_examples=150, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])


def _fresh(requester: Identity, editors: list[Identity]) -> tuple[Store, str]:
    s = Store(":memory:")
    pid = s.create_plan(source_env_id=1, source_env_key="s", target_env_id=2, target_env_key="t",
                        plan_hash="0" * 64, reason="r", requester=requester, expected_items=0)
    for e in editors:
        s.add_editor(pid, e)
    return s, pid


@SETTINGS
@given(requester=accounts, editors=st.lists(accounts, max_size=4), approver=accounts)
def test_approval_allowed_iff_approver_id_is_neither_requester_nor_editor(requester, editors, approver):
    s, pid = _fresh(requester, editors)
    try:
        forbidden = {requester.user_id} | {e.user_id for e in editors}
        if approver.user_id in forbidden:
            with pytest.raises(ApprovalError, match="separation of duties"):
                approve(s, pid, approver)
            assert s.get_plan(pid)["state"] == "PLANNED"
        else:
            d = approve(s, pid, approver)
            assert d.state == "APPROVED" and d.actor_id == approver.user_id
    finally:
        s.close()


@SETTINGS
@given(requester=accounts, other_email=emails)
def test_changing_the_email_never_lets_the_requester_through(requester, other_email):
    s, pid = _fresh(requester, [])
    try:
        assert separation_violation(s, s.get_plan(pid), Identity(requester.user_id, other_email), "approve")
    finally:
        s.close()


@SETTINGS
@given(requester=accounts, impostor=accounts)
def test_sharing_an_email_never_makes_two_accounts_one(requester, impostor):
    s, pid = _fresh(requester, [])
    try:
        same_person = impostor.user_id == requester.user_id
        twin = Identity(impostor.user_id, requester.email)
        assert (separation_violation(s, s.get_plan(pid), twin, "approve") is not None) == same_person
    finally:
        s.close()


@SETTINGS
@given(requester=accounts, editors=st.lists(accounts, max_size=3), caller=accounts)
def test_withdraw_allowed_iff_caller_is_requester_or_editor(requester, editors, caller):
    s, pid = _fresh(requester, editors)
    try:
        allowed = caller.user_id in {requester.user_id} | {e.user_id for e in editors}
        if allowed:
            assert withdraw(s, pid, caller).state == "WITHDRAWN"
        else:
            with pytest.raises(ApprovalError, match="only the requester or an editor"):
                withdraw(s, pid, caller)
    finally:
        s.close()


@SETTINGS
@given(st.text(string.hexdigits, min_size=40, max_size=40))
def test_personal_hex_tokens_are_never_mistaken_for_org_keys(tok):
    assert not is_org_api_key(tok)


@SETTINGS
@given(prefix=st.text(string.ascii_letters + string.digits, min_size=1, max_size=10),
       secret=st.text(string.ascii_letters + string.digits, min_size=1, max_size=40))
def test_prefix_dot_secret_keys_are_always_refused(prefix, secret, monkeypatch):
    key = f"{prefix}.{secret}"
    assert is_org_api_key(key) and is_org_api_key(f"Api-Key {key}")
    with pytest.raises(Exception, match="organisation API key"):
        load_token("http://x/api/v1", env={"FP_USER_TOKEN": key})


@SETTINGS
@given(tok=st.text(string.ascii_letters + string.digits, min_size=8, max_size=64))
def test_stored_token_repr_never_leaks_the_token(tok):
    st_ = StoredToken(token=tok, source="FP_USER_TOKEN", email="a@b")
    assert tok not in repr(st_) and tok not in str(st_)
