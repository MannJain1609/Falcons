"""CLI account auth end to end through the real `open_runtime` (respx-faked Flagsmith):
`fp login/whoami/logout`, the removed `--as`/`--requester`, and approve/reject/apply as the
logged-in account."""
from __future__ import annotations

import json
import os
import stat

import pytest
from typer.testing import CliRunner

from flagpromote import cli
from flagpromote.identity import Identity
from flagpromote.store import Store

from authfakes import (APV_TOKEN, ADMIN_TOKEN, ORG_KEY, REQ_TOKEN, SRC_ID, SRC_KEY, TGT_ID,
                       TGT_KEY, VIEWER_TOKEN)

runner = CliRunner()
REQ = Identity(11, "requester@flagpromote.local")
H = "0" * 64


def fp(*args: str, token: str | None = None, input: str | None = None):
    env = {"FP_USER_TOKEN": token} if token else {}
    return runner.invoke(cli.app, list(args), env=env, input=input)


def _store() -> Store:
    return Store(os.environ["FLAGPROMOTE_DB_PATH"])


def _plan(requester: Identity = REQ) -> str:
    s = _store()
    try:
        return s.create_plan(source_env_id=SRC_ID, source_env_key=SRC_KEY, target_env_id=TGT_ID,
                             target_env_key=TGT_KEY, plan_hash=H, reason="r", requester=requester,
                             expected_items=0)
    finally:
        s.close()


def _state(pid: str) -> str:
    s = _store()
    try:
        return s.get_plan(pid)["state"]
    finally:
        s.close()


# -- removed identity options ------------------------------------------------

LEGACY_AS = [
    ["approve", "p1", "--as", "siddhesh"],
    ["reject", "p1", "--as", "siddhesh", "--reason", "x"],
    ["withdraw", "p1", "--as", "mann"],
    ["apply", "p1", "--as", "siddhesh"],
    ["resume", "p1", "--as", "siddhesh"],
    ["abort", "p1", "--as", "siddhesh"],
    ["undo", "p1", "--as", "mann"],
    ["set-flag", "f", "--on", "--as", "mann"],
    ["run-due", "--as", "scheduler"],
    ["scheduler", "--once", "--as", "scheduler"],
    ["flag", "delete", "f", "--as", "mann", "--reason", "x"],
    ["flag", "recreate", "p1", "--as", "mann"],
    ["plan", "--as", "mann", "--reason", "x"],
    ["plan", "-r", "mann", "--reason", "x"],
    ["plan", "--requester", "mann", "--reason", "x"],
]


@pytest.mark.parametrize("argv", LEGACY_AS, ids=lambda a: " ".join(a[:2]))
def test_removed_identity_options_fail_with_a_pointer_to_fp_login(fake_env, argv):
    r = fp(*argv, token=APV_TOKEN)
    assert r.exit_code == 1, r.output
    assert "no longer supported" in r.output and "fp login" in r.output
    assert "me" not in fake_env.calls          # refused before contacting Flagsmith


@pytest.mark.parametrize("cmd", ["approve", "reject", "withdraw", "apply", "plan", "undo", "set-flag"])
def test_help_no_longer_advertises_as(fake_env, cmd):
    out = fp(cmd, "--help").output
    assert "--as" not in out and "--requester" not in out


# -- login / whoami / logout -------------------------------------------------

def test_login_stores_token_owner_only_and_never_prints_it(fake_env, creds_file):
    r = fp("login", "--email", "approver@flagpromote.local", "--password-stdin", input="pw\n")
    assert r.exit_code == 0, r.output
    assert "logged in as approver@flagpromote.local (Flagsmith user id 22)" in r.output
    assert APV_TOKEN not in r.output and "pw" not in r.output.replace("approver", "")
    assert stat.S_IMODE(creds_file.stat().st_mode) == 0o600
    assert stat.S_IMODE(creds_file.parent.stat().st_mode) == 0o700
    assert json.loads(creds_file.read_text())["token"] == APV_TOKEN


def test_login_with_wrong_password_fails_without_echoing_it(fake_env, creds_file):
    r = fp("login", "--email", "approver@flagpromote.local", "--password-stdin", input="hunter2\n")
    assert r.exit_code == 1
    assert "login failed" in r.output and "hunter2" not in r.output
    assert not creds_file.exists()


def test_login_prompts_for_password_hidden(fake_env, creds_file):
    r = fp("login", input="approver@flagpromote.local\npw\n")
    assert r.exit_code == 0, r.output
    assert "pw\n" not in r.output.split("password")[-1]


def test_whoami_after_login_shows_account_source_and_permissions(fake_env, creds_file):
    fp("login", "--email", "approver@flagpromote.local", "--password-stdin", input="pw\n")
    r = fp("whoami", "--json")
    assert r.exit_code == 0, r.output
    out = json.loads(r.stdout)
    assert (out["user_id"], out["email"]) == (22, "approver@flagpromote.local")
    assert out["token_source"] == str(creds_file)
    assert out["environments"]["target"]["can_approve"] is True
    assert out["environments"]["source"]["can_approve"] is False
    assert APV_TOKEN not in r.output


def test_whoami_with_env_token_names_the_env_var(fake_env):
    r = fp("whoami", token=VIEWER_TOKEN)
    assert r.exit_code == 0
    assert "viewer@flagpromote.local (Flagsmith user id 33) via FP_USER_TOKEN" in r.output
    assert VIEWER_TOKEN not in r.output


def test_env_token_wins_over_stored_login(fake_env):
    fp("login", "--email", "approver@flagpromote.local", "--password-stdin", input="pw\n")
    assert json.loads(fp("whoami", "--json", token=REQ_TOKEN).stdout)["user_id"] == 11


def test_not_logged_in_is_a_clear_error(fake_env):
    for argv in (["whoami"], ["approve", "p1"], ["ledger"]):
        r = fp(*argv)
        assert r.exit_code == 1
        assert "not logged in" in r.output and "fp login" in r.output


def test_org_api_key_is_refused_everywhere(fake_env):
    for argv in (["whoami"], ["approve", "p1"], ["status", "p1"], ["apply", "p1"]):
        r = fp(*argv, token=ORG_KEY)
        assert r.exit_code == 1
        assert "organisation API key" in r.output
        assert ORG_KEY not in r.output


def test_revoked_or_bogus_token_is_rejected(fake_env):
    r = fp("whoami", token="f" * 40)
    assert r.exit_code == 1 and "rejected the token" in r.output


def test_logout_revokes_on_flagsmith_and_removes_the_file(fake_env, creds_file):
    fp("login", "--email", "approver@flagpromote.local", "--password-stdin", input="pw\n")
    r = fp("logout")
    assert r.exit_code == 0 and "revoked" in r.output
    assert not creds_file.exists() and APV_TOKEN in fake_env.revoked
    assert fp("whoami").exit_code == 1


def test_logout_local_only_keeps_the_server_token(fake_env, creds_file):
    fp("login", "--email", "approver@flagpromote.local", "--password-stdin", input="pw\n")
    r = fp("logout", "--local-only")
    assert r.exit_code == 0 and not creds_file.exists()
    assert APV_TOKEN not in fake_env.revoked


def test_logout_when_not_logged_in(fake_env, creds_file):
    r = fp("logout")
    assert r.exit_code == 0 and "no stored login" in r.output


# -- governed verbs as the logged-in account ----------------------------------

def test_approve_as_a_distinct_permitted_account(fake_env):
    pid = _plan()
    r = fp("approve", pid, "--reason", "reviewed", token=APV_TOKEN)
    assert r.exit_code == 0, r.output
    assert "acting as approver@flagpromote.local (Flagsmith user id 22)" in r.output
    assert "APPROVED by approver@flagpromote.local (Flagsmith user id 22)" in r.output
    assert _state(pid) == "APPROVED"


def test_requester_cannot_approve_own_plan(fake_env):
    pid = _plan()
    r = fp("approve", pid, token=REQ_TOKEN)
    assert r.exit_code == 1 and "separation of duties" in r.output
    assert _state(pid) == "PLANNED"


def test_account_without_permission_cannot_approve_or_reject(fake_env):
    pid = _plan()
    for argv in (["approve", pid], ["reject", pid, "--reason", "no"]):
        r = fp(*argv, token=VIEWER_TOKEN)
        assert r.exit_code == 1 and "lacks APPROVE_CHANGE_REQUEST" in r.output
    assert _state(pid) == "PLANNED"


def test_reject_and_withdraw_as_accounts(fake_env):
    p1, p2 = _plan(), _plan()
    assert fp("reject", p1, "--reason", "not now", token=APV_TOKEN).exit_code == 0
    assert _state(p1) == "REJECTED"
    r = fp("withdraw", p2, token=APV_TOKEN)
    assert r.exit_code == 1 and "only the requester or an editor" in r.output
    assert fp("withdraw", p2, token=REQ_TOKEN).exit_code == 0
    assert _state(p2) == "WITHDRAWN"


def test_apply_refused_without_update_permission(fake_env):
    pid = _plan()
    fp("approve", pid, token=APV_TOKEN)
    r = fp("apply", pid, token=REQ_TOKEN)
    assert r.exit_code == 1 and "lacks UPDATE_FEATURE_STATE" in r.output
    assert _state(pid) == "APPROVED"


def test_apply_requires_approver_when_configured(fake_env, monkeypatch):
    monkeypatch.setenv("FP_APPLY_REQUIRES_APPROVER", "1")
    pid = _plan()
    fp("approve", pid, token=APV_TOKEN)
    r = fp("apply", pid, token=ADMIN_TOKEN)
    assert r.exit_code == 1 and "only the approving account" in r.output


def test_status_and_ledger_show_user_ids_and_filter_by_them(fake_env):
    pid, other = _plan(), _plan(Identity(44, "envadmin@flagpromote.local"))
    fp("approve", pid, token=APV_TOKEN)
    st = fp("status", pid, token=VIEWER_TOKEN).output
    assert "(user 11)" in st and "(user 22)" in st
    rows = json.loads(fp("ledger", "--user-id", "22", "--json", token=VIEWER_TOKEN).stdout)
    assert [r["id"] for r in rows] == [pid]
    assert rows[0]["requester_id"] == 11 and rows[0]["approver_id"] == 22
    assert [r["id"] for r in json.loads(fp("ledger", "--user-id", "44", "--json",
                                           token=VIEWER_TOKEN).stdout)] == [other]
