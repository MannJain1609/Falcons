"""Provision the demo's Flagsmith accounts and least-privilege groups (run once, as the admin).

Creates (idempotently) three personal accounts in the organisation and one group each:

  requester@flagpromote.local  group fp-requesters  source: view + update   target: VIEW ONLY
  approver@flagpromote.local   group fp-approvers   source: view           target: view + APPROVE_CHANGE_REQUEST + update
  agent@flagpromote.local      group fp-deployers   source: view           target: view + update (never approve)

"update" is UPDATE_FEATURE_STATE + MANAGE_SEGMENT_OVERRIDES (Flagsmith 403s a write that
carries segment overrides without the latter).

All three groups get VIEW_PROJECT. The admin (admin@flagpromote.local, from setup_admin.py)
stays the only organisation admin and is NOT used for day-to-day flows.

Each account's credentials are written owner-only under the git-ignored secrets/accounts/:
  <role>.credentials.json   the `fp login` file format; point FP_CREDENTIALS_FILE at it
  <role>.password           for an interactive `fp login --email <role>@flagpromote.local`
Tokens and passwords are never printed.

The bootstrap admin token (FLAGSMITH_API_TOKEN in .env) is used only here, to manage the
organisation. Run:  uv run python scripts/provision_accounts.py
"""
from __future__ import annotations

import json
import os
import secrets
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from flagpromote.config import Settings  # noqa: E402
from flagpromote.identity import save_token  # noqa: E402

ACCOUNTS_DIR = REPO_ROOT / "secrets" / "accounts"
VIEW_ENV = "VIEW_ENVIRONMENT"
UPDATE = "UPDATE_FEATURE_STATE"
APPROVE = "APPROVE_CHANGE_REQUEST"
SEG = "MANAGE_SEGMENT_OVERRIDES"


@dataclass(frozen=True)
class Role:
    name: str
    group: str
    source_perms: tuple[str, ...]
    target_perms: tuple[str, ...]


DEMO_ROLES = (
    Role("requester", "fp-requesters", (VIEW_ENV, UPDATE, SEG), (VIEW_ENV,)),
    Role("approver", "fp-approvers", (VIEW_ENV,), (VIEW_ENV, APPROVE, UPDATE, SEG)),
    Role("agent", "fp-deployers", (VIEW_ENV,), (VIEW_ENV, UPDATE, SEG)),
)


class Admin:
    """Organisation management with the bootstrap admin token."""

    def __init__(self, settings: Settings, org_id: int):
        self.s, self.org = settings, org_id
        self.base = settings.api_url.rstrip("/")
        self.http = httpx.Client(timeout=20.0, headers={"Authorization": f"Token {settings.api_token}",
                                                        "Content-Type": "application/json"})

    def close(self) -> None:
        self.http.close()

    def call(self, method: str, path: str, body: Any = None, ok=(200, 201, 204)) -> Any:
        r = self.http.request(method, self.base + path, json=body)
        if r.status_code not in ok:
            raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text[:300]}")
        return r.json() if r.content and r.headers.get("content-type", "").startswith("application/json") else None

    def org_user_ids(self) -> dict[str, int]:
        return {u["email"]: u["id"] for u in self.call("GET", f"/organisations/{self.org}/users/")}

    def invite_hash(self) -> str:
        return self.call("POST", f"/organisations/{self.org}/invite-links/", {"role": "USER"})["hash"]

    def ensure_group(self, name: str) -> int:
        groups = self.call("GET", f"/organisations/{self.org}/groups/?page_size=999")
        for g in groups.get("results", groups) if isinstance(groups, dict) else groups:
            if g["name"] == name:
                return g["id"]
        return self.call("POST", f"/organisations/{self.org}/groups/", {"name": name})["id"]

    def delete_group(self, gid: int) -> None:
        self.call("DELETE", f"/organisations/{self.org}/groups/{gid}/", ok=(204, 404))

    def add_to_group(self, gid: int, user_ids: list[int]) -> None:
        self.call("POST", f"/organisations/{self.org}/groups/{gid}/add-users/", {"user_ids": user_ids})

    def remove_from_org(self, user_id: int) -> None:
        self.call("POST", f"/organisations/{self.org}/remove-users/", [{"id": user_id}], ok=(200, 204, 400, 404))

    def _grant(self, path: str, gid: int, perms: tuple[str, ...]) -> None:
        existing = next((p for p in self.call("GET", path) if p["group"]["id"] == gid), None)
        body = {"group": gid, "permissions": list(perms), "admin": False}
        if existing:
            self.call("PUT", f"{path}{existing['id']}/", body)
        else:
            self.call("POST", path, body)

    def grant_project(self, gid: int, perms: tuple[str, ...] = ("VIEW_PROJECT",)) -> None:
        self._grant(f"/projects/{self.s.project_id}/user-group-permissions/", gid, perms)

    def grant_env(self, env_key: str, gid: int, perms: tuple[str, ...]) -> None:
        self._grant(f"/environments/{env_key}/user-group-permissions/", gid, perms)


def register_or_login(api_url: str, email: str, password: str) -> tuple[str, int]:
    """Personal token + user id for `email`, registering the account on first use."""
    base = api_url.rstrip("/")
    r = httpx.post(f"{base}/auth/login/", json={"email": email, "password": password}, timeout=20.0)
    if r.status_code != 200:
        r = httpx.post(f"{base}/auth/users/", timeout=20.0, json={
            "email": email, "password": password, "re_password": password,
            "first_name": email.split("@")[0].title(), "last_name": "FlagPromote"})
        if r.status_code not in (200, 201):
            raise RuntimeError(f"could not log in or register {email} (HTTP {r.status_code}); if the account "
                               f"exists with an unknown password, reset it or delete secrets/accounts/ and "
                               f"use another email")
    token = r.json()["key"]
    me = httpx.get(f"{base}/auth/users/me/", headers={"Authorization": f"Token {token}"}, timeout=20.0).json()
    return token, int(me["id"])


def join_org(api_url: str, token: str, invite_hash: str) -> None:
    r = httpx.post(f"{api_url.rstrip('/')}/users/join/link/{invite_hash}/",
                   headers={"Authorization": f"Token {token}"}, timeout=20.0)
    if r.status_code not in (200, 201, 400):     # 400 = already a member
        raise RuntimeError(f"joining the organisation failed (HTTP {r.status_code})")


def delete_self(api_url: str, token: str, password: str) -> None:
    httpx.request("DELETE", f"{api_url.rstrip('/')}/auth/users/me/", timeout=20.0,
                  headers={"Authorization": f"Token {token}"}, json={"current_password": password})


def _write_secret(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, text.encode())
    finally:
        os.close(fd)


def _password_for(role: str, out_dir: Path) -> str:
    p = out_dir / f"{role}.password"
    if p.exists():
        return p.read_text().strip()
    pw = secrets.token_urlsafe(24)
    _write_secret(p, pw + "\n")
    return pw


def provision(settings: Settings, admin: Admin, roles: tuple[Role, ...] = DEMO_ROLES, *,
              email_for=lambda role: f"{role}@flagpromote.local", out_dir: Path = ACCOUNTS_DIR,
              group_for=lambda role: role.group) -> dict[str, dict[str, Any]]:
    """Create/refresh accounts, org membership, groups and permissions. Returns, per role,
    {email, user_id, token, password, group_id, credentials_file} (callers must not print it)."""
    invite = admin.invite_hash()
    out: dict[str, dict[str, Any]] = {}
    for role in roles:
        email = email_for(role.name)
        pw = _password_for(role.name, out_dir)
        token, uid = register_or_login(settings.api_url, email, pw)
        if email not in admin.org_user_ids():      # re-joining a member is an HTTP 500 upstream
            join_org(settings.api_url, token, invite)
        gid = admin.ensure_group(group_for(role))
        admin.add_to_group(gid, [uid])
        admin.grant_project(gid)
        admin.grant_env(settings.source_env_key, gid, role.source_perms)
        admin.grant_env(settings.target_env_key, gid, role.target_perms)
        creds = out_dir / f"{role.name}.credentials.json"
        save_token(token, email=email, api_url=settings.api_url, env={"FP_CREDENTIALS_FILE": str(creds)})
        out[role.name] = {"email": email, "user_id": uid, "token": token, "password": pw,
                          "group_id": gid, "credentials_file": str(creds)}
    return out


def main() -> int:
    from flagpromote.config import load_env
    settings = Settings.from_env()
    if not settings.api_token:
        print("FLAGSMITH_API_TOKEN (the bootstrap admin token from setup_admin.py) is required", file=sys.stderr)
        return 1
    admin = Admin(settings, int(load_env().get("FLAGSMITH_ORG_ID", "1")))
    try:
        accounts = provision(settings, admin)
    finally:
        admin.close()
    print(f"provisioned {len(accounts)} accounts in organisation {admin.org} (credentials in {ACCOUNTS_DIR}/, mode 0600):")
    for name, a in accounts.items():
        print(f"  {name:<9} {a['email']:<30} user id {a['user_id']:<4} group {a['group_id']}  "
              f"-> FP_CREDENTIALS_FILE=secrets/accounts/{name}.credentials.json")
    print(json.dumps({"next": "FP_CREDENTIALS_FILE=secrets/accounts/requester.credentials.json uv run fp whoami"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
