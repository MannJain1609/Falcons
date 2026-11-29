"""Respx-backed fake Flagsmith and shared constants for tests/auth/.

The fake knows a handful of users, their personal tokens and their per-environment
permissions, so identity resolution (`/auth/users/me/`), permission checks
(`/environments/{key}/my-permissions/`), login and logout can be exercised without a
server. Named uniquely (not conftest) because several conftest.py files share sys.path.
"""
from __future__ import annotations

import contextlib
import dataclasses
import json
from typing import Any, Iterator

import httpx
import respx

API = "http://fs.test/api/v1"
SRC_KEY, SRC_ID = "srcKEY123", 1
TGT_KEY, TGT_ID = "tgtKEY456", 2

# 40-hex like a real DRF auth token; the org key mimics Flagsmith's `prefix.secret` shape.
REQ_TOKEN = "a" * 40
APV_TOKEN = "b" * 40
VIEWER_TOKEN = "c" * 40
ADMIN_TOKEN = "d" * 40
ORG_KEY = "FqDOhqeT.abcdefghijklmnopqrstuvwxyz012345"


@dataclasses.dataclass
class FakeUser:
    id: int
    email: str
    token: str
    perms: dict[str, list[str]] = dataclasses.field(default_factory=dict)   # env_key -> perms
    env_admin: set[str] = dataclasses.field(default_factory=set)
    password: str = "pw"


@dataclasses.dataclass
class FakeFlagsmith:
    router: respx.MockRouter
    users: dict[str, FakeUser]
    revoked: set[str] = dataclasses.field(default_factory=set)
    calls: list[str] = dataclasses.field(default_factory=list)

    def by_token(self, request: httpx.Request) -> FakeUser | None:
        h = request.headers.get("authorization", "")
        if not h.startswith("Token "):
            return None
        tok = h[len("Token "):]
        if tok in self.revoked:
            return None
        return next((u for u in self.users.values() if u.token == tok), None)


def _json(status: int, body: Any) -> httpx.Response:
    return httpx.Response(status, json=body)


def default_users() -> dict[str, FakeUser]:
    return {
        "requester": FakeUser(11, "requester@flagpromote.local", REQ_TOKEN,
                              perms={SRC_KEY: ["VIEW_ENVIRONMENT", "UPDATE_FEATURE_STATE"],
                                     TGT_KEY: ["VIEW_ENVIRONMENT"]}),
        "approver": FakeUser(22, "approver@flagpromote.local", APV_TOKEN,
                             perms={SRC_KEY: ["VIEW_ENVIRONMENT"],
                                    TGT_KEY: ["VIEW_ENVIRONMENT", "APPROVE_CHANGE_REQUEST",
                                              "UPDATE_FEATURE_STATE"]}),
        "viewer": FakeUser(33, "viewer@flagpromote.local", VIEWER_TOKEN,
                           perms={SRC_KEY: ["VIEW_ENVIRONMENT"], TGT_KEY: ["VIEW_ENVIRONMENT"]}),
        "envadmin": FakeUser(44, "envadmin@flagpromote.local", ADMIN_TOKEN, env_admin={TGT_KEY}),
    }


@contextlib.contextmanager
def fake_flagsmith(users: dict[str, FakeUser] | None = None) -> Iterator[FakeFlagsmith]:
    with respx.mock(base_url=API, assert_all_called=False) as router:
        fs = FakeFlagsmith(router=router, users=users if users is not None else default_users())

        def me(request: httpx.Request) -> httpx.Response:
            fs.calls.append("me")
            if request.headers.get("authorization", "").startswith("Api-Key "):
                return _json(500, {"detail": "server error"})
            u = fs.by_token(request)
            if u is None:
                return _json(401, {"detail": "Invalid token."})
            return _json(200, {"id": u.id, "email": u.email, "uuid": f"uuid-{u.id}",
                               "first_name": "T", "last_name": "U", "is_superuser": False})

        def my_perms(request: httpx.Request, env_key: str) -> httpx.Response:
            fs.calls.append(f"my-permissions:{env_key}")
            if request.headers.get("authorization", "").startswith("Api-Key "):
                return _json(400, {"detail": "This endpoint can only be used with a user "
                                             "and not Master API Key"})
            u = fs.by_token(request)
            if u is None:
                return _json(401, {"detail": "Invalid token."})
            if env_key not in u.perms and env_key not in u.env_admin:
                return _json(404, {"detail": "Not found."})
            return _json(200, {"permissions": u.perms.get(env_key, []),
                               "admin": env_key in u.env_admin, "tag_based_permissions": []})

        def login(request: httpx.Request) -> httpx.Response:
            fs.calls.append("login")
            body = json.loads(request.content or b"{}")
            if request.headers.get("authorization"):
                return _json(400, {"detail": "login must not carry credentials"})
            u = next((u for u in fs.users.values() if u.email == body.get("email")), None)
            if u is None or body.get("password") != u.password:
                return _json(400, {"non_field_errors": ["Unable to log in with provided credentials."]})
            fs.revoked.discard(u.token)
            return _json(200, {"key": u.token})

        def logout(request: httpx.Request) -> httpx.Response:
            fs.calls.append("logout")
            u = fs.by_token(request)
            if u is None:
                return _json(401, {"detail": "Invalid token."})
            fs.revoked.add(u.token)
            return httpx.Response(204)

        router.get("/auth/users/me/").mock(side_effect=me)
        router.get(url__regex=rf"{API}/environments/(?P<env_key>[^/]+)/my-permissions/").mock(
            side_effect=my_perms)
        router.post("/auth/login/").mock(side_effect=login)
        router.post("/auth/logout/").mock(side_effect=logout)
        yield fs
