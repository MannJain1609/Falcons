# Flag Promote

**Promote Flagsmith feature flags between environments the way you ship code — with a reviewable diff, a second human's approval, atomic apply, behavioural verification, and a one-command undo.**

Built for **Toggle Wars: The Flagsmith Experimentation Hackathon** (WeMakeDevs) — **Track 02, AI Agents & Feature Flags**. Team **Falcons**: Mann, Siddhesh, Vedang.

**Demo video:** [VIDEO_LINK_PLACEHOLDER](video/out/flag-promote-demo.mp4) (3:00) · **Docs:** [Setup & usage](docs/SETUP_AND_USAGE.md) · [Architecture](docs/ARCHITECTURE.md) · [Demo runbook](docs/demo.md)

---

![Apply, verify, real impact in production](video/out/beat4.gif)

## The problem

Copying a flag's configuration from `staging` to `production` is a routine, high-stakes act that today is done by hand in a dashboard: click into each flag, eyeball the differences, hope you didn't miss a segment override, and pray nobody changed production while you weren't looking. There is no diff, no approval trail, no undo, and nothing stopping you from flattening a running experiment or promoting a kill-switched flag.

Flag Promote turns that into a governed pipeline. An AI agent (via MCP) can **propose** and **apply** a promotion, but a **named human who is not the requester must approve it out-of-band** first — and every safety rule runs whether a human or an agent drives it.

## What it does

```
diff → plan → approve → apply → verify → undo
```

- **Diff / Plan** — reads both environments through Flagsmith's `__future__` API and shows a two-column *current → proposed* diff per aspect (`enabled`, `value`, multivariate weights, each segment override) with `+ / ~ / - / =` markers and a summary count. A plan is hashed and persisted for approval.
- **Approve** — a second, allowlisted human approves via the CLI, **out-of-band**. The requester cannot approve their own plan; neither can anyone who edited it. The approval is bound to the plan's content hash.
- **Apply** — re-hashes **both** source and target live; if either drifted since approval it **voids** and writes nothing. Otherwise each flag is written in a single atomic `__future__` call, with a per-flag re-read immediately before the write to catch a racing dashboard edit.
- **Verify** — re-reads the target and re-diffs it against what was intended (structural), then evaluates the flag through **throwaway transient identities** to confirm real behaviour (behavioural). Tri-state: `confirmed / contradicted / inconclusive`.
- **Undo** — a full-snapshot restore, itself an ordinary plan through the same approval gate, that honestly states what it *cannot* restore (audit rows, fired webhooks, evaluations already served).

Around the pipeline:
- **Scheduled apply** — `--not-before` defers only the *write*; the plan is still approved by a human up front and is re-hashed at fire time ([details](#scheduled-apply-time-based-go-live)).
- **Flag & tag lifecycle** — create/update flag definitions and tags directly; **deleting a flag is governed** (plan → approve → apply) with a `recreate` restore from the delete snapshot. Governance tags (kill-switch, running-experiment) need a typed confirm to change.
- **`set-flag`** — the one deliberately **ungoverned** path: an immediate on/off kill switch for one flag in one environment. Still locked, drift-checked, journaled and undo-able.
- **Insight views** — read-only `activity`, `flags`, `users` and `user-flags` (real or simulated identity) to answer "what is live right now?", with secrets masked.

### Governance & safety rules enforced
- **Separation of duties** — the MCP server has **no `approve` tool**; approval exists only on the human CLI.
- **Per-environment approver allowlists**; reject requires a reason, withdraw is author-only.
- **Hash binding on both sides** — drift on source *or* target voids the apply, naming the flags.
- **Refusals by design** — running experiments are blocked (never flattened), kill-switch-tagged flags are excluded unless `--include`, pipeline-managed overrides are skipped, multivariate option-set mismatches are blocked.
- **Change-Request-protected targets** are refused, never bypassed.
- **Single-writer apply lock** per target env with stuck-lock recovery; **crash resume** and **cooperative abort** leave a resumable/undoable partial.
- **Secret-looking values are masked** everywhere; `--reveal` is explicit.
- Full queryable **ledger**: plan hash, approver, undo link, retries, voided-after-approval events.

## How it maps to the Track 02 judging criteria

| Criterion | How Flag Promote meets it |
|---|---|
| **Uses the Flagsmith CLI / API / MCP server** | A shared core library drives both a **typer CLI** and an **MCP server** (mcp 2.3.0, stdio) over the Flagsmith REST + `__future__` API. The MCP server exposes the promotion pipeline (`diff, plan, plan_status, apply, verify, undo, withdraw, ledger`), flag and tag lifecycle, `set_flag`, and the read-only insight tools. |
| **Saves real time** | Replaces manual, per-flag dashboard copying with one reviewable batch promotion — tag a release, get one plan, one approval, atomic apply, and a verified result. |
| **A human approves changes** | Hard separation of duties: agents propose/apply, but only a named, allowlisted human who is **not** the requester can approve, out-of-band, bound to the plan hash. There is deliberately no agent approve path. |
| **Clear output** | Two-column diffs with per-aspect markers, partial-promotion banners, masked secrets, per-flag apply results, tri-state verify verdicts naming matched segments, and a structured JSON mode for every verb. |
| **Flagsmith is core / real impact / creativity** | The whole product is a governance layer *for Flagsmith*. Original touches no competitor ships: blocking MV option-set mismatches, refusing to flatten running experiments, hashing both environments, behavioural verification via transient identities, and honest undo. |

## Architecture

```
          ┌──────────────┐        ┌──────────────┐
  agent → │  MCP server  │        │   human CLI  │ ← approver (out-of-band)
          │ (no approve) │        │  (approve)   │
          └──────┬───────┘        └──────┬───────┘
                 └────────────┬──────────┘
                     shared core library
      planner · diff · hashing · approval · apply · verify · undo
                              │
                 ┌────────────┴────────────┐
          SQLite ledger/state        Flagsmith REST + __future__ API
       (plans, approvals,                 (local OSS, Docker)
        journal, locks, aborts)
```

`src/flagpromote/`: `client.py` (Flagsmith REST + `__future__`, bounded retries), `models.py`, `diff.py`, `hashing.py` (both-sides content hash), `planner.py`, `approval.py`, `statemachine.py`, `apply.py` (+ `resume_plan`), `scheduler.py` (`run-due` worker), `verify.py`, `undo.py`, `flags.py` / `tags.py` (lifecycle), `ops.py` (`set-flag`), `insights.py` (read-only views), `store.py` (SQLite ledger), `render.py` (masking, banners), `cli.py`, `server.py`. Full walkthrough in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Quickstart

Prerequisites: Docker, Python 3.12, [uv](https://docs.astral.sh/uv/).

```bash
# 1. Bring up local Flagsmith OSS (image pinned to the verified 2.295.2).
cd infra/flagsmith && docker compose up -d      # ready ~20s; check http://localhost:8000/health

# 2. One-time admin bootstrap. Registration is open on the local compose
#    (ALLOW_REGISTRATION_WITHOUT_INVITE=true), so create the admin, then let
#    setup_admin.py log in, create the org, master key, project and the two
#    environments, and write the git-ignored repo-root .env. Choose any password;
#    it is read from $FP_ADMIN_PASSWORD (or prompted), never written to disk.
export FP_ADMIN_PASSWORD='choose-a-password'
curl -s -X POST localhost:8000/api/v1/auth/users/ -H 'content-type: application/json' \
  -d "{\"email\":\"admin@flagpromote.local\",\"first_name\":\"Admin\",\"last_name\":\"User\",\"password\":\"$FP_ADMIN_PASSWORD\",\"re_password\":\"$FP_ADMIN_PASSWORD\"}"
python3 -I setup_admin.py

# 3. Install, then seed the demo scenario (idempotent; creates demo_* flags)
cd ../.. && uv sync
uv run python scripts/demo_seed.py

# 4. Use it (the demo flags carry the demo_ prefix and the release-42 tag)
uv run fp diff   -f demo_checkout-v2
uv run fp plan   -r mann --reason "ship checkout-v2" -f demo_checkout-v2
uv run fp approve <plan_id> --as siddhesh      # a different human
uv run fp apply  <plan_id> --as siddhesh
uv run fp verify <plan_id>
uv run fp undo   <plan_id> --as mann           # builds a restore plan to approve
uv run fp ledger --actor siddhesh

# Scheduled apply: approve now, let it go live later (unattended)
uv run fp plan   -r mann --reason "india banner" -f demo_banner-copy \
                 --not-before 2026-11-29T09:00+05:30
uv run fp approve <plan_id> --as siddhesh      # reviewed up front, by a human
uv run fp scheduler --as scheduler --interval 60   # demo: foreground loop that fires it at 09:00 IST
#   or, for production, a cron/launchd line calling the idempotent one-shot worker:
#   */1 * * * *  cd /path/to/repo && uv run fp run-due --as scheduler
```

Environments: `setup_admin.py` creates **`Source`** (plays staging) and **`Target`** (plays production); the demo seed and every command use those two. "Staging -> production" elsewhere in these docs means Source -> Target.

As an MCP server (e.g. in Claude Code) — see `.mcp.json`:

```json
{ "mcpServers": { "flag-promote": {
    "command": "uv", "args": ["run", "python", "-m", "flagpromote.server"] } } }
```

**MCP tools** (all return compact JSON, each with read-only/destructive annotations): the pipeline — `health`, `diff`, `plan`, `plan_status` (summary; `include_journal=true` for the full journal), `apply`, `verify`, `ledger` (newest first, default `limit=20`), `withdraw` (cancel your own pending plan), `undo` (proposes a restore plan and returns its diff; needs its own approval); lifecycle — `tags`, `create_tag`, `update_tag`, `delete_tag`, `tag_flag`, `untag_flag`, `create_flag`, `update_flag`, `delete_flag` (governed), `recreate_flags`, `set_flag`; insight — `activity`, `list_flags`, `user_flags`, `list_users`. `plan(prune=true)` needs `confirm_prune=<token>`: the first call is refused and reports the token plus the removals to show a human. `plan` also accepts `not_before` (ISO-8601) to schedule the apply; it still needs human approval and fires via the `fp run-due`/`fp scheduler` CLI (there is deliberately no agent trigger). There is deliberately no approve or reject tool.

**CLI exit codes** (Terraform convention): **0** no changes, **2** changes found, **1** error. `reject` is a reviewer action (reason required); the requester/an editor must use `withdraw`.

### Scheduled apply (time-based go-live)

A plan can carry `--not-before <ISO-8601>` (the MCP `plan` tool takes a `not_before` string). The plan is still **approved up front by a human**; only the *write* is deferred. A manual `fp apply` before the scheduled time is refused, and the plan fires automatically once due:

- `fp run-due --as <actor>` — idempotent one-shot: applies every approved plan whose `not_before` has passed, then exits. Drive it from **cron/launchd** for a schedule that survives logout and reboot.
- `fp scheduler --as <actor> --interval <sec>` — a foreground polling loop over the same worker (convenient for a live demo; `--once` runs a single pass).

Because `apply` re-hashes **both** source and target at fire time, a plan that was approved earlier but whose source/target **drifted** before the scheduled moment is **VOIDED, not shipped** — the property that makes "approve now, apply later" safe. Scheduling adds no agent trigger: an agent may *propose* a scheduled plan, but a human must still approve it before it can fire. Region-specific config (e.g. an India vs US banner) is modelled with Flagsmith **segments**/overrides, which Flag Promote already diffs and promotes; `--not-before` layers the per-region go-live time on top.

## Tests

250+ acceptance + unit tests (last full run: 253 passed, 3 skipped), run from a clean database against a **real local Flagsmith**, not mocks. Every governance rule above has at least one test that tries to break it: self-approval, editor approval, drift on either side, kill-switch and running-experiment refusals, crash resume, stuck locks, secret masking.

```bash
uv run pytest -q
```

Live tests auto-skip if Flagsmith isn't reachable or no API token is set, so the pure-logic suite still runs anywhere.

## Security posture

Credentials live only in a git-ignored `.env` (see `.env.example` for the shape). Secret-looking flag values are masked in all output. Flag names and values are treated as inert data, never as instructions (prompt-injection safety). The agent surface can never approve its own changes.

## Known limitations

- **Identities are seeded names, not authentication.** Requester/approver names (`siddhesh`, `mann`, `vedang`) are an allowlist for the hackathon; there is no cryptographic auth, and MCP `requester`/`actor` are caller-supplied strings. The server still enforces requester != approver and editor != approver, and exposes no approve tool to agents.
- **Approval is single-node: the approver needs access to the same ledger.** The separation-of-duties *model* is real and enforced (requester != approver, allowlist membership, approval bound to the plan's content hash, no agent approve tool), but the approval is recorded in a **local SQLite ledger** (`flagpromote.db`, owner-only `0600`, path overridable via `FLAGPROMOTE_DB_PATH`). So a second approver must reach that same database — same host, or a shared filesystem/volume. Making approvers act from their own machines is a deployment change, not a redesign: point `FLAGPROMOTE_DB_PATH` at a shared volume, put the shared core behind a thin auth service (so `--as` becomes a verified identity), or defer cross-user sign-off to Flagsmith's own Change Requests (which this tool already refuses to bypass).
- **"Target newer" warning is informational and over-eager.** The `__future__` write path does not bump the feature-state `updated_at` the planner reads, so recency degrades to creation order and the note can fire on every changing flag. It is shown once per plan with a per-flag list, never blocks, and drift safety comes from the both-sides content hash, not this timestamp.
- Built and verified against **local OSS Flagsmith 2.295.2**; the org-admin token on OSS cannot create projects, so live tests seed throwaway namespaced features in the existing project.
- Undo restores the **pre-apply snapshot** (including any drift value present at plan time), not an earlier original; it cannot recall audit-log rows, already-fired webhooks, or evaluations already served.
- A sub-millisecond window remains between a flag's pre-write re-read and its PATCH (Flagsmith exposes no ETag); the re-read narrows but cannot eliminate it.
- Not exercised live: running-experiment, pipeline-override and Change-Request-protected-target refusals (they need Experimentation, release pipelines or CR setups); they are covered by planner-level tests.

## Team

Falcons —Mann, Siddhesh, Vedang.
