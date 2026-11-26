# S-H: Infra plan/diff/approve/apply patterns -> Flag Promote

Sources are official docs unless marked. Quotes are under 15 words. "UNVERIFIED" means not confirmed in official text. Flow numbers refer to JOB2-ANALYSIS section 6. Fetch date 2026-11-27.

Source keys:
- TF-plan = https://developer.hashicorp.com/terraform/cli/commands/plan
- TF-apply = https://developer.hashicorp.com/terraform/cli/commands/apply
- TF-lock = https://developer.hashicorp.com/terraform/language/state/locking
- TF-unlock = https://developer.hashicorp.com/terraform/cli/commands/force-unlock
- TF-show = https://developer.hashicorp.com/terraform/cli/commands/show
- TF-sens = https://developer.hashicorp.com/terraform/language/manage-sensitive-data
- TF-taint = https://developer.hashicorp.com/terraform/cli/state/taint
- TF-src = https://github.com/hashicorp/terraform/blob/main/internal/backend/local/backend_local.go (source, not docs)
- ATL-lock = https://www.runatlantis.io/docs/locking.html
- ATL-use = https://www.runatlantis.io/docs/using-atlantis.html
- ATL-req = https://www.runatlantis.io/docs/command-requirements.html
- ATL-auto = https://www.runatlantis.io/docs/autoplanning.html
- ARGO-opt = https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/
- ARGO-auto = https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/
- ARGO-wave = https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/
- ARGO-orph = https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/
- ARGO-sync = https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/
- ARGO-diff = https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/
- ARGO-win = https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/
- ARGO-stuck = https://argo-cd.readthedocs.io/en/stable/proposals/sync-timeout/ (a proposal, not shipped behaviour)
- K8S-api = https://kubernetes.io/docs/reference/using-api/api-concepts/
- KUBECTL-diff = https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/
- FLYWAY = https://documentation.red-gate.com/flyway/flyway-concepts/migrations/undo-migrations
- ALEMBIC = https://alembic.sqlalchemy.org/en/latest/tutorial.html

## Findings that matter most

1. **Terraform's stale check is a serial number, not a content hash.** Source says: "The given plan file can no longer be applied because the state was changed by another operation after the plan was created." It errors "Saved plan is stale" when the plan's recorded state serial differs from the current one, and "Saved plan does not match the given state" when the lineage differs (TF-src). Our content-hash binding is stricter and better for Flagsmith, which has no serial or ETag. But Terraform's serial bumps on ANY state write, including no-op ones. Ours hashes only the in-scope fields, so a dashboard edit to an unrelated flag must not invalidate the plan. Test this explicitly (new flow 23).
2. **Terraform treats passing a plan file as the approval.** TF-apply: with a saved plan, apply runs without a prompt, and "-auto-approve" is ignored. The plan file is the approval artifact. This validates our "approval executes exactly the reviewed plan." Also: "-target", "-var" and planning options cannot be added at apply time (TF-apply; ATL-use says the same). So **scope must be frozen at plan time**, and apply takes no scope flags. Add this as a rule.
3. **Atlantis checks approval at apply time, and docs admit approvals can go stale.** ATL-req: approval is checked "when apply runs, not against the latest plan." Mitigation is the git host's dismiss-stale-reviews setting or `--discard-approval-on-plan`. Our approval-bound-to-hash design avoids this class by construction. Say so in the demo.
4. **Terraform does not roll back a partial apply.** TF-apply: it records the changes already made, unlocks, and exits. "Terraform does not automatically roll back a partially-completed apply." The recovery is to fix the error and apply again. This matches our halt-on-first-error plus journal. It also hints that **resume must re-plan against the journaled state**, not replay the old plan blindly (new flow 24).
5. **Argo CD prunes nothing by default, and offers a confirm mode.** ARGO-auto: automated sync "will not delete resources" absent from Git unless `prune: true`. ARGO-opt: `Prune=confirm` holds the sync until a human confirms. Both map to "overrides the promotion would delete." Make deletions a separate, explicit confirm (new flow 22).
6. **Flyway says undo cannot cover a half-failed migration and is weak for data.** FLYWAY: undo assumes "the whole migration succeeded." It suggests backups and backward compatibility instead. Our undo has the same honest limit: a snapshot restore is only as good as the snapshot's completeness (see rollback rows below).

## (a) Pattern table

| # | Pattern | Tool | Exact behaviour (cited) | Adoption into Flag Promote |
|---|---|---|---|---|
| P1 | Saved plan as approval artifact | Terraform | Passing a saved plan skips the prompt; `-auto-approve` is ignored for it; the file "holds the final decisions" (TF-apply) | Refines 1, 8. Apply accepts only a plan id. No scope or option flags at apply. Reject any attempt to add them. |
| P2 | Stale plan check | Terraform | Errors if state serial changed since plan ("Saved plan is stale"). A lineage mismatch is a separate error (TF-src, source not docs) | Refines 8. Use two distinct refusals: "target changed" (hash mismatch) and "wrong environment or project" (lineage analogue). Show a diff of what changed, since users on HashiCorp forums ask for exactly that (forum, UNVERIFIED as official). |
| P3 | Plan file is opaque, reviewed via `show` | Terraform | `-out` writes an "opaque file format"; `terraform show <file>` renders it (TF-plan, TF-show) | Refines 3. `diff` and `plan show <id>` render the stored plan, never recompute it. The stored object is the single source of truth for reviewer and apply. |
| P4 | Sensitive values masked in output, cleartext in plan file | Terraform | `(sensitive value)` shown; stored in plan file in cleartext (TF-sens, TF-plan). `show -json` prints plain text (TF-show) | NEW edge case. Flag values can hold secrets or PII (JSON values). Mask by default in plan text and in Slack or MCP output, with an explicit `--reveal`. Mind that the stored plan in SQLite holds the cleartext. Show a hash of the value so the reviewer can still see "changed." |
| P5 | Exit codes for CI | Terraform / kubectl | `plan -detailed-exitcode`: 0 no changes, 1 error, 2 changes (TF-plan). `kubectl diff`: 0 none, 1 diffs, >1 error (KUBECTL-diff) | Refines 3. Define CLI exit codes for `diff` and `plan`. Note the two tools disagree on what "1" means. Pick Terraform's: 0, 1, 2. Document it. |
| P6 | No-changes plan | Terraform | Reports no actions needed when nothing differs (TF-plan) | NEW flow 25. A no-op plan is not created for approval, or is auto-closed with "nothing to promote." |
| P7 | Targeting is discouraged | Terraform | "not recommended" for routine use because it can hide drift (TF-plan) | Refines 2, 10. Partial scope (`--include` one flag of a tag batch) is allowed but the plan header states "PARTIAL: N of M tagged flags excluded", and the ledger records it. |
| P8 | `-refresh-only` | Terraform | Updates state to match out-of-band changes without proposing infra changes (TF-plan) | Optional. Maps to `verify`. Observe target truth, change nothing. We already have it. Name the semantics the same way in docs. |
| P9 | State lock, lock timeout, no lock on read | Terraform | Locks state for any operation that could write; `-lock-timeout` retries before erroring; `-lock=false` "dangerous" (TF-plan, TF-lock) | Refines 19 and adds NEW flow 26. One apply per target environment at a time. Second apply waits up to a timeout, then errors naming the holder. `diff` takes no lock. |
| P10 | Force-unlock needs the lock ID, asks to confirm | Terraform | Requires a lock ID as a nonce; prompts unless `-force`; "does not modify your infrastructure" (TF-lock, TF-unlock) | NEW flow 27. Crash leaves a lock. Unlock requires the lock id, shows holder and age, and writes a ledger row. Any allowlisted person may unlock, since the owner may be gone. |
| P11 | Mid-apply error: record progress, unlock, exit | Terraform | Writes changes already made, unlocks, exits; no rollback; re-apply after fix (TF-apply) | Confirms 18, 19. Write the journal row before and after each flag write. Release the lock in all exits. |
| P12 | Tainted object | Terraform | Object exists but "may not be fully-functional"; replaced on next apply (TF-taint) | Maps to a `suspect` per-flag state: write returned an unclear result (timeout). Next plan must re-read it rather than assume. Refines 19. |
| P13 | Destroy is plan then apply, with targeting | Terraform | `destroy` is `apply -destroy`; preview with `plan -destroy` (https://developer.hashicorp.com/terraform/cli/commands/destroy). Confirmation prompt text not on that page (UNVERIFIED) | Refines 16. Treat undo as a plan too: `undo --plan` shows what will change, then needs a confirm. Undo is a second reviewed plan, not a blind button. |
| P14 | Plan locks the workspace until PR closes | Atlantis | Plan locks directory and workspace "until the pull request is merged or closed"; a second PR gets an error linking the holder (ATL-lock) | NEW flow 28. A pending plan for flag F in env B blocks another pending plan for F. Or at least warn loudly. Decide which. |
| P15 | Discard plan and unlock | Atlantis | `atlantis unlock` or the discard link; must re-plan after (ATL-lock) | Refines 7, 9. Add a `cancel` for the requester: discards an unapproved plan and frees the claim. |
| P16 | Locks fail closed | Atlantis | If the lock backend is unreachable it "fails closed and rejects the apply" (ATL-lock) | Refines 19. If SQLite or lock state is unreadable, refuse to apply. Never apply unlocked. |
| P17 | Approval requires someone other than the author | Atlantis | `approved`: at least one person other than the author; approval ignored if dismissed or reviewer later requests changes (ATL-req) | Refines 5, 7. Approve then reject by the same person: the later decision wins, but flow 9 says approve after reject is refused. Atlantis lets a decision be superseded. Keep ours stricter, and say why. |
| P18 | Undiverged check | Atlantis | Prevent applies "if there are any changes on the base branch since the most recent plan" (ATL-req) | This is our flow 8 and the source environment too. Hash both source and target. If source (staging) changed after plan, refuse: you would promote something the approver never saw. Check flow list: only the target drift is covered. NEW flow 22b below. |
| P19 | Extra flags set at plan, ignored at apply | Atlantis | "-target, -var ... are ignored" at apply because the saved plan is used (ATL-use) | Same as P1. |
| P20 | Auto-plan on new commit | Atlantis | New PR or new commit triggers plan (ATL-auto). Effect on existing plans is not documented there (UNVERIFIED) | Our analogue: a flag changes in staging after the plan. Do not auto-replan. Mark the plan `superseded-by-source-change` and require a fresh plan and fresh approval. |
| P21 | Prune off by default | Argo CD | Automated sync does not delete resources removed from Git unless `prune: true` (ARGO-auto) | Refines 15 and adds NEW flow 22. Default: promotion never deletes target overrides. Deletes require an explicit `--prune` at plan time, listed as `-` lines with a count. |
| P22 | Prune=confirm, PruneLast, Prune=false per resource | Argo CD | Confirm holds sync until human confirms; PruneLast prunes as a final wave; `Prune=false` keeps a resource, app shows OutOfSync (ARGO-opt) | Deletes applied last in a flag's write order, after adds and edits. Per-flag `keep` marker for overrides managed elsewhere (ties to flow 12). A kept override leaves the diff non-empty after apply; verify must expect that. See NEW flow 29. |
| P23 | Empty-target guard | Argo CD | Pruning has a safeguard against apps with no target resources; `allowEmpty` overrides (ARGO-auto) | NEW flow 30. If the plan would remove ALL overrides of a flag, or promote a flag with an empty source, require an explicit extra confirm. |
| P24 | Selective sync, hooks skipped | Argo CD | `--resource GROUP:KIND:NAME` with `!` exclusion; "Hooks do not run during a selective sync" (ARGO-sync, ARGO-wave) | Maps to include and exclude lists. Lesson: partial scope changes which safety steps run. Our checks (kill-switch, experiment) must run for every scope, including partial. Test it. |
| P25 | Sync preview before confirm | Argo CD | `--preview-changes` shows diff then waits for confirmation; `--dry-run` previews (ARGO-sync) | Refines 3. Our `plan` is both. |
| P26 | OutOfSync causes and false positives | Argo CD | OutOfSync can persist after a good sync due to mutating webhooks or controllers; normalisation rules and `ignoreDifferences` exist (ARGO-diff) | NEW flow 31. After apply, the re-diff must be empty. If not (default value normalisation, JSON whitespace, number typing), do not report success; report the leftover diff as a plan-accuracy bug. Normalise before hashing. |
| P27 | Auto-sync retries once per commit | Argo CD | Does not retry same commit and parameters after failure; retry block has limit and backoff (ARGO-auto) | Refines 18, 19. Resume is manual and bounded. If we add retries: bounded count, backoff, and no retry on 4xx. |
| P28 | Phased ordering and failure semantics | Argo CD | PreSync failure stops the sync. Sync hook failure marks failed and runs SyncFail hooks. Prune order is reversed. A failed prune wave stops lower waves (ARGO-wave) | Refines 18. Document per-flag write order (overrides, then default; deletes last). Order in a batch is deterministic and shown in the plan. |
| P29 | Sync windows block, with manual override | Argo CD | Deny windows block auto and manual syncs; manual override optional; `syncOverrun` lets running syncs finish (ARGO-win) | Maps to freeze windows (not in scope). If asked: a window closing mid-batch must not leave half a batch. Could note as roadmap only. |
| P30 | Rollback disabled under auto-sync | Argo CD | "Rollback cannot be performed" with automated sync enabled (ARGO-auto) | Not applicable now. If scheduled apply is ever added, undo must clearly say whether a later schedule would re-apply. |
| P31 | Terminate a running operation | Argo CD | `argocd app terminate-op`; terminating deletes in-flight hooks but not what they already started (ARGO-stuck, partial; proposal page, so UNVERIFIED as shipped) | NEW flow 32. `promote abort` on a stuck apply: stop after the current flag, never mid-flag, journal it. |
| P32 | Orphaned resources warn | Argo CD | Detects resources that belong to no Application; shown as warnings, configurable ignore (ARGO-orph) | Maps to "target-only overrides the promotion does not know about." Show them as an informational block: "N overrides exist only in production and are untouched." Helps flow 14, 15. |
| P33 | Server-side dry-run | Kubernetes | Dry run runs the request stages without persisting: "will not be persisted in storage" (K8S-api). Same authorization as real requests | Our plan is client-computed. Day-one question: can we do a server dry-run of the PATCH? Flagsmith has none (UNVERIFIED, from JOB2 section 7: no dry-run noted). So plan accuracy rests on the re-read at apply. Say so honestly. |
| P34 | Generated values can differ between dry run and real | Kubernetes | "not to rely upon the values of these fields" (K8S-api) | Same for us: server-assigned ids (feature-segment ids), updated_at, version numbers. Plan must not include them. Hash only stable fields. |
| P35 | Optimistic concurrency | Kubernetes | Stale `resourceVersion` gives "409 Conflict"; resourceVersions must be passed unmodified (K8S-api) | Flagsmith has no ETag (JOB2 section 7). Our read-compare-write has a race window between compare and write. State the window size in docs. Narrow it: re-read per flag immediately before each PATCH. |
| P36 | `kubectl diff` masks secrets | Kubernetes | Secrets masked unless `--show-secrets` (KUBECTL-diff) | Same as P4. |
| P37 | Undo is limited | Flyway / Alembic | Undo "works for undoing schema changes but not so well" for data; cannot help a half-failed migration (FLYWAY). Alembic: downgrade is optional, "only needed if down-revision capability is desired" (ALEMBIC) | Refines 16, 17. See rollback rows in (b). |

## (b) EDGE-CASE CATALOGUE from infra

| # | Category | Edge case | Infra behaviour (source) | Flag Promote handling | Covered by our flow? |
|---|---|---|---|---|---|
| E1 | Stale plan | Target changed after plan | Serial mismatch gives "Saved plan is stale" (TF-src) | Hash mismatch, refuse, re-plan, show what changed | Flow 8 |
| E2 | Stale plan | Source environment changed after plan | Atlantis `undiverged`: refuse if base changed since plan (ATL-req) | Hash source side too, refuse | **Gap** -> 22b |
| E3 | Stale plan | Unrelated flag edited in same env | Terraform serial bumps for any state write, so false staleness is possible (inferred from TF-src, UNVERIFIED) | Hash only in-scope content | **Gap** -> 23 |
| E4 | Stale plan | Plan wrong env or project (lineage) | "does not match the given state" (TF-src) | Bind plan to project id and env ids, separate message | **Gap** -> 23 |
| E5 | Approval vs new changes | Approval granted, then target changes | Atlantis checks approval at apply and recommends dismissing stale reviews (ATL-req) | Approval carries the hash; any change voids it | Flow 8 |
| E6 | Approval vs new changes | Approver reviewed an old rendering | Atlantis: approval not tied to latest plan (ATL-req) | Approver sees plan id and hash, `approve` echoes both | Flow 5 to 9; add hash echo to approve UX |
| E7 | Approval | Approver is author | Atlantis `approved` needs someone other than the author (ATL-req); Bitbucket self-approval does not count | Server-side refusal | Flow 5 |
| E8 | Approval | Approver changes mind | Atlantis: later change request or dismissal removes approval (ATL-req) | We refuse approve after reject (flow 9); keep, but let requester cancel | Flow 9 |
| E9 | Partial apply | Crash between flag 2 and 3 | State updated for completed work, no rollback (TF-apply) | Journal rows before and after each flag | Flow 18, 19 |
| E10 | Partial apply | Process killed mid-flag; unknown outcome | Taint: object exists but may not work (TF-taint) | Mark flag `unknown`; on resume read target and compare to plan before deciding | **Gap** -> 24 |
| E11 | Partial apply | Resume after a crash, target drifted meanwhile | Terraform says re-apply after fixing, which implies a fresh plan (TF-apply) | Resume re-validates each remaining flag's hash; drifted flags are skipped and reported | **Gap** -> 24 |
| E12 | Concurrency | Two applies to same env | State lock prevents concurrent writers (TF-lock) | Per-target-env apply lock | **Gap** -> 26 |
| E13 | Concurrency | Two pending plans for same flag | Atlantis lock: second plan errors with link to holder (ATL-lock) | Warn or block, decide | **Gap** -> 28 |
| E14 | Concurrency | Lock backend unavailable | Atlantis fails closed (ATL-lock) | Refuse apply | Partly flow 19 |
| E15 | Lock stuck | Crash leaves lock | force-unlock with lock id, confirm prompt (TF-unlock) | `unlock <lock-id>`, shows holder and age, ledger row | **Gap** -> 27 |
| E16 | Lock stuck | Someone unlocks a live operation | "Be very careful"; multiple writers (TF-lock) | Refuse unlock if holder heartbeat is fresh, unless `--force` | **Gap** -> 27 |
| E17 | No-op | Plan with zero changes | "No changes" message; exit 0 under detailed-exitcode (TF-plan) | No plan row created, exit 0 | **Gap** -> 25 |
| E18 | No-op | Plan empties after approval (target already matches) | Apply of a no-op still succeeds (inferred, UNVERIFIED) | Apply reports "already in desired state" per flag, still verifies | **Gap** -> 25 |
| E19 | Sensitive values | Secret in flag value shown in plan | `(sensitive value)` in output, cleartext in plan file (TF-sens, TF-plan) | Mask in rendering; store cleartext only where needed; mask in ledger | **Gap** -> 33 |
| E20 | Prune safety | Promotion would remove target-only overrides | Argo prune off by default; Prune=confirm (ARGO-auto, ARGO-opt) | Default no-delete; `--prune` explicit; confirm | Partly flow 15; **Gap** -> 22 |
| E21 | Prune safety | Plan would remove every override | Argo `allowEmpty` safeguard (ARGO-auto) | Extra confirm | **Gap** -> 30 |
| E22 | Prune safety | Override managed by another system | `Prune=false` keeps a resource, app stays OutOfSync (ARGO-opt) | Skipped and noted (flow 12); verify must not flag it as a failure | Flow 12; clarify verify -> 29 |
| E23 | Orphans | Target-only overrides unseen by the plan | Orphaned resources warning (ARGO-orph) | Informational block in plan | Flow 14 partly; -> 29 |
| E24 | Selective targeting | Partial scope hides drift | "not recommended" for routine use (TF-plan) | PARTIAL banner, recorded in ledger | **Gap** -> 34 |
| E25 | Selective targeting | Safety checks skipped when partial | Hooks do not run in selective sync (ARGO-wave) | Run all checks on any scope | **Gap** -> 34 |
| E26 | Dry run vs real | Plan says X, apply produces Y | Argo OutOfSync after a good sync due to mutating controllers (ARGO-diff). K8s generated values differ (K8S-api) | Post-apply re-diff must be empty; else red | Flow 20 partly; -> 31 |
| E27 | Dry run vs real | No server dry-run available | K8s server dry-run guarantees no persistence (K8S-api); Flagsmith has none (UNVERIFIED) | Re-read at apply; document race window | -> 35 |
| E28 | Optimistic concurrency | Write races with a dashboard edit | K8s 409 on stale resourceVersion (K8S-api); Flagsmith has none (JOB2 section 7) | Re-read immediately before each flag write | Flow 8 partly; -> 35 |
| E29 | Rollback limits | Undo after target drifted | Flyway undo assumes "the whole migration succeeded" (FLYWAY) | Three-way diff | Flow 17 |
| E30 | Rollback limits | Undo of a half-applied batch | Same: partial failure cannot be undone cleanly (FLYWAY) | Undo applies only to journaled-applied flags | Flow 18 |
| E31 | Rollback limits | Undo cannot restore what is not captured | Data changes are hard to reverse (FLYWAY) | Snapshot must include everything we may change. Say what is NOT captured (audit log entries, webhooks fired, evaluations served, scheduled changes) | **Gap** -> 36 |
| E32 | Rollback limits | Undo is optional in some tools | Alembic: downgrade is optional (ALEMBIC) | We always ship undo, but state it is a new write, not a time machine | -> 36 |
| E33 | Idempotency / retry | Same apply invoked twice | Argo does not retry same commit after failure (ARGO-auto) | Apply on an `applied` plan returns the earlier result, no second write | Flow 9 partly; -> 37 |
| E34 | Idempotency / retry | Retry after a timeout where the write landed | Terraform records partial work (TF-apply) | Per-flag write is idempotent (PATCH same values); retry reads first, skips if equal | Flow 19; -> 37 |
| E35 | Timeouts | Apply hangs | Argo: stuck Running syncs motivated a sync-timeout proposal; terminate-op exists (ARGO-stuck, proposal) | Per-call HTTP timeout; overall batch deadline; `abort` | **Gap** -> 32 |
| E36 | Timeouts | Approval never comes | Atlantis: plans stay locked until PR closed (ATL-lock) | Age limit (flow 9) plus cancel | Flow 9 |
| E37 | CI exit codes | Scripts need to tell "changes" from "error" | 0/1/2 (TF-plan); kubectl 0/1/>1 (KUBECTL-diff) | Document exit codes | **Gap** -> 38 |
| E38 | Destroy ergonomics | Dangerous action needs more than a click | `destroy` is apply -destroy and previewable (destroy page). Prompt wording UNVERIFIED | Typed confirmation for prune and undo-with-delete | -> 22, 36 |
| E39 | Windows | Operation crosses a freeze window | Deny windows block auto and manual; `syncOverrun` for running syncs (ARGO-win) | Roadmap only | Non-goal |
| E40 | Verify | Success reported while state not healthy | Argo Progressing vs Healthy; Ingress may stay Progressing (ARGO-stuck search result, FAQ) | Verify has three outcomes: confirmed, contradicted, inconclusive (e.g. evaluation unreachable). Never default to green | Flow 20; -> 39 |

## (c) Recommended NEW flows and edge tests (continuing from 21)

22. **Deletes are opt-in.** Given production has an override on segment S that staging lacks, when the user plans a promotion without `--prune`, then the plan lists it as untouched ("target-only, kept") and apply leaves it. With `--prune`, it appears as `-` lines with their own count and needs a typed confirm. (Argo prune default, Prune=confirm.)
22b. **Source drift.** Given a plan approved on staging state H1, when staging changes before apply, then apply refuses with "source changed" and names the flags. (Atlantis undiverged.) Hash both sides, not only the target.
23. **Hash scope and binding.** Given a plan for flag F, when an unrelated flag in the target changes, then apply still proceeds; when F's in-scope content or a different project and env are used, then apply refuses with distinct messages ("target changed" versus "wrong environment"). (Terraform serial and lineage.) Hash normalised stable fields only, never ids, timestamps, or version numbers.
24. **Crash and resume.** Given the process dies after the PATCH for flag 3 was sent but before the journal row, when the user runs `resume`, then flag 3 is read from the target and compared to the plan: equal means mark applied, different means mark failed, unreadable means stop. Remaining flags are re-checked against their plan hash before writing.
25. **No-op plans.** Given the target already matches the source, when the user runs `plan`, then no approvable plan is created, the output says "No changes", and the exit code is 0. If a plan becomes a no-op after approval, apply reports "already in desired state" and still runs verify.
26. **Apply lock per target env.** Given an apply is running on env B, when a second apply starts, then it waits up to a timeout then fails naming the holder and start time. `diff` and `plan` are never blocked. If the lock store is unreadable, apply refuses.
27. **Stuck lock recovery.** Given the process crashed holding the lock, when someone runs `unlock <lock-id>`, then it shows the holder, age, and last journal row, asks for confirmation, writes a ledger row, and tells the user to run `resume` or `undo`. Unlock of a lock with a fresh heartbeat needs `--force`.
28. **Two plans, one flag.** Given an unapproved plan exists for flag F into env B, when someone else plans F into B, then they are warned (or blocked) with a link to the first plan, and either plan's apply voids the other. Requester can `cancel` to free it. Decide warn versus block before building.
29. **Verify expects kept items.** Given overrides were skipped (pipeline-managed) or kept (no prune), when verify runs, then it checks only planned changes, lists kept and skipped items as informational, and does not report them as contradictions.
30. **Empty-target guard.** Given the plan removes all overrides of a flag, or the source flag has no overrides while the target has several, when the user approves, then an extra typed confirm names the flag and count.
31. **Post-apply re-diff.** Given apply succeeded, when verify re-runs the diff engine source versus target, then it must be empty except kept or skipped items. A leftover diff is reported as a plan-accuracy bug (value typing, default normalisation), not as success.
32. **Abort and deadline.** Given an apply exceeds its deadline or the user runs `abort`, then it stops after the current flag completes (never mid-flag), journals the stop, releases the lock, and offers resume or undo. A hung HTTP call times out and marks the flag `unknown`.
33. **Secret masking.** Given a flag value looks like a secret or is marked sensitive, when plan, diff, ledger, Slack or MCP output renders it, then it shows `(sensitive value)` plus a short hash so reviewers see "changed" without the content. `--reveal` is explicit and logged. Prompt-injection content in values must be rendered inert.
34. **Partial scope.** Given the user promotes 2 of 4 tagged flags, when the plan renders, then a banner says "PARTIAL: 2 excluded" and kill-switch, experiment, and pipeline checks still run on the included flags. The ledger records the exclusion.
35. **Read-before-write window.** Given a dashboard edit lands between the plan check and flag 2's PATCH, then the per-flag re-read catches it, halts, and journals "changed during apply." Document that a window of milliseconds remains because Flagsmith has no ETag.
36. **Undo honesty.** Given undo is requested, then the output states what it restores (default, overrides, variants) and what it cannot (audit log entries already written, webhooks already fired, evaluations already served). Undo is itself planned, shown, and logged as a new write, and a prune-reversal or snapshot containing deletions needs a typed confirm.
37. **Idempotent re-invocation.** Given `apply` runs twice on the same plan id, then the second call returns the first result and writes nothing. Given a timeout where the write landed, then retry reads the target first and skips flags already equal.
38. **CI exit codes.** `diff` and `plan`: 0 no changes, 1 error, 2 changes (Terraform's convention). Document clearly, because kubectl uses 1 for "differences."
39. **Verify is tri-state.** Verify returns confirmed, contradicted, or inconclusive (evaluation endpoint failed or timed out). Inconclusive is never shown green and offers a retry.

## What invalidates or tightens current design choices

- **Nothing invalidates the core design.** Hash-bound approval is stricter than Terraform's serial check and Atlantis's apply-time approval check.
- **Tighten flow 8:** hash must include source as well as target (E2), but exclude unrelated flags and server-generated fields (E3, P34).
- **Tighten flow 9:** "approve after reject refused" is stricter than Atlantis, where later decisions supersede. Keep it, but add requester `cancel`.
- **Tighten flow 15:** "overrides not named in the plan survive" is the prune-off default. Make it an explicit, documented rule with `--prune` as the only way to delete.
- **Tighten flows 16 and 17:** undo must state its limits (new flow 36). Flyway's own docs concede undo is weak when data or partial failures are involved.
- **Gap:** no locking story exists in the 21 flows. Flows 26 to 28 are needed even for a hackathon, since two people can plan and apply at once.

## Unverified items

- Terraform destroy confirmation prompt wording: destroy page does not state it.
- Atlantis behaviour for plans after new commits: autoplanning page only says a new commit triggers a plan.
- Terraform `-target` warning text: not on the plan page; only "not recommended" was confirmed.
- Whether Flagsmith has any server-side dry-run: assumed no, per JOB2 section 7.
- Argo sync timeout and terminate behaviour: from a proposal page and a search summary, not confirmed as shipped.
- Terraform forum threads on stale plans (not official docs) were only used to confirm user pain, not behaviour. Behaviour comes from Terraform source.
