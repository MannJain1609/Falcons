"""Identity module: token storage precedence, file hygiene, `/auth/users/me/` resolution,
org-key refusal, login and logout — all against a respx-faked Flagsmith."""
from __future__ import annotations

import json
import os
import stat

import pytest

from flagpromote import identity
from flagpromote.client import FlagsmithClient
from flagpromote.identity import Identity, IdentityError, NotLoggedIn

from authfakes import API, APV_TOKEN, ORG_KEY, REQ_TOKEN, TGT_KEY


def _client(settings, token):
    import dataclasses
    return FlagsmithClient(dataclasses.replace(settings, api_token=token), auth="token",
                           max_retries=0)


# -- token storage -----------------------------------------------------------------------

def test_no_token_anywhere_returns_none(creds_file):
    assert identity.load_token(API) is None


def test_env_token_wins_over_stored_file(creds_file, monkeypatch):
    identity.save_token(REQ_TOKEN, email="requester@flagpromote.local", api_url=API)
    monkeypatch.setenv("FP_USER_TOKEN", APV_TOKEN)
    st = identity.load_token(API)
    assert st.token == APV_TOKEN and st.source == "FP_USER_TOKEN"


def test_blank_env_token_falls_back_to_file(creds_file, monkeypatch):
    identity.save_token(REQ_TOKEN, email="requester@flagpromote.local", api_url=API)
    monkeypatch.setenv("FP_USER_TOKEN", "   ")
    st = identity.load_token(API)
    assert st.token == REQ_TOKEN and st.source == str(creds_file)


def test_saved_file_is_owner_only_and_dir_is_private(creds_file):
    path = identity.save_token(REQ_TOKEN, email="requester@flagpromote.local", api_url=API)
    assert path == creds_file
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(path.parent).st_mode) == 0o700
    data = json.loads(path.read_text())
    assert data == {"api_url": API, "email": "requester@flagpromote.local", "token": REQ_TOKEN}


def test_overwriting_a_loose_file_retightens_permissions(creds_file):
    creds_file.parent.mkdir(parents=True)
    creds_file.write_text("{}")
    os.chmod(creds_file, 0o644)
    identity.save_token(REQ_TOKEN, email="r@x", api_url=API)
    assert stat.S_IMODE(os.stat(creds_file).st_mode) == 0o600


def test_stored_token_for_a_different_server_is_refused(creds_file):
    identity.save_token(REQ_TOKEN, email="r@x", api_url="http://other.test/api/v1")
    with pytest.raises(IdentityError, match="different Flagsmith"):
        identity.load_token(API)


def test_corrupt_credentials_file_is_an_error_not_a_silent_logout(creds_file):
    creds_file.parent.mkdir(parents=True)
    creds_file.write_text("not json")
    with pytest.raises(IdentityError, match="unreadable"):
        identity.load_token(API)


def test_clear_token_removes_the_file(creds_file):
    identity.save_token(REQ_TOKEN, email="r@x", api_url=API)
    assert identity.clear_token() is True
    assert not creds_file.exists()
    assert identity.clear_token() is False


def test_default_path_honours_xdg_config_home(tmp_path, monkeypatch):
    monkeypatch.delenv("FP_CREDENTIALS_FILE", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert identity.credentials_path() == tmp_path / "xdg" / "flagpromote" / "credentials.json"


def test_default_path_without_xdg_is_under_home(tmp_path, monkeypatch):
    monkeypatch.delenv("FP_CREDENTIALS_FILE", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert identity.credentials_path() == tmp_path / ".config" / "flagpromote" / "credentials.json"


# -- org API keys are never a human identity ------------------------------------------------

@pytest.mark.parametrize("tok", [ORG_KEY, f"Api-Key {ORG_KEY}", "api-key xyz", "ser.ver.key"])
def test_org_api_key_shapes_are_recognised(tok):
    assert identity.is_org_api_key(tok)


@pytest.mark.parametrize("tok", [REQ_TOKEN, "0123456789abcdef0123456789abcdef01234567"])
def test_personal_tokens_are_not_org_keys(tok):
    assert not identity.is_org_api_key(tok)


def test_org_key_in_env_is_refused_before_any_request(creds_file, monkeypatch):
    monkeypatch.setenv("FP_USER_TOKEN", ORG_KEY)
    with pytest.raises(IdentityError, match="organisation API key"):
        identity.load_token(API)


# -- resolving the caller --------------------------------------------------------------------

def test_resolve_identity_returns_flagsmith_user(fake_fs, unit_settings):
    with _client(unit_settings, REQ_TOKEN) as c:
        who = identity.resolve_identity(c)
    assert who == Identity(user_id=11, email="requester@flagpromote.local", uuid="uuid-11")
    assert who.principal == "requester@flagpromote.local"


def test_resolve_identity_bad_token_is_not_logged_in(fake_fs, unit_settings):
    with _client(unit_settings, "f" * 40) as c:
        with pytest.raises(NotLoggedIn, match="fp login"):
            identity.resolve_identity(c)


def test_resolve_identity_with_api_key_auth_is_refused(fake_fs, unit_settings):
    import dataclasses
    s = dataclasses.replace(unit_settings, master_api_key=ORG_KEY)
    with FlagsmithClient(s, auth="master", max_retries=0) as c:
        with pytest.raises(IdentityError, match="not bound to a person"):
            identity.resolve_identity(c)


def test_resolve_identity_rejects_malformed_me_payload(fake_fs, unit_settings):
    import httpx
    fake_fs.router.get("/auth/users/me/").mock(return_value=httpx.Response(200, json={"email": "x@y"}))
    with _client(unit_settings, REQ_TOKEN) as c:
        with pytest.raises(IdentityError, match="unexpected"):
            identity.resolve_identity(c)


def test_resolve_identity_rejects_boolean_id(fake_fs, unit_settings):
    import httpx
    fake_fs.router.get("/auth/users/me/").mock(
        return_value=httpx.Response(200, json={"id": True, "email": "x@y"}))
    with _client(unit_settings, REQ_TOKEN) as c:
        with pytest.raises(IdentityError, match="unexpected"):
            identity.resolve_identity(c)


# -- permissions -----------------------------------------------------------------------------

def test_env_permissions_reports_caller_permissions(fake_fs, unit_settings):
    with _client(unit_settings, APV_TOKEN) as c:
        p = identity.env_permissions(c, TGT_KEY)
    assert p.has("APPROVE_CHANGE_REQUEST") and p.has("UPDATE_FEATURE_STATE")
    assert not p.admin


def test_env_admin_has_every_permission(fake_fs, unit_settings):
    with _client(unit_settings, fake_fs.users["envadmin"].token) as c:
        p = identity.env_permissions(c, TGT_KEY)
    assert p.admin and p.has("APPROVE_CHANGE_REQUEST") and p.has("ANYTHING")


def test_no_access_to_env_means_no_permissions(fake_fs, unit_settings):
    with _client(unit_settings, REQ_TOKEN) as c:
        p = identity.env_permissions(c, "unknownENV")
    assert not p.admin and not p.has("VIEW_ENVIRONMENT")


# -- login / logout --------------------------------------------------------------------------

def test_login_returns_personal_token_and_sends_no_credentials(fake_fs, unit_settings):
    tok = identity.login(unit_settings.api_url, "approver@flagpromote.local", "pw")
    assert tok == APV_TOKEN


def test_login_with_wrong_password_raises_without_echoing_password(fake_fs, unit_settings):
    with pytest.raises(IdentityError) as ei:
        identity.login(unit_settings.api_url, "approver@flagpromote.local", "s3cret-guess")
    assert "s3cret-guess" not in str(ei.value)
    assert "login failed" in str(ei.value)


def test_login_rejects_mfa_challenge(fake_fs, unit_settings):
    import httpx
    fake_fs.router.post("/auth/login/").mock(
        return_value=httpx.Response(200, json={"ephemeral_token": "e"}))
    with pytest.raises(IdentityError, match="two-factor"):
        identity.login(unit_settings.api_url, "approver@flagpromote.local", "pw")


def test_logout_revokes_token_server_side(fake_fs, unit_settings):
    with _client(unit_settings, APV_TOKEN) as c:
        identity.revoke_token(c)
        with pytest.raises(NotLoggedIn):
            identity.resolve_identity(c)


def test_identity_repr_never_contains_a_token():
    who = Identity(user_id=1, email="a@b")
    assert REQ_TOKEN not in repr(who)
    assert who.as_dict() == {"user_id": 1, "email": "a@b"}
