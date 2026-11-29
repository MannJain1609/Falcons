"""T8: Flagsmith API contract tests — offline replay of scrubbed live recordings,
live schema-drift re-verification, and scoped schemathesis `not_a_server_error`.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from flagpromote.client import FlagsmithClient, FlagsmithError
from flagpromote.config import Settings
from flagpromote.planner import _tag_labels
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "reverify_flagsmith_contracts.py"
_SPEC = importlib.util.spec_from_file_location("reverify_flagsmith_contracts", _SCRIPT_PATH)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)
DEFAULT_FIXTURE = _MOD.DEFAULT_FIXTURE
run_scoped_schemathesis = _MOD.run_scoped_schemathesis
verify_live_against_fixture = _MOD.verify_live_against_fixture


@pytest.fixture(scope="module")
def bundle() -> dict[str, Any]:
    return json.loads(DEFAULT_FIXTURE.read_text())


def _offline_client(bundle: dict[str, Any]) -> tuple[FlagsmithClient, list[httpx.Request]]:
    meta = bundle["meta"]
    ep = bundle["endpoints"]
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path_q = request.url.path + (f"?{request.url.query.decode()}" if request.url.query else "")
        m = request.method.upper()

        if m == "GET" and path_q == f"/api/v1/environments/{meta['target_env_key']}/":
            return httpx.Response(200, json=ep["get_environment"]["response"])
        if m == "GET" and path_q == f"/api/v1/projects/{meta['project_id']}/features/?environment={meta['target_env_id']}&page_size=100":
            return httpx.Response(200, json=ep["list_features_page1"]["response"])
        if m == "GET" and path_q == ep["list_features_page2"]["path"]:
            return httpx.Response(200, json=ep["list_features_page2"]["response"])
        if m == "GET" and path_q == f"/api/v1/projects/{meta['project_id']}/segments/":
            return httpx.Response(200, json=ep["list_segments"]["response"])
        if m == "GET" and path_q == f"/api/v1/projects/{meta['project_id']}/tags/":
            return httpx.Response(200, json=ep["list_tags"]["response"])
        if m == "GET" and path_q == f"/api/v1/environments/{meta['target_env_key']}/featurestates/?feature={meta['feature_std_id']}":
            return httpx.Response(200, json=ep["feature_state_meta"]["response"])
        if m == "GET" and path_q == f"/api/__future__/environments/{meta['target_env_key']}/features/{meta['feature_std_id']}/":
            return httpx.Response(200, json=ep["future_get"]["response"])
        if m == "PATCH" and path_q == f"/api/__future__/environments/{meta['target_env_key']}/features/{meta['feature_std_id']}/":
            body = json.loads(request.content.decode())
            overs = body.get("segment_overrides", [])
            if len({o["priority"] for o in overs}) < len(overs):
                return httpx.Response(
                    ep["future_duplicate_priority_400"]["status"],
                    json=ep["future_duplicate_priority_400"]["response"],
                )
            if body.get("environment_default", {}).get("value", {}) == {"type": "string", "value": "__cr__"}:
                return httpx.Response(
                    ep["future_change_requests_enabled_409"]["status"],
                    json=ep["future_change_requests_enabled_409"]["response"],
                )
            return httpx.Response(200, json=ep["future_patch"]["response"])
        if m == "PUT" and path_q == f"/api/__future__/environments/{meta['target_env_key']}/features/{meta['feature_mv_id']}/":
            return httpx.Response(200, json=ep["future_put_mv"]["response"])
        if m == "GET" and path_q == f"/api/__future__/environments/{meta['target_env_key']}/features/999999999/":
            return httpx.Response(
                ep["future_not_found_404"]["status"],
                json=ep["future_not_found_404"]["response"],
            )
        if m == "POST" and path_q == "/api/v1/identities/":
            return httpx.Response(200, json=ep["evaluate_transient"]["response"])
        if m == "GET" and path_q == f"/api/v1/environments/{meta['target_env_key']}/document/":
            return httpx.Response(200, json=ep["get_environment_document"]["response"])
        if m == "GET" and path_q == "/api/v1/html-500/":
            return httpx.Response(500, content=b"<!doctype html><html><title>Server Error (500)</title></html>")
        return httpx.Response(404, json={"detail": f"Unmocked: {m} {path_q}"})

    s = Settings(
        api_url=meta["api_url"],
        api_token="scrubbed-token",
        master_api_key="scrubbed-master",
        project_id=meta["project_id"],
        source_env_key="src_env_key_scrubbed_0001",
        source_env_id=1,
        target_env_key=meta["target_env_key"],
        target_env_id=meta["target_env_id"],
        db_path=Path("/tmp/unused_contract.db"),
    )
    client = FlagsmithClient(s, auth="token", max_retries=0)
    client._http.close()
    client._http = httpx.Client(transport=httpx.MockTransport(handler))
    return client, seen


def test_recorded_fixture_contains_no_live_secrets(bundle):
    raw_text = DEFAULT_FIXTURE.read_text()
    live_s = Settings.from_env()
    for secret in [live_s.api_token, live_s.master_api_key, live_s.source_env_key, live_s.target_env_key]:
        if secret:
            assert secret not in raw_text
    assert "admin@flagpromote.local" not in raw_text
    assert len(bundle["endpoints"]) == 14


def test_offline_contract_replay_all_client_endpoints(bundle):
    meta = bundle["meta"]
    ek = meta["target_env_key"]
    client, seen = _offline_client(bundle)
    try:
        # 1. get_environment
        env = client.get_environment(ek)
        assert env.id == meta["target_env_id"]
        assert env.api_key == ek
        assert env.minimum_change_request_approvals is None
        assert env.use_v2_feature_versioning is False

        # 2. list_features follows `next` URL across page 1 -> page 2
        feats = client.list_features(meta["target_env_id"])
        assert len(feats) == len(bundle["endpoints"]["list_features_page1"]["response"]["results"]) + len(
            bundle["endpoints"]["list_features_page2"]["response"]["results"]
        )
        assert any(f["name"] == meta["feature_std_name"] for f in feats)

        # 3. list_segments & _tag_labels
        segs = client.list_segments()
        assert any(sg["id"] == meta["segment_id"] for sg in segs)
        tags = _tag_labels(client)
        assert tags[meta["tag_id"]] == meta["tag_label"]

        # 4. feature_state_meta
        fs_meta = client.feature_state_meta(ek, meta["feature_std_id"])
        assert "updated_at" in fs_meta and "version" in fs_meta

        # 5. __future__ GET, PATCH (segment override), PUT (MV variants)
        cfg = client.get_flag(ek, meta["feature_std_id"], meta["feature_std_name"])
        assert cfg.enabled is False and cfg.value is not None and cfg.value.value == "v1"

        patched = client.patch_flag(
            ek, meta["feature_std_id"], bundle["endpoints"]["future_patch"]["request"]
        )
        assert patched["environment_default"]["enabled"] is True
        assert patched["segment_overrides"][0]["segment"]["id"] == meta["segment_id"]

        put_mv = client.put_flag(
            ek, meta["feature_mv_id"], bundle["endpoints"]["future_put_mv"]["request"]
        )
        assert len(put_mv["environment_default"]["variants"]) == 2

        # 6. evaluate_transient uses X-Environment-Key (never Authorization: Token)
        flags = client.evaluate_transient(ek, traits=[{"trait_key": "plan", "trait_value": "premium"}])
        assert any(fl["feature"]["name"] == meta["feature_std_name"] for fl in flags)
        id_reqs = [r for r in seen if r.url.path == "/api/v1/identities/"]
        assert len(id_reqs) == 1
        assert id_reqs[0].headers.get("X-Environment-Key") == ek
        assert "Authorization" not in id_reqs[0].headers

        # 7. /document/ structure contract matches T7 differential oracle expectations
        doc = client.api("GET", f"/environments/{ek}/document/")
        assert "feature_states" in doc and "segments" in doc["project"]

        # 8. Error contracts (400 duplicate priority, 409 CR, 404 not found, HTML 500)
        with pytest.raises(FlagsmithError) as e400:
            client.patch_flag(ek, meta["feature_std_id"], {
                "environment_default": {"enabled": True, "value": None},
                "segment_overrides": [
                    {"segment": {"id": 1}, "priority": 1, "enabled": True, "value": None},
                    {"segment": {"id": 2}, "priority": 1, "enabled": False, "value": None},
                ],
            })
        assert e400.value.status == 400 and e400.value.is_duplicate_priority

        with pytest.raises(FlagsmithError) as e409:
            client.patch_flag(ek, meta["feature_std_id"], {
                "environment_default": {"enabled": True, "value": {"type": "string", "value": "__cr__"}},
                "segment_overrides": [],
            })
        assert e409.value.status == 409 and e409.value.is_change_requests_enabled

        with pytest.raises(FlagsmithError) as e404:
            client.get_flag_raw(ek, 999999999)
        assert e404.value.status == 404

        with pytest.raises(FlagsmithError) as e500:
            client.api("GET", "/html-500/")
        assert e500.value.status == 500 and "Server Error (500)" in str(e500.value.body)
    finally:
        client.close()


def test_live_flagsmith_matches_recorded_contracts(_live, base_settings: Settings):
    issues = verify_live_against_fixture(base_settings, DEFAULT_FIXTURE)
    assert issues == [], f"Live Flagsmith drifted from recorded contracts: {issues}"


def test_scoped_schemathesis_called_endpoints_no_5xx(_live, base_settings: Settings):
    rc, output = run_scoped_schemathesis(base_settings, max_examples=5, seed=42)
    assert rc == 0, f"Scoped schemathesis failed:\n{output}"
