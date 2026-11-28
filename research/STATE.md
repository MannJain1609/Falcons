# Project state — paused by user, 26 Nov 2026

## The decision (REVISED 27 Nov — Job 1 dropped by user; promotion only)

Build **Flag Promote** for Toggle Wars Track 02: governed environment promotion for Flagsmith — plan (Terraform-style diff incl. segment overrides and MV weights) → approval by a second named person (out-of-band, hash-bound, no agent approve tool) → per-flag-atomic apply → verify via transient identities → full-snapshot undo. Plus tag-based batch and a standalone env diff. MCP front door + CLI for every verb.

- Master analysis: `research/phase1/JOB2-ANALYSIS.md` (problem evidence #7072/#1472/#5231/#6303/#542, differentiation ledger, 21 flows, verified technical foundations, risks, demo, build plan).
- Architecture: MCP server + CLI, SQLite, Flagsmith API client. *(28 Nov, PR #2: scheduled apply added — `not_before` on plans, `fp run-due` one-shot worker for cron/launchd; apply still approval-gated and drift-voided.)*
- Scope is promotion only. An earlier grant-based scope was removed from the repo on user instruction (git history only) — do not implement grants, expiry or scheduled overrides.
- Tripwire each morning: #542, #7072, new Flagsmith PRs touching copy/promote (S-E recon file has the latest picture).
- Deadline: submissions close Sat 29 Nov, 20:00 IST. Public repo + README + demo video required.

## Approved process

`research/process/PROCESS.md` — phases 0–8 with sources and evidence labels (user reviewed and approved). Key defaults: local Docker open-source Flagsmith; Python 3.12 via uv; `mcp` SDK 2.3.0 pinned; stdio transport; SQLite state; cron/launchd poller for schedules; approval core server-side with CLI surface first, Slack Socket Mode as demo surface; no agent-callable approve tool; approver ≠ requester enforced server-side.

## Where everything lives

| What | Where |
|---|---|
| Approved process (phases, sources, timeline) | `research/process/PROCESS.md` |
| Process evidence notes | `research/process/P1-design-phase.md`, `P2-build-and-verify.md`, `P3-mcp-and-agents.md` |
| Idea shortlist evolution | `research/00-shortlist.md` (round 2), `research/round3/curated/FILTERED.md` (61 filtered problems), `research/round3/curated/INDEX.md` |
| Pain-point evidence by source | `research/01…08-*.md`, `research/round3/S1–S8*.json`, `research/round4/R1–R5*.json` |
| Deep dives on discarded ideas | `research/ideas/1–4*.md` |
| Agent/plugin landscape matrices | `research/round3/S7-agent-surface-matrix.md`, `S8-plugin-integration-matrix.md` |
| Other entrants (crowding map) | `hackathon-entrants.md` (259 repos, labelled) |
| Competitor list | `competitor.md` (committed and pushed) |
| Phase 1 study — COMPLETE | `research/phase1/FLOWS.md` (**the flow spec: 39 flows, state machine, priorities, test-bed seed — build tests from this**), `JOB2-ANALYSIS.md` (master analysis), `S-C` (promotion shapes + differentiation ledger), `S-D` (API contract, 16 day-one tests), `S-E` (threat recon), `S-F` (shared foundations), `S-G` (competitor flow depth, 41 edge cases), `S-H` (infra plan/apply patterns, 40 edge cases) |
| GitHub repo | https://github.com/SiddheshKanawade/flagsmith-plugin (private; only competitor.md pushed) |

## Paused before

Phase 0 (feasibility gate). Nothing is built; no Docker containers created; no credentials exist yet.

## Resume checklist

1. Start Docker Desktop (daemon was down; disk was 4.8 GB free — clearing space helps).
2. Re-check tripwire: Flagsmith issues #542 and #7072, plus any new PRs touching compare/copy/promote (`gh issue view 542 -R Flagsmith/flagsmith`).
3. Read `research/phase1/JOB2-ANALYSIS.md` (master) + `S-D` day-one list + `S-F` foundations.
4. Phase 0 gate: compose up → admin + API key (git-ignored) → S-D's write-path tests (__future__ PATCH/PUT, priorities, value typing, v1 vs v2 envs) → `mcp` 2.3.0 skeleton handshakes with Claude Code.
5. Then Phase 2: short product + tech docs distilled from JOB2-ANALYSIS → AI reviewer pass → user sign-off → walking skeleton (flow 1).
