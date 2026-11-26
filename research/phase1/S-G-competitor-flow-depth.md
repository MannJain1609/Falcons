# S-G: Competitor flow depth (Phase 1, Job 2 follow-up)

Study date 2026-11-27. Builds on S-C (not repeated). Method: WebFetch (model-summarised pages), WebSearch, read-only `gh`. Quotes <15 words. UNVERIFIED = snippet only, page silent, or inference. "Page silent" means the fetched page did not say, not that the product lacks it.

Opened this session:
- LD UI: https://launchdarkly.com/docs/home/flags/compare-copy
- LD approvals: https://launchdarkly.com/docs/home/releases/approval-requests.md ; https://launchdarkly.com/docs/home/releases/approval-reviews.md ; https://launchdarkly.com/docs/api/approvals/create-approval-request-to-copy-flag-configurations-across-environments.md (general sections only; body schema was past the fetch window) ; https://launchdarkly.com/docs/api/approvals/post-approval-request-apply.md
- Unleash: https://docs.getunleash.io/concepts/import-export ; https://docs.getunleash.io/concepts/change-requests
- FeatBit: https://docs.featbit.co/feature-flags/organizing-flags/compare-and-copy-settings
- ConfigCat: https://configcat.com/docs/news (entries only; no dedicated copy-dialog docs page found; the ~2.2M-char llms-full.txt was only read for the first 100k chars)
- Harness FME: https://developer.harness.io/feature-management-experimentation/management-and-administration/api-best-practices/examples/copy-flag-definition.md
- Flipt: `gh issue view 5382`, `gh pr view 5772`, `gh pr view 5536`, `gh pr diff 5536` (flipt-io/flipt); https://docs.flipt.io/v2/guides/user/environments/merge-proposals.md ; search snippets of https://docs.flipt.io/v2/configuration/environments
- GrowthBook: https://docs.growthbook.io/features/publishing-and-approval-flows.md

---
## (a) Step-by-step flow per product

### LaunchDarkly: compare and copy (UI)
| # | Step (as documented) |
|---|---|
| 1 | Sidebar: Feature management > Flags |
| 2 | Three-dot menu on an environment > "Compare to another environment" |
| 3 | Pick Source (provides settings) and Target (receives) |
| 4 | List shows only flags that differ; click a flag row |
| 5 | Detail: two columns, target's current settings vs proposed settings; exclamation icon flags a targeting difference (e.g. same-named segments) |
| 6 | Tick per-setting checkboxes (rules, on/off, prerequisites, individual targets, default rule, off variation); "Select all" for rules |
| 7 | Click "Copy settings" (applies directly; no extra confirmation step documented) OR "Request approval" in more-options |
| 8 | If target requires approval, "Review and request approval" is the default; you pick any member/team reviewer |

### LaunchDarkly: approval request lifecycle
| # | Step |
|---|---|
| 1 | Requester submits request (or copy-as-request); pending shows in the flag's "Pending changes" sidebar |
| 2 | Reviewer chooses Approve and apply / Approve only / Decline / Comment only / Add approvers (does not change required count) |
| 3 | If approved-only, requester or any member with `applyApprovalRequest` applies later (calendar icon allows a scheduled apply) |
| 4 | After apply the page freezes; commenting stops |
| 5 | Users with `bypassRequiredApproval` can skip the whole flow |
Docs say conflicting changes "will fail if approved and applied" and the flag is not updated (api general section). Pages do NOT document out-of-date state, withdraw, apply-failure UX, or self-approval (approval-requests.md, approval-reviews.md both silent). A pending request does not lock the flag (search snippet, UNVERIFIED).

### Unleash: environment import
| # | Step |
|---|---|
| 1 | Export from one source environment (file, <=500 kB, else 413) |
| 2 | Import wizard: choose file, pick ONE target project + environment |
| 3 | Validate stage: errors listed; "Errors must be fixed" then restart; warnings do not block |
| 4 | Finish import. If CRs are enabled on target env: creates a DRAFT change request containing everything; no pending CRs allowed beforehand |
| 5 | CR goes through normal review (up to 10 approvals; editing after submit revokes approvals) |
Scheduled CRs: suspended if they contain archived flag or a since-updated/deleted strategy, segment, variant; failed scheduled apply stays Scheduled so you can reschedule or reject; authors/admins cancel, reviewers/admins reject (change-requests page).

### FeatBit compare and copy
| # | Step |
|---|---|
| 1 | Flag list > select flag > three dots > Compare (drawer) |
| 2 | Choose one or more target environments |
| 3 | If target lacks the same flag key: a message says so; else side-by-side |
| 4 | Tick settings to copy; for Individual Targeting and Targeting Rules choose append or overwrite |
| 5 | Review "Value after applied" preview |
| 6 | Click "Copy Settings" |
| Overview | Flag list > Compare > pick target envs > Apply > matrix (flags x envs), click cell for detail |

### ConfigCat (changelog only; no dedicated docs page found)
| # | Step |
|---|---|
| 1 | "Copy rules to" dialog on a config (whole config or chosen flags, 2025-06-03 entry) |
| 2 | Dialog previews changes before confirm (2026-05-06 entry) |
| 3 | Separate "compare between environments" diff of configs and flags; audit log entries for value changes use the comparison tool |
Append vs overwrite, exclusions, warnings: not documented anywhere I could open (https://configcat.com/docs/news is a changelog). UNVERIFIED.

### Flipt
| # | Step |
|---|---|
| 1 | Flag details page > copy action > dialog with environment selector and namespace selector (PR #5772, merged 2026-07-13, "Fixes #5382") |
| 2 | Reads from source env, writes using the DESTINATION environment's revision (PR body) |
| 3 | Same-env namespace copy still works |
Related, not confirmed shipped: PR #5536 (state CLOSED, so possibly superseded; UNVERIFIED which parts landed) defined `BulkApplyResources` with conflict strategies FAIL (error text "already exists"), SKIP, OVERWRITE, a revision threaded through each write, a Compare page (statuses include SOURCE_ONLY, TARGET_ONLY), and Pro-license gating ("requires a Flipt Pro license"). No user docs page found for the shipped copy dialog; limitations beyond the PR text unknown. Environments are config-defined, not created in UI. Flipt's documented promotion path is Git branch + merge proposal (Pro + Git sync; conflicts left to the SCM; changes appear only after `poll_interval` sync).

### GrowthBook
| # | Step |
|---|---|
| 1 | Any feature edit auto-creates an unpublished draft revision; published revisions are locked |
| 2 | Edit freely; if someone publishes first, non-overlapping changes merge automatically, overlapping changes show a diff where you choose a side |
| 3 | Approval flows (Enterprise): reviewer needs Review permission covering the draft's environments; env-limited reviewers only approve their envs; option to reset review when draft changes after approval |
| 4 | Publish all at once with optional commit message ("Approve & Publish" option) |
| 5 | Revert: pick prior version in Revision dropdown > Revert > review changes > submit (i.e. revert is itself a new draft/revision) |
Creator can never approve own draft; optional "Block contributors from self-approving" extends to anyone who edited. Bypass permission exists. Environment-to-environment copy: NOT documented in the page opened; v1.2.0 "copy and move" claim from S-C remains snippet-only. The docs describe no copy button; treat as UNVERIFIED.

### Harness FME
Single-flag Python script: export treatments, default treatment, rules, default rule from source env, then `update_definition` on target. Overwrites target definition; one flag per run; no undo, errors, or rate limits documented; target flag must exist (inferred, UNVERIFIED). Steps: install wrapper, create Admin API key, set source/target vars, run.

### DevCycle
Only the 2025-04-30 changelog (S-C). Nothing new found; skipped.

---
## (b) EDGE-CASE CATALOGUE

Flag Promote design anchors: PATCH-merge, plan hash-bound to source+target state, pre-apply snapshots, second-person approval, per-flag journal.

| # | Edge case | Product | How they handle it | How Flag Promote should handle it |
|---|---|---|---|---|
| 1 | Version conflict mid-flow (target changed after plan) | LD | `currentVersion` check, 409 `optimistic_locking_error` (S-C); approvals: conflicting changes "fail if approved and applied" | Plan stores target state hash per flag; apply re-reads, refuses with `PLAN_STALE` listing which flags moved; offer re-plan with diff-of-diff (what changed since approval) |
| 2 | Draft diverges while open | GrowthBook | Auto-merge non-overlapping; diff + pick side for overlaps | Never auto-merge a decided plan (approval was for exact bytes); on re-plan show old-vs-new plan so the approver reviews only the delta |
| 3 | Approval goes stale after approved | LD | Page silent; only "conflicts fail on apply" | Approval bound to plan hash + TTL; any change to hash voids approval; ledger records "approval voided: target drift" |
| 4 | Editing a request after approval | Unleash | Edit revokes existing approvals | Plans are immutable; "edit" = new plan id, old one superseded; approvals never carry over |
| 5 | Optional reset-on-change of reviews | GrowthBook | Setting "reset review when draft changes after approval" | Make this always-on and non-configurable |
| 6 | Self-approval | GrowthBook | Creator never approves; optional stricter "anyone who edited" | Flow 5: also block anyone who changed plan scope (added flags); server-side check on identity, not UI |
| 7 | Bypass of approval | LD, GrowthBook | `bypassRequiredApproval` / "Bypass draft approvals" permission; API-key bypass org setting | No bypass in v1; if break-glass added, force reason + ledger flag "bypassed" |
| 8 | Archived flag in scope | Unleash | Import of archived-on-target flags blocked; scheduled CR suspended if it contains archived flag | Error-level refusal line "flag archived in target/source", no write; archived in source = excluded with reason |
| 9 | Deleted flag between plan and apply | Unleash (suspend), LD (409 implied) | CR suspended needing manual review | Apply fails that flag only (`FLAG_GONE`), journal marks it, batch halts per flow 18 |
| 10 | Flag missing in target env | FeatBit | Message "no flag with same key" and no compare | In Flagsmith features are project-wide so rare; if feature-state row missing, plan shows `+ create state`; if flag absent from project, refuse |
| 11 | Segment missing in target | LD, FeatBit, Unleash | LD: no rules copy, others do; FeatBit: rule copy blocked; Unleash: import stops | Refuse only the segment-override aspect with named segments; other aspects stay selectable; no silent drop; never auto-create (project-level segments mostly avoid this) |
| 12 | Same-name different-definition segment | LD | Exclamation icon, treated as distinct | Compare segment definition hash; if differs, warning line "same name, different rules in target" |
| 13 | Partial copy (subset of aspects) | LD (`includedActions`), FeatBit (checkboxes) | Per-setting checkboxes | Aspect tags `enabled/value/variants/segment_override:<name>`; plan hash covers selected aspects only; unselected aspects untouched (flow 15) |
| 14 | Append vs overwrite for targeting | FeatBit | User chooses per aspect | Overrides: per-segment upsert by default; "remove target-only overrides" is a separate explicit `-` line needing approval, never implicit |
| 15 | Overwrite of whole definition | Harness, Flagsmith bulk import | Overwrites target, no undo documented | Always snapshot before; undo from snapshot (flows 16, 17) |
| 16 | Partial batch failure | Unleash (CR atomic as one draft), Flipt PR (per-resource results) | Unleash: whole draft CR; Flipt: per-resource result with error text | Per-flag atomic, halt on first failure, journal applied/pending, resume or undo-applied (flow 18) |
| 17 | Permissions insufficient in target env only | Unleash | Always needs Update feature flags; with CRs on, strategy/variant perms waived | Pre-flight check at PLAN time with the requester's token against target env; report `target_denied` per flag before any approval is spent |
| 18 | Permission to apply vs approve differ | LD | `applyApprovalRequest` separate from approve; requester can apply their own approved request | Apply requires approved plan hash; allow requester to apply (not approver-only) but record actor; consider requiring apply perm in target env at apply time too |
| 19 | Identical-state no-op | LD (list shows only differing flags), FeatBit (matrix cell empty) | Not shown | Plan states "0 changes, nothing to approve", exit 0, no approval request created; in a batch, no-op flags listed as `=` |
| 20 | Flag type / value type mismatch | None documented | N/A | Hard error-level refusal "type differs (boolean vs multivariate)"; never coerce |
| 21 | MV variant set differs between envs | None documented (Flagsmith bulk import copies weights) | N/A | Variants are project-wide in Flagsmith; if option ids differ, error; if weights differ, `~` line per option (flow 4); check weights sum to 100 post-state |
| 22 | Rate limiting | LD (429 documented) | Retry later | Apply loop with backoff honoring `Retry-After`; per-flag idempotent retry (flow 19); journal records retries |
| 23 | Very large diff readability | LD (only differing flags listed, per-flag drill-down), FeatBit (matrix + cell detail), Unleash (500 kB / 100-row caps) | Summary then drill-in | Count line + per-flag collapsed sections; cap expansion; hard batch limit (e.g. 100 flags) with refusal text, not truncation |
| 24 | Concurrent copy operations on same target | LD (409 "conflicts with a concurrent API request", retry) | Retry | Advisory lock per target env + flag; second apply gets `LOCKED` or stale-hash error; never interleave |
| 25 | Pending change request on same flag/env | Unleash | No pending CRs allowed before import; imports create a draft CR instead | Flow 13: detect pending CRs on target flags at plan time; refuse or route via native CR; surface "N pending CRs touch these flags" |
| 26 | Copy routed through target's approval | LD | Target requires approval -> "Request approval" becomes default, copy becomes a request | Our approval is always required; if Flagsmith CR also on, dual-path (stage in CR) as flow 13 |
| 27 | Rollout in progress (guarded/progressive) | LD | Converted to plain % rollout at current allocation | Flagsmith has phased rollout via pipelines: skip pipeline-managed overrides (flow 12) and state "snapshot of current weights, no ongoing sync" |
| 28 | Dependencies / prerequisites missing | Unleash (parent flags must exist), LD (prerequisites aspect) | Import blocked | Flagsmith has no prerequisites; if added, include as dependency in tag expansion |
| 29 | Context field/legal-value mismatch | Unleash | Error blocks | Analogue: segment rule trait referencing differing trait values; warning only |
| 30 | Scheduled change collision | Unleash (suspend scheduled CR on updated entity), LD (scheduled apply) | Suspend, manual review | Scheduled feature states on target flag: refuse or warn "scheduled change will override after promotion" |
| 31 | Failed scheduled apply | Unleash | Stays Scheduled; reschedule or reject | Not applicable (no scheduling in v1); on apply failure plan state = `FAILED_PARTIAL` with explicit resume/undo |
| 32 | Cancel vs reject distinct | Unleash | Author cancels, reviewer rejects, separate states | Add `WITHDRAWN` (requester) distinct from `REJECTED` (approver) in ledger |
| 33 | Decline of request | LD | Decline denies changes; commenting frozen after apply | Reject writes nothing, reason required (flow 7); plan terminal |
| 34 | Plan expiry / stale age | None documented | N/A | TTL (flow 9); expired plan cannot be applied or approved |
| 35 | Disabling approval while requests pending | Unleash | Scheduled CRs still apply after CRs disabled; must reject manually | Allowlist/config changes must not retroactively approve; pending plans keep their original policy snapshot |
| 36 | Dry-run preview with no side effect | FeatBit "Value after applied", ConfigCat dialog preview, LD proposed column | Preview before commit | Plan includes post-state per flag (flow 3 reuse) |
| 37 | Source file size / count caps | Unleash 500 kB, 100 rows | 413 / bulk select cap | Plan size cap; refuse with count |
| 38 | Idempotent re-submit | None documented | N/A | Apply idempotency key = plan hash; second apply returns journal, writes nothing |
| 39 | Revert is itself a reviewed change | GrowthBook | Revert creates new draft for review | Undo = new inverse plan needing its own approval (S-C #14) unless policy allows requester undo within window |
| 40 | Plan-gating (Enterprise/Pro) | LD, Flipt (Pro), GrowthBook approvals (Enterprise), Unleash clone (Enterprise) | Feature locked | Our tool is plan-agnostic; note this as selling point |
| 41 | Environment-scope of import | Unleash | One env per import | One source-to-target pair per plan; batch is across flags not env pairs |

---
## (c) Flow-depth suggestions per flow (21)

1. **Full happy path**: Add LD-style per-aspect checkboxes upfront (value, enabled, variants, overrides) and FeatBit-style "Value after applied" column next to the diff. Include a pre-flight line "you can write target: yes/no" (Unleash perms). After apply show Unleash-style per-item result.
2. **Tag batch**: Expand tag to explicit names (FeatBit matrix); list `=` no-op flags and refused flags separately; cap batch size; show per-flag error text like Flipt's per-resource results.
3. **Standalone diff**: FeatBit helicopter matrix (flags x env pairs) is the model; LD shows only differing flags, so default filter = differing only with a toggle for identical. Exit code semantics per S-C Terraform note.
4. **Multivariate**: No competitor documents MV mismatch, so this is original; assert option-id parity and weight sum, treat mismatch as error.
5. **Self-approval refused**: GrowthBook extends the rule to anyone who edited; adopt. Check at server, test API-key actors (GrowthBook calls this out explicitly).
6. **Approver not on allowlist**: GrowthBook scopes reviewers by environment; consider per-target-env allowlist rather than a single global list.
7. **Reject**: LD/Unleash both distinguish decline/cancel; add `WITHDRAWN` for requester; require reason on reject.
8. **Hash binding**: LD only surfaces a 409 at apply time; we should additionally show approvers the staleness live ("target moved since approval") and offer re-plan with delta. Unleash revokes approvals on edit; mirror.
9. **Decided-plan immutability**: GrowthBook "reset review on change" as always-on; no edit-after-approve path.
10. **Kill-switch exclusion**: No competitor does this; closest is LD exclamation icon. Use refusal line with distinct styling, require explicit include plus approval.
11. **Running experiment block**: No competitor equivalent documented; LD's guarded rollout flattening shows the risk; refuse rather than flatten.
12. **Pipeline-managed overrides**: LD converts rollouts to static percentage; we skip and say why, not convert.
13. **Target env CRs enabled**: Unleash is the best precedent: import creates a draft CR, requires no pending CRs, and waives strategy/variant permissions. Mirror: refuse if pending CRs overlap; else offer staging as native CR.
14. **Production-ahead reverse diff**: Not documented elsewhere; LD two-column "current vs proposed" is the base UI; add direction arrows and a per-aspect "target newer" tag.
15. **Overrides not in plan survive**: FeatBit's append mode is the nearest; make append the default and `-` removals explicit lines.
16. **Undo exact**: GrowthBook's revert-as-new-revision and "review the changes before submitting" imply undo gets its own diff view; show it. Note GrowthBook revert for SDK connections does not restore archive status, so list "not restored" aspects for ours.
17. **Undo after drift**: GrowthBook conflict diff with "choose which version" is the pattern; offer per-aspect choose (keep current / restore snapshot).
18. **Mid-batch failure**: Unleash avoids this by being one draft CR; Flipt reports per-resource results. We keep per-flag results; add a "what's untouched" list.
19. **Unreachable mid-apply**: LD documents 409 "retry" and 429 backoff; make retry safe through idempotency key and per-flag resume.
20. **Verify failure**: No competitor verifies; ours is original. Verify at least by re-reading both sides and comparing the aspect hash.
21. **Ledger**: LD audit entry unclear (S-C); ConfigCat logs value changes with comparison data. Record plan hash, approver, bypass flag, retries, and "approval voided" events.

---
## Summary notes for caller
- Corrections to S-C: LD UI page documents NO confirmation step on "Copy settings" (S-C implied none; consistent), and its page says "select plans" availability. FeatBit "overwrite vs append" confirmed. ConfigCat detail pages (S-C UNVERIFIED) remain unverifiable: only changelog exists. Flipt (new): flag-copy dialog shipped via PR #5772 (UI only, cross-environment, namespace selector); conflict strategy FAIL/SKIP/OVERWRITE exists in the related bulk-apply PR #5536, which is CLOSED (unverified whether landed). No contradictions with S-C on LD/Unleash facts.
