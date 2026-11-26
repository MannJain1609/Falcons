# Build process for Flag Promote — governed environment promotion (Toggle Wars, Track 02)

> **SCOPE NOTE (27 Nov):** the product is environment promotion ONLY — plan → approve → apply → verify → undo (`research/phase1/JOB2-ANALYSIS.md` is the master and overrides this file on scope). Any grant/expiry/customer-override wording below is legacy from an earlier, removed scope: do not implement it. The scheduler/worker is stretch-only (scheduled apply), not core.

For review before any build work starts. Written 2026-11-26; scope revised 2026-11-27.

Every step cites its source and carries a support label:
**[standard]** a published standard or specification · **[case data]** an industry study with data · **[controlled]** a controlled experiment · **[expert]** widely adopted expert practice, no measured evidence · **[vendor]** vendor guidance · **[inference]** our own extension of a source.

Full source notes, including what each agent could and could not verify: `P1-design-phase.md`, `P2-build-and-verify.md`, `P3-mcp-and-agents.md` in this folder.

## The honest evidence summary

Most of software process is expert practice, not measured science. Where we found real data, it says:

- **TDD:** an observational Microsoft/IBM study found 40–90% lower defect density at the cost of 15–35% longer initial development; a study of 82 professionals found the *order* (test first vs. after) had no important influence — what correlated with quality was small, steady steps. We therefore use test-first as a small-step discipline and as a **definition of done for AI agents** (the test exists, failed, then passed), not as a claim of proven defect reduction.
- **Review:** Google case data (9M changes): small changes, one reviewer, fast turnaround. Microsoft case data: the reviewer's main difficulty is understanding the change, so authors must attach context. Multiple reviewers with distinct perspectives has only mixed controlled support; applying it to AI reviewers is our inference.
- **Exploratory testing:** one controlled experiment found it as effective as scripted testing and cheaper to design — this justifies the edge-case phase.
- **AI agents and tests:** published benchmarks document agents editing tests to make them pass; Kent Beck reports the same. Guards are mandatory, not optional.

## What the MCP research changed

1. **Current MCP spec is 2026-07-28; the official Python SDK is `mcp` 2.3.0 (`MCPServer`).** Older FastMCP tutorials are stale. Pin the SDK; verify the protocol era against Claude Code and Codex on day one. [vendor/spec]
2. **Elicitation reaches the requester, not a second person**, and the spec says not to trust client-claimed identity. So MCP's built-in confirmation CANNOT be the approval step. [spec]
3. **Approval must be out-of-band and enforced server-side**: no agent-callable approve tool; the approver acts through their own channel under their own identity; the server rejects approver == requester. Pattern: NIST SP 800-53 AC-5 separation of duties [standard], GitHub prevent-self-review, OAuth CIBA's binding message [design by analogy — no MCP source covers this directly].
4. **Each pending request is bound to a content hash, a random ID and an expiry**, and the approver is shown a human-readable summary of exactly what will change. [analogy: CIBA; MCP security best practices]
5. **Scheduled starts and expiries cannot live in the MCP process** (it only runs when a client calls). They live in a SQLite table, executed by an idempotent per-minute poller (cron/launchd) that catches up after downtime. [expert]

## Decisions taken (defaults — veto any)

| Decision | Default | Why |
|---|---|---|
| Transport | stdio | Simplest; both target clients support it |
| State | SQLite file | Survives restarts; no server to run |
| SDK | official `mcp` 2.3.0, pinned | Current; in-memory test client |
| Approver channel | CLI command (`flagdesk approve <id>`) run by the approver, identity from an allowlist; local web page as stretch | Out-of-band, named identity, demoable |
| Scheduler | SQLite + cron poller | Flagsmith OSS has no scheduled flags; APScheduler 4 is alpha |
| External harness (Spec Kit, BMAD…) | None | No measured results; setup cost exceeds 3-day benefit. Optionally time-box OpenSpec to 1 hour |
| Language | Python 3.12 via uv | User's choice |
| Flagsmith | Open-source, local Docker | User's choice |

## The phases

### Phase 0 — Day-one feasibility (gate: stop and rethink if any fails)
1. Docker up; Flagsmith OSS running locally; admin user + API key created (stored git-ignored).
2. Per-customer (identity) overrides: create, read, delete via REST API — and via `flagsmith` CLI if its auth works against a local instance.
3. `mcp` 2.3.0 server skeleton handshakes with Claude Code (and Codex if available).
4. Pick and run the sample customer app (lightweight; disk is at 4.9 GB).

### Phase 1 — Study (parallel, Sonnet agents, capped)
- How LaunchDarkly (expiring targets, approvals), Reflag (company controls), Schematic (overrides) model this feature; what their UIs record. → feeds product doc.
- Flagsmith internals actually needed: identity/override endpoints, segment fallback behaviour, audit entries, Edge vs core identities on OSS.

### Phase 2 — Product design document (≤ 2 pages) [expert: Working Backwards + Shape Up]
Press-release paragraph · FAQ · problem narrative with the evidence (issues #7072, #1472, #5231, #6303, #542; LaunchDarkly copy-API and Terraform-plan precedent) · appetite (remaining days) · rabbit holes · explicit no-gos (no drift dashboards, no cross-project copy, no dashboard UI, no Slack in v1) · separation-of-duties requirement citing NIST AC-5 [standard].
**Review:** two AI reviewers with distinct perspectives — a product sceptic ("would a team use this?") and a Flagsmith-judge stand-in ("does this duplicate Flagsmith?") [inference from perspective-based reading — mixed evidence; lead decides]. Author attaches context notes [case data: Microsoft]. You sign off.

### Phase 3 — Technical design document (2–4 pages) [expert: Google design docs, Rust RFC]
Goals and non-goals · context diagram + container diagram (C4 levels 1–2 only) · the plan state machine (planned → approved/rejected → applying → applied → verified, undone; cancelled; terminal states immutable) as a transition table · tool list with annotations (`readOnlyHint`, `requiresUserInteraction` on submit) · approval protocol (hash, ID, expiry, allowlist) · scheduler design · alternatives considered · open questions. One short ADR per real decision [expert: Nygard].
**Review:** two AI reviewers — an architecture/safety reviewer and one that verifies **every Flagsmith call against the live local instance** (not just the spec, which has a known mismatch issue). You sign off.

### Phase 4 — User flows (~20, depth first) [expert: story mapping, walking skeleton, BDD]
- Example-mapping pass per feature area, then flows written as declarative Given-When-Then.
- **Flow 1 is the complete happy path** (promotion request → plan diff → approve → apply → verify → undo available → ledger). Flows 2–20 widen: rejection, self-approval refused, expiry edits, conflicts with manual dashboard edits, restart recovery, inventory of pre-existing overrides, customer view, multi-user customers, value-typed flags, etc.
- Each flow is numbered, has preconditions, and will run as an automated acceptance test.

### Phase 5 — Build, test-first [expert + case data, per evidence summary above]
1. **Walking skeleton:** Flow 1 end-to-end through a real local Flagsmith, ugly but complete, before anything else. [expert: tracer bullets]
2. Per flow: failing acceptance test → red-green-refactor in small steps. [expert: Canon TDD]
3. Test mix: acceptance tests against real Flagsmith (Docker), unit tests for the state machine and approval rules; prefer real implementations over mocks. [vendor: Google SWE book]
4. State machine: full transition table + Hypothesis stateful property test. Time: injected clock everywhere; freezegun fallback. [vendor docs]
5. **Agent guards:** implementation agents may not edit test files (enforced by hook); every task's done-evidence is failing-then-passing output; reviewer agent reads diffs ≤ 400 lines with author context. [vendor + benchmarks: ImpossibleBench]
6. MCP layer tested model-free via the SDK's in-memory client + tool-list snapshot; 8–12 scripted real-client runs as outcome-graded evals at the end. [vendor: Anthropic]

### Phase 6 — Run all flows
All ~20 acceptance flows green against real local Flagsmith + the sample app, in one command, from a clean database. Pass/fail table reported.

### Phase 7 — Edge cases [controlled: exploratory testing evidence]
1. Systematic: boundary values on plan age, version tokens and batch sizes; decision table over (environment × approver × state); state-transition sneak paths (approve twice, approve after expiry, cancel after start). [expert: ISTQB techniques]
2. Mutation testing (mutmut) on the approval and state-machine modules only; no coverage target. [case data: coverage is a weak quality proxy]
3. Two chartered exploratory sessions (60–90 min): one adversarial-requester charter (prompt-injection attempts through flag names and reasons; agent trying to approve), one operations charter (restarts, clock skew, Flagsmith down mid-apply).
4. Fix, re-run all flows.

### Phase 8 — Package
README (setup, judging-criteria mapping, what the agent does alone vs. waits for), demo script (three scenes: batch plan→approve→apply→verify; refused self-approval + drift refusal; undo restoring production), demo video, repo public, submit.

## Timeline against the deadline (submissions close Sat 29 Nov, 20:00 IST)

- **Today (Wed):** Phases 0–2 (feasibility gate by midday, study in parallel, product doc + review by evening).
- **Thu:** Phase 3 + Phase 4; walking skeleton started.
- **Fri:** Phase 5–6 (build flows; all green by evening).
- **Sat:** Phase 7 morning; Phase 8 afternoon; submit with ≥ 2 hours of buffer.

Scope (REVISED 27 Nov — promotion only; Job 1 dropped): one product, Flag Promote — plan / approve / apply / verify / undo for Flagsmith environments, plus tag batch and standalone diff. Flows and full analysis: research/phase1/JOB2-ANALYSIS.md (21 flows replace the earlier sketch groups). No scheduler/worker in core. Scheduled apply and Slack approval are stretch.

If the schedule slips: cut in this order — (1) scheduled-apply stretch, (2) Slack surface, (3) robustness flows 17–20, (4) tag batch (flow 2), (5) mutation testing. Never cut: spine (flow 1), approval rules (5–9), undo (16), standalone diff (3).
