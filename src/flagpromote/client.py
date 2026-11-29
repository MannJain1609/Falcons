"""Flagsmith REST + `__future__` client (verified against local OSS in Phase 0).

Synchronous (httpx). Low-level `_request` plus typed methods for the promotion
read/write path, and admin helpers used by tests to build throwaway projects.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import quote

import httpx

_RETRY_STATUS = {429, 502, 503, 504}

from .config import Settings
from .models import FlagConfig


class FlagsmithError(RuntimeError):
    def __init__(self, status: int, body: Any, method: str, path: str):
        self.status = status
        self.body = body
        self.method = method
        self.path = path
        super().__init__(f"{method} {path} -> {status}: {str(body)[:300]}")

    @property
    def is_change_requests_enabled(self) -> bool:
        return self.status == 409 and isinstance(self.body, dict) and \
            (self.body.get("detail") == "change_requests_enabled" or
             "change request" in str(self.body).lower())

    @property
    def is_duplicate_priority(self) -> bool:
        return self.status == 400 and "duplicate priority" in str(self.body).lower()


@dataclass
class EnvInfo:
    api_key: str
    id: int
    name: str
    minimum_change_request_approvals: int | None
    use_v2_feature_versioning: bool


class FlagsmithClient:
    def __init__(self, settings: Settings, *, auth: str = "token", timeout: float = 20.0,
                 max_retries: int = 3, sleep: Callable[[float], None] = time.sleep):
        self.s = settings
        self.auth = auth
        self.max_retries = max_retries
        self._sleep = sleep
        self._root = settings.api_url[: -len("/api/v1")] if settings.api_url.endswith("/api/v1") else settings.api_url
        self._http = httpx.Client(timeout=timeout)

    # -- lifecycle ---------------------------------------------------------
    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "FlagsmithClient":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    # -- low level ---------------------------------------------------------
    def _headers(self, auth: str | None = None, env_key: str | None = None) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        mode = auth or self.auth
        if env_key is not None:
            h["X-Environment-Key"] = env_key  # SDK-style, no admin auth
        elif mode == "master":
            h["Authorization"] = f"Api-Key {self.s.master_api_key}"
        elif mode == "token":
            h["Authorization"] = f"Token {self.s.api_token}"
        return h

    def _request(self, method: str, url: str, *, body: Any = None,
                 auth: str | None = None, env_key: str | None = None,
                 retry_on_transport_error: bool | None = None) -> Any:
        # flow 19: bounded retries with exponential backoff on transient errors
        # (429 / 5xx). Per-flag atomicity + idempotent writes mean a retried PATCH
        # cannot half-apply a flag. Change-request 409s are NOT retried.
        # Non-idempotent-in-window mutations (PATCH/PUT) must NOT blindly retry
        # transport errors (httpx.HTTPError) before reading target state first.
        if retry_on_transport_error is None:
            retry_on_transport_error = method.upper() not in ("PATCH", "PUT")
        headers = self._headers(auth, env_key)
        last_exc: httpx.HTTPError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                r = self._http.request(method, url, json=body, headers=headers)
            except httpx.HTTPError as e:  # connection refused, timeout, etc.
                last_exc = e
                if retry_on_transport_error and attempt < self.max_retries:
                    self._sleep(0.1 * (2 ** attempt))
                    continue
                raise
            if r.status_code in _RETRY_STATUS and attempt < self.max_retries:
                self._sleep(0.1 * (2 ** attempt))
                continue
            if r.status_code >= 400:
                try:
                    parsed = r.json()
                except Exception:
                    parsed = r.text[:400]
                raise FlagsmithError(r.status_code, parsed, method, url)
            if r.status_code == 204 or not r.content:
                return {}
            return r.json()
        raise last_exc  # pragma: no cover

    def api(self, method: str, path: str, **kw: Any) -> Any:
        return self._request(method, f"{self.s.api_url}{path}", **kw)

    # -- caller identity (Flagsmith user accounts) --------------------------------------
    def me(self) -> dict[str, Any]:
        """The Flagsmith user behind this client's token (401 = bad token; an org Api-Key
        is not user-bound and errors)."""
        return self.api("GET", "/auth/users/me/")

    def my_env_permissions(self, env_key: str) -> dict[str, Any]:
        """The caller's own permissions on one environment: `{permissions: [...], admin}`."""
        return self.api("GET", f"/environments/{env_key}/my-permissions/")

    def logout(self) -> None:
        """Revoke this client's token server-side (Flagsmith keeps one token per user, so
        every session using it — CLI, MCP server — is logged out)."""
        self.api("POST", "/auth/logout/")

    def _future_url(self, env_key: str, feature_id: int, seg_id: int | None = None) -> str:
        base = f"{self._root}/api/__future__/environments/{env_key}/features/{feature_id}/"
        if seg_id is not None:
            base += f"segment-overrides/{seg_id}/"
        return base

    # -- promotion read/write path ----------------------------------------
    def get_flag_raw(self, env_key: str, feature_id: int, **kw: Any) -> dict[str, Any]:
        return self._request("GET", self._future_url(env_key, feature_id), **kw)

    def get_flag(self, env_key: str, feature_id: int, feature_name: str, **kw: Any) -> FlagConfig:
        return FlagConfig.from_future(feature_id, feature_name, self.get_flag_raw(env_key, feature_id, **kw))

    def patch_flag(self, env_key: str, feature_id: int, body: dict[str, Any], **kw: Any) -> dict[str, Any]:
        return self._request("PATCH", self._future_url(env_key, feature_id), body=body, **kw)

    def put_flag(self, env_key: str, feature_id: int, body: dict[str, Any], **kw: Any) -> dict[str, Any]:
        return self._request("PUT", self._future_url(env_key, feature_id), body=body, **kw)

    def _paginate(self, path: str) -> list[dict[str, Any]]:
        """GET a Flagsmith list endpoint, following `next` cursors. Accepts a page-1 path."""
        out: list[dict[str, Any]] = []
        nxt: str | None = path
        while nxt:
            page = self.api("GET", nxt)
            if isinstance(page, dict) and "results" in page:
                out.extend(page["results"])
                n = page.get("next")
                nxt = n[len(self.s.api_url):] if n else None
            else:
                out.extend(page if isinstance(page, list) else [])
                nxt = None
        return out

    def list_features(self, env_id: int) -> list[dict[str, Any]]:
        return self._paginate(
            f"/projects/{self.s.project_id}/features/?environment={env_id}&page_size=100")

    def list_project_features(self) -> list[dict[str, Any]]:
        """Project-scoped feature list (no environment state); each row carries id/name/tags."""
        return self._paginate(f"/projects/{self.s.project_id}/features/?page_size=100")

    def get_environment(self, env_key: str) -> EnvInfo:
        d = self.api("GET", f"/environments/{env_key}/")
        return EnvInfo(
            api_key=d["api_key"], id=d["id"], name=d["name"],
            minimum_change_request_approvals=d.get("minimum_change_request_approvals"),
            use_v2_feature_versioning=bool(d.get("use_v2_feature_versioning", False)),
        )

    def list_segments(self, include_feature_specific: bool = True) -> list[dict[str, Any]]:
        q = "" if include_feature_specific else "?include_feature_specific=false"
        d = self.api("GET", f"/projects/{self.s.project_id}/segments/{q}")
        return d.get("results", d) if isinstance(d, dict) else d

    def feature_state_meta(self, env_key: str, feature_id: int) -> dict[str, Any]:
        """Default feature-state row (carries updated_at/version, unlike __future__)."""
        d = self.api("GET", f"/environments/{env_key}/featurestates/?feature={feature_id}")
        rows = d.get("results", d) if isinstance(d, dict) else d
        return rows[0] if rows else {}

    def evaluate_transient(self, env_key: str, traits: list[dict[str, Any]],
                           identifier: str = "flagpromote-verify") -> list[dict[str, Any]]:
        """Behavioural verify: identify a throwaway transient identity, read its flags."""
        return self.evaluate_identity(env_key, traits, identifier=identifier, transient=True).get("flags", [])

    def evaluate_identity(self, env_key: str, traits: list[dict[str, Any]],
                          identifier: str = "flagpromote-sim",
                          transient: bool = True) -> dict[str, Any]:
        """Identify a user (SDK path, env-key auth) and return the full evaluation:
        `{identifier, traits, flags}`. `transient=True` never persists the identity."""
        d = self._request("POST", f"{self.s.api_url}/identities/",
                           body={"identifier": identifier, "transient": transient, "traits": traits},
                           env_key=env_key)
        return d if isinstance(d, dict) else {"identifier": identifier, "traits": [], "flags": []}

    # -- read-only insight views (audit activity / per-user / per-env listings) --------
    # NB: `list_tags` lives in the tag-management section below; the insight views reuse it.
    def list_audit(self, environment_id: int | None = None, *,
                   search: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        """Project audit log, newest first (bounded to one page of `limit`, max 100).
        Optionally scoped to one environment id and/or a free-text `search`."""
        ps = max(1, min(limit, 100))
        q = f"/audit/?project={self.s.project_id}&page_size={ps}"
        if environment_id is not None:
            q += f"&environment={environment_id}"
        if search:
            q += f"&search={quote(str(search))}"
        d = self.api("GET", q)
        rows = d.get("results", []) if isinstance(d, dict) else (d or [])
        return rows[:limit]

    def list_identities(self, env_key: str, *, search: str | None = None,
                        limit: int = 50) -> list[dict[str, Any]]:
        """List persisted identities (users) in an environment, newest first (bounded to
        one page of `limit`, max 100). `search` matches on identifier substring (`q=`)."""
        ps = max(1, min(limit, 100))
        q = f"/environments/{env_key}/identities/?page_size={ps}"
        if search:
            q += f"&q={quote(str(search))}"
        d = self.api("GET", q)
        rows = d.get("results", []) if isinstance(d, dict) else (d or [])
        return rows[:limit]

    def get_identity(self, env_key: str, identifier: str) -> dict[str, Any]:
        """SDK-style identify (GET, env-key auth): a REAL stored identity's saved traits
        plus its fully-evaluated flags — `{identifier, traits, flags}`."""
        d = self._request("GET", f"{self.s.api_url}/identities/?identifier={quote(identifier)}",
                          env_key=env_key)
        return d if isinstance(d, dict) else {"identifier": identifier, "traits": [], "flags": []}

    # -- admin / test helpers ---------------------------------------------
    def create_project(self, name: str, organisation_id: int) -> dict[str, Any]:
        return self.api("POST", "/projects/", body={"name": name, "organisation": organisation_id})

    def create_environment(self, name: str, project_id: int, v2: bool = False) -> dict[str, Any]:
        env = self.api("POST", "/environments/", body={"name": name, "project": project_id})
        if v2:
            self.api("POST", f"/environments/{env['api_key']}/enable-v2-versioning/")
        return env

    def create_feature(self, project_id: int, name: str, ftype: str = "STANDARD",
                        initial_value: Any = None, mv_options: list[dict[str, Any]] | None = None,
                        tags: list[int] | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name, "type": ftype, "project": project_id}
        if initial_value is not None:
            body["initial_value"] = initial_value
        if mv_options:
            body["multivariate_options"] = mv_options
        if tags:
            body["tags"] = tags
        return self.api("POST", f"/projects/{project_id}/features/", body=body)

    def create_segment(self, project_id: int, name: str, rules: list[dict[str, Any]] | None = None,
                        feature: int | None = None) -> dict[str, Any]:
        if rules is None:
            rules = [{"type": "ALL", "rules": [], "conditions": [
                {"operator": "EQUAL", "property": "plan", "value": "premium"}]}]
        body: dict[str, Any] = {"name": name, "project": project_id, "rules": rules}
        if feature is not None:
            body["feature"] = feature
        return self.api("POST", f"/projects/{project_id}/segments/", body=body)

    def create_tag(self, project_id: int, label: str, color: str = "#3d4db6",
                   description: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"label": label, "color": color, "project": project_id}
        if description is not None:
            body["description"] = description
        return self.api("POST", f"/projects/{project_id}/tags/", body=body)

    # -- tag management ----------------------------------------------------
    def list_tags(self, project_id: int) -> list[dict[str, Any]]:
        return self._paginate(f"/projects/{project_id}/tags/?page_size=100")

    def update_tag(self, project_id: int, tag_id: int, fields: dict[str, Any]) -> dict[str, Any]:
        # PATCH is partial; Flagsmith keys are label/color/description.
        return self.api("PATCH", f"/projects/{project_id}/tags/{tag_id}/", body=fields)

    def delete_tag(self, project_id: int, tag_id: int) -> None:
        self.api("DELETE", f"/projects/{project_id}/tags/{tag_id}/")

    def set_feature_tags(self, project_id: int, feature_id: int, tag_ids: list[int]) -> dict[str, Any]:
        """Replace a feature's tag set (Flagsmith stores tags as a list of tag ids)."""
        return self.api("PATCH", f"/projects/{project_id}/features/{feature_id}/",
                        body={"tags": tag_ids})

    # -- feature lifecycle (create / update / delete the project-level feature) --------
    def get_feature(self, feature_id: int) -> dict[str, Any]:
        """The project-level feature definition (name, type, tags, MV options, …)."""
        return self.api("GET", f"/projects/{self.s.project_id}/features/{feature_id}/")

    def update_feature(self, feature_id: int, fields: dict[str, Any]) -> dict[str, Any]:
        """PATCH the feature definition (partial). Keys: description, is_archived, name, …"""
        return self.api("PATCH", f"/projects/{self.s.project_id}/features/{feature_id}/", body=fields)

    def delete_feature(self, feature_id: int) -> None:
        """DELETE a feature from the project — removes it from EVERY environment. Irreversible
        on the Flagsmith side (history/analytics are lost); callers must snapshot first."""
        self.api("DELETE", f"/projects/{self.s.project_id}/features/{feature_id}/")

    def list_environments(self) -> list[dict[str, Any]]:
        """All environments in the project (each carries api_key / id / name)."""
        return self._paginate(f"/environments/?project={self.s.project_id}&page_size=100")
