"""Who is calling: Flagsmith user accounts are Flag Promote's only identity mechanism.

A caller is the Flagsmith user behind a personal auth token, resolved live through
`GET /auth/users/me/`. There is no free-text name anywhere: the CLI and the MCP server
both act as exactly the account whose token they hold.

Token sources, in order:
  1. `FP_USER_TOKEN` (an agent's / CI account's own token; never the shared admin token);
  2. the credentials file written by `fp login` — `$FP_CREDENTIALS_FILE`, else
     `$XDG_CONFIG_HOME/flagpromote/credentials.json` (default `~/.config/...`), outside the
     repo, directory 0700 and file 0600.

Organisation master API keys are never accepted as a human identity: Flagsmith does not
bind them to a person (`/me` errors) and on OSS they are always full admin.
Tokens are never printed or logged by this module.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import httpx

from .client import FlagsmithClient, FlagsmithError

ENV_TOKEN = "FP_USER_TOKEN"
ENV_CREDENTIALS = "FP_CREDENTIALS_FILE"

APPROVE = "APPROVE_CHANGE_REQUEST"
UPDATE = "UPDATE_FEATURE_STATE"
VIEW = "VIEW_ENVIRONMENT"
MANAGE_SEGMENT_OVERRIDES = "MANAGE_SEGMENT_OVERRIDES"

LOGIN_HINT = ("run `fp login` (or set FP_USER_TOKEN to an agent/CI account's own token); "
              "`fp whoami` shows who you are")


class IdentityError(RuntimeError):
    pass


class NotLoggedIn(IdentityError):
    pass


@dataclass(frozen=True)
class Identity:
    user_id: int
    email: str
    uuid: str | None = None

    @property
    def principal(self) -> str:
        """The label recorded as requester/approver/actor in the ledger (ids sit beside it)."""
        return self.email

    def as_dict(self) -> dict[str, Any]:
        return {"user_id": self.user_id, "email": self.email}


@dataclass(frozen=True)
class StoredToken:
    token: str
    source: str            # "FP_USER_TOKEN" or the credentials file path
    email: str | None = None

    def __repr__(self) -> str:   # never leak the token through a repr
        return f"StoredToken(source={self.source!r}, email={self.email!r})"


@dataclass(frozen=True)
class EnvPermissions:
    admin: bool
    permissions: frozenset[str]

    def has(self, perm: str) -> bool:
        return self.admin or perm in self.permissions


def credentials_path(env: Mapping[str, str] | None = None) -> Path:
    e = os.environ if env is None else env
    explicit = (e.get(ENV_CREDENTIALS) or "").strip()
    if explicit:
        return Path(explicit)
    base = (e.get("XDG_CONFIG_HOME") or "").strip()
    root = Path(base) if base else Path(e.get("HOME") or Path.home()) / ".config"
    return root / "flagpromote" / "credentials.json"


def is_org_api_key(token: str) -> bool:
    """Organisation master keys look like `prefix.secret` (or arrive with an `Api-Key`
    scheme); personal login tokens are bare hex."""
    t = token.strip()
    return t.lower().startswith("api-key") or "." in t


def _refuse_org_key(token: str, where: str) -> None:
    if is_org_api_key(token):
        raise IdentityError(
            f"{where} holds an organisation API key; Flag Promote only accepts a personal "
            f"Flagsmith login (org keys are not bound to a person and are full admin) — {LOGIN_HINT}")


def load_token(api_url: str, env: Mapping[str, str] | None = None) -> StoredToken | None:
    """The caller's token, or None when nobody is logged in."""
    e = os.environ if env is None else env
    raw = (e.get(ENV_TOKEN) or "").strip()
    if raw:
        _refuse_org_key(raw, ENV_TOKEN)
        return StoredToken(token=raw, source=ENV_TOKEN)
    path = credentials_path(e)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text())
        token = str(data["token"]).strip()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise IdentityError(f"credentials file {path} is unreadable ({type(exc).__name__}); "
                            f"run `fp logout` then `fp login`") from exc
    stored_url = str(data.get("api_url") or "").rstrip("/")
    if stored_url and stored_url != api_url.rstrip("/"):
        raise IdentityError(f"the stored login in {path} is for a different Flagsmith "
                            f"({stored_url}); run `fp login` against {api_url}")
    _refuse_org_key(token, str(path))
    return StoredToken(token=token, source=str(path), email=data.get("email"))


def save_token(token: str, *, email: str, api_url: str,
               env: Mapping[str, str] | None = None) -> Path:
    """Persist a login token owner-only (dir 0700, file 0600), replacing any previous one."""
    path = credentials_path(env)
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    payload = json.dumps({"api_url": api_url.rstrip("/"), "email": email, "token": token})
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, payload.encode())
    finally:
        os.close(fd)
    return path


def clear_token(env: Mapping[str, str] | None = None) -> bool:
    path = credentials_path(env)
    if path.exists():
        path.unlink()
        return True
    return False


def resolve_identity(client: FlagsmithClient) -> Identity:
    """Ask Flagsmith who owns the client's credentials."""
    try:
        d = client.me()
    except FlagsmithError as e:
        if e.status in (401, 403):
            raise NotLoggedIn(f"Flagsmith rejected the token (HTTP {e.status}); {LOGIN_HINT}") from e
        raise IdentityError(
            f"could not resolve the caller (HTTP {e.status}); the credential is not bound to a "
            f"person (an organisation API key?) — {LOGIN_HINT}") from e
    uid = d.get("id") if isinstance(d, dict) else None
    email = d.get("email") if isinstance(d, dict) else None
    if not isinstance(uid, int) or isinstance(uid, bool) or not isinstance(email, str) or not email:
        raise IdentityError("unexpected /auth/users/me/ response (no user id/email)")
    return Identity(user_id=uid, email=email, uuid=d.get("uuid"))


def env_permissions(client: FlagsmithClient, env_key: str) -> EnvPermissions:
    """The caller's permissions on one environment. No access at all (404) = none."""
    try:
        d = client.my_env_permissions(env_key)
    except FlagsmithError as e:
        if e.status in (403, 404):
            return EnvPermissions(admin=False, permissions=frozenset())
        raise
    return EnvPermissions(admin=d.get("admin") is True,
                          permissions=frozenset(str(p) for p in (d.get("permissions") or [])))


def login(api_url: str, email: str, password: str, *, timeout: float = 20.0) -> str:
    """Exchange email + password for the user's personal token (never logged)."""
    try:
        r = httpx.post(f"{api_url.rstrip('/')}/auth/login/", json={"email": email, "password": password},
                       headers={"Content-Type": "application/json"}, timeout=timeout)
    except httpx.HTTPError as e:
        raise IdentityError(f"login failed: Flagsmith unreachable at {api_url} ({type(e).__name__})") from e
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code != 200:
        raise IdentityError(f"login failed for {email} (HTTP {r.status_code}): check the email and password")
    if isinstance(body, dict) and body.get("ephemeral_token") and not body.get("key"):
        raise IdentityError("this account uses two-factor login, which `fp login` does not support; "
                            "set FP_USER_TOKEN to a token instead")
    key = body.get("key") if isinstance(body, dict) else None
    if not isinstance(key, str) or not key:
        raise IdentityError("login failed: Flagsmith returned no token")
    return key


def revoke_token(client: FlagsmithClient) -> None:
    client.logout()
