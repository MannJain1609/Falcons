#!/usr/bin/env python3
"""Record & re-verify live Flagsmith HTTP contracts used by FlagsmithClient.

Usage:
    uv run python scripts/reverify_flagsmith_contracts.py           # verify live Flagsmith vs fixture
    uv run python scripts/reverify_flagsmith_contracts.py --record  # refresh scrubbed fixture
    uv run python scripts/reverify_flagsmith_contracts.py --schemathesis
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

import httpx

from flagpromote.client import FlagsmithClient, FlagsmithError
from flagpromote.config import Settings

DEFAULT_FIXTURE = (
    Path(__file__).resolve().parent.parent
    / "tests"
    / "depth"
    / "fixtures"
    / "flagsmith_contracts.json"
)

SCRUBBED_API_URL = "https://flagsmith.example/api/v1"
SCRUBBED_SOURCE_KEY = "src_env_key_scrubbed_0001"
SCRUBBED_TARGET_KEY = "tgt_env_key_scrubbed_0002"
SCRUBBED_UUID = "00000000-0000-4000-8000-000000000000"


def _scrub(obj: Any, secrets: list[str], env_keys: dict[str, str], base_url: str) -> Any:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if k == "email" and isinstance(v, str):
                out[k] = "user@example.test"
            elif k in ("uuid",) and isinstance(v, str):
                out[k] = SCRUBBED_UUID
            else:
                out[k] = _scrub(v, secrets, env_keys, base_url)
        return out
    if isinstance(obj, list):
        return [_scrub(x, secrets, env_keys, base_url) for x in obj]
    if isinstance(obj, str):
        s = obj
        if base_url:
            s = s.replace(base_url, SCRUBBED_API_URL)
        for real_k, sub_k in env_keys.items():
            if real_k:
                s = s.replace(real_k, sub_k)
        for sec in secrets:
            if sec:
                s = s.replace(sec, "REDACTED")
        return s
    return obj


def _shape(obj: Any) -> Any:
    """Summarize structural type schema of JSON responses for drift checks."""
    if obj is None:
        return "null"
    if isinstance(obj, bool):
        return "bool"
    if isinstance(obj, int):
        return "int"
    if isinstance(obj, float):
        return "float"
    if isinstance(obj, str):
        return "str"
    if isinstance(obj, list):
        if not obj:
            return ["empty"]
        # Merge dict schemas across items or use first element
        if all(isinstance(x, dict) for x in obj):
            merged: dict[str, Any] = {}
            for item in obj:
                for k, v in item.items():
                    if k not in merged or merged[k] == "null":
                        merged[k] = _shape(v)
            return [merged]
        return [_shape(obj[0])]
    if isinstance(obj, dict):
        return {k: _shape(v) for k, v in obj.items()}
    return type(obj).__name__


def _collect_live_contracts(s: Settings) -> dict[str, Any]:
    """Run all endpoints called by FlagsmithClient against live Flagsmith on disposable objects."""
    uid = uuid.uuid4().hex[:8]
    c = FlagsmithClient(s, auth="token")
    env_keys = {s.source_env_key: SCRUBBED_SOURCE_KEY, s.target_env_key: SCRUBBED_TARGET_KEY}
    secrets = [s.api_token, s.master_api_key]
    created_fids: list[int] = []
    created_sids: list[int] = []
    created_tids: list[int] = []

    try:
        tag = c.create_tag(s.project_id, f"fp_contract_{uid}_tag")
        created_tids.append(tag["id"])
        seg1 = c.create_segment(
            s.project_id,
            f"fp_contract_{uid}_seg1",
            rules=[{"type": "ALL", "rules": [], "conditions": [
                {"operator": "EQUAL", "property": "plan", "value": "premium"}
            ]}],
        )
        seg2 = c.create_segment(s.project_id, f"fp_contract_{uid}_seg2")
        created_sids.extend([seg1["id"], seg2["id"]])

        f_std = c.create_feature(
            s.project_id, f"fp_contract_{uid}_std", initial_value="v1", tags=[tag["id"]]
        )
        f_mv = c.create_feature(
            s.project_id,
            f"fp_contract_{uid}_mv",
            ftype="MULTIVARIATE",
            mv_options=[
                {"default_percentage_allocation": 20.0, "type": "unicode", "string_value": "ctrl"},
                {"default_percentage_allocation": 80.0, "type": "unicode", "string_value": "treat"},
            ],
        )
        created_fids.extend([f_std["id"], f_mv["id"]])
        fid_std = f_std["id"]
        fid_mv = f_mv["id"]

        # Seed initial state + segment override on target
        c.patch_flag(s.target_env_key, fid_std, {
            "environment_default": {"enabled": False, "value": {"type": "string", "value": "v1"}},
            "segment_overrides": [],
        })
        mv_raw0 = c.get_flag_raw(s.target_env_key, fid_mv)
        mv_vars = [{"id": v["id"], "weight": w} for v, w in zip(mv_raw0["environment_default"]["variants"], [35.0, 65.0])]

        ek = s.target_env_key
        pid = s.project_id
        eid = s.target_env_id

        # 1. GET /environments/{api_key}/
        r_env = c.api("GET", f"/environments/{ek}/")

        # 2. GET /projects/{project_id}/features/?environment={env_id}&page_size=4 (page 1 & final page 2)
        r_feat_p1 = c.api("GET", f"/projects/{pid}/features/?environment={eid}&page_size=4")
        p2_path = r_feat_p1["next"][len(s.api_url):] if r_feat_p1.get("next") else None
        r_feat_p2 = c.api("GET", p2_path) if p2_path else {"count": 0, "next": None, "previous": None, "results": []}

        # 3. GET /projects/{project_id}/segments/
        r_segs = c.api("GET", f"/projects/{pid}/segments/")

        # 4. GET /projects/{project_id}/tags/
        r_tags = c.api("GET", f"/projects/{pid}/tags/")

        # 5. GET /environments/{api_key}/featurestates/?feature={fid}
        r_fs = c.api("GET", f"/environments/{ek}/featurestates/?feature={fid_std}")

        # 6. GET /api/__future__/environments/{ek}/features/{fid}/
        r_fut_get = c.get_flag_raw(ek, fid_std)

        # 7. PATCH /api/__future__/environments/{ek}/features/{fid}/
        patch_req = {
            "environment_default": {"enabled": True, "value": {"type": "string", "value": "v2"}},
            "segment_overrides": [{
                "segment": {"id": seg1["id"]},
                "priority": 1,
                "enabled": True,
                "value": {"type": "string", "value": "vip-on"},
            }],
        }
        r_fut_patch = c.patch_flag(ek, fid_std, patch_req)

        # 8. PUT /api/__future__/environments/{ek}/features/{fid_mv}/ (with MV variants)
        put_req = {
            "environment_default": {"enabled": True, "value": None, "variants": mv_vars},
            "segment_overrides": [],
        }
        r_fut_put_mv = c.put_flag(ek, fid_mv, put_req)

        # 9. POST /api/v1/identities/ (SDK header, transient=True, matching segment override)
        r_eval = c._request(
            "POST",
            f"{s.api_url}/identities/",
            body={"identifier": f"fp-contract-{uid}", "transient": True,
                  "traits": [{"trait_key": "plan", "trait_value": "premium"}]},
            env_key=ek,
        )

        # 10. GET /api/v1/environments/{ek}/document/
        r_doc = c.api("GET", f"/environments/{ek}/document/")

        # 11. Error contract: 400 duplicate priority
        err_dup: dict[str, Any] = {}
        try:
            c.patch_flag(ek, fid_std, {
                "environment_default": {"enabled": True, "value": None},
                "segment_overrides": [
                    {"segment": {"id": seg1["id"]}, "priority": 1, "enabled": True, "value": None},
                    {"segment": {"id": seg2["id"]}, "priority": 1, "enabled": False, "value": None},
                ],
            })
        except FlagsmithError as e:
            err_dup = {"status": e.status, "body": e.body}

        # 12. Error contract: 404 missing feature on __future__
        err_404: dict[str, Any] = {}
        try:
            c.get_flag_raw(ek, 999999999)
        except FlagsmithError as e:
            err_404 = {"status": e.status, "body": e.body}

        raw_contracts: dict[str, Any] = {
            "get_environment": {
                "method": "GET",
                "path": f"/api/v1/environments/{SCRUBBED_TARGET_KEY}/",
                "status": 200,
                "response": r_env,
            },
            "list_features_page1": {
                "method": "GET",
                "path": f"/api/v1/projects/{pid}/features/?environment={eid}&page_size=4",
                "status": 200,
                "response": r_feat_p1,
            },
            "list_features_page2": {
                "method": "GET",
                "path": f"/api/v1/projects/{pid}/features/?environment={eid}&page=2&page_size=4",
                "status": 200,
                "response": r_feat_p2,
            },
            "list_segments": {
                "method": "GET",
                "path": f"/api/v1/projects/{pid}/segments/",
                "status": 200,
                "response": r_segs,
            },
            "list_tags": {
                "method": "GET",
                "path": f"/api/v1/projects/{pid}/tags/",
                "status": 200,
                "response": r_tags,
            },
            "feature_state_meta": {
                "method": "GET",
                "path": f"/api/v1/environments/{SCRUBBED_TARGET_KEY}/featurestates/?feature={fid_std}",
                "status": 200,
                "response": r_fs,
            },
            "future_get": {
                "method": "GET",
                "path": f"/api/__future__/environments/{SCRUBBED_TARGET_KEY}/features/{fid_std}/",
                "status": 200,
                "response": r_fut_get,
            },
            "future_patch": {
                "method": "PATCH",
                "path": f"/api/__future__/environments/{SCRUBBED_TARGET_KEY}/features/{fid_std}/",
                "request": patch_req,
                "status": 200,
                "response": r_fut_patch,
            },
            "future_put_mv": {
                "method": "PUT",
                "path": f"/api/__future__/environments/{SCRUBBED_TARGET_KEY}/features/{fid_mv}/",
                "request": put_req,
                "status": 200,
                "response": r_fut_put_mv,
            },
            "evaluate_transient": {
                "method": "POST",
                "path": "/api/v1/identities/",
                "auth_header": "X-Environment-Key",
                "request": {
                    "identifier": "fp-contract-verify",
                    "transient": True,
                    "traits": [{"trait_key": "plan", "trait_value": "premium"}],
                },
                "status": 200,
                "response": r_eval,
            },
            "get_environment_document": {
                "method": "GET",
                "path": f"/api/v1/environments/{SCRUBBED_TARGET_KEY}/document/",
                "status": 200,
                "response": r_doc,
            },
            "future_duplicate_priority_400": {
                "method": "PATCH",
                "path": f"/api/__future__/environments/{SCRUBBED_TARGET_KEY}/features/{fid_std}/",
                "status": err_dup.get("status"),
                "response": err_dup.get("body"),
            },
            "future_not_found_404": {
                "method": "GET",
                "path": f"/api/__future__/environments/{SCRUBBED_TARGET_KEY}/features/999999999/",
                "status": err_404.get("status"),
                "response": err_404.get("body"),
            },
            "future_change_requests_enabled_409": {
                "source": "documented_enterprise_contract",
                "method": "PATCH",
                "path": f"/api/__future__/environments/{SCRUBBED_TARGET_KEY}/features/{fid_std}/",
                "status": 409,
                "response": {"detail": "change_requests_enabled"},
            },
        }
        scrubbed = _scrub(raw_contracts, secrets, env_keys, s.api_url)
        return {
            "meta": {
                "feature_std_id": fid_std,
                "feature_std_name": f_std["name"],
                "feature_mv_id": fid_mv,
                "feature_mv_name": f_mv["name"],
                "segment_id": seg1["id"],
                "segment_name": seg1["name"],
                "tag_id": tag["id"],
                "tag_label": tag["label"],
                "project_id": pid,
                "target_env_id": eid,
                "target_env_key": SCRUBBED_TARGET_KEY,
                "api_url": SCRUBBED_API_URL,
            },
            "endpoints": scrubbed,
        }
    finally:
        for fid in created_fids:
            try:
                c.api("DELETE", f"/projects/{s.project_id}/features/{fid}/")
            except Exception:
                pass
        for sid in created_sids:
            try:
                c.api("DELETE", f"/projects/{s.project_id}/segments/{sid}/")
            except Exception:
                pass
        for tid in created_tids:
            try:
                c.api("DELETE", f"/projects/{s.project_id}/tags/{tid}/")
            except Exception:
                pass
        c.close()


def _compare_shapes(expected: Any, actual: Any, path: str = "$") -> list[str]:
    """Compare required contract fields/types between recorded fixture and live Flagsmith."""
    diffs: list[str] = []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"{path}: expected dict, got {actual!r}"]
        for k, ev in expected.items():
            if k not in actual:
                diffs.append(f"{path}.{k}: missing key in live response")
                continue
            av = actual[k]
            if ev == "null" or av == "null":
                continue
            if ev in ("int", "float") and av in ("int", "float"):
                continue
            diffs.extend(_compare_shapes(ev, av, f"{path}.{k}"))
        return diffs
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return [f"{path}: expected list, got {actual!r}"]
        if expected == ["empty"] or actual == ["empty"]:
            return diffs
        diffs.extend(_compare_shapes(expected[0], actual[0], f"{path}[0]"))
        return diffs
    if expected != actual:
        if expected in ("int", "float") and actual in ("int", "float"):
            return diffs
        diffs.append(f"{path}: expected type {expected}, got {actual}")
    return diffs


def verify_live_against_fixture(s: Settings, fixture_path: Path = DEFAULT_FIXTURE) -> list[str]:
    recorded = json.loads(fixture_path.read_text())["endpoints"]
    live = _collect_live_contracts(s)["endpoints"]
    issues: list[str] = []
    for name, rec in recorded.items():
        if rec.get("source") == "documented_enterprise_contract":
            continue
        cur = live.get(name)
        if cur is None:
            issues.append(f"{name}: missing from live capture")
            continue
        if rec["status"] != cur["status"]:
            issues.append(f"{name}: status {cur['status']} != recorded {rec['status']}")
            continue
        issues.extend(_compare_shapes(_shape(rec["response"]), _shape(cur["response"]), path=name))
    return issues


def _schemathesis_launcher() -> list[str] | None:
    """Resolve how to launch schemathesis. `uvx` is the happy path, but on machines
    where only the `uv` binary is installed (no `uvx` shim on PATH) fall back to
    `uv tool run`. Returns None if neither is available, so callers can skip cleanly."""
    import shutil
    if shutil.which("uvx"):
        return ["uvx", "schemathesis", "run"]
    uv = shutil.which("uv")
    if uv:
        return [uv, "tool", "run", "schemathesis", "run"]
    return None


def run_scoped_schemathesis(s: Settings, *, max_examples: int = 10, seed: int = 42) -> tuple[int, str]:
    """Run schemathesis (--checks not_a_server_error) scoped strictly to client-called endpoints
    on a disposable Flagsmith environment + feature, leaving Source/Target/demo untouched."""
    c = FlagsmithClient(s, auth="token")
    uid = uuid.uuid4().hex[:8]
    env = c.create_environment(f"fp_schema_{uid}", s.project_id)
    feat = c.create_feature(s.project_id, f"fp_schema_feat_{uid}", initial_value="v1")
    ek, fid, eid = env["api_key"], feat["id"], env["id"]
    try:
        spec = httpx.get(f"{s.api_url}/swagger.json", timeout=15.0).json()
        # Only operations actually exercised by FlagsmithClient (+ /document/ oracle),
        # with query parameters bounded to valid domain values that FlagsmithClient can emit.
        keep = {
            "/api/__future__/environments/{environment_key}/features/{feature_id}/": ["get", "patch", "put"],
            "/api/v1/projects/{project_pk}/features/": ["get"],
            "/api/v1/environments/{api_key}/": ["get"],
            "/api/v1/environments/{api_key}/document/": ["get"],
            "/api/v1/projects/{project_pk}/segments/": ["get"],
            "/api/v1/environments/{environment_api_key}/featurestates/": ["get"],
            "/api/v1/projects/{project_pk}/tags/": ["get"],
            "/api/v1/identities/": ["post"],
        }

        def _patch_params(params: list[dict[str, Any]], path_tmpl: str) -> list[dict[str, Any]]:
            out = []
            for p in params:
                p = json.loads(json.dumps(p))
                if p.get("in") == "path":
                    n = p["name"]
                    if n == "project_pk":
                        p["schema"] = {"type": "integer", "enum": [s.project_id]}
                    elif n in ("environment_key", "api_key", "environment_api_key"):
                        p["schema"] = {"type": "string", "enum": [ek]}
                    elif n == "feature_id":
                        p["schema"] = {"type": "integer", "enum": [fid]}
                elif p.get("in") == "query":
                    n = p["name"]
                    if path_tmpl == "/api/v1/projects/{project_pk}/features/":
                        # client.list_features only sends environment & page_size
                        if n not in ("environment", "page", "page_size"):
                            continue
                        if n == "environment":
                            p["schema"] = {"type": "integer", "enum": [eid]}
                        elif n == "page_size":
                            p["schema"] = {"type": "integer", "minimum": 1, "maximum": 100}
                        elif n == "page":
                            p["schema"] = {"type": "integer", "minimum": 1, "maximum": 3}
                    elif path_tmpl == "/api/v1/projects/{project_pk}/segments/":
                        # client.list_segments only sends include_feature_specific
                        if n != "include_feature_specific":
                            continue
                    elif path_tmpl == "/api/v1/environments/{environment_api_key}/featurestates/":
                        if n not in ("feature", "page", "page_size"):
                            continue
                        if n == "feature":
                            p["schema"] = {"type": "integer", "enum": [fid]}
                        elif n == "page_size":
                            p["schema"] = {"type": "integer", "minimum": 1, "maximum": 100}
                        elif n == "page":
                            p["schema"] = {"type": "integer", "minimum": 1, "maximum": 3}
                out.append(p)
            return out

        filtered = dict(spec)
        new_paths: dict[str, Any] = {}
        for p, methods in keep.items():
            path_item: dict[str, Any] = {}
            orig_item = spec["paths"].get(p, {})
            if "parameters" in orig_item:
                path_item["parameters"] = _patch_params(orig_item["parameters"], p)
            for m in methods:
                if m in orig_item:
                    op = json.loads(json.dumps(orig_item[m]))
                    if "parameters" in op:
                        op["parameters"] = _patch_params(op["parameters"], p)
                    path_item[m] = op
            new_paths[p] = path_item
        filtered["paths"] = new_paths

        root_url = s.api_url[:-len("/api/v1")] if s.api_url.endswith("/api/v1") else s.api_url
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
            json.dump(filtered, tf)
            spec_path = tf.name
        launcher = _schemathesis_launcher()
        if launcher is None:
            return 0, "SKIPPED: neither `uvx` nor `uv` is on PATH to launch schemathesis"
        try:
            res = subprocess.run(
                [
                    *launcher, spec_path,
                    "--url", root_url,
                    "--checks", "not_a_server_error",
                    "--phases", "examples,coverage,fuzzing",
                    "--mode", "positive",
                    "--max-examples", str(max_examples),
                    "--seed", str(seed), "--generation-database", "none",
                    "--output-sanitize", "true",
                    "-H", f"Authorization: Token {s.api_token}",
                    "-H", f"X-Environment-Key: {ek}",
                ],
                capture_output=True,
                text=True,
                cwd=tempfile.gettempdir(),
                timeout=120,
            )
            return res.returncode, res.stdout + ("\n" + res.stderr if res.stderr else "")
        finally:
            os.unlink(spec_path)
    finally:
        try:
            c.api("DELETE", f"/environments/{ek}/")
        except Exception:
            pass
        try:
            c.api("DELETE", f"/projects/{s.project_id}/features/{fid}/")
        except Exception:
            pass
        c.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="Record or re-verify Flagsmith HTTP API contracts.")
    ap.add_argument("--record", action="store_true", help="Record scrubbed fixtures from live Flagsmith")
    ap.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    ap.add_argument("--schemathesis", action="store_true", help="Also run scoped schemathesis --checks not_a_server_error")
    args = ap.parse_args()

    s = Settings.from_env()
    if args.record:
        bundle = _collect_live_contracts(s)
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(json.dumps(bundle, indent=2, sort_keys=False) + "\n")
        print(f"Wrote {len(bundle['endpoints'])} scrubbed contract recordings to {args.fixture}")
        return 0

    issues = verify_live_against_fixture(s, args.fixture)
    if issues:
        print("CONTRACT DRIFT DETECTED:")
        for issue in issues:
            print(" -", issue)
        return 1
    print(f"Live Flagsmith matches {args.fixture} across all recorded endpoints.")

    if args.schemathesis:
        rc, out = run_scoped_schemathesis(s)
        print(out)
        return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
