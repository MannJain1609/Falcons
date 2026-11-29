# FLOWS.md — Flag Promote acceptance-flow specification (Phase 4 input)

Final flow spec, 27 Nov 2026. Merges JOB2-ANALYSIS §6 (core 21) with S-G (competitor flow depth, 41-row edge catalogue) and S-H (infra plan/apply patterns, 40-row catalogue). Each flow below becomes one automated acceptance test against real local Flagsmith, run from a clean database. Full edge-case tables live in S-G §(b) and S-H §(b); this file is the buildable spec.

## Plan state machine

`PLANNED → APPROVED | REJECTED | WITHDRAWN` · `APPROVED → APPLYING → APPLIED | FAILED` · `APPLIED → VERIFIED | CONTRADICTED` · any pre-apply state `→ VOIDED` (edit, source/target drift, competing plan applied) · `UNDONE` via a new plan referencing the snapshot.
Rules: REJECTED (reviewer, reason required) ≠ WITHDRAWN (author). Terminal states immutable. Any edit returns a plan to PLANNED and voids approvals (Unleash/GrowthBook pattern). Editors of a plan may not approve it; requester ≠ approver; both server-enforced; API-key actors included in the ban.
*Amendment (Flagsmith account auth, 29 Nov 2026):* every actor is a **Flagsmith account**, resolved from its own token via `/auth/users/me/`; requester ≠ approver and editor ≠ approver compare **Flagsmith user ids** only (no names, no `--as`, no allowlist). **API-key rule:** organisation API keys (`Api-Key …`, the master key) identify no person, so they are refused for **every** human step — plan, approve, reject, apply/resume, withdraw, undo, set-flag — in both the CLI and the MCP server; Flagsmith itself cannot resolve them (`/auth/users/me/` 500s, my-permissions 400s).

## Part A — core flows (deepened)

1. **Full happy path.** Given staging and production differ on `checkout-v2` (value + 2 segment overrides), when the requester asks via MCP to promote it, then the plan shows a two-column current-vs-proposed diff with `+/~/-` per aspect, a FeatBit-style "value after applied" column, a "can write target: yes" pre-flight line, and a summary count; when Priya (a different Flagsmith account holding `APPROVE_CHANGE_REQUEST` on production — *amended: was "allowlisted"*) approves via her CLI, then apply executes exactly the reviewed plan, per-item results print, verify confirms via transient identities naming the matched segment, and the ledger row records plan hash, approver, timings, undo token.
2. **Tag batch.** Given 4 flags tagged `release-42`, when planned, then the tag expands to explicit names; no-op (`=`) and refused flags are listed separately from changes; one approval covers the batch; apply reports per-flag results; a cap guards huge batches. *Refinement (lead-decided, fail-closed, post-T10): an unknown `--tag` is an error (exit 1, nothing planned), not a silent "No changes" exit 0.*
3. **Standalone diff.** Given two environments, when `diff` runs (no approval), then only differing flags show by default (toggle for identical), format matches the plan renderer, and exit codes are 0 none / 2 differences / 1 error.
4. **Multivariate flag.** Given an MV flag whose option set matches, weights copy by option id and the plan shows weight changes; given the option sets differ between environments, then plan **blocks** with an explanation (original — no competitor handles this).
5. **Self-approval refused.** Given a plan requested by Flagsmith account *A* (user id N), when account *A* — under any email, alias or display name — or any account that edited the plan attempts to approve or reject it, then the server refuses, naming the rule and the user id; an organisation API key is refused outright (API-key rule). *Amended for account auth: identity is the account id, so typing another name is no longer possible (`--as` is rejected with a pointer to `fp login`). Live-tested with real accounts in `tests/auth/test_auth_live_accounts.py`.*
6. **Approve permission scoped per target env.** Given an account that holds `APPROVE_CHANGE_REQUEST` (or environment admin) on staging only, when it approves a production plan, then refusal naming the missing permission, the environment and the user id. *Amended for account auth: the per-environment name allowlist is replaced by Flagsmith's own per-environment permissions, granted through groups (`fp-approvers`), checked live via `/environments/{key}/my-permissions/`. Apply likewise needs `UPDATE_FEATURE_STATE` (+ `MANAGE_SEGMENT_OVERRIDES` for override writes) and is made with the caller's own token, so Flagsmith enforces it too (requester's direct prod write → 404 on `__future__`, 403 on featurestates). Optional `FP_APPLY_REQUIRES_APPROVER=1`: only the approving account may apply.*
7. **Reject and withdraw.** Reviewer reject requires a reason → REJECTED; author cancel → WITHDRAWN; both terminal, both ledgered, nothing written to Flagsmith.
8. **Hash binding, both sides.** Given an approved plan, when the TARGET changes in-scope → apply refuses "target changed"; when the SOURCE changes → apply refuses "source changed" naming flags (plans hash both sides); the approver view shows live staleness and offers re-plan with the delta.
9. **Decided-plan immutability.** Approve twice = idempotent; approve after reject/withdraw/void = refused; plans expire after a TTL; no edit-after-approval path exists.
10. **Kill-switch exclusion.** Given a flag tagged kill-switch/do-not-promote in scope, then it is excluded with a distinct refusal line; `--include` moves it into the plan body for explicit approval.
11. **Running experiment block.** Given a flag attached to a running experiment, then error-level block (refuse, never flatten — LaunchDarkly flattens rollouts; we don't).
12. **Pipeline-managed overrides skipped.** Overrides with `segment_managed_by=release_pipeline` are skipped and noted; never converted.
13. **Target env with Change Requests.** Given the target returns 409 `change_requests_enabled`, then (mirroring Unleash import): refuse if a pending CR overlaps the flags, else offer to stage the promotion as a native draft CR; never bypass. *Note (account auth): Flag Promote reuses Flagsmith's `APPROVE_CHANGE_REQUEST` environment permission as the "may approve a promotion" right, but holding it never bypasses a CR-protected target — such targets are still refused at plan time. The two-person rule here is Flag Promote's own (by account id), not Flagsmith's CR workflow.*
14. **Production-ahead reverse diff.** Given the target is newer on some aspect (hotfix), then the plan tags that aspect "target newer" with direction arrows; it is a warning, never silently overwritten.
15. **Upsert semantics proven.** Given the target has an override the plan doesn't mention, then after apply it survives untouched (PATCH-merge); removals appear only as explicit `-` lines.
16. **Undo exact and honest.** Undo renders its own diff (it is a new plan through the same approval), restores default/overrides/variants from the snapshot, and lists what it cannot restore (audit rows, fired webhooks, served evaluations).
17. **Undo after drift.** Given the target changed since apply, undo shows a three-way diff with per-aspect choice (keep current / restore snapshot); no silent overwrite.
18. **Mid-batch failure.** Given flag 3 of 4 fails, then halt; journal lists applied / failed / untouched; options: resume or undo-applied.
19. **Flagsmith unreachable / rate-limited.** 429/409 → bounded retries with backoff under the plan-hash idempotency key; per-flag atomicity means no half-flag; journal stays accurate.
20. **Verify failure.** Given apply succeeded but evaluation contradicts the plan, then a red CONTRADICTED report with the aspect hash comparison and a one-command undo offer.
21. **Ledger.** Queryable by env/tag/date/actor; rows carry plan hash, approver, bypass/include flags, retries, voided-approval events, undo links. *Amended: requester/approver/applier are recorded as Flagsmith user id + email (`fp ledger --user-id N`); rows from before account auth keep NULL ids and can only be withdrawn.*

## Part B — flows from infra patterns (22–39)

22. **Deletes opt-in (prune).** Target-only overrides are listed "target-only, kept" by default; `--prune` renders them as `-` lines with their own count and requires a typed confirm (Argo prune pattern).
23. **Hash scope.** Hash normalised in-scope stable fields only (never ids/timestamps/version numbers); unrelated target edits don't void a plan; "target changed" vs "wrong environment" are distinct errors.
24. **Crash and resume.** After a crash between PATCH and journal row, `resume` re-reads the unknown flag: equal→applied, different→failed, unreadable→stop; remaining flags re-check their hash before writing.
25. **No-op plan.** Identical envs → "No changes", exit 0, no approvable plan created; a plan that becomes no-op after approval reports "already in desired state" and still verifies.
26. **Apply lock per target env.** Second concurrent apply waits then fails naming holder + start time; plan/diff never blocked; unreadable lock store → refuse (fail closed).
27. **Stuck lock recovery.** `unlock <id>` shows holder, age, last journal row; confirms; ledgers; fresh-heartbeat locks need `--force`.
28. **Two plans, one flag — DECIDED: block.** Planning a flag that already has a pending plan into the same target is refused with a link to the existing plan; the first author may `withdraw` to free it. (Settled by the lead, 27 Nov.)
29. **Verify tolerates kept/skipped.** Verify checks planned changes only; kept (no prune) and skipped (pipeline-managed) items are informational, not contradictions.
30. **Empty-target guard.** A plan removing all of a flag's overrides triggers an extra typed confirm naming flag and count.
31. **Post-apply re-diff.** After apply, the diff engine re-runs; any leftover difference (value typing, normalisation) is reported as a plan-accuracy bug, never swallowed.
32. **Abort and deadline.** Abort stops after the current flag (never mid-flag), journals, releases the lock, offers resume/undo; hung HTTP → flag marked `unknown`.
33. **Secret masking.** Secret-looking or marked-sensitive values render as `(sensitive value)` + short hash everywhere (plan, ledger, MCP output); `--reveal` is explicit and logged; flag names/values render inert (prompt-injection safety).
34. **Partial scope banner.** Promoting 2 of 4 tagged flags shows "PARTIAL: 2 excluded"; safety checks still run on included flags; exclusion ledgered.
35. **Read-before-write window.** A dashboard edit landing between plan check and a flag's PATCH is caught by the per-flag re-read; halt + journal "changed during apply"; the residual millisecond window is documented (no ETag in Flagsmith).
36. **Undo honesty statement.** (Merged into flow 16; kept as its own assertion test.)
37. **Idempotent re-invocation.** `apply` twice on one plan id → second returns the first result, writes nothing; retry after timeout reads target first and skips equal flags.
38. **CI exit codes.** `diff`/`plan`: 0 none, 1 error, 2 changes (Terraform convention; documented against kubectl's differing use of 1).
39. **Tri-state verify.** confirmed / contradicted / **inconclusive** (evaluation failed or timed out); inconclusive is never green and offers retry.

## Priority against the cut order

- **Never cut:** 1, 3, 5–9, 15, 16, 23, 25, 37 (spine, approval integrity, upsert, undo, hash correctness, idempotency).
- **Core robustness:** 2, 4, 10–14, 17–21, 22, 29, 31, 39.
- **Hardening (cut first under pressure):** 24, 26–28, 30, 32–35, 38.

## Test-bed seed (multi-env)

Project with `staging` + `production` (+ `dev` for allowlist scoping): ~12 flags including — a value flag with 2 segment overrides (flow 1); 4 flags tagged `release-42` of which one is a no-op and one kill-switch-tagged (2, 10); an MV flag with matching options and one with mismatched option sets (4); a flag in a running experiment (11); a pipeline-managed override if reproducible on OSS, else simulated tag (12); a production-ahead hotfix flag (14); a target-only override (15, 22); a secret-looking value (33); a type-mismatched flag (block case); segments shared project-wide; one env with `minimum_change_request_approvals` set if OSS honours it (13 — day-one test).
