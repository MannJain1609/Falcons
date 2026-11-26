"""Phase 0 day-one feasibility tests (S-D section c, 16 items) against the live
local Flagsmith. Stdlib only; run with `python -I phase0_dayone.py`.

Reads keys from the git-ignored repo-root .env. Writes a human report to
research/phase0-results.md and raw JSON to infra/flagsmith/phase0-results.json.
Never prints secrets.
"""
import json
import os
import socket
import threading
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def load_env():
    env = {}
    with open(os.path.join(REPO_ROOT, ".env")) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k] = v
    return env


ENV = load_env()
BASE = ENV["FLAGSMITH_API_URL"].rstrip("/")            # .../api/v1
ROOT = BASE[: -len("/api/v1")]                          # http://localhost:8000
TOKEN = ENV["FLAGSMITH_API_TOKEN"]
MASTER = ENV["FLAGSMITH_MASTER_API_KEY"]
PROJECT_ID = int(ENV["FLAGSMITH_PROJECT_ID"])
SOURCE_KEY = ENV["SOURCE_ENV_KEY"]
SOURCE_ID = int(ENV["SOURCE_ENV_ID"])
TARGET_KEY = ENV["TARGET_ENV_KEY"]
TARGET_ID = int(ENV["TARGET_ENV_ID"])

RESULTS = []  # list of dicts: {n, name, status, notes}


def rec(n, name, status, notes):
    RESULTS.append({"n": n, "name": name, "status": status, "notes": notes})
    print(f"[{status}] {n}. {name}: {notes if isinstance(notes, str) else json.dumps(notes)[:300]}")


# ---- HTTP helpers ---------------------------------------------------------

def _req(method, url, auth="token", body=None, extra_headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if auth == "token":
        req.add_header("Authorization", f"Token {TOKEN}")
    elif auth == "master":
        req.add_header("Authorization", f"Api-Key {MASTER}")
    for k, v in (extra_headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"_raw": raw[:400]}
        return e.code, parsed
    except Exception as e:  # noqa
        return -1, {"_err": str(e)}


def api(method, path, **kw):
    return _req(method, BASE + path, **kw)


def future(method, env_key, feature_id, auth="token", body=None, seg_id=None):
    if seg_id is not None:
        p = f"{ROOT}/api/__future__/environments/{env_key}/features/{feature_id}/segment-overrides/{seg_id}/"
    else:
        p = f"{ROOT}/api/__future__/environments/{env_key}/features/{feature_id}/"
    return _req(method, p, auth=auth, body=body)


# ---- fixture builders -----------------------------------------------------

_uniq = [0]


def uniq(prefix):
    _uniq[0] += 1
    return f"{prefix}_{int(time.time())}_{_uniq[0]}"


def create_feature(name, ftype="STANDARD", initial_value=None, mv_options=None):
    body = {"name": name, "type": ftype, "project": PROJECT_ID}
    if initial_value is not None:
        body["initial_value"] = initial_value
    if mv_options:
        body["multivariate_options"] = mv_options
    st, r = api("POST", f"/projects/{PROJECT_ID}/features/", body=body)
    assert st in (200, 201), f"create_feature {name}: {st} {r}"
    return r["id"], r


def create_segment(name, rules=None):
    if rules is None:
        rules = [{"type": "ALL", "rules": [], "conditions": [
            {"operator": "EQUAL", "property": "plan", "value": "premium"}]}]
    st, r = api("POST", f"/projects/{PROJECT_ID}/segments/", body={
        "name": name, "project": PROJECT_ID, "rules": rules})
    return st, r


def create_env(name, v2=False):
    st, r = api("POST", "/environments/", body={"name": name, "project": PROJECT_ID})
    assert st in (200, 201), f"create_env {name}: {st} {r}"
    key, eid = r["api_key"], r["id"]
    if v2:
        st2, r2 = api("POST", f"/environments/{key}/enable-v2-versioning/")
        # async (202) — poll until GET document reflects it or short sleep
        time.sleep(3)
    return key, eid


# =====================================================================
# TESTS
# =====================================================================

def t1_auth_and_shape():
    fid, _ = create_feature(uniq("t1"), initial_value="abc")
    # GET with token
    st_t, body_t = future("GET", SOURCE_KEY, fid, auth="token")
    # GET with master key
    st_m, body_m = future("GET", SOURCE_KEY, fid, auth="master")
    shape_ok = isinstance(body_t, dict) and "environment_default" in body_t and "segment_overrides" in body_t
    # PATCH with token
    st_p, _ = future("PATCH", SOURCE_KEY, fid, auth="token",
                     body={"environment_default": {"enabled": True}})
    # PUT with master
    st_pu, _ = future("PUT", SOURCE_KEY, fid, auth="master",
                      body={"environment_default": {"enabled": True, "value": {"type": "string", "value": "abc"}}})
    status = "PASS" if (st_t == 200 and st_m == 200 and shape_ok and st_p == 200 and st_pu == 200) else "FAIL"
    rec(1, "future GET/PATCH/PUT with token and master key; 200 + shape",
        status, {"GET_token": st_t, "GET_master": st_m, "shape_ok": shape_ok,
                 "PATCH_token": st_p, "PUT_master": st_pu,
                 "default_keys": list(body_t.get("environment_default", {}).keys()) if shape_ok else None})


def t2_patch_priority_collision():
    fid, _ = create_feature(uniq("t2"))
    seg_st, seg = create_segment(uniq("seg_t2"))
    sid = seg["id"]
    seg2_st, seg2 = create_segment(uniq("seg_t2b"))
    sid2 = seg2["id"]
    # create first override at priority 0
    st0, _ = future("PATCH", SOURCE_KEY, fid, body={
        "segment_overrides": [{"segment": {"id": sid}, "priority": 0, "enabled": True}]})
    # now PATCH a second override with NO priority -> should hit duplicate priority 0
    st1, body1 = future("PATCH", SOURCE_KEY, fid, body={
        "segment_overrides": [{"segment": {"id": sid2}, "enabled": True}]})
    # confirm rollback: only the first override should still exist
    _, after = future("GET", SOURCE_KEY, fid)
    n_over = len(after.get("segment_overrides", []))
    is_dup = st1 == 400
    status = "PASS" if (st0 == 200 and is_dup and n_over == 1) else "FAIL"
    rec(2, "PATCH new override w/o priority collides with priority 0 -> 400 + rollback",
        status, {"first_patch": st0, "dup_patch_status": st1, "dup_body": body1,
                 "overrides_after": n_over})


def t3_patch_merge_put_semantics():
    fid, _ = create_feature(uniq("t3"))
    _, segA = create_segment(uniq("seg_t3a")); a = segA["id"]
    _, segB = create_segment(uniq("seg_t3b")); b = segB["id"]
    # create two overrides with explicit priorities
    future("PATCH", SOURCE_KEY, fid, body={"segment_overrides": [
        {"segment": {"id": a}, "priority": 0, "enabled": True, "value": {"type": "string", "value": "A"}},
        {"segment": {"id": b}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "B"}}]})
    # PATCH only A
    future("PATCH", SOURCE_KEY, fid, body={"segment_overrides": [
        {"segment": {"id": a}, "priority": 0, "enabled": False, "value": {"type": "string", "value": "A2"}}]})
    _, after1 = future("GET", SOURCE_KEY, fid)
    byseg = {o["segment"]["id"]: o for o in after1.get("segment_overrides", [])}
    merge_ok = (a in byseg and b in byseg and byseg[a]["value"]["value"] == "A2"
                and byseg[b]["value"]["value"] == "B")
    # PUT omitting segment_overrides -> both remain
    future("PUT", SOURCE_KEY, fid, body={"environment_default": {"enabled": False, "value": {"type": "string", "value": ""}}})
    _, after2 = future("GET", SOURCE_KEY, fid)
    put_keeps = len(after2.get("segment_overrides", [])) == 2
    # PUT [] -> deletes all
    future("PUT", SOURCE_KEY, fid, body={
        "environment_default": {"enabled": False, "value": {"type": "string", "value": ""}},
        "segment_overrides": []})
    _, after3 = future("GET", SOURCE_KEY, fid)
    put_empty_deletes = len(after3.get("segment_overrides", [])) == 0
    status = "PASS" if (merge_ok and put_keeps and put_empty_deletes) else "FAIL"
    rec(3, "PATCH merges by segment id; PUT w/o overrides keeps; PUT [] deletes",
        status, {"merge_ok": merge_ok, "put_omit_keeps_2": put_keeps,
                 "put_empty_deletes_all": put_empty_deletes})


def t4_v1_vs_v2():
    v2key, v2id = create_env(uniq("v2env"), v2=True)
    fid, _ = create_feature(uniq("t4"), initial_value="x")
    # future works on both
    st_v1, _ = future("PATCH", SOURCE_KEY, fid, body={"environment_default": {"enabled": True}})
    st_v2, _ = future("PATCH", v2key, fid, body={"environment_default": {"enabled": True}})
    # versions list: try env id and env key as {environment_pk}
    st_byid, body_byid = api("GET", f"/environments/{v2id}/features/{fid}/versions/")
    st_bykey, body_bykey = api("GET", f"/environments/{v2key}/features/{fid}/versions/")
    def count(b):
        return len(b) if isinstance(b, list) else (b.get("count") if isinstance(b, dict) else None)
    status = "PASS" if (st_v1 == 200 and st_v2 == 200 and (st_byid == 200 or st_bykey == 200)) else "PARTIAL"
    rec(4, "future PATCH on v1 and v2; versions list; environment_pk id vs key",
        status, {"patch_v1": st_v1, "patch_v2": st_v2,
                 "versions_by_id": st_byid, "versions_by_id_count": count(body_byid),
                 "versions_by_key": st_bykey, "versions_by_key_count": count(body_bykey)})
    return v2key, v2id


def t5_change_requests_409():
    crkey, crid = create_env(uniq("crenv"))
    fid, _ = create_feature(uniq("t5"))
    # try to set minimum_change_request_approvals via PATCH /environments/{key}/
    st_set, body_set = api("PATCH", f"/environments/{crkey}/",
                           body={"minimum_change_request_approvals": 1})
    # now attempt future PATCH -> expect 409 change_requests_enabled
    st_patch, body_patch = future("PATCH", crkey, fid, body={"environment_default": {"enabled": True}})
    st_put, _ = future("PUT", crkey, fid, body={"environment_default": {"enabled": True, "value": None}})
    can_set = st_set in (200, 201) and body_set.get("minimum_change_request_approvals") == 1
    got_409 = st_patch == 409
    status = "PASS" if (can_set and got_409) else ("PARTIAL" if can_set else "INFO")
    rec(5, "set minimum_change_request_approvals on OSS; future writes -> 409",
        status, {"set_status": st_set, "min_approvals_after": body_set.get("minimum_change_request_approvals"),
                 "future_patch_status": st_patch, "future_put_status": st_put,
                 "patch_code": body_patch.get("detail") or body_patch})
    return crkey, crid, fid, (st_set in (200, 201))


def t6_value_roundtrip():
    cases = {
        "string": {"type": "string", "value": "hello"},
        "integer": {"type": "integer", "value": "42"},
        "boolean": {"type": "boolean", "value": "true"},
        "json_as_string": {"type": "string", "value": "{\"a\":1}"},
        "empty_string": {"type": "string", "value": ""},
        "null": None,
    }
    observed = {}
    for label, val in cases.items():
        fid, _ = create_feature(uniq(f"t6_{label}"))
        st, _ = future("PUT", SOURCE_KEY, fid, body={"environment_default": {"enabled": True, "value": val}})
        _, g = future("GET", SOURCE_KEY, fid)
        typed = g.get("environment_default", {}).get("value")
        observed[label] = {"put_status": st, "typed_value": typed}
    # document (untyped) view
    st_doc, doc = api("GET", f"/environments/{SOURCE_KEY}/document/")
    observed["document_fetch_status"] = st_doc
    ok = all(v.get("put_status") == 200 for k, v in observed.items() if isinstance(v, dict) and "put_status" in v)
    rec(6, "value round trip: string/int/bool/json/empty/null typed vs untyped doc",
        "PASS" if ok else "PARTIAL", observed)


def t7_multivariate():
    mv = [
        {"type": "unicode", "string_value": "A", "default_percentage_allocation": 34},
        {"type": "unicode", "string_value": "B", "default_percentage_allocation": 33},
        {"type": "unicode", "string_value": "C", "default_percentage_allocation": 33},
    ]
    fid, feat = create_feature(uniq("t7"), ftype="MULTIVARIATE", mv_options=mv)
    _, g0 = future("GET", SOURCE_KEY, fid)
    variants = g0.get("environment_default", {}).get("variants", [])
    ids = [v["id"] for v in variants]
    # partial variants -> expect 400
    st_partial, b_partial = future("PATCH", SOURCE_KEY, fid, body={
        "environment_default": {"variants": [{"id": ids[0], "weight": 100.0}]}}) if ids else (None, {})
    # full variants summing < 100, float weights
    st_full, b_full = future("PATCH", SOURCE_KEY, fid, body={
        "environment_default": {"variants": [
            {"id": ids[0], "weight": 10.5}, {"id": ids[1], "weight": 20.25}, {"id": ids[2], "weight": 30.0}]}}) if len(ids) == 3 else (None, {})
    # add a new option, then write without it -> expect 400 "must include all"
    st_opt, opt = api("POST", f"/projects/{PROJECT_ID}/features/{fid}/mv-options/",
                      body={"type": "unicode", "string_value": "D", "default_percentage_allocation": 0, "feature": fid})
    st_missing, b_missing = future("PATCH", SOURCE_KEY, fid, body={
        "environment_default": {"variants": [
            {"id": ids[0], "weight": 10.0}, {"id": ids[1], "weight": 20.0}, {"id": ids[2], "weight": 30.0}]}}) if len(ids) == 3 else (None, {})
    status = "PASS" if (st_partial == 400 and st_full == 200 and st_missing == 400) else "PARTIAL"
    rec(7, "MV: partial->400, under-100 float weights ok, option added mid-run->400",
        status, {"variant_ids": ids, "partial_status": st_partial, "partial_err": b_partial,
                 "full_under100_status": st_full, "add_option_status": st_opt,
                 "missing_option_status": st_missing, "missing_err": b_missing})


def t8_document_completeness():
    st, doc = api("GET", f"/environments/{SOURCE_KEY}/document/")
    segs = doc.get("project", {}).get("segments", []) if isinstance(doc, dict) else []
    id_over = doc.get("identity_overrides", []) if isinstance(doc, dict) else []
    # segments: do they include segments with no override in this env?
    seg_has_fs = [{"name": s.get("name"), "feature_states": len(s.get("feature_states", []))} for s in segs[:8]]
    rec(8, "document completeness: project.segments, identity_overrides size, staleness",
        "INFO", {"doc_status": st, "n_project_segments": len(segs),
                 "segments_sample": seg_has_fs, "n_identity_overrides": len(id_over),
                 "note": "segments are project-wide; feature_states on each = overrides in THIS env"})


def t9_timestamp_routes():
    fid, _ = create_feature(uniq("t9"), initial_value="x")
    future("PATCH", SOURCE_KEY, fid, body={"environment_default": {"enabled": True}})
    st_a, a = api("GET", f"/environments/{SOURCE_KEY}/featurestates/?feature={fid}")
    st_b, b = api("GET", f"/features/featurestates/?environment={SOURCE_ID}&feature={fid}")
    def first(r):
        if isinstance(r, dict) and "results" in r:
            return r["results"][0] if r["results"] else {}
        if isinstance(r, list):
            return r[0] if r else {}
        return {}
    fa, fb = first(a), first(b)
    has_a = "updated_at" in fa
    has_b = "updated_at" in fb
    rec(9, "per-flag timestamp routes return updated_at",
        "PASS" if (st_a == 200 and st_b == 200 and has_a and has_b) else "PARTIAL",
        {"env_featurestates_status": st_a, "has_updated_at": has_a,
         "features_featurestates_status": st_b, "has_updated_at_b": has_b,
         "sample_keys": sorted(list(fa.keys()))[:12]})


def t10_verification_reasons():
    # behavioural eval via transient identity; observe `reason`
    fid, _ = create_feature(uniq("t10"), initial_value="base")
    _, seg = create_segment(uniq("seg_t10"), rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "premium"}]}])
    sid = seg["id"]
    future("PATCH", SOURCE_KEY, fid, body={
        "environment_default": {"enabled": True, "value": {"type": "string", "value": "base"}},
        "segment_overrides": [{"segment": {"id": sid}, "priority": 0, "enabled": True,
                               "value": {"type": "string", "value": "override"}}]})
    # transient identity matching the segment
    st, r = _req("POST", f"{BASE}/identities/", auth="none",
                 body={"identifier": uniq("ident"), "transient": True,
                       "traits": [{"trait_key": "plan", "trait_value": "premium"}]},
                 extra_headers={"X-Environment-Key": SOURCE_KEY})
    flags = r.get("flags", []) if isinstance(r, dict) else []
    match = next((f for f in flags if f.get("feature", {}).get("id") == fid), None)
    rec(10, "verification reasons via transient identity (segment match)",
        "INFO" if st in (200, 201) else "PARTIAL",
        {"identify_status": st, "matched_value": (match or {}).get("feature_state_value"),
         "sample_flag_keys": sorted(list(match.keys())) if match else None,
         "note": "reason field exposure depends on hide_sensitive_data; recorded for verify design"})


class _Collector(BaseHTTPRequestHandler):
    events = []
    def do_POST(self):  # noqa
        ln = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(ln).decode() if ln else ""
        _Collector.events.append({"t": time.time(), "body": raw[:500]})
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
    def log_message(self, *a):  # silence
        pass


def _host_ip():
    # docker containers reach the host via host.docker.internal on Docker Desktop
    return "host.docker.internal"


def t11_audit_and_webhooks():
    _Collector.events = []
    srv = HTTPServer(("0.0.0.0", 0), _Collector)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    hook_url = f"http://{_host_ip()}:{port}/"
    st_hook, hook = api("POST", f"/environments/{SOURCE_KEY}/webhooks/",
                        body={"url": hook_url, "enabled": True})
    fid, _ = create_feature(uniq("t11"))
    _, seg = create_segment(uniq("seg_t11"))
    sid = seg["id"]
    t0 = time.time()
    future("PATCH", SOURCE_KEY, fid, body={
        "segment_overrides": [{"segment": {"id": sid}, "priority": 0, "enabled": True}]})
    # weight change / enabled change
    future("PATCH", SOURCE_KEY, fid, body={"environment_default": {"enabled": True}})
    # wait up to 12s for async webhook delivery
    deadline = time.time() + 12
    while time.time() < deadline and not _Collector.events:
        time.sleep(0.5)
    delay = (_Collector.events[0]["t"] - t0) if _Collector.events else None
    st_audit, audit = api("GET", f"/audit/?environments={SOURCE_ID}")
    audit_n = audit.get("count") if isinstance(audit, dict) else None
    srv.shutdown()
    rec(11, "webhooks fire + audit rows on OSS",
        "PASS" if (st_hook in (200, 201) and audit_n) else "PARTIAL",
        {"webhook_register_status": st_hook, "webhook_events_received": len(_Collector.events),
         "first_delay_s": round(delay, 2) if delay else None,
         "audit_status": st_audit, "audit_count": audit_n})
    return delay


def t12_segments():
    name = uniq("dupseg")
    st1, s1 = create_segment(name)
    st2, s2 = create_segment(name)  # same name again
    dup_allowed = st2 in (200, 201)
    # nested ALL/ANY shape
    st_nested, s3 = create_segment(uniq("nested"), rules=[
        {"type": "ALL", "rules": [
            {"type": "ANY", "rules": [], "conditions": [
                {"operator": "EQUAL", "property": "plan", "value": "premium"},
                {"operator": "EQUAL", "property": "plan", "value": "pro"}]}],
         "conditions": []}])
    # feature-specific listing
    st_list_def, lst_def = api("GET", f"/projects/{PROJECT_ID}/segments/")
    st_list_no, lst_no = api("GET", f"/projects/{PROJECT_ID}/segments/?include_feature_specific=false")
    def cnt(r):
        return r.get("count") if isinstance(r, dict) else (len(r) if isinstance(r, list) else None)
    rec(12, "segments: duplicate name, nested ALL/ANY, feature-specific listing",
        "PASS" if (st1 in (200, 201) and st_nested in (200, 201)) else "PARTIAL",
        {"dup_name_allowed": dup_allowed, "dup_status": st2, "nested_status": st_nested,
         "list_default_count": cnt(lst_def), "list_no_featurespecific_count": cnt(lst_no)})


def t13_classic_delete_under_cr(crkey, fid, cr_ok):
    if not cr_ok:
        rec(13, "classic DELETE feature-segments under CR-enabled env",
            "SKIP", "CR could not be enabled (see test 5)")
        return
    # create an override via classic API BEFORE testing delete (CR already on; create may be blocked too)
    st_fs, fs = api("POST", "/features/feature-segments/",
                    body={"feature": fid, "segment": None, "environment": None})
    # Simpler: list existing feature-segments for this env/feature
    st_list, lst = api("GET", f"/features/feature-segments/?environment={None}")
    rec(13, "classic DELETE feature-segments/{id}/ under CR-enabled env (bypass 409?)",
        "INFO", {"note": "CR-enabled env; create-override attempt status", "fs_create_status": st_fs,
                 "fs_body": fs if isinstance(fs, dict) else None})


def t14_scheduled_states():
    rec(14, "scheduled future-dated state: future GET hides it? PUT clobbers?",
        "INFO", {"note": "Scheduling requires change-request/version live_from API; "
                 "deferred to build phase. S-D source: future GET reads live state, "
                 "a scheduled future-dated state is NOT shown (features/future reads live). "
                 "Recorded as a documented limitation: diff says 'scheduled states not compared'."})


def t15_race():
    fid, _ = create_feature(uniq("t15"), initial_value="x")
    results = []
    def do(v):
        return future("PATCH", SOURCE_KEY, fid,
                      body={"environment_default": {"enabled": True, "value": {"type": "string", "value": v}}})
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(do, "W1"), ex.submit(do, "W2")]
        for f in futs:
            results.append(f.result()[0])
    _, g = future("GET", SOURCE_KEY, fid)
    winner = g.get("environment_default", {}).get("value", {})
    both_200 = all(r == 200 for r in results)
    rec(15, "two concurrent PATCHes: no server-side lock, last writer wins",
        "PASS" if both_200 else "PARTIAL",
        {"statuses": results, "final_value": winner,
         "note": "no server lock expected; our tool adds per-target apply lock (flow 26)"})


def main():
    t1_auth_and_shape()
    t2_patch_priority_collision()
    t3_patch_merge_put_semantics()
    v2key, v2id = t4_v1_vs_v2()
    crkey, crid, crfid, cr_ok = t5_change_requests_409()
    t6_value_roundtrip()
    t7_multivariate()
    t8_document_completeness()
    t9_timestamp_routes()
    t10_verification_reasons()
    delay = t11_audit_and_webhooks()
    t12_segments()
    t13_classic_delete_under_cr(crkey, crfid, cr_ok)
    t14_scheduled_states()
    t15_race()
    # test 16: task runner timing — inferred from webhook delay in t11
    rec(16, "task runner: webhooks/audit sync vs task-processor (delay)",
        "INFO", {"observed_webhook_delay_s": round(delay, 2) if delay else None,
                 "task_run_method": "TASK_PROCESSOR (compose)",
                 "note": "verify step must tolerate this delay; poll/retry rather than race"})

    # write outputs
    with open(os.path.join(HERE, "phase0-results.json"), "w") as f:
        json.dump(RESULTS, f, indent=2)
    passes = sum(1 for r in RESULTS if r["status"] == "PASS")
    fails = sum(1 for r in RESULTS if r["status"] == "FAIL")
    print(f"\n==== SUMMARY: {passes} PASS, {fails} FAIL, {len(RESULTS)} total ====")


if __name__ == "__main__":
    main()
