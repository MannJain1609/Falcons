# Flag Promote — Technical Design

Companion to `docs/product-design.md`. Authoritative Flagsmith behavior is `research/phase0-results.md` (verified live, 27 Nov 2026) which overrides the spec where they differ; API shapes are from `research/phase1/S-D-promotion-contract.md`.

## Goals / non-goals

**Goals:** promote a Flagsmith flag's full config (enabled, typed value, multivariate weights, segment overrides) between two environments of one project, gated by second-person approval, with a verifiable apply and a full-snapshot undo. Front doors: MCP (stdio) and CLI. State survives restarts.

**Non-goals:** scheduling/background workers, Slack, cross-project copy, web UI, grants/expiry/customer overrides, identity-override promotion (invisible to our read path — stated as a limitation).

## Context (C4 level 1)

```mermaid
flowchart LR
    R[Requester] -->|plain English| MCP[Flag Promote MCP server]
    R -->|CLI verbs| CLI[flagpromote CLI]
    A[Approver] -->|out-of-band approve| CLI
    MCP --> CORE[Core library]
    CLI --> CORE
    CORE -->|REST + __future__| FS[(Local Flagsmith OSS)]
    CORE --> DB[(SQLite: plans, journal, ledger, snapshots)]
```

## Containers (C4 level 2)

```mermaid
flowchart TB
    subgraph Frontends
        MCP[server.py — MCP tools]
        CLI[cli.py — Typer verbs]
    end
    subgraph Core[Core library]
        PLN[planner.py]
        DIF[diff.py]
        HSH[hashing.py]
        SM[statemachine.py]
        APR[approval.py]
        APL[apply.py]
        VER[verify.py]
        UND[undo.py]
        ST[store.py]
        CL[client.py]
    end
    MCP --> PLN & DIF & VER & ST
    CLI --> PLN & DIF & APR & APL & VER & UND & ST
    PLN --> DIF --> CL
    PLN --> HSH
    APL --> CL & ST & SM
    APR --> SM & ST
    VER --> CL
    UND --> PLN & ST
    ST --> SQLITE[(flagpromote.db)]
    CL --> FLAGSMITH[(Flagsmith :8000)]
```

## Plan state machine

Source of truth: `research/phase1/FLOWS.md`. Terminal states are immutable; any edit returns a plan to `PLANNED` and voids approvals.

| From | Event | To | Guard |
|---|---|---|---|
| — | `plan` created | `PLANNED` | no other pending plan for any flag+target in scope (else blocked, flow 28) |
| `PLANNED` | approve | `APPROVED` | approver ∈ allowlist for target; approver ≠ requester ≠ any editor; not expired |
| `PLANNED` | reject (reason required) | `REJECTED` | reviewer ≠ nothing written |
| `PLANNED` | withdraw | `WITHDRAWN` | author only |
| `PLANNED` | edit | `PLANNED` | voids any approval, re-hashes |
| any pre-apply | source/target drift, competing apply, TTL expiry | `VOIDED` | — |
| `APPROVED` | apply starts | `APPLYING` | plan hash still matches both sides; apply lock acquired |
| `APPLYING` | all flags written | `APPLIED` | per-flag atomic |
| `APPLYING` | a flag fails | `FAILED` | halt-on-first-error; journal intact |
| `APPLIED` | verify confirms | `VERIFIED` | structural + behavioural match |
| `APPLIED` | verify contradicts | `CONTRADICTED` | offers undo |
| `APPLIED`/`FAILED` | undo plan applied | `UNDONE` | undo is itself an approved plan |

`REJECTED`, `WITHDRAWN`, `VOIDED`, `VERIFIED`, `CONTRADICTED`, `UNDONE`, `FAILED` are terminal (FAILED can still route to resume/undo via a *new* operation, not a transition). The machine is implemented as an explicit transition table and covered by a Hypothesis stateful test.

## Flagsmith integration contract (verified Phase 0)

- **Write:** one `PATCH /api/__future__/environments/{env_api_key}/features/{feature_id}/` per flag = one DB transaction (atomic). Body carries `environment_default{enabled,value:{type,value},variants}` and `segment_overrides[{segment:{id},priority,enabled,value,variants}]`.
- **PATCH vs PUT:** PATCH merges segment overrides by `segment.id`; **PUT replaces** (unnamed overrides deleted, `[]` deletes all). We use **PATCH to apply changes** and **PUT only for full-snapshot undo** (and show every deletion explicitly). Always send explicit override priorities (missing priority on create → `400 Duplicate priority`, whole request rolled back).
- **Types:** typed values live in `__future__` (`{type,value}`, booleans as `"true"/"false"`); the environment document is untyped — read types from `__future__`.
- **Multivariate:** a write must include *all* of a feature's variants (partial → 400); refuse promotion when the two environments' option sets differ.
- **No ETag, no server lock:** concurrent writes = last-writer-wins. Mitigations: hash-bound plans, a per-target apply lock, and a per-flag re-GET-and-compare immediately before each write (documented millisecond TOCTOU window).
- **Verify:** (1) structural — re-GET `__future__` for the target and deep-equal the intended object; (2) behavioural — `POST /api/v1/identities/` with `X-Environment-Key` + `transient:true` + traits, reading each flag's `enabled`/value/`reason`.
- **Drift timing:** `updated_at`/`version` come from `GET /environments/{key}/featurestates/?feature=` (not from `__future__` or the document).
- **OSS gaps (own in README):** change requests not settable on OSS (flow 13 refuses via pre-flight read; 409 branch unit-tested); Flagsmith REST `/audit/` empty for API writes (we keep our own ledger); webhooks reject private/localhost URLs (verify polls). Dev stack runs `TASK_RUN_METHOD: SYNCHRONOUSLY`.
- **Auth:** user token (`Authorization: Token …`) or org master API key (`Authorization: Api-Key …`); both verified.

## MCP tool surface

No agent-callable approve tool (separation of duties). Annotations follow the MCP `ToolAnnotations` hints.

| Tool | readOnlyHint | Notes |
|---|---|---|
| `health` | true | liveness (Phase 0 skeleton) |
| `diff(source, target, [tag], [flag])` | true | standalone comparison |
| `plan(source, target, [tag]/[flag], reason)` | false | creates a PLANNED plan; returns the diff + plan id + hash |
| `plan_status(plan_id)` | true | current state, staleness, who may approve |
| `apply(plan_id)` | false | refuses unless APPROVED and hash still matches; idempotent on plan id |
| `verify(plan_id)` | true | re-evaluates; returns confirmed/contradicted/inconclusive |
| `ledger(filters)` | true | query history |

`approve`/`reject`/`withdraw`/`undo` are **CLI-only** (out-of-band, human identity). Apply is marked non-read-only and, in clients that support it, `requiresUserInteraction` on submit.

## Storage (SQLite, `./flagpromote.db`)

- `plans(id, source_env, target_env, state, plan_hash, reason, requester, created_at, expires_at)`
- `plan_items(plan_id, feature_id, feature_name, action, before_json, after_json, refused_reason)`
- `snapshots(plan_id, feature_id, full_future_json)` — pre-apply exact state for undo
- `approvals(plan_id, actor, decision, reason, at)` — includes voided-approval events
- `journal(plan_id, feature_id, status, detail, at)` — applied/failed/untouched/changed-during-apply
- `locks(target_env, holder, heartbeat_at, plan_id)` — per-target apply lock
- `ledger` is a view over plans + approvals + journal.

Time is injected (a `Clock`) everywhere for testable TTL/expiry; freezegun as fallback.

## Approval protocol

1. A plan is bound to `plan_hash` = canonical hash of in-scope stable fields of **both** source and target (never ids, timestamps, or version numbers — flow 23).
2. Approve requires: approver in the target's allowlist (siddhesh/mann/vedang for the demo); approver ∉ {requester, editors, api-key-actors-for-them}; plan not expired (TTL 24h); state `PLANNED`.
3. Approval records the hash it approved. Apply re-checks the live hash of both sides; any mismatch ⇒ refuse ("source changed" vs "target changed" vs "wrong environment" are distinct errors).
4. Apply is idempotent on plan id (second call returns the first result, writes nothing).

## Alternatives considered

- **Classic REST (feature-segments + featurestates) instead of `__future__`:** ~3 non-atomic calls per override; rejected except as a fallback (`S-D` §2).
- **Version-history revert for undo:** no "revert to version" route exists and it's v2-only; we keep our own JSON snapshot for both v1 and v2 (ADR-3).
- **Flagsmith audit log as the ledger:** empty over REST on OSS (Phase 0); we keep our own (ADR-4).
- **Optimistic ETag concurrency:** Flagsmith exposes none; replaced by hash-binding + apply lock + per-flag re-read (ADR-2).

## ADRs (one line each — Nygard)

- **ADR-1 `__future__` as the write path.** Atomic per flag, one call, handles v1+v2. *Status: accepted.*
- **ADR-2 Hash-bound plans, no ETag.** Approval binds to a content hash of both sides; drift ⇒ refuse + re-plan. *Accepted.*
- **ADR-3 Own JSON snapshot for undo.** Version history is v2-only and can't un-publish. *Accepted.*
- **ADR-4 Own SQLite ledger.** Flagsmith REST audit is empty on OSS. *Accepted.*
- **ADR-5 Out-of-band CLI approval, no agent approve tool.** Enforces AC-5 against automation. *Accepted.*
- **ADR-6 Synchronous Flagsmith task mode in dev.** Removes the verify-vs-task-processor race. *Accepted.*

## Open questions

- Exact `reason` strings for percentage-split / modulo segments (can't be reliably targeted with synthetic traits — verify marks these *inconclusive*, never green).
- Whether `GET /features/featurestates/?environment=&feature=` is limited to the live version on v2 (treat as LIVE-unverified; re-GET `__future__` is the source of truth for apply).
