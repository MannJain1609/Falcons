# S-C: Promotion shapes across products (Phase 1, Job 2)

Study date 2026-11-26. Method: WebFetch (model-summarised pages), WebSearch, read-only `gh api` against Flagsmith/flagsmith `main`. Quotes under 15 words. UNVERIFIED = not opened, page silent, or only a search snippet. Prior notes `ideas/2-environment-drift.md` and `phase1/S-A-competitor-shapes.md` were read and are not repeated; only deltas are recorded here.

## 1. LaunchDarkly: compare and copy flag settings

Opened: https://launchdarkly.com/docs/home/flags/compare-copy ; https://launchdarkly.com/docs/api/feature-flags/copy-feature-flag.md (both halves, via offset) ; https://launchdarkly.com/docs/api/approvals/create-approval-request-to-copy-flag-configurations-across-environments.md (schema part not reached) ; https://launchdarkly.com/docs/home/account/environment/clone ; https://launchdarkly.com/docs/api/feature-flags/patch-feature-flag.md (no copy instruction there).

**UI flow.** Feature management > Flags > three-dot menu on an environment > "Compare to another environment" > pick source and target > click a flag row > tick settings > "Copy settings". Missing-segment mismatches show an exclamation icon.

**What is copied (UI, one checkbox per item):** custom targeting rules (with "Select all"), targeting state (on/off), prerequisites, individual context targets, the default rule when on, and the off variation ("If targeting is off, serve").

**Exclusions and rules (UI page):**
- If any custom rule references a segment absent in the target, none of the rules copy; the other settings still can.
- Segments and contexts are per environment; same-named segments count as different.
- A source rule with an active guarded or progressive rollout is created in the target as a plain percentage rollout, with allocations frozen at the source's current state.
- No general conflict-resolution process described: you see per-flag differences and choose.

**API.** `POST /api/v2/flags/{projectKey}/{featureFlagKey}/copy`. Body `FlagCopyConfigPost`:
- `source` and `target`, each `{ key (required), currentVersion (optional int) }`.
- `comment` (optional).
- `includedActions` or `excludedActions` (not both; neither means copy everything). Enum: `updateOn`, `updateRules`, `updateFallthrough`, `updateOffVariation`, `updatePrerequisites`, `updateTargets`, `updateFlagConfigMigrationSettings`.
- Responses: 201 returns the `FeatureFlag`; 409 example code `optimistic_locking_error`; 400, 401, 405, 429.
- Locking: `currentVersion` on the target is checked; mismatch rejects the copy (page text: "If it doesn't match, the copy is rejected").
- Plan: page says "Copying flag settings is available to customers on an Enterprise plan"; the UI page says "select plans". Treat as Enterprise-gated.

**Approvals gate the copy.** UI: if the target requires approval you are prompted to request it from another member; also "Request approval" in the more-options menu. Separate endpoint `POST /api/v2/projects/{projectKey}/flags/{featureFlagKey}/environments/{environmentKey}/approval-requests-flag-copy` creates an approval request to copy instead of copying. Its request-body fields were not reached (page truncated): UNVERIFIED.

**Audit and permissions:** page silent on both. UNVERIFIED.

**Refuses:** the copy of rules when a segment is missing. Nothing else documented.

**Note, environment clone (different feature):** copies flag settings plus segment and flag rules; does not copy context targeting; contexts in segments are replaced by an empty placeholder segment; REST API only; unavailable if the source has over 1,000 segments.

## 2. Unleash

Opened: https://docs.getunleash.io/concepts/environments ; https://docs.getunleash.io/concepts/import-export ; https://docs.getunleash.io/api/import-toggles . Not opened (404): `/how-to/how-to-import-export`, `/how-to/how-to-environment-import-export`.

**Environment clone.** Copies feature strategies and their states ("a flag rolled out to 67% ... same strategy in the clone"). User permissions only if you opt in. Enterprise, since v4.19. Afterwards: "environments are independent and do not stay in sync."

**Import/export (environment level).** Three stages: import file, validate configuration, finish import.
- Included: project level flags, tags, dependencies; environment level activation strategies (constraints, segment references), strategy variants, flag status; global context fields and tag types.
- Excluded: segments and custom strategies are references only; "If the target lacks them, the import stops". Release plans must be recreated.
- Validation: errors block, warnings do not. Rules: referenced segments and strategies must exist in the target; parent flags must exist in target or file; flags that exist in another project are rejected; archived flags cannot be imported; context legal values must be a subset.
- **Change-request-aware mode: yes.** If change requests are enabled on the environment, import creates a draft change request containing all changes. The target project and environment must have no pending change requests before import. With change requests on, strategy and variant permissions are not required of the importer.
- Limits: 500 kB file (413 above), bulk select up to 100 rows. Plan gating not stated on the page (the clone page says Enterprise).
- API `POST import-toggles`: `project`, `environment`, `data` (`features`, `featureStrategies`, `tagTypes` required; `featureEnvironments`, `contextFields`, `featureTags`, `segments`, `dependencies`, `links` optional). The API page does not describe validation or change-request behaviour (only an experimental `changeRequestIds` on `featureEnvironmentSchema`).
- Round-trip: segments, custom strategies and release plans do not round-trip; strategies referencing them block. Audit: UNVERIFIED.

## 3. ConfigCat, FeatBit, DevCycle, Harness, GrowthBook

**ConfigCat.** Opened https://configcat.com/docs/news . 2022-02-23 "Copy feature flag values between environments" (including segment, targeting, percentage rules). 2025-06-03 "Copy all feature flag rules" for a whole config or chosen flags. 2026-05-06 "Introducing: Review Changes": "Compare between environments ... diff configs and feature flags", and "the copy rules dialog now previews the changes". Detail pages for each not opened; permissions, audit, gating UNVERIFIED. Shape worth noting: compare and copy preview are the same surface.

**FeatBit.** Opened https://docs.featbit.co/feature-flags/organizing-flags/compare-and-copy-settings . Per flag: three dots > Compare > pick target environments > side-by-side. Tick differing settings; each shows a "Value after applied" preview. For Individual Targeting and Targeting Rules you choose append or overwrite. "Copy Settings" applies. Limit: rules referencing environment-specific segments, or incompatible shared segments, cannot copy. "Helicopter view": project-level table, flags as rows, environments as columns, each cell the diff versus the current environment; click a cell for detail. Permissions, plan, audit: page silent.

**DevCycle.** Search result only (https://devcycle.productlane.com/changelog/2025-04-30-copying-targeting-rules , opened): 2025-04-30 "Copy Targeting Rule" moves one targeting rule between environments within the same feature, keeping definition, variation and schedule. No steps or limits documented. No whole-feature promotion found; DevCycle docs not opened: UNVERIFIED.

**Harness FME.** Not opened this session beyond titles in search results ("Copy and Overwrite Feature Flag Definitions Between Environments", API example). UNVERIFIED.

**GrowthBook.**
- Issue #443 (opened via WebFetch https://github.com/growthbook/growthbook/issues/443): title "Easy way to export/import features between GrowthBook instances", by jdorn, opened 2022-07-13, open, label `roadmap`, 6 thumbs-up. Request: "we should show a confirmation diff of everything that's going to be added or changed." Mar 2025 comment asks to include experiments. 2026-09-02 triage comment suggests closing as "not planned (different direction)" because YAML restore exists, config.yml is being retired, and the path is REST, MCP or Git. Assigned the same day.
- Shipped: v1.2.0 release note (search snippet, not opened): rules per environment "can be copied and moved between them". Environments docs (snippet): on creation an environment can inherit rules from a parent, then they are independent ("a fork or snapshot"). Revision API v2 rules take `allEnvironments`/`environments` scope. Treat as UNVERIFIED beyond snippets.

## 4. Terraform plan/apply

Opened: https://developer.hashicorp.com/terraform/cli/commands/plan .
- Symbols: `+` create, `-` destroy, `~` update in place, `-/+` destroy then recreate. Header "Terraform will perform the following actions". Footer count line "Plan: 2 to add, 1 to change, 2 to destroy."
- `-out=FILENAME` writes a plan that `apply` can execute later; treat as sensitive. `-detailed-exitcode`: 0 no changes, 1 error, 2 changes.
- Refresh by default syncs state with remote before diffing, so external drift is picked up. `-refresh=false` can give an incomplete or incorrect plan. `-refresh-only` reports drift without proposing actions.
- The page does not itself promise a saved plan applies identically, but warns a plan made without `-out` can differ if the target changes in the meantime.
- What makes it reviewable: one symbol per change kind, a count line, per-attribute before and after, a separable saved artefact, and a nonzero exit code for "changes pending".

## 5. Flagsmith surfaces (verified in source/docs)

**Compare Environments page.** From the earlier note: read-only plus Edit button per environment, no copy action; marks a flag changed when either side has any segment override. Not re-opened this session. No docs page found.

**Bulk import/export.** Docs https://docs.flagsmith.com/administration-and-security/data-management/bulk-import-and-export (opened): exports flags, states, multivariate values and weights. Excludes "Feature-based segments and segment overrides", custom fields, schedules, tags, owners. Strategies: Skip (existing features untouched) and Overwrite Destructive (replaces the target's state for overlapping features including segment and identity overrides). Exports kept two weeks. No plan limit on the page. Source confirms: `api/features/import_export/types.py` `FeatureExportData` has only `name`, `default_enabled`, `is_server_key_only`, `initial_value`, `value`, `type`, `enabled`, `multivariate[]` (no segments, tags, owners). `api/features/import_export/services.py` `overwrite_feature_for_environment` runs `FeatureSegment.objects.filter(feature=..., environment=...).delete()` and deletes identity feature states, then rewrites only the default state and multivariate allocations. So Overwrite Destructive deletes the target's segment and identity overrides and brings none from the source. `constants.py`: `SKIP`, `OVERWRITE_DESTRUCTIVE`, `MAX_FEATURE_EXPORT_SIZE = 1000_000`. No diff, no per-flag selection, no approval.

**Environment clone.** `api/environments/models.py` `Environment.clone(name, api_key, clone_feature_states_async)` deep-copies the environment at creation (`is_creating = True`); `api/environments/tasks.py` `clone_environment_feature_states` reads source states with `additional_filters=Q(identity__isnull=True)`, so environment defaults and segment overrides are copied and identity overrides are not. View: `POST` `clone` action in `api/environments/views.py`. It creates a new environment; it cannot target an existing one. One-time.

**Release Pipelines.** Source `api/features/release_pipelines/core/models.py`; docs `docs/docs/managing-flags/release-pipeline.md` (both read).
- `PipelineStage` has `environment = ForeignKey("environments.Environment")` and `order`. So each stage targets a specific environment, and a flag moves stage by stage, which can be different environments (the docs: "Each stage can represent an environment or phase").
- `StageTriggerType`: `ON_ENTER`, `WAIT_FOR`. `StageActionType`: `TOGGLE_FEATURE`, `UPDATE_FEATURE_VALUE`, `TOGGLE_FEATURE_FOR_SEGMENT`, `UPDATE_FEATURE_VALUE_FOR_SEGMENT`, `PHASED_ROLLOUT`. `PipelineStageAction.action_body` is a JSON blob fixed when the pipeline is authored.
- Published pipelines are immutable. Docs say the feature is "in a closed beta"; earlier notes say paid, Enterprise for self-hosted. Optional abort condition on `WAIT_FOR` stages.
- Audit events: `RELEASE_PIPELINE_CREATED_MESSAGE`, `RELEASE_PIPELINE_PUBLISHED_MESSAGE`, `RELEASE_PIPELINE_FEATURE_ADDED_MESSAGE`, `FEATURE_STATE_UPDATED_BY_RELEASE_PIPELINE_MESSAGE`, `RELEASE_PIPELINE_ABORTED_MESSAGE`, `RELEASE_PIPELINE_DELETED_MESSAGE`.
- Verdict: it is a pre-authored, forward-only, time-driven sequence of toggles and value sets, one flag at a time, with no read of the source environment's state, no diff, no segment override copy beyond a named segment toggle or value, no approval step of its own, no tag batch, and no undo. It changes different environments, so it overlaps on "flag reaches production after staging", but it is not "make B equal A". Not already promotion. Segment overrides it manages are marked `segment_managed_by = release_pipeline` (from the earlier note), which our tool must skip.

**#542 mockup scope.** `gh api repos/Flagsmith/flagsmith/issues/542`: open, 11 comments, 2 thumbs-up. 2026-11-10 shreesha345 posts a Figma link (titled "Flagsmith #542 - Apply features between environments") and a screenshot; says they are in the WeMakeDevs hackathon "by creating some kind of plugin". matthewelwell: needs "UX / UI research" and mockups first. The Figma file returned 403 and the screenshot is an image, so the mockup's exact scope (which aspects, diff, approval, undo) is UNVERIFIED. Per the issue body and kyle-ssg's comment (earlier note) the intended scope is a dashboard apply with checkboxes for value, enabled, multivariate and segment overrides.

## Design decisions this suggests for promotion

1. **Diff is a plan with symbols and a count line (Terraform).** Render each change as `+` create (override added), `~` update, `-` delete (override removed) with before and after per attribute, and a footer "Plan: X to add, Y to change, Z to remove". Separate verdict line for refusals. Reviewable because the count is checkable.
2. **Per-aspect granularity, named like LaunchDarkly's action enum.** Plan lines tagged `enabled`, `value`, `variants` (weights), `segment_override:<segment>`, `priority`. Mirrors `includedActions`/`excludedActions`; the approver can see which aspects are in the plan and the request can exclude some (also the #542 checkbox ask).
3. **Segment-missing rule: refuse or auto-create, never silently drop (LaunchDarkly, FeatBit, Unleash).** LaunchDarkly blocks all rules if one segment is missing; Unleash stops the import. Flagsmith segments are project-level (earlier note), so most cases do not arise. Where a segment is absent from the target in our design, show it as an explicit `+ segment` plan line, approved with the rest, copying rules exactly; refuse if it would need rules we cannot reproduce.
4. **Optimistic locking from LaunchDarkly `currentVersion`.** Record each target flag's state fingerprint (and v2 version uuid where available) in the plan; at apply, re-read and reject with a conflict (LaunchDarkly 409 `optimistic_locking_error`) if it moved. The plan is a saved artefact (Terraform `-out`); apply executes only that.
5. **Preview of the post-state before approval (FeatBit "Value after applied", ConfigCat preview in copy dialog).** The reviewer sees the target as it will be, not only the delta.
6. **Approval gates the copy, not the draft (LaunchDarkly approval-requests-flag-copy, Unleash import to draft change request).** Preview and plan are free; apply is blocked until a second named person approves. Do not bypass; where Flagsmith change requests are on for the target, route through them rather than around (Unleash precedent).
7. **What must round-trip.** The superset Flagsmith bulk import drops: segment overrides, their priority order and per-override variant weights, tags (for the batch selector), plus default enabled/value/weights. Verification re-reads and compares these. Per the earlier note, identity overrides are out of scope (clone also excludes them).
8. **Copy exclusions, stated in the plan output (LaunchDarkly, Unleash, clone).** Never copied: identity overrides, scheduled changes, segment overrides owned by another feature (`segment_managed_by`), flags in a running experiment, deliberate-difference and kill-switch flags. Each appears as a refused line with a reason, in the manner of LaunchDarkly's exclamation icon and Unleash's "validation errors block, warnings do not" split.
9. **Errors versus warnings (Unleash validation).** Two severities. Errors block apply (missing prerequisite, target changed). Warnings (value looks environment-specific, production is newer than staging) need an explicit acknowledgment from the approver.
10. **Direction and drift rule (Terraform refresh).** Compute the diff against freshly read state of both sides, not a cached snapshot; stale reads give "an incomplete or incorrect plan". Exit code or status "changes pending" for CI.
11. **Active rollout handling (LaunchDarkly).** If a source override is a partial percentage or still ramping, state in the plan that the target gets the current frozen allocation, or refuse; do not imply ongoing sync.
12. **Tag batch as selection, not scope creep.** FeatBit's helicopter view (flags by environments) and Unleash's tag handling suggest: expand "release-42" to explicit flag names in the plan; the approver approves the expansion, so a tag edited after approval cannot widen the change.
13. **No one-way sync semantics (clone and Unleash both "do not stay in sync").** A promotion is a one-time, point-in-time, approved action; state this and record the source state hash.
14. **Undo from a stored before-state.** Terraform has no undo; LaunchDarkly copy returns no inverse. We store the target's before-state in the plan and apply an inverse plan, itself approved, guarded by the same version check.

## Differentiation ledger

- **Flagsmith Compare page:** read-only (Edit button only); we add selection, a reviewable plan, second-person approval, apply, verify and undo, and we refuse kill switches and deliberate differences.
- **Flagsmith bulk import/export:** exports omit segment overrides, tags and owners and Overwrite Destructive deletes the target's overrides with no diff; we promote overrides per flag, preview a diff, require approval, and verify.
- **Flagsmith Release Pipelines:** pre-authored, forward-only, time-triggered toggles per flag, closed beta or paid, no source-state read, no diff, no undo; we copy actual state from A to B on demand, by flag or tag, with diff and approval.
- **#542 mockup / dashboard apply:** a UI apply screen with checkboxes, awaiting Flagsmith UX sign-off, scope beyond that UNVERIFIED; we add an approval by a second named person, a version-checked apply, verification, undo, refusal rules and a non-dashboard (API/CLI-style) surface.
- **LaunchDarkly copy:** Enterprise-gated, UI per flag or one API call, approval optional per target environment config, no inverse, missing segment blocks all rules, rollouts flattened; we work on Flagsmith at any plan, add tag batch, segment auto-create, refusal of deliberate differences, post-apply verification and a first-class undo.

## Could not verify
- LaunchDarkly: approval-copy request body fields; audit entry for copies; required permissions.
- ConfigCat and FeatBit: permissions, plan, audit; ConfigCat per-release detail pages.
- DevCycle whole-feature promotion; Harness copy example; GrowthBook v1.2.0 and environment docs (snippets only).
- Unleash how-to pages (404); audit event names.
- Figma mockup content (403).
