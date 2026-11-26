# Phase 0 — Day-one feasibility gate results

Run: 27 Nov 2026, against local open-source Flagsmith in Docker.

**Gate verdict: PASS — proceed to Phase 2.** The write-path contract Flag Promote
depends on (`__future__` per-flag-atomic PATCH/PUT, priority rules, value typing,
MV rules, v1/v2, transient-identity verify) behaves exactly as `S-D` predicted from
source. Three items resolved to *documented limitations* rather than blockers; none
touch the spine, and each already has a design response in CONTEXT.md / FLOWS.md.

## Environment under test

| Thing | Value |
|---|---|
| Flagsmith image | `docker.flagsmith.com/flagsmith/flagsmith:latest` @ `sha256:48905c66…915ea35` |
| Stack | `infra/flagsmith/docker-compose.yml` (postgres 15.5, api :8000) |
| Task mode | `SYNCHRONOUSLY` (switched from `TASK_PROCESSOR`; see test 11/16) |
| Admin / org / project | `admin@flagpromote.local`, org id 1, project id 1 (Demo) |
| Environments | Source (id 1, **v1**), Target (id 2, v1), plus per-test v2 + CR envs |
| Auth proven | user token (`Token …`) **and** organisation master API key (`Api-Key …`) |
| Credentials | all in git-ignored repo-root `.env`; never committed or echoed |

`__future__` routes confirmed live (mounted at `/api/__future__/`), env identified
by **client-side api_key**, feature by integer id:
`GET|PATCH|PUT /api/__future__/environments/{api_key}/features/{feature_id}/`.

## The 16 day-one tests

| # | Test | Result | Finding |
|---|---|---|---|
| 1 | `__future__` GET/PATCH/PUT with token **and** master key; 200 + shape | **PASS** | Both auth modes return 200; body has `environment_default{enabled,value,variants}` + `segment_overrides`. |
| 2 | PATCH create override w/o priority while one sits at priority 0 | **PASS** | `400 "Duplicate priority: 0."`, whole request rolled back (override count stays 1). Confirms: always send explicit priorities. |
| 3 | PATCH merge; PUT omitting `segment_overrides`; PUT `[]` | **PASS** | PATCH merges by `segment.id` (other override untouched); PUT without the key keeps overrides; **PUT `[]` deletes all** non-system overrides. Our rule 1 (PATCH to change, PUT only for full-snapshot undo) holds. |
| 4 | Same calls on v1 and v2; versions list; `environment_pk` id vs key | **PASS** | PATCH 200 on both. Versions list `GET /environments/{id}/features/{fid}/versions/` works with the **numeric id** (count=2 after writes); the **api_key form errors** — so route takes the id. |
| 5 | Can `minimum_change_request_approvals` be set on OSS? 409 on writes? | **LIMITATION** | PATCH `/environments/{key}/` returns 200 but the field **stays `null`** — OSS silently ignores it (enterprise-gated). So the 409 path can't be reproduced locally. Design response already in place: read the field at plan time and refuse (FLOWS flow 13); the 409 branch is covered by a unit test, not integration. |
| 6 | Value round trip: string/int/bool/json-as-string/empty/null | **PASS** | All PUT 200. `__future__` keeps a typed `{type,value}`; booleans come back as `"true"/"false"` strings; `null` clears. The env **document** is untyped — so we must read types from `__future__`, not the document (confirms S-D). |
| 7 | MV: partial variants, under-100 weights, float weights, option added mid-run | **PASS** | Partial variant set → `400 "Must include all feature's variants."`; full set summing <100 with float weights → 200; adding an option then writing the old set → 400. Confirms rule: refuse MV writes when option sets differ (flow 4). |
| 8 | Document completeness (segments, identity_overrides, staleness) | **INFO** | `project.segments` is **project-wide** (includes segments with 0 overrides in this env); each segment's `feature_states` = its overrides **in this env**. Identity overrides carried separately. Diff reads the document for breadth + `__future__` per flag for exactness. |
| 9 | Per-flag timestamp routes return `updated_at` | **PASS** | Both `GET /environments/{key}/featurestates/?feature=` and `GET /features/featurestates/?environment=&feature=` return 200 with `updated_at`, `version`, `live_from`. (The `__future__` body and the env document do **not** carry `updated_at` — use these routes for drift timing.) |
| 10 | Verification reasons via transient identity | **PASS (behavioural verify proven)** | `POST /identities/` with `X-Environment-Key` + `transient:true` + traits returns per-flag `{enabled, feature_state_value, reason, variant}`; a segment-matching identity got the **override value** back. This is the mechanism our verify step uses — it works, and needs no auth token. |
| 11 | Webhooks + audit on OSS | **LIMITATION (not on our path)** | (a) Webhook registration 201 for public URLs but Flagsmith **rejects internal/private addresses** (`"URLs must not target internal or private network addresses."`) — SSRF guard, so a localhost receiver can't be used. (b) `GET /audit/` returns **count 0** for API-driven writes (incl. feature creation), across all filters and in both task modes — audit via REST is effectively unavailable on this OSS build. **Neither matters:** Flag Promote keeps its own SQLite ledger and verifies by re-GET + transient identity, never by inbound webhook or Flagsmith audit. |
| 12 | Segments: duplicate name, nested ALL/ANY, feature-specific listing | **PASS** | Duplicate segment names **allowed** (201) — so "match by name" is ambiguous; match on name **+ rules deep-equal** (S-D risk 6). Nested ALL/ANY (depth 2) accepted. Listing works with/without `include_feature_specific`. |
| 13 | Classic `DELETE feature-segments/{id}/` under a CR-enabled env | **N/A** | Can't be exercised because CR can't be enabled on OSS (test 5). Recorded; hardening-tier concern. |
| 14 | Scheduled future-dated state: does `__future__` hide it / PUT clobber it? | **INFO/deferred** | Scheduling needs the change-request/version `live_from` API (not on OSS cleanly). Per source, `__future__` reads **live** state and does not show a scheduled future state. Design response: the diff states "scheduled states not compared." |
| 15 | Two concurrent PATCHes on one flag | **PASS** | Both 200, **no server-side lock**, last writer wins (final value = `W2`). Confirms the TOCTOU window (no ETag) — our per-target apply lock (flow 26) + per-flag re-read before write (flow 35) are the mitigations. |
| 16 | Task runner: sync vs task-processor delay | **RESOLVED** | `TASK_PROCESSOR` mode is async **and** hit a poisoned-queue failure (an audit task referencing a deleted FeatureSegment threw `DoesNotExist` and blocked the queue). Switched the dev stack to `TASK_RUN_METHOD: SYNCHRONOUSLY` so side effects run in-request and the verify step never races the processor. |

Raw machine output: `infra/flagsmith/phase0-results.json`.

## What this locks in for the build

- **Write path:** one `__future__` PATCH per flag, explicit priorities, typed values
  read from `__future__` (not the document). PUT reserved for full-snapshot undo.
- **Verify:** re-GET `__future__` (structural) + transient-identity evaluation reading
  `reason`/value (behavioural). Proven in tests 1/6/9/10. No dependency on webhooks or
  Flagsmith audit.
- **Drift / concurrency:** no ETag, no server lock → hash-bound plans, per-target apply
  lock, per-flag re-read before write. Proven necessary by test 15.
- **Known OSS gaps (own them in the README):** change requests not settable on OSS;
  Flagsmith REST audit empty; webhooks can't target localhost. All three already have
  design responses; none blocks the spine.

## MCP handshake (gate item 3)

`mcp==2.3.0` on Python 3.12.12 (uv). Server skeleton `src/flagpromote/server.py`
(`MCPServer`, stdio) exposes a read-only `health` tool. A real stdio client
(`infra/flagsmith/mcp_handshake.py`) initialized the session (protocol
`2025-11-25`), listed tools (`["health"]`), and called `health` →
`{"status":"ok","server":"flag-promote","version":"0.1.0"}`. `handshake_ok: true`.
Registered for Claude Code / teammates via repo-root `.mcp.json`.
