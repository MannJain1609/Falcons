"""Independent-state oracle for the live depth tests (T2).

Reads Flagsmith back WITHOUT any Flag Promote code on the read path: raw httpx against
the server-side environment document (`/api/v1/environment-document/`, the document the
Flagsmith SDKs evaluate from) and the SDK `/api/v1/flags/` endpoint. Neither touches
`FlagsmithClient`, `FlagConfig` or the `__future__` API that the product writes through,
so a bug shared by our write path and our read path cannot hide here.
Credentials come from the git-ignored .env and are never printed.
"""
from __future__ import annotations

import uuid
from typing import Any

import httpx
import pytest

from flagpromote.config import Settings


class EnvDocOracle:
    def __init__(self, settings: Settings, env_key: str):
        self._api = settings.api_url
        self._admin = {"Authorization": f"Token {settings.api_token}"}
        self._env_key = env_key
        self._http = httpx.Client(timeout=20)
        r = self._http.post(f"{self._api}/environments/{env_key}/api-keys/", headers=self._admin,
                            json={"name": f"depth-oracle-{uuid.uuid4().hex[:6]}"})
        r.raise_for_status()
        self._key_id, self._server_key = r.json()["id"], r.json()["key"]

    def close(self) -> None:
        try:
            self._http.delete(f"{self._api}/environments/{self._env_key}/api-keys/{self._key_id}/",
                              headers=self._admin)
        finally:
            self._http.close()

    def document(self) -> dict:
        r = self._http.get(f"{self._api}/environment-document/",
                           headers={"X-Environment-Key": self._server_key})
        r.raise_for_status()
        return r.json()

    def flag(self, feature_id: int) -> dict[str, Any]:
        """Concrete end state of one feature: default enabled/value plus each segment
        override keyed by segment id -> (priority, enabled, value)."""
        doc = self.document()
        fs = next((f for f in doc["feature_states"] if f["feature"]["id"] == feature_id), None)
        assert fs is not None, f"feature {feature_id} missing from environment document"
        overrides = {}
        for seg in doc["project"]["segments"]:
            for sfs in seg.get("feature_states") or []:
                if sfs["feature"]["id"] == feature_id:
                    overrides[seg["id"]] = {
                        "priority": (sfs.get("feature_segment") or {}).get("priority"),
                        "enabled": sfs["enabled"], "value": sfs["feature_state_value"]}
        return {"enabled": fs["enabled"], "value": fs["feature_state_value"],
                "mv": sorted((m.get("percentage_allocation"),) for m in
                             fs.get("multivariate_feature_state_values") or []),
                "overrides": overrides}

    def sdk_flags(self, client_env_key: str) -> dict[str, dict]:
        """What an SDK client is served (no traits): name -> {enabled, value}."""
        r = self._http.get(f"{self._api}/flags/", headers={"X-Environment-Key": client_env_key})
        r.raise_for_status()
        return {f["feature"]["name"]: {"enabled": f["enabled"], "value": f["feature_state_value"]}
                for f in r.json()}

    def identity_flag(self, client_env_key: str, name: str, traits: dict[str, Any]) -> dict:
        r = self._http.post(f"{self._api}/identities/", headers={"X-Environment-Key": client_env_key},
                            json={"identifier": f"oracle-{uuid.uuid4().hex[:8]}", "transient": True,
                                  "traits": [{"trait_key": k, "trait_value": v} for k, v in traits.items()]})
        r.raise_for_status()
        f = next(f for f in r.json()["flags"] if f["feature"]["name"] == name)
        return {"enabled": f["enabled"], "value": f["feature_state_value"]}


@pytest.fixture
def oracle(world, base_settings):
    """Oracle over the TARGET environment of the live world."""
    o = EnvDocOracle(base_settings, world.target.key)
    try:
        yield o
    finally:
        o.close()


@pytest.fixture
def src_oracle(world, base_settings):
    o = EnvDocOracle(base_settings, world.source.key)
    try:
        yield o
    finally:
        o.close()
