"""Exact-behaviour pins for the account-auth modules, written against the mutants that survived
the first `mutmut run`: precise refusal messages (users act on them), ledger/journal side
effects of approve/reject/withdraw, env-override paths in token storage, and the edge cases
of Flagsmith responses. All Flagsmith traffic is faked (respx or a stub client)."""
from __future__ import annotations

import json

import httpx
import pytest
import respx

from flagpromote import authz, identity
from flagpromote.approval import ApprovalError, approve, reject, withdraw
from flagpromote.client import FlagsmithError
from flagpromote.identity import EnvPermissions, Identity, IdentityError, NotLoggedIn
from flagpromote.store import Store

H = "0" * 64
REQ = Identity(11, "requester@x")
APV = Identity(22, "approver@x")
APV2 = Identity(33, "second@x")
LOGIN_API = "http://login.test/api/v1"


def _plan(store: Store, requester: Identity = REQ) -> str:
    return store.create_plan(source_env_id=1, source_env_key="s", target_env_id=2, target_env_key="t",
                             plan_hash=H, reason="r", requester=requester, expected_items=0)


# --------------------------------------------------------------------------- login


def _login_route(router, **kw):
    return router.post(f"{LOGIN_API}/auth/login/").mock(return_value=httpx.Response(**kw))


def test_login_posts_json_to_the_normalised_url_with_the_default_timeout(monkeypatch):
    seen = {}
    real = httpx.post

    def spy(url, **kw):
        seen.update(url=url, **kw)
        return real(url, **kw)
    monkeypatch.setattr(identity.httpx, "post", spy)
    with respx.mock as router:
        route = _login_route(router, status_code=200, json={"key": "abc123"})
        assert identity.login(LOGIN_API + "/", "a@x", "pw") == "abc123"
    assert route.called
    assert seen["url"] == f"{LOGIN_API}/auth/login/"
    assert seen["json"] == {"email": "a@x", "password": "pw"}
    assert seen["timeout"] == 20.0
    assert json.loads(route.calls.last.request.content) == {"email": "a@x", "password": "pw"}


def test_login_unreachable_message_names_the_url_and_error_type():
    with respx.mock as router:
        router.post(f"{LOGIN_API}/auth/login/").mock(side_effect=httpx.ConnectError("boom"))
        with pytest.raises(IdentityError) as ei:
            identity.login(LOGIN_API, "a@x", "pw")
    assert str(ei.value) == f"login failed: Flagsmith unreachable at {LOGIN_API} (ConnectError)"


@pytest.mark.parametrize("body", [{}, [], {"key": ""}, {"key": 123}, {"key": None}])
def test_login_without_a_usable_token_says_so_exactly(body):
    with respx.mock as router:
        _login_route(router, status_code=200, json=body)
        with pytest.raises(IdentityError) as ei:
            identity.login(LOGIN_API, "a@x", "pw")
    assert str(ei.value) == "login failed: Flagsmith returned no token"


def test_login_non_json_200_is_no_token():
    with respx.mock as router:
        _login_route(router, status_code=200, text="<html>")
        with pytest.raises(IdentityError, match="^login failed: Flagsmith returned no token$"):
            identity.login(LOGIN_API, "a@x", "pw")


def test_login_two_factor_message_exact():
    with respx.mock as router:
        _login_route(router, status_code=200, json={"ephemeral_token": "e"})
        with pytest.raises(IdentityError) as ei:
            identity.login(LOGIN_API, "a@x", "pw")
    assert str(ei.value) == ("this account uses two-factor login, which `fp login` does not support; "
                             "set FP_USER_TOKEN to a token instead")


def test_login_ephemeral_token_alongside_a_key_still_logs_in():
    with respx.mock as router:
        _login_route(router, status_code=200, json={"ephemeral_token": "e", "key": "k1"})
        assert identity.login(LOGIN_API, "a@x", "pw") == "k1"


# --------------------------------------------------------------------------- token storage


def test_credentials_path_uses_the_given_env_not_the_process_env(tmp_path, monkeypatch):
    monkeypatch.setenv("FP_CREDENTIALS_FILE", str(tmp_path / "process.json"))
    assert identity.credentials_path({"XDG_CONFIG_HOME": str(tmp_path / "x")}) == \
        tmp_path / "x" / "flagpromote" / "credentials.json"
    assert identity.credentials_path({"HOME": str(tmp_path / "h")}) == \
        tmp_path / "h" / ".config" / "flagpromote" / "credentials.json"


def test_save_load_clear_honour_an_explicit_env(tmp_path, monkeypatch):
    monkeypatch.setenv("FP_CREDENTIALS_FILE", str(tmp_path / "process.json"))
    env = {"FP_CREDENTIALS_FILE": str(tmp_path / "given.json")}
    p = identity.save_token("abc", email="a@x", api_url="http://h/api/v1/", env=env)
    assert p == tmp_path / "given.json" and not (tmp_path / "process.json").exists()
    assert json.loads(p.read_text()) == {"api_url": "http://h/api/v1", "email": "a@x", "token": "abc"}
    st = identity.load_token("http://h/api/v1", env=env)
    assert (st.token, st.source, st.email) == ("abc", str(p), "a@x")
    assert identity.load_token("http://h/api/v1/", env=env).token == "abc"
    assert identity.clear_token(env=env) is True and not p.exists()
    assert identity.clear_token(env=env) is False


def test_stored_login_without_api_url_is_accepted(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"token": "abc"}))
    st = identity.load_token("http://any/api/v1", env={"FP_CREDENTIALS_FILE": str(p)})
    assert (st.token, st.email) == ("abc", None)


def test_stored_login_with_trailing_slash_url_matches(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"token": "abc", "api_url": "http://h/api/v1/"}))
    assert identity.load_token("http://h/api/v1", env={"FP_CREDENTIALS_FILE": str(p)}).token == "abc"


def test_stored_login_for_another_flagsmith_is_refused_exactly(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"token": "abc", "api_url": "http://other/api/v1"}))
    with pytest.raises(IdentityError) as ei:
        identity.load_token("http://h/api/v1", env={"FP_CREDENTIALS_FILE": str(p)})
    assert str(ei.value) == (f"the stored login in {p} is for a different Flagsmith (http://other/api/v1); "
                             f"run `fp login` against http://h/api/v1")


def test_unreadable_credentials_message_names_the_error_type(tmp_path):
    p = tmp_path / "c.json"
    p.write_text("{not json")
    with pytest.raises(IdentityError) as ei:
        identity.load_token("http://h", env={"FP_CREDENTIALS_FILE": str(p)})
    assert str(ei.value) == (f"credentials file {p} is unreadable (JSONDecodeError); "
                             f"run `fp logout` then `fp login`")


def test_org_key_refusals_name_where_the_key_came_from(tmp_path):
    with pytest.raises(IdentityError) as ei:
        identity.load_token("http://h", env={"FP_USER_TOKEN": "ab.cd"})
    assert str(ei.value).startswith("FP_USER_TOKEN holds an organisation API key; ")
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"token": "ab.cd"}))
    with pytest.raises(IdentityError) as ei:
        identity.load_token("http://h", env={"FP_CREDENTIALS_FILE": str(p)})
    assert str(ei.value).startswith(f"{p} holds an organisation API key; ")


# --------------------------------------------------------------------------- /me and my-permissions


class _Stub:
    auth = "token"

    def __init__(self, me=None, perms=None):
        self._me, self._perms = me, perms

    def me(self):
        if isinstance(self._me, Exception):
            raise self._me
        return self._me

    def my_env_permissions(self, key):
        if isinstance(self._perms, Exception):
            raise self._perms
        return self._perms


def _err(status):
    return FlagsmithError(status, {}, "GET", "/x")


@pytest.mark.parametrize("status", [401, 403])
def test_rejected_token_is_not_logged_in(status):
    with pytest.raises(NotLoggedIn, match=f"HTTP {status}"):
        identity.resolve_identity(_Stub(me=_err(status)))


def test_me_404_is_an_unbound_credential_not_a_logout():
    with pytest.raises(IdentityError) as ei:
        identity.resolve_identity(_Stub(me=_err(404)))
    assert not isinstance(ei.value, NotLoggedIn) and "not bound to a person" in str(ei.value)


@pytest.mark.parametrize("body", [[], "x", None, {"id": 1, "email": ""}, {"id": True, "email": "a@x"},
                                  {"id": "1", "email": "a@x"}, {"id": 1}])
def test_malformed_me_response_is_refused_exactly(body):
    with pytest.raises(IdentityError) as ei:
        identity.resolve_identity(_Stub(me=body))
    assert str(ei.value) == "unexpected /auth/users/me/ response (no user id/email)"


@pytest.mark.parametrize("status", [403, 404])
def test_no_access_to_an_environment_is_no_permissions(status):
    p = identity.env_permissions(_Stub(perms=_err(status)), "k")
    assert p == EnvPermissions(admin=False, permissions=frozenset())
    assert p.admin is False


def test_other_permission_errors_propagate():
    with pytest.raises(FlagsmithError):
        identity.env_permissions(_Stub(perms=_err(500)), "k")


# --------------------------------------------------------------------------- authz gate


def test_gate_messages_for_non_account_callers_are_exact(store):
    pid = _plan(store)

    class NoAuth:
        pass
    with pytest.raises(authz.AuthzError) as ei:
        authz.approve_as(NoAuth(), store, pid, APV)
    assert str(ei.value) == ("organisation API keys cannot approve, reject or apply; "
                             "log in with a personal Flagsmith account (`fp login`)")
    with pytest.raises(authz.AuthzError) as ei:
        authz.approve_as(_Stub(), store, pid, "approver@x")
    assert str(ei.value) == "an authenticated Flagsmith account is required (`fp login`)"


def test_gate_self_approval_message_names_the_approve_command(store):
    pid = _plan(store)
    with pytest.raises(authz.AuthzError) as ei:
        authz.approve_as(_Stub(), store, pid, REQ)
    assert str(ei.value) == (f"separation of duties: the requester cannot approve their own plan {pid} "
                             f"(same Flagsmith account, user id 11); another account with approve "
                             f"permission on the target environment must run `fp approve {pid}`")


def test_gate_permission_message_names_the_action(store):
    pid = _plan(store)
    stub = _Stub(perms={"admin": False, "permissions": []})
    with pytest.raises(authz.AuthzError) as ei:
        authz.approve_as(stub, store, pid, APV)
    assert str(ei.value).startswith("approver@x (Flagsmith user id 22) lacks APPROVE_CHANGE_REQUEST on "
                                    "target environment t (env id 2), required to approve plan ")


def test_gate_passes_the_approval_reason_through(store):
    pid = _plan(store)
    stub = _Stub(perms={"admin": False, "permissions": ["APPROVE_CHANGE_REQUEST"]})
    authz.approve_as(stub, store, pid, APV, reason="looks right")
    assert store.binding_approval(pid)["reason"] == "looks right"


def _approved_with_items(store: Store, items: list[tuple[str, object, object]]) -> str:
    pid = _plan(store)
    for fid, (action, after, snap) in enumerate(items, start=1):
        store.add_item(pid, fid, f"f{fid}", action, before=[], after=after)
        if snap is not None:
            store.save_snapshot(pid, fid, snap)
    store.record_approval(pid, APV, "APPROVED", bound_hash=H)
    store.set_state(pid, "APPROVED")
    return pid


OVR = {"segment_overrides": [{"segment": {"id": 7}, "priority": 1}]}
UPDATE_ONLY = {"admin": False, "permissions": ["UPDATE_FEATURE_STATE"]}


def test_refused_items_do_not_need_segment_override_permission(store):
    pid = _approved_with_items(store, [("refused", OVR, None), ("change", {"environment_default": {}}, None)])
    authz.check_can_apply(_Stub(perms=UPDATE_ONLY), store, pid, APV2)


def test_items_after_a_refused_one_are_still_checked(store):
    pid = _approved_with_items(store, [("refused", {}, None), ("change", OVR, None)])
    with pytest.raises(authz.AuthzError) as ei:
        authz.check_can_apply(_Stub(perms=UPDATE_ONLY), store, pid, APV2)
    assert "required to apply (it writes segment overrides) plan" in str(ei.value)


def test_items_without_an_after_body_are_checked_by_snapshot_only(store):
    pid = _approved_with_items(store, [("change", None, None)])
    authz.check_can_apply(_Stub(perms=UPDATE_ONLY), store, pid, APV2)
    pid2 = _approved_with_items(store, [("change", None, OVR)])
    with pytest.raises(authz.AuthzError, match="MANAGE_SEGMENT_OVERRIDES"):
        authz.check_can_apply(_Stub(perms=UPDATE_ONLY), store, pid2, APV2)


def test_null_after_json_in_the_ledger_is_tolerated(store):
    pid = _approved_with_items(store, [("change", {}, None)])
    store._c.execute("UPDATE plan_items SET after_json=NULL WHERE plan_id=?", (pid,))
    authz.check_can_apply(_Stub(perms=UPDATE_ONLY), store, pid, APV2)


# --------------------------------------------------------------------------- core approval effects


def test_core_refuses_non_identities_naming_the_role_and_type(store):
    pid = _plan(store)
    for fn, role in ((approve, "approver"), (reject, "reviewer"), (withdraw, "requester")):
        with pytest.raises(ApprovalError) as ei:
            fn(store, pid, "someone", reason="x")
        assert str(ei.value) == f"the {role} must be an authenticated Flagsmith account (`fp login`), not str"


def test_unknown_plan_message_exact(store):
    with pytest.raises(ApprovalError) as ei:
        approve(store, "nope", APV)
    assert str(ei.value) == "plan nope not found; run `fp ledger` to list recent plan IDs"


def test_approve_records_binding_hash_journal_and_decision(store):
    pid = _plan(store)
    d = approve(store, pid, APV, reason="ok")
    assert (d.plan_id, d.state, d.actor, d.actor_id, d.bound_hash) == (pid, "APPROVED", "approver@x", 22, H)
    b = store.binding_approval(pid)
    assert (b["actor"], b["actor_id"], b["decision"], b["reason"], b["bound_hash"]) == \
        ("approver@x", 22, "APPROVED", "ok", H)
    assert store.get_plan(pid)["approved_hash"] == H
    j = store.journal(pid)[-1]
    assert (j["status"], j["detail"]) == ("APPROVED", "approved by approver@x (user 22)")


def test_reapprove_is_idempotent_and_reports_the_original_approver(store):
    pid = _plan(store)
    approve(store, pid, APV)
    d = approve(store, pid, APV2)
    assert (d.plan_id, d.state, d.actor, d.actor_id, d.bound_hash) == (pid, "APPROVED", "approver@x", 22, H)
    assert len(store.approvals(pid)) == 1


def test_decided_and_expired_plan_messages_exact(store):
    pid = _plan(store)
    reject(store, pid, APV, reason="no")
    with pytest.raises(ApprovalError) as ei:
        approve(store, pid, APV)
    assert str(ei.value) == (f"cannot approve plan {pid} in state REJECTED (decided plans are immutable); "
                             f"inspect with `fp status {pid}`")
    with pytest.raises(ApprovalError) as ei:
        reject(store, pid, APV, reason="again")
    assert str(ei.value) == f"cannot reject plan {pid} in state REJECTED; inspect with `fp status {pid}`"
    with pytest.raises(ApprovalError) as ei:
        withdraw(store, pid, REQ)
    assert str(ei.value) == (f"cannot withdraw plan {pid} in state REJECTED (only PLANNED plans can be "
                             f"withdrawn); inspect with `fp status {pid}`")
    pid2 = _plan(store)
    store._c.execute("UPDATE plans SET expires_at='2000-01-01T00:00:00+00:00' WHERE id=?", (pid2,))
    with pytest.raises(ApprovalError) as ei:
        approve(store, pid2, APV)
    assert str(ei.value) == f"plan {pid2} has expired; run `fp plan` again to refresh the hash"


def test_reject_records_reason_hash_journal_and_decision(store):
    pid = _plan(store)
    d = reject(store, pid, APV, reason="wrong flag")
    assert (d.plan_id, d.state, d.actor, d.actor_id) == (pid, "REJECTED", "approver@x", 22)
    a = store.approvals(pid)[-1]
    assert (a["actor_id"], a["decision"], a["reason"], a["bound_hash"]) == (22, "REJECTED", "wrong flag", H)
    j = store.journal(pid)[-1]
    assert (j["status"], j["detail"]) == ("REJECTED", "rejected by approver@x (user 22): wrong flag")


def test_reject_sod_message_names_the_reject_command_and_withdraw(store):
    pid = _plan(store)
    with pytest.raises(ApprovalError) as ei:
        reject(store, pid, REQ, reason="x")
    assert str(ei.value) == (f"separation of duties: the requester cannot reject their own plan {pid} "
                             f"(same Flagsmith account, user id 11); another account with approve "
                             f"permission on the target environment must run `fp reject {pid} --reason "
                             f"\"...\"`; to cancel your own plan run `fp withdraw {pid}`")


def test_withdraw_journal_and_decision(store):
    pid = _plan(store)
    d = withdraw(store, pid, REQ, reason="changed my mind")
    assert (d.plan_id, d.state, d.actor, d.actor_id) == (pid, "WITHDRAWN", "requester@x", 11)
    j = store.journal(pid)[-1]
    assert (j["status"], j["detail"]) == ("WITHDRAWN", "withdrawn by requester@x (user 11): changed my mind")
    pid2 = _plan(store)
    withdraw(store, pid2, REQ)
    assert store.journal(pid2)[-1]["detail"] == "withdrawn by requester@x (user 11): "


def test_withdraw_of_a_legacy_plan_is_noted(store):
    pid = _plan(store)
    store._c.execute("UPDATE plans SET requester_id=NULL, requester='mann' WHERE id=?", (pid,))
    withdraw(store, pid, APV2)
    assert store.journal(pid)[-1]["detail"] == "withdrawn by second@x (user 33) (pre-account-auth plan): "
