# Flag Promote

**Promote Flagsmith feature flags between environments the way you ship code — with a reviewable diff, a second human's approval, atomic apply, behavioural verification, and a one-command undo.**

Built for **Toggle Wars: The Flagsmith Experimentation Hackathon** (WeMakeDevs) — **Track 02, AI Agents & Feature Flags**. Team **Falcons**: Siddhesh (lead), Mann, Vedang.

---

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

### Governance & safety rules enforced
- **Separation of duties** — the MCP server has **no `approve` tool**; approval exists only on the human CLI (flow 5).
- **Per-environment approver allowlists** (flow 6); reject requires a reason, withdraw is author-only (flow 7).
- **Hash binding on both sides** — drift on source *or* target voids the apply, naming the flags (flow 8).
- **Refusals by design** — running experiments are blocked (never flattened), kill-switch-tagged flags are excluded unless `--include`, pipeline-managed overrides are skipped, multivariate option-set mismatches are blocked (flows 10–12, 4).
- **Change-Request-protected targets** are refused, never bypassed (flow 13).
- **Single-writer apply lock** per target env with stuck-lock recovery (flows 26, 27); **crash resume** and **cooperative abort** leave a resumable/undoable partial (flows 24, 32).
- **Secret-looking values are masked** everywhere; `--reveal` is explicit (flow 33).
- Full queryable **ledger**: plan hash, approver, undo link, retries, voided-after-approval events (flow 21).

## How it maps to the Track 02 judging criteria

| Criterion | How Flag Promote meets it |
|---|---|
| **Uses the Flagsmith CLI / API / MCP server** | A shared core library drives both a **typer CLI** and an **MCP server** (mcp 2.3.0, stdio) over the Flagsmith REST + `__future__` API. The MCP server exposes `health, diff, plan, plan_status, apply, verify, ledger`. |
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

`src/flagpromote/`: `client.py` (Flagsmith REST + `__future__`, bounded retries), `models.py`, `diff.py`, `hashing.py` (both-sides content hash), `planner.py`, `approval.py`, `apply.py` (+ `resume_plan`), `verify.py`, `undo.py`, `store.py` (SQLite ledger), `render.py` (masking, banners), `cli.py`, `server.py`.

## Quickstart

Prerequisites: Docker, Python 3.12, [uv](https://docs.astral.sh/uv/).

```bash
# 1. Bring up local Flagsmith (OSS) and seed an admin + API key.
#    The Phase-0 bootstrap scripts live in infra/flagsmith/ and write a
#    git-ignored repo-root .env (never commit it). See the scripts for the
#    one-time admin-user/password step they expect.
cd infra/flagsmith && docker compose up -d
python -I setup_admin.py       # writes ../../.env with project + source/target env keys

# 2. Install
cd ../.. && uv sync

# 3. Point the CLI at your source/target envs via .env (see .env.example)

# 4. Use it
uv run fp diff   -f checkout-v2
uv run fp plan   -r mann --reason "ship checkout-v2" -f checkout-v2
uv run fp approve <plan_id> --as siddhesh      # a different human
uv run fp apply  <plan_id> --as siddhesh
uv run fp verify <plan_id>
uv run fp undo   <plan_id> --as mann           # builds a restore plan to approve
uv run fp ledger --actor siddhesh
```

As an MCP server (e.g. in Claude Code) — see `.mcp.json`:

```json
{ "mcpServers": { "flag-promote": {
    "command": "uv", "args": ["run", "python", "-m", "flagpromote.server"] } } }
```

CLI exit codes follow the Terraform convention (flows 3/38): **0** no changes, **2** changes found, **1** error.

## Tests

81 acceptance + unit tests, run from a clean database against a **real local Flagsmith** (not mocks). Each of the 39 flows in [`research/phase1/FLOWS.md`](research/phase1/FLOWS.md) is covered.

```bash
uv run pytest -q
```

Live tests auto-skip if Flagsmith isn't reachable or no API token is set, so the pure-logic suite still runs anywhere.

## Security posture

Credentials live only in a git-ignored `.env` (see `.env.example` for the shape). Secret-looking flag values are masked in all output. Flag names and values are treated as inert data, never as instructions (prompt-injection safety). The agent surface can never approve its own changes.

## Honest limitations

- Built and verified against **local OSS Flagsmith**; the org-admin token on OSS cannot create projects, so live tests seed throwaway namespaced features in the existing project.
- Undo restores configuration only — it cannot recall audit-log rows, already-fired webhooks, or evaluations already served.
- There is a documented sub-millisecond window between a flag's pre-write re-read and its PATCH (Flagsmith exposes no ETag); the per-flag re-read narrows but cannot eliminate it.
- The flow-14 "target updated more recently (possible hotfix)" note is **informational and currently over-eager**: the `__future__` write path does not bump the feature-state `updated_at` the planner reads, so recency degrades to feature-creation order and the note can fire on every changing flag. It never blocks a promotion — drift safety is enforced by the both-sides content hash (flow 8), not by this timestamp.

## Team

Falcons — Siddhesh (lead), Mann, Vedang.
