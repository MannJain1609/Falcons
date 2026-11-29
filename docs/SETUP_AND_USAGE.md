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

### 2.4 Accounts: who you are is your Flagsmith login

Flag Promote has **no names of its own**. Every human or agent step runs as a real Flagsmith
account: the CLI and MCP server resolve the caller from the token
(`GET /auth/users/me/`), record that account's **user id** (and email, for display) in the
ledger, and ask Flagsmith what that account may do on the target environment
(`GET /environments/{key}/my-permissions/`). There is no `--as`, no `-r/--requester`, and no
name allowlist; passing `--as`/`-r` is an error pointing you to `fp login`.

Provision the demo's least-privilege accounts once, as the admin (the only use of the
bootstrap admin token outside the seed):

```bash
uv run python scripts/provision_accounts.py        # idempotent
```

| Account | Group | Source env | **Target (prod) env** |
|---|---|---|---|
| `admin@flagpromote.local` | — (organisation admin) | everything | everything — **not used for day-to-day flows** |
| `requester@flagpromote.local` | `fp-requesters` | view + update | **view only** |
| `approver@flagpromote.local` | `fp-approvers` | view | view + `APPROVE_CHANGE_REQUEST` + update |
| `agent@flagpromote.local` | `fp-deployers` | view | view + update — **never approve** (the MCP server's account) |

"update" = `UPDATE_FEATURE_STATE` + `MANAGE_SEGMENT_OVERRIDES`; every group also has
`VIEW_PROJECT`. The **agent** account is an addition to the requester/approver pair: it is
what the MCP server (and a cron'd `fp run-due`) authenticates as, so an agent never borrows a
human's or the admin's token.

Credentials land in the git-ignored `secrets/accounts/` (directory `0700`, files `0600`):
`<role>.credentials.json` (the `fp login` file format) and `<role>.password`. Nothing is
printed. Use an account either way:

```bash
# a human on their own machine: log in once (password prompted, token stored 0600)
uv run fp login --email approver@flagpromote.local
uv run fp whoami                    # account, user id, token source, permissions on source/target
uv run fp logout                    # revokes the token on Flagsmith and deletes the local file

# the demo / CI / an agent: point at a provisioned credentials file, or export a token
export FP_CREDENTIALS_FILE=secrets/accounts/requester.credentials.json
export FP_USER_TOKEN=…              # wins over any stored login; never echoed
```

The examples below use three shell aliases, one per account:

```bash
alias fp-req='FP_CREDENTIALS_FILE=secrets/accounts/requester.credentials.json uv run fp'
alias fp-apv='FP_CREDENTIALS_FILE=secrets/accounts/approver.credentials.json uv run fp'
alias fp-agent='FP_CREDENTIALS_FILE=secrets/accounts/agent.credentials.json uv run fp'
```

**Who may do what** (all checked against the caller's own Flagsmith permissions):

| Step | Required on the target environment | Also refused when |
|---|---|---|
| `plan`, `diff`, `withdraw`, reads | read access (Flagsmith enforces it) | — |
| `approve`, `reject` | `APPROVE_CHANGE_REQUEST` or environment admin | caller is the plan's requester or an editor (by **user id**); caller is an organisation API key |
| `apply`, `resume`, `run-due`/`scheduler` | `UPDATE_FEATURE_STATE` (+ `MANAGE_SEGMENT_OVERRIDES` when the plan writes overrides) | the binding approval was not made by an account; organisation API key; with `FP_APPLY_REQUIRES_APPROVER=1`, anyone but the approving account |
| `withdraw` | — | caller is not the requester or an editor (by user id) |

The apply itself is made **with the caller's own token**, so Flagsmith independently enforces
`UPDATE_FEATURE_STATE`: a direct prod write with the requester's own token is refused by
Flagsmith whatever Flag Promote does — **404** `environment_not_found` on the `__future__` write
path Flag Promote uses, 403 on the classic featurestates endpoint. Flag *definition* and
tag management (`fp flag create/update`, `fp tag …`, applying a governed delete) need the
project permissions `CREATE_FEATURE` / `MANAGE_TAGS` / `DELETE_FEATURE`, which the demo grants
to no group: log in as the admin for those.

**Organisation API keys** (`FLAGSMITH_MASTER_API_KEY`, `Api-Key …`) identify no person, so they
are refused for every human step (plan/approve/reject/apply/withdraw/undo/set-flag) in both
the CLI and MCP server. Flagsmith itself cannot answer "who is this?" for them (`/auth/users/me/`
fails with an Api-Key).

### 2.5 Environment variables (`.env`)

Written by `setup_admin.py`; see `.env.example` for the shape. `.env` is git-ignored — never commit real keys.

| Var | Meaning |
|---|---|
| `FLAGSMITH_API_URL` | REST base (default `http://localhost:8000/api/v1`) |
| `FLAGSMITH_API_TOKEN` | bootstrap **admin** login token (secret) — used only by `setup_admin.py`, `demo_seed.py`, `provision_accounts.py` and the live tests' seeding; **never** used to identify a CLI/MCP caller |
| `FLAGSMITH_MASTER_API_KEY` | organisation master key (secret) — refused for every human step |
| `FLAGSMITH_ORG_ID`, `FLAGSMITH_PROJECT_ID` | identifiers (non-secret) |
| `SOURCE_ENV_KEY` / `SOURCE_ENV_ID` | environment to promote **from** |
| `TARGET_ENV_KEY` / `TARGET_ENV_ID` | environment to promote **to** |
| `FLAGPROMOTE_DB_PATH` | *(optional)* path to the SQLite ledger (default `./flagpromote.db`) |
| `FP_USER_TOKEN` | *(process env)* personal Flagsmith token to act as; wins over a stored login |
| `FP_CREDENTIALS_FILE` | *(process env)* where `fp login` stores/reads the token (default `~/.config/flagpromote/credentials.json`, `0600`) |
| `FP_APPLY_REQUIRES_APPROVER` | *(optional)* `1` = only the account that approved a plan may apply it (default off: any account with update permission may) |

Every command prints a **stderr banner** naming the resolved source/target and where each
value came from (`.env` vs process env), so an exported var silently redirecting a promotion
is impossible to miss, followed by `acting as <email> (Flagsmith user id N)`. `--json` output stays clean on stdout.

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
fp-req plan --reason "ship checkout-v2" -f demo_checkout-v2

# 3. A DIFFERENT account with approve permission approves, out-of-band (bound to the plan hash)
fp-req approve <plan_id>            # ❌ separation of duties: same Flagsmith account (user id)
fp-agent approve <plan_id>          # ❌ lacks APPROVE_CHANGE_REQUEST on the target
fp-apv approve <plan_id>            # ✅ APPROVED by approver@… (Flagsmith user id N)

# 4. Apply with an account that can write prod — re-hashes BOTH sides; voids on drift
fp-req apply <plan_id>              # ❌ lacks UPDATE_FEATURE_STATE (Flagsmith would refuse it anyway)
fp-agent apply <plan_id>            # ✅ (or fp-apv)

# 5. Verify — structural re-diff + behavioural check via throwaway identities
uv run fp verify <plan_id>

# 6. Undo — a full-snapshot restore, itself an approvable plan
fp-req undo <plan_id>               # then approve + apply the undo plan like any other
```

**What each step guarantees**

- **diff / plan** — reads both environments through Flagsmith's `__future__` API and shows a
  GitHub-style `-`/`+` diff per aspect (`enabled`, `value`, multivariate weights, each
  **segment override**) plus a plain-English summary. The plan is content-hashed and stored.
- **approve** — the requester's account (and any account that edited the plan) is refused,
  compared by Flagsmith **user id**; the approver must hold `APPROVE_CHANGE_REQUEST` (or be
  environment admin) on the target. The approval binds to the plan's hash, so a later edit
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
uv run fp ledger --user-id 5         # audit ledger by account id / env / tag / date (--actor <email> searches text)
```

---

## 4. Scheduled apply (time-based, unattended go-live)

Approve a promotion **now** (reviewed by a human) and let it apply **later**, on its own.

```bash
# India banner goes live 09:00 IST tomorrow — approved up front today
fp-req plan --reason "india banner" -f demo_banner-copy \
            --not-before 2026-11-29T09:00+05:30
fp-apv approve <plan_id>

# Fire it automatically once due, as the agent account — pick ONE:
fp-agent scheduler --interval 60                        # foreground loop (great for a demo)
# …or production, via cron/launchd calling the idempotent one-shot worker:
#   */1 * * * *  cd /path/to/repo && FP_CREDENTIALS_FILE=secrets/accounts/agent.credentials.json uv run fp run-due
```

- A manual `fp apply` **before** the scheduled time is refused ("scheduled: not before … (in 41s)").
- `run-due` applies every approved plan whose `--not-before` has passed, then exits (idempotent).
- Only the *write* is deferred; **approval still happens up front by a human**. The worker
  applies as its own account, so each due plan passes the same apply gate as a manual apply
  (a plan the worker may not apply is reported and skipped, not written).
- Because apply re-hashes both sides at fire time, a plan whose source/target **drifted** after
  approval is **VOIDed, not shipped**. That is what makes "approve now, apply later" safe.
- Region-specific config (India vs US banner) is modelled as Flagsmith **segments/overrides**,
  which the diff/promote path already handles; `--not-before` just layers the go-live time on top.

---

## 5. Direct operational toggle — `set-flag` (UNGOVERNED)

A fast on/off for one flag in one environment, for operational use like a kill switch. It is
the **one path that bypasses approval**, by design — so it is clearly labelled.

```bash
fp-agent set-flag demo_payouts --disable                       # immediate, no approval
fp-req   set-flag demo_payouts --enable --env source
```

It still keeps every other rail: reads live state first (no-op if already in that state),
refuses if the flag has a **pending governed plan** into that env, takes the single-writer
lock, re-reads under the lock to avoid clobbering a racing change, journals to the ledger,
and is **reversible with `fp undo`**. The calling account is recorded as the sole author, and
the write uses that account's own token, so Flagsmith refuses it without `UPDATE_FEATURE_STATE`
on that environment (the requester cannot kill-switch prod).

---

## 6. Flag lifecycle — `fp flag`

Create/update the flag *definition* (safe, direct) and **governed** deletion.

```bash
uv run fp flag create my-new-flag --description "…" --type STANDARD
uv run fp flag update my-new-flag --description "…" --archive
fp-req flag delete --reason "retire" -f old-flag   # builds an approvable DELETE plan
# approve + apply the delete plan like any promotion (applying needs DELETE_FEATURE); then:
uv run fp flag recreate <delete_plan_id>          # restore from the delete snapshot (needs CREATE_FEATURE)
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
fp-agent resume <plan_id>        # recover a plan stuck APPLYING/FAILED (same gate as apply)
fp-agent abort  <plan_id>        # cooperative abort: stop after the current flag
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
    "command": "uv", "args": ["run", "python", "-m", "flagpromote.server"],
    "env": { "FP_CREDENTIALS_FILE": "secrets/accounts/agent.credentials.json" } } } }
```

The server acts as **its own Flagsmith account**, read from `FP_USER_TOKEN` or
`FP_CREDENTIALS_FILE` (above: the provisioned `agent@flagpromote.local`). No tool takes a
free-text requester/actor; plans it creates are requested by that account, and every write
tool reports `acting_as` (user id + email). The `ledger` tool's `requester`/`actor`/`user_id`
arguments are search filters, not identity. Without a token, every tool except `health`
fails with a message naming `FP_USER_TOKEN`; an organisation API key is refused.

The server exposes the **read + propose + apply + verify + audit + lifecycle** surface:
`health, diff, plan, plan_status, apply, withdraw, undo, verify, ledger`,
`tags / create_tag / update_tag / delete_tag / tag_flag / untag_flag`,
`create_flag / update_flag / delete_flag / recreate_flags / set_flag`,
and the insight tools `activity / list_flags / user_flags / list_users`.

**Governance boundary:** there is deliberately **no `approve` or `reject` tool**, and the agent
account holds no approve permission in Flagsmith either. An agent can propose and apply an
*approved* plan (with its own update permission), and can propose a *scheduled* plan, but **a human must
approve it out-of-band via the CLI** before it can take effect. `plan(prune=true)` needs a
`confirm_prune` token (the first call is refused and reports it); `plan(not_before=…)`
schedules an apply that still needs human approval and fires only via `fp run-due`/`fp scheduler`.

---

## 12. Running the tests

```bash
uv run pytest -q
```

Tests run from a clean database against a **real local Flagsmith** (not mocks). Live tests
auto-skip if Flagsmith is unreachable or no API token is set, so the pure-logic suite still
runs anywhere. `tests/auth/` holds the account-auth suite: respx-faked unit/property/parity
tests plus `test_auth_live_accounts.py`, which provisions throwaway accounts and groups on the
real Flagsmith and deletes them afterwards. Mutation testing (`uv run mutmut run`) is scoped to
the identity/authz/approval modules and runs only the faked unit tests.
