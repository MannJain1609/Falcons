# CONTEXT.md — session handover for Flag Promote

**Repo: https://github.com/MannJain1609/Falcons** (branch `main`; this file lives at its root).

Written 27 Nov 2026 by the research session. Read this first, then `research/STATE.md` (the file index), then `research/phase1/FLOWS.md` (the 39-flow acceptance spec) and `research/phase1/JOB2-ANALYSIS.md` (the master analysis). Everything here is pushed to the repo, so any machine/session has it.

## What this is

Entry for **Toggle Wars: The Flagsmith Experimentation Hackathon** (WeMakeDevs), **Track 02 — AI Agents and Feature Flags**. **Deadline: Saturday 29 Nov 2026, 20:00 IST** — public repo + README + demo video. Team: Siddhesh (lead; this account), Mann, Vedang. One team, one project, one track.

Track 02 judging: uses the Flagsmith CLI/API/MCP server; saves real time; **a human approves changes**; clear output. Plus overall: Flagsmith is core; real impact; creativity; demo video.

## The product (final scope — do not re-litigate without the lead)

**Flag Promote — governed environment promotion for Flagsmith.**
Plan (Terraform-style diff incl. segment overrides + multivariate weights) → approval by a second named person → per-flag-atomic apply → verify → full-snapshot undo. Plus tag-based batch and a standalone read-only env diff. MCP server front door (requesters type plain English in Claude Code etc.) + CLI for every verb. Python 3.12 (uv), `mcp` SDK 2.3.0 pinned, stdio, SQLite. Local open-source Flagsmith in Docker. **No scheduler/worker in core.** Slack approval and scheduled apply are stretch only.

**History you must not re-open:** an earlier scope ("customer flag desk", grants with expiry, Flagsmith issue #8289) was researched, then **removed on the lead's instruction** — git history only. Do not implement grants/expiry/customer overrides. Shared facts that survived live in `research/phase1/S-F-shared-foundations.md`.

## Why this product (one paragraph)

Promotion is the most-asked Flagsmith problem of 2026 (issues #7072, #1472, #5231, #6303, #542 — all open, first-hand). Verified in source: the Compare page is read-only; bulk import omits segment overrides and its overwrite mode deletes the target's; Release Pipelines (closed beta) never reads source state and has no diff/approval/undo; Change Requests can't author via API keys (HTTP 500) and don't span environments. No entrant or third-party tool anywhere does approve-gated apply between Flagsmith environments (recon 27 Nov, `S-E`). Differentiation ledger: `S-C` and JOB2-ANALYSIS §4.

## Key design rules (each has a verified source — see S-D/S-G)

1. PATCH to change (merges segment overrides by id), **PUT only for full-snapshot undo, never partial PUT** (it resets omitted fields). Always send explicit override priorities.
2. One `__future__` call per flag = one DB transaction (atomic per flag). Batch = halt-on-first-error + journal.
3. No ETag anywhere → hash-bound plans: approval binds to a content hash; target drift ⇒ refuse, re-plan. Apply idempotent, keyed on the plan hash.
4. Approval is **out-of-band** (approver's own CLI identity, allowlist): no agent-callable approve tool; requester ≠ approver; **plan editors can't approve**; approval voided on edit; `WITHDRAWN` (author) distinct from `REJECTED` (reviewer).
5. Refusals: kill-switch-tagged flags, flags in running experiments, `segment_managed_by=release_pipeline` overrides; errors block / warnings proceed (Unleash pattern); permission on target env checked at plan time.
6. Verify via transient identities (`transient:true` + traits; response `reason` names the matching segment). Undo is itself a reviewed plan (GrowthBook revert pattern).
7. Original edge cases nobody else documents (own them in README): flag **type mismatch** and **MV variant-set mismatch** between environments → block with explanation.

## Where everything lives

| What | Where |
|---|---|
| File index + resume checklist | `research/STATE.md` |
| Master analysis: evidence, 21 flows (§6), ledger, risks, demo, build plan | `research/phase1/JOB2-ANALYSIS.md` |
| Build process, phases 0–8, evidence-labelled, cut order | `research/process/PROCESS.md` (scope banner = promotion only) |
| Verified API contract + 16 day-one tests | `research/phase1/S-D-promotion-contract.md` |
| Competitor copy/promote shapes + differentiation | `research/phase1/S-C-promotion-shapes.md` |
| Flow-level competitor edge cases (41 rows) | `research/phase1/S-G-competitor-flow-depth.md` |
| Infra plan/apply patterns (Terraform/Argo/Atlantis) | `research/phase1/S-H-infra-flow-patterns.md` — **see In-flight below** |
| Shared foundations (auth, local run, verify trick, approval shapes) | `research/phase1/S-F-shared-foundations.md` |
| Fresh threat recon (27 Nov) | `research/phase1/S-E-promotion-recon.md` |
| Raw evidence archives (provenance only, NOT scope) | `research/round3/`, `round4/`, `ideas/`, `01–08*.md` |
| Crowding map of other entrants | `hackathon-entrants.md` |

## In-flight at handover

Nothing. All research landed and the flow spec is synthesized: **`research/phase1/FLOWS.md`** (39 flows with the state machine, priorities against the cut order, and the test-bed seed) is the Phase-4 specification — acceptance tests are written from it directly. Next action for the executing session: **Phase 0 feasibility gate** (Docker up → PROCESS.md Phase 0 + S-D's day-one tests).

## The build pipeline from here (PROCESS.md is authoritative)

Phase 0 gate (Docker up → Flagsmith compose → admin + API key git-ignored → S-D's day-one write-path tests → `mcp` 2.3.0 handshake with Claude Code) → short product+tech docs distilled from JOB2-ANALYSIS → AI-reviewer pass → **lead sign-off (×2)** → walking skeleton = flow 1 end-to-end → test-first build of remaining flows → run all flows from clean DB → edge-case passes (Hypothesis stateful, boundaries, two exploratory charters, mutation on approval/plan modules) → README + demo video + submit. Cut order if slipping: scheduled-apply → Slack → robustness flows 17–20 → batch → mutation. Never cut: spine, approval rules, undo, diff.

## Working agreements (the lead's standing instructions)

- **Subagents on smaller models** (Sonnet; Haiku for mechanical work), capped tool budgets — credits are tight.
- GitHub **read-only** for research (`gh`); never write to others' repos. Reddit/G2/StackExchange/Medium block our tools — **do not route around blocked sites**.
- Every factual claim cites a URL/file actually opened; no invented quotes (<15 words when quoting); mark unverified as such.
- Credentials: local-only, git-ignored, never echoed in chat. No LLM API key needed (MCP client supplies the model).
- **Morning tripwire** (2 min): `gh issue view 542 -R Flagsmith/flagsmith`, check #7072, and new Flagsmith PRs touching compare/copy/promote. #542 is assigned to two maintainers (no PR/milestone as of 27 Nov) — if Flagsmith ships apply-between-envs, pivot the pitch to approval+batch+verify+undo.
- Lead reviews: product doc and tech doc sign-offs. Pauses when the lead says pause; store findings before stopping.
- **Commit and push after every stage**: each completed phase, each flow going green, each document — small commits with clear messages to this repo. Never leave finished work uncommitted; the repo is the team's shared state.
- **TDD is mandatory during development**: every flow starts as a failing acceptance test (from FLOWS.md), then red → green → refactor in small steps. Implementation subagents may NOT edit test files (enforce with a hook or review); each task's done-evidence is failing-then-passing test output. Mutation testing on the approval/plan modules before submission.
- **Use multiple subagents to avoid context bloat and context rot**: the main session orchestrates and holds decisions; delegate self-contained work (implementing a flow, writing a doc section, reviewing a diff, researching a question) to subagents with narrow briefs and capped budgets, on smaller models (Sonnet; Haiku for mechanical tasks). Give each subagent the file paths it needs, not pasted content; require it to write results to disk. Reviewer agents get the diff and context notes, never the implementer's conversation. Keep the main context for: plan state, user decisions, gate results.

## Human steps (everything else is the session's job, including starting Docker and cloning)

- Design-doc sign-offs: **settled in advance** — see "Pre-approved decisions". No stops.
- `gh auth login` only if the machine isn't authenticated (the session will ask).
- At submission: flip Falcons **public** (Mann has admin), record demo narration, submit the WeMakeDevs form from a registered account; every team member must be registered on wemakedevs.org.
- Note: ~4.8 GB disk free on the original machine — tight but sufficient for Flagsmith's images.

## Pre-approved decisions — sign-offs settled by Siddhesh, 27 Nov (do NOT stop to ask)

The lead has pre-answered every judgment call the product and tech docs would have raised. The two sign-off stops are **waived**: write both docs to match these decisions and proceed. Contact Siddhesh only if you hit a genuine contradiction between these decisions, FLOWS.md and reality.

1. **Name: Flag Promote.** README title, demo, submission. CLI command `flagpromote` (alias `fp`).
2. **Plan clash (flow 28): BLOCK.** One pending plan per flag+target; the second requester gets a link to the first; the first author may withdraw. No void-each-other logic.
3. **Approver allowlist: siddhesh, mann, vedang** — all three, any may approve a plan they didn't request or edit; server enforces requester/editor ≠ approver.
4. **Spare time goes to hardening flows (24, 26–35)** — locks, crash-resume, abort, secret masking. Slack approval and scheduled apply are NOT built this session.
5. Defaults set by the research session: batch cap 50 flags; plan TTL 24 h; prune requires typed confirm (flow 22); per-environment allowlist scoping supported but all three approvers valid everywhere for the demo; SQLite DB at `./flagpromote.db`, secrets in git-ignored `.env`.

## Kickoff prompt for the executing session

Paste this (and nothing else) to start the build session from the repo root:

> You are executing the build pipeline for Flag Promote. Set up your own prerequisites first: if this repo is not already your working directory, clone https://github.com/MannJain1609/Falcons and work from its root; check `gh auth status` and, if unauthenticated, ask me to run `! gh auth login`; start the Docker daemon yourself if it is not running (on macOS `open -a Docker`, then wait until `docker info` succeeds). Then read CONTEXT.md, research/STATE.md, research/phase1/FLOWS.md and research/process/PROCESS.md — scope is frozen; do not re-litigate it. Start with Phase 0 (feasibility gate): bring up local open-source Flagsmith via docker compose, create the admin user and API keys (git-ignored), run every TEST ON DAY ONE item from research/phase1/S-D-promotion-contract.md and record results in research/phase0-results.md, and verify an `mcp` 2.3.0 server skeleton handshakes with Claude Code. Report the gate verdict to me before Phase 2. Then proceed through the phases without stopping: short product + tech docs distilled from JOB2-ANALYSIS.md, written to match the **Pre-approved decisions** section of CONTEXT.md (sign-offs are settled — do not wait for approval; contact Siddhesh only on a genuine contradiction), then the walking skeleton (flow 1), then test-first implementation of the flows in FLOWS.md priority order; if core finishes early, build the hardening flows (24, 26–35) — not Slack, not scheduled apply. Follow the working agreements in CONTEXT.md strictly: TDD with failing-test-first evidence, subagents for self-contained work to keep your context lean (smaller models, capped budgets), commit and push to origin after every stage and every green flow, check issues #542/#7072 and new Flagsmith PRs once at the start, and keep credentials git-ignored and never echoed. Target: complete the pipeline this session (~5–6 hours); if anything threatens that, apply PROCESS.md's cut order and tell me immediately.

## Testing kickoff prompt (deepening + further testing — share with whoever runs it)

Paste this to start a testing session. Teammates can split it: phases T1–T2 and T3 must run sequentially on one machine (they share the repo and DB), but a second teammate on their own machine with their own local Flagsmith can take T3's families in parallel on a short-lived branch; merge via PR.

> You are deepening and extending the test suite for Flag Promote. Set up your own prerequisites: clone https://github.com/MannJain1609/Falcons if not already your working directory; check `gh auth status` (ask me to run `! gh auth login` if needed); start Docker if down; follow README quickstart to bring up local Flagsmith, create the admin, seed, `uv sync`, and run `uv run pytest -q` to confirm the ~101-test baseline is green (~3 min, drives live Flagsmith) before changing anything.
>
> Read first: CONTEXT.md (working agreements — binding: never modify existing test files, new tests/files only; TDD with failing-test-first evidence for any code fix; commit+push after every green stage; subagents on smaller models for self-contained work; credentials git-ignored, never echoed), research/testing-techniques.md (the sourced playbook), research/phase1/FLOWS.md, research/mcp-gap-report.md, research/verification-run.md.
>
> **T1 — Measure the suite's depth before deepening (the lead suspects shallowness; prove or refute it with numbers):** (1) Oracle audit: classify every test's strongest assertion — independent-state oracle (reads Flagsmith back via raw API/environment document), own-output oracle (asserts our CLI/MCP return values only), or smoke (exit code / didn't crash). Table per test file; flag flows whose only coverage is own-output or smoke — self-confirmation through our own client on both write and read paths is the shallow pattern. (2) Mutation testing, scoped: NEVER run mutants against the 3-minute live suite; run mutmut over the pure modules (statemachine.py, hashing.py, approval.py, diff.py) using only the fast Flagsmith-free unit tests; if mutmut misbehaves, hand-roll 10–15 deliberate breaks instead — the measurement matters, not the tool. Record score per module and every surviving mutant. (3) Structural: zero-assert tests, assertions-per-test, sleeps. Write research/test-depth-report.md with all of it.
>
> **T2 — Deepen where T1 points:** kill the surviving mutants that matter (approval, statemachine, hashing first) with new tests; add independent-oracle assertions for every flow T1 flagged — raw HTTP reads of Flagsmith state (not our client helpers) asserting concrete end state, as new tests/depth/ files with their own conftest; add a Hypothesis stateful machine over the plan lifecycle (ops: plan, edit, approve-as-various, reject, withdraw, apply, undo; invariants: terminal immutability, requester/editor≠approver, approvals void on edit, one pending plan per flag+target, journal monotonic; ~300 examples, deadline=None); add the metamorphic relations (apply ⇒ re-diff empty except kept/skipped; undo∘apply ⇒ snapshot restored field-level; plan twice ⇒ identical hash; diff(A,A) ⇒ empty). Re-run mutation after; report before/after.
>
> **T3 — The impactful families (research/testing-techniques.md has sources and detail):** (a) SQLite concurrency: multi-process stress of apply+approve on one DB — a CONFIRMED finding awaits: src/flagpromote/store.py:89 is a bare sqlite3.connect with no busy_timeout/WAL/BEGIN IMMEDIATE; reproduce SQLITE_BUSY, then fix it failing-test-first. (b) Approval-boundary abuse: `--as` case/whitespace/Unicode variants, tampering a stored plan row (hash must catch it), regression that no MCP tool sequence reaches APPROVED. (c) Secret canary scan: plant canary values, grep every surface — CLI, MCP, ledger, logs, the SQLite file. (d) MCP argument fuzzing via Hypothesis against the in-memory client (malformed/hostile tool JSON; expect isError, never tracebacks). (e) CLI vs MCP differential parity on the same operations. (f) Plan-TTL boundaries with the injected clock.
>
> **T4 — Close out:** two chartered exploratory sessions (adversarial requester incl. prompt-injection content in flag names/values rendered inert; operational: restarts, kill -9 at journal write points, Flagsmith down mid-apply) logging notes and bugs; then a cold-run README replay on a clean checkout. Every REAL bug found anywhere: verify on main (file:line root cause), fix failing-test-first, own commit, push; approval-semantics changes beyond FLOWS.md: stop and ask me. Update research/test-depth-report.md with final numbers; full suite green before every push; re-seed the demo and leave containers running when done. Report: shallowness verdict with numbers, bugs found/fixed with commits, residual gaps.

## Pitch lines (tested against the evidence)

- One-liner: **"Promote flags like code ships: plan, approve, apply, verify, undo."**
- Never claim "Flagsmith has no approvals" — say: *even with Change Requests, promotion between environments has no diff, no approval, no undo, and API-key authors can't use CRs at all; Flag Promote closes that on every plan, including free.*
- Demo (3 min): batch plan→approve→apply→verify (with kill-switch exclusion shown) · self-approval refused + drift refusal · undo restores production · criteria card.
