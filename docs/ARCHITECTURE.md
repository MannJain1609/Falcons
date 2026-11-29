# Flag Promote — Architecture

How the system is built and why. For how to install and drive it, see
[`SETUP_AND_USAGE.md`](SETUP_AND_USAGE.md).

---

## 1. Design goals

1. **One core, two faces.** Every rule — diffing, hashing, approval, drift, locking — lives in
   a shared library. The human **CLI** and the agent-facing **MCP server** are thin shells over
   it, so a safety check can never exist on one path but not the other.
2. **Governance is structural, not advisory.** Separation of duties is enforced by *which tools
   exist where*: the MCP surface has no `approve`/`reject`. An agent physically cannot approve
   its own change.
3. **Safe against a moving target.** Flagsmith can be edited from the dashboard at any moment, so
   every write re-reads and re-hashes live state and refuses on drift rather than clobbering it.
4. **Honest output.** Tri-state verdicts, explicit partial banners, masked secrets, and undo that
   states what it cannot restore — the tool never implies more certainty than it has.

---

## 2. High-level shape

```mermaid
flowchart TB
    agent([AI agent<br/>agent account token]) --> mcp["MCP server<br/>server.py<br/>(no approve / reject)"]
    human([requester<br/>fp login]) --> cli["CLI · fp<br/>cli.py<br/>(approve lives here)"]
    approver([2nd human · approver<br/>own fp login]) --> cli

    mcp --> gate
    cli --> gate
    gate["identity.py + authz.py<br/>who: /auth/users/me/<br/>may: my-permissions"] --> core

    subgraph core["shared core library (src/flagpromote/)"]
        direction LR
        pipe["planner · diff · hashing<br/>approval · apply · verify · undo"]
        ops2["ops · flags · tags · insights · scheduler"]
    end

    core --> store["store.py<br/>SQLite ledger<br/>plans · approvals · journal<br/>locks · aborts"]
    core --> client["client.py<br/>Flagsmith REST<br/>+ __future__ API"]
    client --> fs[("Flagsmith OSS<br/>(Docker, localhost:8000)")]
    store --> db[("flagpromote.db<br/>0600")]
```

The governance boundary is the two front-ends: approval is a verb that **only exists on the CLI**.
Both front-ends call the identical core, so the kill-switch, experiment, drift and lock rules apply
no matter who drives.

---

## 3. Module map

All under `src/flagpromote/`.

| Module | Responsibility |
|---|---|
| `client.py` | Flagsmith REST + `__future__` API wrapper; bounded retries, timeouts |
| `models.py` | dataclasses + `PlanState` enum (the vocabulary of a plan) |
| `diff.py` | per-aspect diff (`enabled`, `value`, variants, each segment override) with `+ ~ - =` kinds |
| `hashing.py` | canonical **both-sides** content hash of a plan |
| `planner.py` | builds a `PlanResult`: reads both envs, diffs, applies refusal rules, hashes, persists; validates `not_before` |
| `identity.py` | who is calling: token sources (`FP_USER_TOKEN`, then the `fp login` file, 0600), org-key refusal, `/auth/users/me/` → `Identity(user_id, email)`, `my-permissions`, login/logout |
| `authz.py` | the account gate in front of the core: approve/reject need `APPROVE_CHANGE_REQUEST` (or env admin) on the target, apply needs `UPDATE_FEATURE_STATE` (+ `MANAGE_SEGMENT_OVERRIDES` for override writes); refuses Api-Key clients; optional approver-must-apply |
| `runtime.py` | builds the per-command runtime from the caller's **own** token (never the `.env` admin token) and resolves the identity up front |
| `approval.py` | approve / reject / withdraw / edit; separation of duties by **Flagsmith user id** (requester≠approver, editor≠approver); no names, no allowlist |
| `apply.py` | drift re-check, single-writer lock, atomic per-flag `__future__` writes, `resume_plan`, scheduled gate |
| `verify.py` | structural re-diff + behavioural check via throwaway identities; tri-state verdict |
| `undo.py` | builds a restore plan from the pre-apply snapshot (goes through approval too) |
| `scheduler.py` | `run_due` idempotent worker — applies every due, approved, scheduled plan |
| `ops.py` | `set_flag_enabled` — the one ungoverned, immediate single-flag toggle (still journaled/locked/drift-checked) |
| `flags.py` | flag-definition create/update (direct) + **governed** delete (plan→approve→apply) with restore snapshot |
| `tags.py` | project-tag CRUD + attach/detach; governance tags guarded by a typed confirm |
| `insights.py` | read-only views: `activity`, `list_flags`, `user_flags`, `list_users` (values masked) |
| `statemachine.py` | the single source of truth for legal plan transitions |
| `store.py` | SQLite ledger: plans, approvals, journal, locks, aborts, snapshots; injectable `clock` |
| `render.py` | JSON-for-MCP + text-for-CLI; secret masking; colour; plain-English summaries |
| `cli.py` | typer CLI (`fp`); the only place `approve`/`reject` exist; `login`/`whoami`/`logout`; `--as`/`-r` are rejected with a pointer to `fp login` |
| `server.py` | MCP server (stdio); every tool **except** approve/reject; acts as the account in its own `FP_USER_TOKEN`/credentials file, no identity arguments |

---

## 4. The plan lifecycle (state machine)

`statemachine.py` owns every legal transition; both front-ends go through it, so no path can
invent an illegal jump. Drift can void a plan from any live state.

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> APPROVED: approve (2nd human)
    PLANNED --> REJECTED: reject (reason)
    PLANNED --> WITHDRAWN: withdraw (author)
    PLANNED --> PLANNED: edit (re-hash → re-approve)
    APPROVED --> APPLYING: start_apply
    APPLYING --> APPLIED: applied
    APPLYING --> FAILED: failed
    APPLIED --> VERIFIED: verified
    APPLIED --> CONTRADICTED: contradicted
    APPLIED --> UNDONE: undo
    FAILED --> UNDONE: undo
    APPROVED --> VOIDED: drift detected
    APPLYING --> VOIDED: drift detected
    VERIFIED --> [*]
```

Scheduled apply adds no new states: a plan carries a `not_before` timestamp, sits in `APPROVED`,
and `apply` is gated until due. When the scheduler fires it, the normal
`APPROVED → APPLYING → APPLIED` path runs — including the drift re-hash, which can still send it to
`VOIDED` instead.

---

## 5. Data model (SQLite ledger)

The ledger is the durable state. Core tables:

- **plans** — id, source/target env, scope, the canonical diff, `plan_hash`, `state`, requester
  (`requester_id` = Flagsmith user id, `requester` = email), `editor_ids`, `applied_by(_id)`,
  `reason`, `created_at`/`expires_at`, `not_before` (scheduled apply), pre-apply **snapshot** (for
  undo/recreate), retry/abort bookkeeping.
- **approvals** — plan id, approver (`actor_id` = Flagsmith user id, `actor` = email), timestamp,
  and the **plan_hash the approval was bound to** (so a later edit invalidates it).

All `*_id` columns were added by an idempotent in-place migration; rows written before account
auth keep `NULL` ids. Such legacy plans can still be withdrawn (by anyone, journaled as
pre-account-auth) but never approved, rejected or applied — they must be re-planned.
- **journal** — append-only event log per plan (every transition, drift, retry, void) → `fp status`
  and the queryable `fp ledger`.
- **locks** — one row per target env: the single-writer apply lock, with holder + acquired-at for
  stuck-lock recovery.
- **aborts** — cooperative-abort flags a running apply polls between flags.

The DB path is `FLAGPROMOTE_DB_PATH` (default `./flagpromote.db`), created `0600`. `store.clock()`
is injectable, which is how scheduled-apply and expiry are tested deterministically.

---

## 6. Drift & the both-sides hash

The property that makes "approve now, apply later/automatically" safe.

```mermaid
sequenceDiagram
    participant P as planner
    participant A as apply
    participant F as Flagsmith
    P->>F: read source + target
    P->>P: hash(source, target) = H₀  (stored with plan)
    Note over A: later — at apply / scheduled fire time
    A->>F: re-read source + target
    A->>A: hash(source, target) = H₁
    alt H₁ ≠ H₀
        A-->>A: VOID — write nothing, name drifted flags
    else H₁ = H₀
        loop each flag
            A->>F: re-read this flag (catch a racing edit)
            A->>F: atomic __future__ write
        end
    end
```

The hash covers **both** environments, so a change to *either* source or target after approval
voids the apply. A final per-flag re-read immediately before each write narrows the remaining race
(Flagsmith exposes no ETag, so a sub-millisecond window stays — documented, not hidden).

---

## 7. Governed vs ungoverned writes

Not everything needs a two-person review; the split is deliberate and labelled.

| Path | Governance | Why |
|---|---|---|
| **Promotion** (diff→plan→approve→apply) | full: 2nd-human approval, hash binding, drift void | the high-stakes, multi-flag config move |
| **Scheduled apply** (`--not-before`) | full approval up front; write deferred + re-drifted | time-based go-live without losing review |
| **Governed delete** (`fp flag delete`) | full: plan→approve→apply, restore snapshot | project-wide, server-irreversible |
| **`set-flag`** (operational toggle) | **none** (ungoverned) — but journaled, locked, drift-checked, undoable, refuses if a governed plan is pending | kill-switch speed when minutes matter |
| **Flag create/update** | direct (definition only, never per-env state) | additive, low-risk metadata |
| **Tag mutation** | typed confirm for governance tags | tags drive refusal rules |
| **Insight views** | read-only | never write |

The single ungoverned *state* change (`set_flag_enabled`) keeps every rail except the approval gate,
and still refuses if a governed plan is pending into that env — so the fast path can't quietly
front-run a change that's under review.

---

## 8. External interface: Flagsmith `__future__` API

A flag's *environment* configuration — `environment_default` plus all `segment_overrides` — is read
and written as one document via
`GET|PATCH|PUT /api/__future__/environments/{env_key}/features/{feature_id}/`. This is what lets
Flag Promote diff and move **segment overrides** as first-class aspects, which the dashboard's
per-environment screens don't surface cross-environment. `client.py` wraps it with bounded retries
and timeouts; flag *definitions* (name/description/tags/type) and audit/identity reads use the
ordinary REST v1 API.

One known wrinkle: `__future__` writes don't bump the feature-state `updated_at` the planner reads,
so the "target newer than source" note degrades to creation order and is **informational only** — it
never blocks, and real drift safety comes from the both-sides hash, not that timestamp.

---

## 9. Concurrency & recovery

- **Single-writer lock** per target env (`locks` table) — only one apply touches an env at a time.
- **Stuck-lock recovery** — `fp unlock` shows the holder and age before forcing.
- **Crash resume** — a plan left `APPLYING`/`FAILED` is resumable; `apply` records per-flag progress
  so `resume_plan` continues rather than re-running completed writes.
- **Cooperative abort** — `fp abort` sets a flag the apply loop checks between flags, leaving a
  clean, resumable/undoable partial.
- **Idempotent scheduler** — `run_due` can be called repeatedly (cron) without double-applying;
  already-applied plans are no longer "due".

---

## 10. Deployment & scaling

Today Flag Promote runs as a **single-node** tool: CLI, MCP server and approver all share one local
SQLite ledger. Identity is real — every actor is a Flagsmith account resolved from its own token,
separation of duties compares Flagsmith user ids, and approve/apply rights come from the account's
Flagsmith permissions — but the *ledger* is a local file: a second approver must reach the same
`flagpromote.db`, and anyone who can write that file can forge rows.

The paths to multi-user are deployment changes, not a redesign:

- point `FLAGPROMOTE_DB_PATH` at a shared volume so approvers act from their own machines (each
  with their own `fp login`);
- move the ledger behind a small service that verifies the caller's Flagsmith token itself, so the
  ledger is no longer client-writable;
- or defer cross-user sign-off to Flagsmith's own **Change Requests** — which this tool already
  refuses to bypass rather than working around.

Residual identity gaps (Flagsmith-side): organisation admins pass every permission check; one
person can hold two accounts (an admin can invite one, open registration lets anyone create one);
OSS personal tokens do not expire until `fp logout`; group permissions are deprecated upstream in
favour of roles; and the OSS audit log stays empty for these writes, so the ledger is the audit
trail.

The **scheduler** is likewise deployment-shaped: `fp scheduler` is a convenient foreground loop for
a demo; in production the idempotent `fp run-due` one-shot is driven by cron/launchd so scheduled
go-lives survive logout and reboot.

---

## 11. Security posture

- Credentials live only in a git-ignored `.env`; `flagpromote.db` is `0600`.
- Secret-looking flag names/values are masked in **all** output; `--reveal` is explicit.
- Flag names and values are treated as inert data, never interpreted as instructions
  (prompt-injection safety) — see the `render.py` module docstring.
- The agent surface (MCP) can propose and apply an approved plan but **cannot approve**, cannot
  reject, and cannot trigger a scheduled plan early; a human stays in the loop by construction.
