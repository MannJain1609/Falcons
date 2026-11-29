# Flag Promote — Setup & Usage Guide

How to stand up Flag Promote locally and use everything it does. For how the system is
built internally, see [`ARCHITECTURE.md`](ARCHITECTURE.md).

Flag Promote is a **governance layer for Flagsmith**: it promotes feature-flag configuration
between environments the way you ship code — with a reviewable diff, a second human's
approval, atomic apply, behavioural verification, and a one-command undo — and exposes the
same core to both a human **CLI** (`fp`) and an **MCP server** for AI agents.

---

## 1. Prerequisites

| Need | Why |
|---|---|
| **Docker** (+ compose) | runs local OSS Flagsmith (pinned image `2.295.2`) |
| **Python 3.12** | runtime |
| **[uv](https://docs.astral.sh/uv/)** | dependency + script runner (`uv sync`, `uv run`) |

Everything runs locally. No cloud account or external network is required.

---

## 2. One-time setup

### 2.1 Bring up Flagsmith

```bash
cd infra/flagsmith && docker compose up -d        # ready ~20s
curl -s http://localhost:8000/health              # expect: ok
```

The dashboard **and** the REST API are both served at `http://localhost:8000`.

### 2.2 Bootstrap the admin, org, project and environments

Local compose has open registration (`ALLOW_REGISTRATION_WITHOUT_INVITE=true`). Create the
admin user, then let `setup_admin.py` log in and create the organisation, a master API key,
the project, and the two environments **`Source`** (plays staging) and **`Target`** (plays
production). It writes the git-ignored repo-root `.env` for you.

```bash
export FP_ADMIN_PASSWORD='choose-a-password'      # read from env or prompted; never written to disk
curl -s -X POST localhost:8000/api/v1/auth/users/ -H 'content-type: application/json' \
  -d "{\"email\":\"admin@flagpromote.local\",\"first_name\":\"Admin\",\"last_name\":\"User\",\"password\":\"$FP_ADMIN_PASSWORD\",\"re_password\":\"$FP_ADMIN_PASSWORD\"}"
python3 -I setup_admin.py                          # -I = isolated, ignores cwd imports
```

> Lost the admin password? It is only ever in `$FP_ADMIN_PASSWORD`. Re-export it and re-run,
> or reset via the Flagsmith container's `manage.py` (`USERNAME_FIELD=email`).

### 2.3 Install and seed the demo

```bash
cd ../.. && uv sync
uv run python scripts/demo_seed.py                 # idempotent; (re)creates the demo_* flags
```

The seed creates four `release-42`-tagged flags that exercise the whole system:

| Flag | What it demonstrates |
|---|---|
| `demo_checkout-v2` | value change **plus a `demo_premium` segment override** (the dashboard can't diff these cross-env) |
| `demo_banner-copy` | a simple value + enabled change (the "regional banner" scheduled-apply demo) |
| `demo_pricing-tiers` | identical on both sides → a correct **no-op** |
| `demo_payouts` | tagged `do-not-promote` → a **kill-switch refusal** |

### 2.4 Environment variables (`.env`)

Written by `setup_admin.py`; see `.env.example` for the shape. `.env` is git-ignored — never commit real keys.

| Var | Meaning |
|---|---|
| `FLAGSMITH_API_URL` | REST base (default `http://localhost:8000/api/v1`) |
| `FLAGSMITH_API_TOKEN` | admin login token (secret) |
| `FLAGSMITH_MASTER_API_KEY` | server-side master key (secret) |
| `FLAGSMITH_ORG_ID`, `FLAGSMITH_PROJECT_ID` | identifiers (non-secret) |
| `SOURCE_ENV_KEY` / `SOURCE_ENV_ID` | environment to promote **from** |
| `TARGET_ENV_KEY` / `TARGET_ENV_ID` | environment to promote **to** |
| `FLAGPROMOTE_DB_PATH` | *(optional)* path to the SQLite ledger (default `./flagpromote.db`) |

Every command prints a **stderr banner** naming the resolved source/target and where each
value came from (`.env` vs process env), so an exported var silently redirecting a promotion
is impossible to miss. `--json` output stays clean on stdout.

---

## 3. The governed promotion pipeline

The core workflow. Each step is a CLI verb; exit codes follow the Terraform convention
(**0** = no changes, **2** = changes found, **1** = error).

```
diff → plan → approve → apply → verify → undo
```

```bash
# 1. See what promoting Source → Target would change (creates no plan)
uv run fp diff --tag release-42                    # or -f demo_checkout-v2

# 2. Create an approvable, hashed, persisted plan
uv run fp plan -r mann --reason "ship checkout-v2" -f demo_checkout-v2

# 3. A DIFFERENT allowlisted human approves, out-of-band (bound to the plan hash)
uv run fp approve <plan_id> --as siddhesh

# 4. Apply — re-hashes BOTH sides; voids on drift; atomic per flag
uv run fp apply <plan_id> --as siddhesh

# 5. Verify — structural re-diff + behavioural check via throwaway identities
uv run fp verify <plan_id>

# 6. Undo — a full-snapshot restore, itself an approvable plan
uv run fp undo <plan_id> --as mann
```

**What each step guarantees**

- **diff / plan** — reads both environments through Flagsmith's `__future__` API and shows a
  GitHub-style `-`/`+` diff per aspect (`enabled`, `value`, multivariate weights, each
  **segment override**) plus a plain-English summary. The plan is content-hashed and stored.
- **approve** — the requester (and anyone who edited the plan) is refused; only an
  allowlisted reviewer can approve. The approval binds to the plan's hash, so a later edit
  voids it.
- **apply** — re-reads and re-hashes source *and* target; if either drifted since approval it
  **VOIDs and writes nothing**, naming the drifted flags. Otherwise each flag is one atomic
  `__future__` write, with a per-flag re-read immediately before to catch a racing edit.
- **verify** — tri-state `confirmed / contradicted / inconclusive`, naming matched segments.
- **undo** — restores the pre-apply snapshot and states honestly what it cannot restore
  (audit rows, fired webhooks, evaluations already served).

**Scoping a plan:** `-f/--feature <name>` (repeatable), `--tag <label>` (expand a tag to its
flags), or neither (all flags). `--include <flag>` force-adds a kill-switch-tagged flag;
`--prune` removes target-only overrides (needs a typed confirm token).

**Useful adjuncts**

```bash
uv run fp status <plan_id>            # state, approvals, journal, schedule
uv run fp ledger --actor siddhesh     # query audit ledger by env / actor / tag / date
```

---

## 4. Scheduled apply (time-based, unattended go-live)

Approve a promotion **now** (reviewed by a human) and let it apply **later**, on its own.

```bash
# India banner goes live 09:00 IST tomorrow — approved up front today
uv run fp plan -r mann --reason "india banner" -f demo_banner-copy \
               --not-before 2026-11-29T09:00+05:30
uv run fp approve <plan_id> --as siddhesh

# Fire it automatically once due — pick ONE:
uv run fp scheduler --as scheduler --interval 60       # foreground loop (great for a demo)
# …or production, via cron/launchd calling the idempotent one-shot worker:
#   */1 * * * *  cd /path/to/repo && uv run fp run-due --as scheduler
```

- A manual `fp apply` **before** the scheduled time is refused ("scheduled: not before … (in 41s)").
- `run-due` applies every approved plan whose `--not-before` has passed, then exits (idempotent).
- Only the *write* is deferred; **approval still happens up front by a human**.
- Because apply re-hashes both sides at fire time, a plan whose source/target **drifted** after
  approval is **VOIDed, not shipped**. That is what makes "approve now, apply later" safe.
- Region-specific config (India vs US banner) is modelled as Flagsmith **segments/overrides**,
  which the diff/promote path already handles; `--not-before` just layers the go-live time on top.

---

## 5. Direct operational toggle — `set-flag` (UNGOVERNED)

A fast on/off for one flag in one environment, for operational use like a kill switch. It is
the **one path that bypasses approval**, by design — so it is clearly labelled.

```bash
uv run fp set-flag demo_payouts --disable --as siddhesh        # immediate, no approval
uv run fp set-flag demo_payouts --enable  --as siddhesh --env source
```

It still keeps every other rail: reads live state first (no-op if already in that state),
refuses if the flag has a **pending governed plan** into that env, takes the single-writer
lock, re-reads under the lock to avoid clobbering a racing change, journals to the ledger,
and is **reversible with `fp undo`**. `--as` is recorded as the sole author.

---

## 6. Flag lifecycle — `fp flag`

Create/update the flag *definition* (safe, direct) and **governed** deletion.

```bash
uv run fp flag create my-new-flag --description "…" --type STANDARD
uv run fp flag update my-new-flag --description "…" --archive
uv run fp flag delete -r mann --reason "retire" -f old-flag   # builds an approvable DELETE plan
# approve + apply the delete plan like any promotion; then:
uv run fp flag recreate <delete_plan_id> --as siddhesh        # restore from the delete snapshot
```

Create/update touch only the project-level definition (name, description, tags, type, archive)
— **never** a flag's per-environment enabled/value, which stay behind the governed promotion
path. Deletion is project-wide and irreversible server-side, so it is governed exactly like a
promotion: plan → approve → apply, with a restore snapshot for `recreate`.

---

## 7. Tag management — `fp tag`

Tags are not cosmetic: the planner **refuses** to promote flags carrying a governance tag
(kill-switch or running-experiment). So mutating those tags is guarded with a typed confirm.

```bash
uv run fp tag list
uv run fp tag create release-43 --color "#3d4db6"
uv run fp tag attach release-43 -f demo_checkout-v2
uv run fp tag detach release-43 -f demo_checkout-v2
uv run fp tag delete release-43                      # refused w/ token if still attached / governance tag
```

---

## 8. Read-only insight views

No writes, no governance — answer "what is the state right now?"

```bash
uv run fp activity --limit 20                        # recent Flagsmith audit-log entries
uv run fp flags --env target --tag release-42        # each flag's enabled + value in one env
uv run fp users --env target                         # persisted identities
uv run fp user-flags <identifier>                    # flags a REAL stored identity evaluates to
uv run fp user-flags --trait plan=premium            # a SIMULATED identity (traits not persisted)
```

Secret-looking values are masked here too.

---

## 9. Recovery & concurrency ops

```bash
uv run fp resume <plan_id> --as siddhesh     # recover a plan stuck APPLYING/FAILED after a crash
uv run fp abort  <plan_id> --as siddhesh     # cooperative abort: stop after the current flag
uv run fp unlock <target_env_id> --force --yes   # break a stuck apply lock (shows holder + age first)
```

---

## 10. Output modes

- **`--json`** on every read/write verb → machine-readable output on stdout (banner stays on stderr).
- **Masking** — credential-looking flag values are masked everywhere; pass **`--reveal`** to show them.
- **Colour** — `-`/`+` diffs render red/green on a TTY; auto-disabled when piped or `NO_COLOR=1` is set.

---

## 11. Using it as an MCP server (AI agents)

See `.mcp.json`:

```json
{ "mcpServers": { "flag-promote": {
    "command": "uv", "args": ["run", "python", "-m", "flagpromote.server"] } } }
```

The server exposes the **read + propose + apply + verify + audit + lifecycle** surface:
`health, diff, plan, plan_status, apply, withdraw, undo, verify, ledger`,
`tags / create_tag / update_tag / delete_tag / tag_flag / untag_flag`,
`create_flag / update_flag / delete_flag / recreate_flags / set_flag`,
and the insight tools `activity / list_flags / user_flags / list_users`.

**Governance boundary:** there is deliberately **no `approve` or `reject` tool**. An agent can
propose and apply an *approved* plan, and can propose a *scheduled* plan, but **a human must
approve it out-of-band via the CLI** before it can take effect. `plan(prune=true)` needs a
`confirm_prune` token (the first call is refused and reports it); `plan(not_before=…)`
schedules an apply that still needs human approval and fires only via `fp run-due`/`fp scheduler`.

---

## 12. Running the tests

```bash
uv run pytest -q
```

250+ acceptance + unit tests (last full run: 253 passed, 3 skipped), run from a clean database
against a **real local Flagsmith**, not mocks. Every governance rule has at least one test that
tries to break it: self-approval, editor approval, drift on either side, kill-switch and
running-experiment refusals, crash resume, stuck locks, secret masking. Live tests auto-skip if
Flagsmith is unreachable or no API token is set, so the pure-logic suite still runs anywhere.

---

## 13. Known limitations

- **Identities are seeded names, not authentication.** Requester/approver names (`siddhesh`,
  `mann`, `vedang`) are an allowlist for the hackathon; there is no cryptographic auth, and MCP
  `requester`/`actor` are caller-supplied strings. The server still enforces requester != approver
  and editor != approver, and exposes no approve tool to agents.
- **Approval is single-node: the approver needs access to the same ledger.** The approval is
  recorded in a local SQLite ledger (`flagpromote.db`, owner-only `0600`, path overridable via
  `FLAGPROMOTE_DB_PATH`), so a second approver must reach that same database — same host, or a
  shared filesystem/volume. Making approvers act from their own machines is a deployment change:
  point `FLAGPROMOTE_DB_PATH` at a shared volume, put the shared core behind a thin auth service
  (so `--as` becomes a verified identity), or defer cross-user sign-off to Flagsmith's own Change
  Requests (which this tool already refuses to bypass).
- **"Target newer" warning is informational and over-eager.** The `__future__` write path does
  not bump the feature-state `updated_at` the planner reads, so recency degrades to creation order
  and the note can fire on every changing flag. It is shown once per plan, never blocks, and drift
  safety comes from the both-sides content hash, not this timestamp.
- Built and verified against **local OSS Flagsmith 2.295.2**; the org-admin token on OSS cannot
  create projects, so live tests seed throwaway namespaced features in the existing project.
- Undo restores the **pre-apply snapshot** (including any drift value present at plan time), not
  an earlier original; it cannot recall audit-log rows, already-fired webhooks, or evaluations
  already served.
- A sub-millisecond window remains between a flag's pre-write re-read and its PATCH (Flagsmith
  exposes no ETag); the re-read narrows but cannot eliminate it.
- Not exercised live: running-experiment, pipeline-override and Change-Request-protected-target
  refusals (they need Experimentation, release pipelines or CR setups); they are covered by
  planner-level tests.
