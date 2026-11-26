# Flow sketch for Phase 4 — SUPERSEDED 27 Nov

Job 1 was dropped; the product is promotion-only. The current flow list (21 flows) lives in `JOB2-ANALYSIS.md` §6. This file is retained for the grant flows (groups A–F) should Job 1 return as roadmap work.

# Original sketch (stored while paused, 26 Nov 2026)

Input to Phase 4, where each becomes a numbered Given-When-Then acceptance test. Flow 1 is built first as the walking skeleton. Groups A–E were sketched in conversation; group F was added after the user asked whether the multi-customer core case was covered — it was under-represented.

## A. Spine
1. Full lifecycle (depth-first skeleton): request trial for Acme → preview (current state, blast radius, "nobody else affected") → second person approves → scheduled start fires → desk verifies Acme users evaluate ON → expiry day → removal proposed → human approves → prior state restored → complete ledger trail.
2. Immediate start (no future date).
3. Named single user (identity override path) instead of a company (segment override path).
4. Value flag: "give Acme limit=100" (typed value, not boolean).

## B. Approval rules
5. Self-approval refused (requester == approver), server-side.
6. Approver not on allowlist refused.
7. Rejection: nothing written to Flagsmith; reason recorded.
8. Request edited after approval → approval resets (content-hash binding; Unleash pattern).
9. Approving an expired or already-decided request → refused / idempotent.

## C. Time and worker
10. Scheduled start fires on time (injected clock).
11. Worker down at due time → next tick catches up, applies late, records lateness.
12. Expiry proposes removal; nothing removed until approved.
13. Pre-existing identity override is snapshot-restored at expiry, not deleted.

## D. Conflict and failure
14. Manual dashboard edit mid-window → drift detected and flagged, not overwritten.
15. Flag archived/deleted before start date → clean failure, ledger + approver notified.
16. Flagsmith unreachable at apply → retry, stays scheduled, no half-applied state.
17. Identity override shadows segment grant → preview warns (overridden_by == IDENTITY check from the contract study).

## E. Read-only value
18. Customer view: "what does Acme have that differs from default, and why".
19. Ledger queries: active, expiring soon, by customer.
20. First-run inventory: pre-existing overrides with no reason or end date.

## F. Multi-customer base (the core B2B case — added)
21. Isolation: grant to Acme; Globex and Initech still evaluate OFF (checked in preview AND verified after apply by evaluating samples from other companies).
22. Same flag, several customers, different expiry windows — each expiry fires independently, removes only its own grant.
23. Overlapping grant sources: customer already has the feature via a plan rule → preview says "no change needed: plan rule", writes nothing.
24. One customer, many flags: grants stay distinct in view, ledger and expiry.
25. Batch request: one request covering N named customers → one approval → N grants, N ledger rows; partial failure handled per-customer.
26. Customer disambiguation: ambiguous name ("Acme" vs acme-corp / acme-gmbh traits) → desk asks the requester, never guesses.

## Test-bed requirement (derived from group F)
Seed the sample app as a multi-tenant base: ~6 companies across plans (free/pro/enterprise), several users per company, pre-existing undocumented overrides (feeds flow 20), one company with a conflicting identity override (feeds flow 17), one ambiguous company-name pair (feeds flow 26).

## G. Environment promotion (second request type — COMMITTED scope 26 Nov; builds after flows 1–13 are green, target Friday midday; shrinks to flows 27–31 only if that gate slips)
G-extras committed with it:
32. Tag-based batch: "promote everything tagged release-42" → one combined diff, one approval, per-flag apply results (partial failure handled per flag) — the #1472 ask.
33. Standalone env diff command (read-only, no approval needed): clean human-readable diff of two environments for a flag set — the #6303 ask; doubles as the promotion preview.
Dropped from earlier sketch to fund G (user decision): flow 20 (inventory), flow 25 (batch grants), billing/value-check stretches, version-cohort scene; flow 18 (customer view) shrinks to a basic read tool; Slack surface → stretch.
27. Promote one flag staging → production: snapshot both → diff (default, value, segment overrides) → approval → apply → verify via transient identity → ledger.
28. The diff explicitly includes segment overrides (the thing bulk export drops — #7072's pain); applying re-creates them in the target, mapping segments by name.
29. DESCOPED (S-D finding): segments are project-scoped and shared across environments, so "segment missing in target" cannot occur in same-project promotion; only applies cross-project, which is out of scope. Replaced by: 29b. Apply uses PATCH with explicit priorities (never partial PUT — it resets omitted fields); undo is a full-snapshot PUT, with a three-way diff prompt if the target drifted after snapshot.
30. Flag tagged kill-switch / production deliberately differs → flagged do-not-promote; requires explicit human override to include.
31. Undo after promotion restores the target's snapshot exactly.
Non-goals within G: drift dashboards, continuous sync, multi-instance, intended-vs-drift classification (contested by #542 entrant + FlagLens; Release Pipelines beta owns staged multi-env progression).

## Known non-goals of this suite (covered elsewhere or explicitly manual)
- Concurrent requests for the same customer+flag → Phase 7 (Hypothesis stateful + targeted test).
- Date boundaries (end before start, same-minute, DST) → Phase 7 boundary analysis.
- Slack surface → manual + scripted runs, not full E2E.
- Real-model MCP behaviour → 8–12 outcome-graded client runs (non-deterministic, graded on outcomes).
