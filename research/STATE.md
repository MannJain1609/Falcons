# Project state — paused by user, 26 Nov 2026

## The decision (REVISED 27 Nov — Job 1 dropped by user; promotion only)

Build **Flag Promote** for Toggle Wars Track 02: governed environment promotion for Flagsmith — plan (Terraform-style diff incl. segment overrides and MV weights) → approval by a second named person (out-of-band, hash-bound, no agent approve tool) → per-flag-atomic apply → verify via transient identities → full-snapshot undo. Plus tag-based batch and a standalone env diff. MCP front door + CLI for every verb.

- Master analysis: `research/phase1/JOB2-ANALYSIS.md` (problem evidence #7072/#1472/#5231/#6303/#542, differentiation ledger, 21 flows, verified technical foundations, risks, demo, build plan).
- Architecture simplified: no scheduler/worker in core (no expiry). Pieces: MCP server + CLI, SQLite, Flagsmith API client.
- Job 1 (customer grants, #8289) cut for focus; S-A/S-B research retained as the roadmap answer.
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
| Phase 1 study — COMPLETE for both jobs | Job 1: `research/phase1/S-A-competitor-shapes.md` (approval/expiry shapes), `S-B-flagsmith-contract.md` (identity/override API contract). Job 2: `S-C-promotion-shapes.md` (LD copy API, Terraform plan shape, differentiation ledger vs Compare/bulk-import/Release-Pipelines/#542), `S-D-promotion-contract.md` (__future__ endpoint PATCH-merge/PUT-replace semantics, per-flag atomic writes, write order + undo recipe, 16 day-one tests). Flow sketch: `flow-sketch.md` (flows 1–33; 29 descoped — segments are project-scoped) |
| GitHub repo | https://github.com/SiddheshKanawade/flagsmith-plugin (private; only competitor.md pushed) |

## Scope revision (26 Nov, user decision — supersedes earlier add-on list)

The product is **one governed pipeline (request → preview diff → approval → apply → verify → undo) with two committed request types**, pitched as "governed flag operations for everything Change Requests can't reach":

1. **Customer grants** (#8289): the full spine — request, approval, scheduled start, expiry restoring prior state, ledger. Unchanged.
2. **Environment promotion** (#7072, #1472, #5231, #6303, #542): per-flag promotion including segment overrides, tag-based batch ("promote everything tagged release-42"), standalone readable env-diff command, segment auto-create in target, kill-switch refusal, undo. Flows 27–31 plus batch/diff flows in `phase1/flow-sketch.md`.

**Dropped to fund it:** inventory add-on, billing check, value-schema check, batch grants, version-cohort scene; Slack approval demoted to stretch (CLI approval is the committed surface); customer view shrinks to a basic read tool.

**Out of promotion scope, deliberately:** drift dashboards, intended-vs-drift classification, scheduled multi-stage pipelines, dashboard UI, cross-instance sync (contested by the #542 mockup entrant, FlagLens entrants, and Flagsmith's Release Pipelines beta).

**Sequencing:** desk spine first; gate at Friday midday — if core flows 1–13 aren't green, promotion shrinks to the minimal slice (27–31) or README-next. **Daily tripwire now watches #542 and #7072 alongside #8289** (the maintainer is engaging with the mockup entrant on #542).

Demo sentence: "one pipeline, two changes Flagsmith can't govern."

## Paused before

Phase 0 (feasibility gate). Nothing is built; no Docker containers created; no credentials exist yet.

## Resume checklist

1. Start Docker Desktop (daemon was down; disk was 4.8 GB free — clearing space helps).
2. Re-check tripwire: Flagsmith issue #8289 and any new PRs touching identity overrides (`gh issue view 8289 -R Flagsmith/flagsmith`).
3. Read `research/phase1/S-B-flagsmith-contract.md` → run its TEST ON DAY ONE list against the local instance.
4. Phase 0 gate: compose up → admin + API key (git-ignored) → create/read/delete identity override via API → `mcp` 2.3.0 skeleton handshakes with Claude Code.
5. Then Phase 2: product design doc (inputs: S-A shapes file + evidence links above) → two AI reviewers → user sign-off.
