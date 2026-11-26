# Flag Promote — the Job-2-only product (master analysis, 27 Nov 2026)

**The product is environment promotion only.** This is the master document; anything elsewhere that mentions customer grants, expiry or scheduled overrides is legacy from an earlier, removed scope — do not implement it. Sources: S-C (competitor shapes), S-D (verified API contract), S-F (shared foundations: auth, local run, verify trick, approval shapes), ideas/2-environment-drift.md, round3 chunk-B/verdicts-B, S-E (fresh recon).

## 1. One-liner

**Promote flags like code ships.** Plan → a second person approves → apply → verify → undo, for Flagsmith environments. Terraform-plan ergonomics for the flag changes teams today retype by hand.

## 2. The problem, in their users' words (all first-hand, on Flagsmith's tracker)

- #7072 (Mar 2026, open): developers struggle to move a flag with five segment overrides between environments; "one typo can break production". Staff: makes sense, not on short-term roadmap.
- #1472 (2022, open; re-voiced Mar 2025): about to write his own script to copy flags tagged "promote", wants a diff before applying.
- #5231 (Mar 2025, open): creates the same segment rules three times, once per environment.
- #6303 (Nov 2025, open): post-processes CLI exports with Python/sed just to diff environments.
- #542 (Dec 2021, open, 11 comments): the original "apply features from one environment to another" ask; a hackathon entrant posted a dashboard mockup 10 Nov; maintainer engaged.
- Careem mobile engineering manager (PeerSpot review): wants to set a flag's value across environments in one view. AWS Marketplace reviewer: cross-environment management is weak.
- Same pain at competitors: Flipt #5382 (closed as shipped — validation of demand), Unleash #12765 (4 instances, ~200 flags, diffed by eye), GrowthBook #443 (open since 2022).

This was the single most-asked Flagsmith problem in our 2026 recency ranking.

## 3. Today, by hand (the demo's "before" picture)

1. Engineer works out which flags belong to the release (PRs + memory).
2. Opens dashboard Compare page — sees differences, read-only.
3. For each flag: opens target environment, retypes value, toggles enabled, re-creates each segment override and its priority, re-enters multivariate weights. 2–5 min per flag, error-prone (#7072's typo).
4. Checks production by clicking around (often skipped). Posts in chat what changed.
5. Alternative "tools" make it worse: bulk export silently omits segments/tags and its overwrite mode **deletes** the target's segment overrides and identity states (verified in source, S-C); the Terraform provider drifts from dashboard edits and until recently lost overrides.

## 4. Why nothing existing solves it (differentiation ledger, source-verified)

| Existing thing | What it does | What it can't do (and we do) |
|---|---|---|
| Compare Environments page | Read-only diff in dashboard | Plan, approve, apply, verify, undo |
| Bulk import/export | Copies values; overwrite mode | Omits segment overrides + tags; **destroys** target overrides; no diff, no undo |
| Release Pipelines (closed beta, paid) | Timed, pre-authored actions per stage | Never reads source state; no diff/approval/undo; we must skip its `segment_managed_by` overrides |
| Environment clone | New environment at creation only | Not promotion between existing envs |
| Change Requests (paid) | Approve an edit in one environment | Nothing cross-environment |
| #542 entrant mockup | Dashboard apply screen (scope part-unknown, Figma 403) | Second-person approval, version-checked apply, batch, undo, refusals |
| LaunchDarkly copy API (Enterprise) | includedActions copy with 409 locking | No undo; segments per-env so same-name ≠ same; Enterprise-only — our free-plan + undo story survives |
| Terraform provider | Flags as code | Dashboard edits drift; needs HCL adoption; no ad-hoc "promote what's in staging now" |

## 5. Product scope

**Core (committed):**
- `plan`: diff env A → env B for a flag, a tag group, or all; Terraform-style `+/~/-` with a summary count line; includes environment default (enabled + value), segment overrides (with priorities), multivariate weights. Severity levels: errors block (flag in running experiment; pipeline-managed override), warnings don't (production-ahead reverse diff, kill-switch tag → do-not-promote unless explicitly included).
- `approve` / `reject`: second named person, out-of-band CLI under their own identity; server refuses approver == requester; approval bound to the plan's content hash — target drift between plan and apply ⇒ refuse and re-plan.
- `apply`: executes the exact approved plan; per-flag atomic via the `__future__` endpoint (PATCH, explicit priorities); halt-on-first-error across flags with a journal; snapshot of target taken first.
- `verify`: transient-identity evaluations against env B; reports observed truth per flag.
- `undo`: full-snapshot PUT per flag; if target drifted since apply, three-way diff and ask.
- `diff` standalone (read-only, no approval) — the #6303 ask; same engine as plan.
- MCP server front door (requests in plain English from Claude Code etc.) + CLI equivalents for every verb (tests, CI, and judges without MCP).

**Stretch, in order:** Slack approval (Socket Mode); scheduled apply ("promote at 02:00" — brings a worker back, optional); PR-comment mode (plan posted on a release PR).

**Explicit non-goals:** drift dashboards, intended-vs-drift classification, continuous sync, cross-project/instance copy, dashboard UI, multi-stage timed progressions (Release Pipelines' turf).

**Architecture simplification vs the two-job product:** no expiry ⇒ **no scheduler/worker in core**. Pieces: MCP server + CLI (one codebase), SQLite (plans, approvals, snapshots, journal, ledger), Flagsmith API client. The worker returns only if scheduled-apply stretch happens.

## 6. The flows (depth first; replaces groups A–G of flow-sketch.md)

**Spine**
1. Full happy path: request "promote checkout-v2 staging→production" → plan (one flag, value + 2 segment overrides, `~` marks) → Priya approves → apply → verify ("prod users in beta segment now get v2") → ledger row + undo token.
2. Tag batch: "promote release-42" (4 flags) → one combined plan with per-flag sections and summary line → one approval → per-flag apply, journal, per-flag results.
3. Standalone diff, no approval, clean output (works as plan preview too).
4. Multivariate flag: weights copied by option id; plan shows weight changes.

**Approval machinery**
5. Self-approval refused (requester == approver), server-side.
6. Approver not on allowlist refused.
7. Reject: nothing written; reason in ledger.
8. Hash binding: target env changes between plan and approval → apply refuses, demands re-plan.
9. Decided-plan immutability: approve twice idempotent; approve after reject refused; stale plan (age limit) refused.

**Refusals and safety**
10. Kill-switch-tagged flag in scope → excluded with warning; explicit `--include` + approval to override.
11. Flag attached to a running experiment → error-level block.
12. Pipeline-managed segment overrides (`segment_managed_by=release_pipeline`) → skipped, noted in plan.
13. Target env has Change Requests enabled (409) → dual-path: surface it, offer to stage via native CR (paid envs), never bypass.
14. Production-ahead reverse diff (prod has a hotfix staging lacks) → warning with direction arrows; never auto-overwritten silently.
15. Overrides not named in the plan survive apply untouched (PATCH-merge semantics proven by test).

**Apply/undo robustness**
16. Undo restores the snapshot exactly (including deleting overrides the promotion created).
17. Undo after target drifted → three-way diff prompt, no silent overwrite.
18. Mid-batch failure (flag 3 of 4 errors) → halt, journal shows applied/pending, options: resume or undo-applied.
19. Flagsmith unreachable mid-apply → per-flag atomicity means no half-flag; retry safe; journal accurate.
20. Verify failure (flag applied but evaluation contradicts plan) → red report + one-command undo offer.

**Read value**
21. Ledger: who promoted what, when, approved by whom, with links to undo tokens; filter by env/tag/date.

Phase 7 still adds: boundary/decision-table cases, Hypothesis stateful sequences over the plan→approve→apply→undo machine, adversarial exploratory session (prompt injection via flag names/descriptions; agent attempting approval), operational session (restarts, concurrent dashboard edits).

## 7. Technical foundations (verified in S-D, source-cited there)

- `__future__` endpoint: GET/PATCH/PUT one object = default + segment_overrides + variants. PATCH merges by segment id; PUT replaces and **resets omitted fields** → rule: PATCH to change, PUT only for snapshot restore, never partial PUT.
- Always send explicit override priorities (auto-priority can 400 and roll back).
- One call per flag = one DB transaction; publishes a version on v2 environments.
- MV option ids are project-scoped → same-project copy by id is safe. Segments are project-scoped → no mapping needed (cross-project is out of scope anyway).
- No ETag/If-Match anywhere → our own read-compare-write with content hashes.
- Env document (2 GETs) = cheap whole-env read for diff; carries no updated_at.
- Classic fallback write order if `__future__` misbehaves: overrides first, default last; delete via `DELETE /api/v1/features/feature-segments/{id}/`.
- 409 `change_requests_enabled` check is `minimum_change_request_approvals != null` (no plan check) — may be reproducible on OSS: day-one test.
- Day-one tests: the 16 in S-D §(c), led by PATCH priority collision, PUT-with-omitted-list semantics, v1 vs v2 env behaviour, value typing round-trip, audit/webhook rows per write type.

## 8. Risks and judge objections, with answers

1. **"Release Pipelines will do this"** → verified: stages never read source state; no diff/approval/undo; different job (timed progression vs state promotion). Say it with the source file name.
2. **#542 entrant / Flagsmith ships apply** → maintainer is engaged on the thread; mockup is dashboard-apply without approval/undo/batch. Tripwire: check #542/#7072 + new PRs each morning (S-E recon covers today). If they ship: our pitch narrows to approval + batch + verify + undo — still standing.
3. **"Just use Terraform"** → drift from dashboard edits is the top-voted provider complaint; Terraform can't do ad-hoc "promote what staging has now"; no undo of live state.
4. **"Why is Flagsmith core here?"** (judge criterion) → every verb is Flagsmith API calls; verification uses Flagsmith's own evaluation engine; dual-path integrates native Change Requests where present.
5. **Crowding within the hackathon** → 2–3 drift-viewer entrants, none visibly doing approve-gated apply with undo (S-E confirms/updates). Our differentiation ledger is README-ready.
6. **Demo risk** → all seeded, no clocks needed anymore (simpler than the two-job demo); backup recording before submission night.

## 9. Demo (3 minutes)

- 0:00–0:25 Problem in their words: #7072 quote + bulk-import destruction shown live (import wipes an override — 10s of horror).
- 0:25–1:40 Scene 1: plan for release-42 (4 flags, +/~/- summary), Priya approves in her terminal, apply, verify output. One flag was kill-switch-tagged — shown excluded.
- 1:40–2:10 Scene 2: agent tries to approve its own plan → refused (no tool, server rule). Target edited mid-flight → apply refuses, re-plan shows the drift.
- 2:10–2:45 Scene 3: the promoted release misbehaves → one-command undo, prod restored exactly; ledger shows the whole story.
- 2:45–3:00 Criteria card: MCP+API+CLI ✓ / saves real time (vs hand-retyping per env) ✓ / human approves ✓ / clear output ✓ — "on every plan, including free."

## 10. Build plan against the clock (now ~2.5 days)

- **Today:** Phase 0 gate (Docker; S-D day-one tests; MCP skeleton handshake) → product + tech docs (short, from this analysis) → reviewer pass → walking skeleton of flow 1 started.
- **Fri:** flows 1–9 green (spine + approval) by midday gate; 10–20 by evening.
- **Sat:** flow 21 + Phase 7 edge passes + mutation on approval/plan modules → README, video, submit with buffer.
- **Cut order if slipping:** scheduled-apply stretch → Slack → flows 17–20 robustness extras → batch (flow 2) last-resort (never cut: spine, approval rules, undo, diff).

## 11. Roadmap answer (if a judge asks "what else could this pipeline govern?")

The same plan → approve → apply → verify → undo pipeline generalises to other ungoverned Flagsmith changes (e.g. per-customer overrides, which bypass Change Requests on every plan). Researched and deliberately cut for focus; out of scope for this build.
