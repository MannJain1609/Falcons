"""Live multi-account tests against the real local Flagsmith (skipped when it is unreachable).

A session fixture provisions throwaway personal accounts and least-privilege groups with the
same code as `scripts/provision_accounts.py`, and deletes them afterwards:

  requester  source view+update            target VIEW only
  approver   source view                   target view + APPROVE_CHANGE_REQUEST + update
  agent      source view                   target view + update (no approve)
  outsider   source view                   target: no permissions at all

Every CLI step runs through the real `open_runtime` with that account's own FP_USER_TOKEN,
so identity comes from Flagsmith's /auth/users/me/ and permissions from my-permissions.
Seeding uses the `world` fixture (admin token), exactly like the rest of the live suite.
"""
from __future__ import annotations

import asyncio
import json
import sys
import uuid
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from flagpromote import cli, server
from flagpromote.client import FlagsmithClient
from flagpromote.store import Store

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import provision_accounts as pa  # noqa: E402

pytestmark = pytest.mark.usefixtures("_live")

ROLES = (
    pa.Role("requester", "requesters", (pa.VIEW_ENV, pa.UPDATE, pa.SEG), (pa.VIEW_ENV,)),
    pa.Role("approver", "approvers", (pa.VIEW_ENV,), (pa.VIEW_ENV, pa.APPROVE, pa.UPDATE, pa.SEG)),
    pa.Role("agent", "deployers", (pa.VIEW_ENV,), (pa.VIEW_ENV, pa.UPDATE, pa.SEG)),
    pa.Role("outsider", "outsiders", (pa.VIEW_ENV,), ()),
)


@pytest.fixture(scope="session")
def accounts(_live, base_settings, org_id, tmp_path_factory):
    suffix = uuid.uuid4().hex[:6]
    admin = pa.Admin(base_settings, org_id)
    out: dict = {}
    try:
        out = pa.provision(base_settings, admin, ROLES,
                           email_for=lambda r: f"fpt-{r}-{suffix}@flagpromote.local",
                           group_for=lambda role: f"fpt-{role.group}-{suffix}",
                           out_dir=tmp_path_factory.mktemp("accounts"))
        yield out
    finally:
        for a in out.values():
            # a test may have revoked the token (logout); log in again to delete the account
            tok, _ = pa.register_or_login(base_settings.api_url, a["email"], a["password"])
            pa.delete_self(base_settings.api_url, tok, a["password"])
            admin.delete_group(a["group_id"])
        admin.close()


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Invoke the real CLI as a given account (its own token, shared per-test ledger db)."""
    db = tmp_path / "ledger.db"
    monkeypatch.setenv("FLAGPROMOTE_DB_PATH", str(db))
    monkeypatch.setenv("FP_CREDENTIALS_FILE", str(tmp_path / "no-login.json"))
    monkeypatch.delenv("FP_APPLY_REQUIRES_APPROVER", raising=False)
    runner = CliRunner()

    def go(account: dict | str, *args: str, env: dict | None = None, input: str | None = None):
        tok = account if isinstance(account, str) else account["token"]
        return runner.invoke(cli.app, list(args), env={"FP_USER_TOKEN": tok, **(env or {})}, input=input)

    go.db = db
    return go


def _plan(run, world, account, *names: str) -> str:
    feats = [a for n in names for a in ("-f", world.ns(n))]
    r = run(account, "plan", "--reason", "live account test", *feats, "--json")
    assert r.exit_code == 2, r.output           # 2 = plan created with changes
    return json.loads(r.stdout)["plan_id"]


def _state(run, pid: str) -> str:
    s = Store(str(run.db))
    try:
        return s.get_plan(pid)["state"]
    finally:
        s.close()


def _seed_change(world, name: str = "flag"):
    return world.seed(name, source={"enabled": True, "value": "new"}, target={"enabled": False, "value": "old"})


def _target_value(world, fid: int):
    ed = world.client.get_flag_raw(world.target.key, fid)["environment_default"]
    return ed["enabled"], (ed.get("value") or {}).get("value")


# --------------------------------------------------------------------------- identity


def test_live_whoami_resolves_each_account_and_its_real_permissions(run, accounts, base_settings):
    for role, a in accounts.items():
        r = run(a, "whoami", "--json")
        assert r.exit_code == 0, r.output
        d = json.loads(r.stdout)
        assert (d["user_id"], d["email"]) == (a["user_id"], a["email"])
        assert d["token_source"] == "FP_USER_TOKEN"
        assert a["token"] not in r.output
    perms = {role: json.loads(run(a, "whoami", "--json").stdout)["environments"]["target"]
             for role, a in accounts.items()}
    assert perms["requester"]["can_approve"] is False and perms["requester"]["can_update"] is False
    assert perms["approver"]["can_approve"] is True and perms["approver"]["can_update"] is True
    assert perms["agent"]["can_approve"] is False and perms["agent"]["can_update"] is True
    assert perms["outsider"]["can_approve"] is False and perms["outsider"]["can_update"] is False


def test_live_org_api_key_is_refused_for_every_human_step(run, world, accounts, base_settings):
    key = base_settings.master_api_key
    if not key:
        pytest.skip("no FLAGSMITH_MASTER_API_KEY in .env")
    _seed_change(world)
    pid = _plan(run, world, accounts["requester"], "flag")
    for args in (["approve", pid], ["reject", pid, "--reason", "x"], ["apply", pid], ["plan", "--reason", "x"],
                 ["whoami"]):
        r = run(key, *args)
        assert r.exit_code == 1, (args, r.output)
        assert "organisation API key" in r.output and "fp login" in r.output, (args, r.output)
        assert key not in r.output
    # and at the gate itself, for a caller that builds an Api-Key client directly
    from flagpromote import authz
    from flagpromote.identity import Identity
    c = FlagsmithClient(base_settings, auth="master")
    s = Store(str(run.db))
    try:
        with pytest.raises(authz.AuthzError, match="organisation API keys cannot approve"):
            authz.approve_as(c, s, pid, Identity(accounts["approver"]["user_id"], accounts["approver"]["email"]))
    finally:
        s.close(); c.close()
    assert _state(run, pid) == "PLANNED"


def test_live_legacy_as_flag_cannot_impersonate(run, world, accounts):
    _seed_change(world)
    pid = _plan(run, world, accounts["requester"], "flag")
    r = run(accounts["requester"], "approve", pid, "--as", accounts["approver"]["email"])
    assert r.exit_code == 1 and "--as is no longer supported" in r.output
    assert _state(run, pid) == "PLANNED"


# --------------------------------------------------------------------------- approval rules


def test_live_self_approval_is_refused_by_account_id(run, world, accounts):
    _seed_change(world)
    req = accounts["requester"]
    pid = _plan(run, world, req, "flag")
    for args in (["approve", pid], ["reject", pid, "--reason", "nope"]):
        r = run(req, *args)
        assert r.exit_code == 1, r.output
        assert "separation of duties" in r.output and f"user id {req['user_id']}" in r.output
    assert _state(run, pid) == "PLANNED"


def test_live_self_approval_refused_even_for_a_requester_holding_approve(run, world, accounts):
    """The approver files their own plan: having APPROVE_CHANGE_REQUEST does not let them pass SoD."""
    _seed_change(world)
    apv = accounts["approver"]
    pid = _plan(run, world, apv, "flag")
    r = run(apv, "approve", pid)
    assert r.exit_code == 1 and "separation of duties" in r.output
    assert _state(run, pid) == "PLANNED"


def test_live_approver_without_permission_is_refused(run, world, accounts):
    _seed_change(world)
    pid = _plan(run, world, accounts["requester"], "flag")
    for role in ("agent", "outsider"):
        a = accounts[role]
        r = run(a, "approve", pid)
        assert r.exit_code == 1, r.output
        assert "lacks APPROVE_CHANGE_REQUEST" in r.output and f"user id {a['user_id']}" in r.output
        r = run(a, "reject", pid, "--reason", "x")
        assert r.exit_code == 1 and "lacks APPROVE_CHANGE_REQUEST" in r.output
    assert _state(run, pid) == "PLANNED"


def test_live_happy_path_three_distinct_accounts_and_ledger_records_ids(run, world, accounts):
    f = _seed_change(world)
    req, apv, agent = accounts["requester"], accounts["approver"], accounts["agent"]
    pid = _plan(run, world, req, "flag")

    r = run(apv, "approve", pid)
    assert r.exit_code == 0, r.output
    assert f"APPROVED by {apv['email']} (Flagsmith user id {apv['user_id']})" in r.stdout

    r = run(req, "apply", pid)                       # the requester cannot write prod
    assert r.exit_code == 1 and "lacks UPDATE_FEATURE_STATE" in r.output
    assert _target_value(world, f.id) == (False, "old")

    r = run(agent, "apply", pid)
    assert r.exit_code == 0, r.output
    assert _state(run, pid) == "APPLIED"
    assert _target_value(world, f.id) == (True, "new")

    s = Store(str(run.db))
    try:
        plan = s.get_plan(pid)
        assert (plan["requester_id"], plan["requester"]) == (req["user_id"], req["email"])
        assert (plan["applied_by_id"], plan["applied_by"]) == (agent["user_id"], agent["email"])
        row = next(x for x in s.ledger(user_id=req["user_id"]) if x["id"] == pid)
        assert (row["approver_id"], row["approver"]) == (apv["user_id"], apv["email"])
        assert s.binding_approval(pid)["actor_id"] == apv["user_id"]
    finally:
        s.close()

    led = run(req, "ledger", "--user-id", str(apv["user_id"]))
    assert led.exit_code == 0 and f"{req['email']}#{req['user_id']}" in led.stdout
    assert f"approver={apv['email']}#{apv['user_id']}" in led.stdout


def test_live_writes_with_segment_overrides_need_manage_segment_overrides(run, world, accounts, base_settings,
                                                                          org_id):
    """Flagsmith 403s a feature-state write carrying segment overrides without
    MANAGE_SEGMENT_OVERRIDES; the apply gate refuses before the first write instead."""
    seg = world.segment("beta", rules=[{"type": "ALL", "rules": [{"type": "ANY", "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "beta"}]}]}])
    f = world.seed("ovr", source={"enabled": True, "value": "new",
                                  "overrides": [{"segment": {"id": seg}, "priority": 1, "enabled": True,
                                                 "value": None}]},
                   target={"enabled": False, "value": "old"})
    req, apv, agent = accounts["requester"], accounts["approver"], accounts["agent"]
    pid = _plan(run, world, req, "ovr")
    assert run(apv, "approve", pid).exit_code == 0
    admin = pa.Admin(base_settings, org_id)
    try:
        admin.grant_env(base_settings.target_env_key, agent["group_id"], (pa.VIEW_ENV, pa.UPDATE))
        r = run(agent, "apply", pid)
        assert r.exit_code == 1 and "lacks MANAGE_SEGMENT_OVERRIDES" in r.output, r.output
        assert _state(run, pid) == "APPROVED" and _target_value(world, f.id) == (False, "old")
    finally:
        admin.grant_env(base_settings.target_env_key, agent["group_id"], ROLES[2].target_perms)
        admin.close()
    r = run(agent, "apply", pid)
    assert r.exit_code == 0, r.output
    assert _state(run, pid) == "APPLIED"


def test_live_apply_requires_approver_option(run, world, accounts):
    _seed_change(world)
    req, apv, agent = accounts["requester"], accounts["approver"], accounts["agent"]
    pid = _plan(run, world, req, "flag")
    assert run(apv, "approve", pid).exit_code == 0
    on = {"FP_APPLY_REQUIRES_APPROVER": "1"}
    r = run(agent, "apply", pid, env=on)
    assert r.exit_code == 1 and "only the approving account" in r.output
    assert _state(run, pid) == "APPROVED"
    r = run(apv, "apply", pid, env=on)
    assert r.exit_code == 0, r.output
    assert _state(run, pid) == "APPLIED"


def test_live_withdraw_only_by_the_requesting_account(run, world, accounts):
    _seed_change(world)
    req, apv = accounts["requester"], accounts["approver"]
    pid = _plan(run, world, req, "flag")
    r = run(apv, "withdraw", pid)
    assert r.exit_code == 1 and "only the requester or an editor" in r.output
    r = run(req, "withdraw", pid)
    assert r.exit_code == 0, r.output
    assert _state(run, pid) == "WITHDRAWN"


# --------------------------------------------------------------------------- Flagsmith itself


def test_live_requester_cannot_patch_prod_directly(world, accounts, base_settings):
    """The tool's gate is not the only control: Flagsmith refuses the requester's own token on
    prod — 404 on the `__future__` write path, 403 on the classic featurestates endpoint."""
    f = _seed_change(world)
    tgt = base_settings.target_env_key
    fs_id = next(x["id"] for x in world.client.api("GET", f"/environments/{tgt}/featurestates/?feature={f.id}")
                 ["results"])
    url = f"{base_settings.api_url}/environments/{tgt}/featurestates/{fs_id}/"
    seen = {}
    for role in ("requester", "outsider"):
        r = httpx.patch(url, json={"enabled": True}, timeout=10.0,
                        headers={"Authorization": f"Token {accounts[role]['token']}"})
        seen[role] = r.status_code
    assert seen["requester"] == 403, seen
    assert seen["outsider"] in (403, 404), seen
    # the __future__ write path Flag Promote itself uses hides the environment from a
    # view-only token (404), while an account with update permission gets through
    future = f"{base_settings.api_url.rsplit('/v1', 1)[0]}/__future__/environments/{tgt}/features/{f.id}/"
    same = {"environment_default": {"enabled": False, "value": {"type": "string", "value": "old"}}}
    r = httpx.patch(future, json=same, timeout=10.0,
                    headers={"Authorization": f"Token {accounts['requester']['token']}"})
    assert r.status_code == 404 and r.json().get("code") == "environment_not_found", r.text
    r = httpx.patch(future, json=same, timeout=10.0, headers={"Authorization": f"Token {accounts['agent']['token']}"})
    assert r.status_code == 200, r.text
    assert _target_value(world, f.id) == (False, "old")
    # the same token can write the source environment it is allowed to edit
    sfs = next(x["id"] for x in world.client.api(
        "GET", f"/environments/{base_settings.source_env_key}/featurestates/?feature={f.id}")["results"])
    r = httpx.patch(f"{base_settings.api_url}/environments/{base_settings.source_env_key}/featurestates/{sfs}/",
                    json={"enabled": False}, timeout=10.0,
                    headers={"Authorization": f"Token {accounts['requester']['token']}"})
    assert r.status_code == 200, r.text


# --------------------------------------------------------------------------- MCP


def _mcp(name, args=None):
    from mcp.client import Client

    async def go():
        async with Client(server.mcp) as c:
            r = await c.call_tool(name, args or {})
            return r.is_error, "".join(getattr(x, "text", "") for x in r.content)
    return asyncio.run(go())


def test_live_mcp_acts_as_its_own_account_and_cannot_approve(run, world, accounts, monkeypatch):
    f = _seed_change(world)
    req, apv, agent = accounts["requester"], accounts["approver"], accounts["agent"]
    monkeypatch.setenv("FP_USER_TOKEN", agent["token"])
    err, txt = _mcp("plan", {"reason": "agent plan", "features": [world.ns("flag")]})
    assert not err, txt
    d = json.loads(txt)
    assert d["acting_as"]["user_id"] == agent["user_id"]
    pid = d["plan_id"]
    assert _state(run, pid) == "PLANNED"

    async def list_tools():
        from mcp.client import Client
        async with Client(server.mcp) as c:
            return {t.name for t in (await c.list_tools()).tools}
    names = asyncio.run(list_tools())
    assert "approve" not in names and "reject" not in names

    assert run(apv, "approve", pid).exit_code == 0
    monkeypatch.setenv("FP_USER_TOKEN", req["token"])
    err, txt = _mcp("apply", {"plan_id": pid})
    assert err and "lacks UPDATE_FEATURE_STATE" in txt
    monkeypatch.setenv("FP_USER_TOKEN", agent["token"])
    err, txt = _mcp("apply", {"plan_id": pid})
    assert not err, txt
    assert _state(run, pid) == "APPLIED" and _target_value(world, f.id) == (True, "new")


# --------------------------------------------------------------------------- login / logout


def test_live_login_stores_owner_only_and_logout_revokes_server_side(run, accounts, base_settings, tmp_path,
                                                                     monkeypatch):
    a = accounts["outsider"]
    creds = tmp_path / "login" / "credentials.json"
    monkeypatch.setenv("FP_CREDENTIALS_FILE", str(creds))
    runner = CliRunner()
    r = runner.invoke(cli.app, ["login", "--email", a["email"], "--password-stdin"], input=a["password"] + "\n",
                      env={"FP_USER_TOKEN": ""})
    assert r.exit_code == 0, r.output
    assert a["password"] not in r.output and a["token"] not in r.output
    assert creds.stat().st_mode & 0o777 == 0o600
    token = json.loads(creds.read_text())["token"]
    r = runner.invoke(cli.app, ["whoami", "--json"], env={"FP_USER_TOKEN": ""})
    assert json.loads(r.stdout)["user_id"] == a["user_id"]

    r = runner.invoke(cli.app, ["logout"], env={"FP_USER_TOKEN": ""})
    assert r.exit_code == 0, r.output
    assert not creds.exists()
    me = httpx.get(f"{base_settings.api_url}/auth/users/me/", headers={"Authorization": f"Token {token}"})
    assert me.status_code == 401
    a["token"], _ = pa.register_or_login(base_settings.api_url, a["email"], a["password"])
