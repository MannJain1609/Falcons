"""Shared fixtures and raw-HTTP Flagsmith oracle for tests/depth/.

Nothing in RawFlagsmithOracle uses flagpromote.client.FlagsmithClient or
flagpromote.models.FlagConfig — it speaks directly to Flagsmith REST + SDK endpoints
via bare httpx so write/read symmetry bugs in our client or models cannot hide.
"""
from __future__ import annotations

import dataclasses
from typing import Any

import httpx
import pytest

from flagpromote.config import Settings


@dataclasses.dataclass
class RawFlagsmithOracle:
    api_url: str
    root_url: str
    api_token: str
    project_id: int
    source_env_key: str
    target_env_key: str

    def __post_init__(self) -> None:
        self._http = httpx.Client(timeout=15.0)

    def close(self) -> None:
        self._http.close()

    def _tok(self) -> dict[str, str]:
        return {"Authorization": f"Token {self.api_token}", "Content-Type": "application/json"}

    def _sdk(self, env_key: str) -> dict[str, str]:
        return {"X-Environment-Key": env_key, "Content-Type": "application/json"}

    def get_future(self, env_key: str, feature_id: int) -> dict[str, Any]:
        r = self._http.get(
            f"{self.root_url}/api/__future__/environments/{env_key}/features/{feature_id}/",
            headers=self._tok(),
        )
        r.raise_for_status()
        return r.json()

    def get_sdk_flags(self, env_key: str) -> dict[str, dict[str, Any]]:
        r = self._http.get(f"{self.api_url}/flags/", headers=self._sdk(env_key))
        r.raise_for_status()
        return {row["feature"]["name"]: row for row in r.json()}

    def eval_transient(
        self,
        env_key: str,
        traits: list[dict[str, Any]],
        identifier: str = "raw-oracle-ident",
    ) -> dict[str, dict[str, Any]]:
        r = self._http.post(
            f"{self.api_url}/identities/",
            headers=self._sdk(env_key),
            json={"identifier": identifier, "transient": True, "traits": traits},
        )
        r.raise_for_status()
        return {row["feature"]["name"]: row for row in r.json().get("flags", [])}

    def get_featurestates(self, env_key: str, feature_id: int) -> list[dict[str, Any]]:
        r = self._http.get(
            f"{self.api_url}/environments/{env_key}/featurestates/?feature={feature_id}",
            headers=self._tok(),
        )
        r.raise_for_status()
        body = r.json()
        return body.get("results", body) if isinstance(body, dict) else body

    def assert_target_state(
        self,
        feature_id: int,
        feature_name: str,
        *,
        enabled: bool,
        value: Any,
        vtype: str = "string",
        expected_segments: dict[int, tuple[bool, Any]] | None = None,
        absent_segments: set[int] | None = None,
        expected_variants: dict[int, float] | None = None,
        check_sdk_default: bool = True,
    ) -> dict[str, Any]:
        """Assert concrete live Flagsmith state on target via raw REST + SDK endpoints."""
        fut = self.get_future(self.target_env_key, feature_id)
        ed = fut["environment_default"]
        assert ed["enabled"] is enabled, f"{feature_name}: raw enabled={ed['enabled']} != {enabled}"
        if value is None:
            assert ed["value"] is None or ed["value"].get("value") is None, (
                f"{feature_name}: raw value={ed['value']} != None"
            )
        else:
            assert ed["value"] == {"type": vtype, "value": value}, (
                f"{feature_name}: raw value={ed['value']} != {{'type': {vtype!r}, 'value': {value!r}}}"
            )

        by_seg = {int(o["segment"]["id"]): o for o in fut.get("segment_overrides", [])}
        if expected_segments is not None:
            for sid, (seg_en, seg_val) in expected_segments.items():
                assert sid in by_seg, f"{feature_name}: missing segment {sid} in {list(by_seg)}"
                ov = by_seg[sid]
                assert ov["enabled"] is seg_en
                if seg_val is None:
                    assert ov["value"] is None or ov["value"].get("value") is None
                else:
                    assert ov["value"] is not None and ov["value"]["value"] == seg_val
        if absent_segments is not None:
            for sid in absent_segments:
                assert sid not in by_seg, f"{feature_name}: unexpected segment {sid} still present: {by_seg[sid]}"

        if expected_variants is not None:
            got_w = {int(v["id"]): float(v["weight"]) for v in ed.get("variants", [])}
            assert got_w == expected_variants, f"{feature_name}: raw variants {got_w} != {expected_variants}"

        if check_sdk_default and expected_variants is None:
            sdk = self.get_sdk_flags(self.target_env_key)
            assert feature_name in sdk, f"{feature_name} missing from SDK /flags/"
            assert bool(sdk[feature_name]["enabled"]) is enabled
            if value is None:
                assert sdk[feature_name]["feature_state_value"] is None
            elif vtype == "integer":
                assert sdk[feature_name]["feature_state_value"] == int(value)
            elif vtype == "boolean":
                assert sdk[feature_name]["feature_state_value"] is (str(value).lower() == "true")
            else:
                assert sdk[feature_name]["feature_state_value"] == value
        return fut


@pytest.fixture
def raw_oracle(base_settings: Settings):
    root = (
        base_settings.api_url[: -len("/api/v1")]
        if base_settings.api_url.endswith("/api/v1")
        else base_settings.api_url
    )
    oracle = RawFlagsmithOracle(
        api_url=base_settings.api_url,
        root_url=root,
        api_token=base_settings.api_token,
        project_id=base_settings.project_id,
        source_env_key=base_settings.source_env_key,
        target_env_key=base_settings.target_env_key,
    )
    try:
        yield oracle
    finally:
        oracle.close()
