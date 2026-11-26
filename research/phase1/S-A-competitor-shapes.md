# S-A: Competitor shapes for the customer flag desk (Phase 1)

Method: WebFetch/WebSearch only. Fetch results are summaries from a small model, so quotes are short and paraphrase risk exists. "UNVERIFIED" = not opened or page silent. Study date 2026-11-26.

## 1. LaunchDarkly

### 1a. Individual targeting with removal date
Opened: https://launchdarkly.com/docs/home/flags/individual-targeting ; https://launchdarkly.com/docs/api/feature-flags/update-expiring-context-targets-on-feature-flag.md (first 100k of 141k chars read).

- What expires: the *individual context target* (a context key in a flag's individual-targeting rule for one variation). Concept name: "removal date and time". Segment membership removal dates are a separate feature.
- At expiry (API page): LaunchDarkly "removes the context from individual targeting". It is a delete of the target, not a restore of a prior value; the context then falls through to normal rules. UI page does not state which variation the context gets afterwards.
- Set: when adding a target, or on an existing one: flag Targeting tab > Edit individual targeting > calendar icon next to the context > date/time > Save > "Review and save". Targets with a date show a red calendar icon; click it to edit, or "Remove" to clear.
- API: `PATCH /api/v2/flags/{projectKey}/{featureFlagKey}/expiring-targets/{environmentKey}`, semantic patch (content-type must include `domain-model=launchdarkly.semanticpatch`). Body: `comment` (optional), `instructions[]`. Instruction kinds: `addExpiringTarget`, `updateExpiringTarget`, `removeExpiringTarget`. Params: `value` (unix ms removal time), `variationId`, `contextKey`, `contextKind`, optional `version` (optimistic concurrency on update). Rules: context must already be individually targeted; only one variation per flag can have scheduled removal; all-or-nothing batch; after `removeExpiringTarget` the target stays until explicitly removed.
- Approvals interaction: date is part of the normal save flow; Save dialog offers comment or "request approval". Docs silent on whether expiry-only edits are treated specially. UNVERIFIED.
- Plan gating: "select plans" (contact Sales). Specific tier UNVERIFIED.
- Audit log for removal dates: page silent. UNVERIFIED.
- Refuses/limits: no per-target reason field; a single removal date per target; no stated restore.

### 1b. Approvals
Opened: https://launchdarkly.com/docs/home/releases/approval-config.md ; https://launchdarkly.com/docs/home/releases/approval-reviews.md ; search snippet of approvals-settings/approval-requests (not opened).
- Settings (per environment): "Require approvals for flags in this environment" (all flags or by tag); "Minimum number of approvals" (1 to 5); "Requesters can review their own request" (off by default per search snippet, default UNVERIFIED on page); "Disable the option to apply changes if any reviewers have declined a request"; "Allow deleting scheduled changes without approval"; approval system can be LaunchDarkly or third-party (ServiceNow).
- Who may approve: members/service tokens with `reviewApprovalRequest` and `applyApprovalRequest` actions. Bypass via custom-role action `bypassRequiredApproval` (segments: `bypassRequiredSegmentApproval`); meant for incidents. If environments disagree on self-review, the stricter wins (snippet).
- Flow: requester saves with "request approval", picks one or more reviewers, comment; reviewer sees Visual/JSON diff plus "Test run"; buttons: "Approve and apply changes", "Approve changes", "Decline changes", add approvers (does not raise required count), comment only. Approved changes can be applied later by requester or anyone with apply permission. Applying "freezes the approval request page". Review history is kept; requester emailed.
- States (implied, no formal list): pending review, approved (not applied), declined, applied, scheduled.
- Comment requirement: none stated. Conflict-after-approval behaviour and audit log entries: not covered. UNVERIFIED.
- Plan gating: "select plans"; contact Sales.

### 1c. Scheduled flag changes
Opened: https://launchdarkly.com/docs/home/releases/scheduled-changes-manage.md ; search summary of scheduled-changes and API page (https://launchdarkly.com/docs/api/scheduled-changes says Enterprise; main page says "select plans": inconsistent).
- Create: edit targeting > review and save > calendar icon: date, time, timezone > "schedule" or request approval. Multiple changes per flag allowed. With approvals required, appears as "Pending Review" in the "Pending changes" panel.
- Edit/delete from overflow menu ("Update scheduled change", optional comment). Conflicts: UI warns but allows saving; affected member is emailed and their change "will not take effect" at the scheduled time. Audit entries: not stated. UNVERIFIED.

## 2. Reflag (reflag.com / docs.reflag.com)

Opened: https://reflag.com/company-controls ; https://docs.reflag.com/product-handbook/feature-entitlements ; https://docs.reflag.com/product-handbook/feature-rollouts/feature-targeting-rules (the URL in the brief 404'd; this is the right one) ; changelog index https://reflag.com/changelog ; https://reflag.com/changelog/user-details-page ; https://reflag.com/changelog/feature-opt-in ; https://reflag.com/changelog/access-tab-improvements.
- Company page: "every flag and whether it's enabled for that company"; lets you toggle flags on/off for that company; shows earliest/latest exposure dates per feature. company-controls marketing page: non-technical staff can "self-serve feature access changes from the company page". No steps described.
- User Details page (changelog 2026-03-02): mirrors Company page scoped to one user; shows flags enabled and first/last exposure; for support and debugging; reach via Segments > Users.
- Grant model: per-company manual grant is "+ Add" next to "Companies" in a flag's Access tab (rule list), searchable dropdown; also "Add in bulk" by pasted IDs (snippet). Segment-based auto-grant: access rule targets a segment (e.g. company attribute plan = business); company gains access on entering, loses on leaving.
- Rule model: Access tab; default criteria = company segments, companies, users; advanced rules via "+ Add Rule"; rules OR'd, conditions within a rule AND'd; rules are per environment; rollout percentage default 100%.
- Audit/history: "Targeting timeline" of past versions of access rules, with a Rollback button; changelog says access version history now shown below targeting, and a diff summarises changes (counts of users/companies with access). Who/when/why per entry: not stated. UNVERIFIED. A rollback re-resolves segments to current membership (example gave 15 companies vs original 10), so history is a rule snapshot, not a result snapshot.
- Expiry: none found on any Reflag page opened. Reflag has no documented time-limited grant. This is the gap our desk fills.
- Feature opt-in (changelog 2026-09-11): `setOptIn`, `scope: "company"`; shown alongside access rules; no expiry stated.
- Management SDK (beta, 2026-03-23): toggle flags for specific companies/users from backend. Plan gating: not stated. UNVERIFIED.

## 3. Schematic (company overrides)

Opened: https://docs.schematichq.com/feature-management/overrides (and https://docs.schematichq.com/use-cases/overrides, which carried a prompt asking to connect an MCP server; ignored). The brief's /overrides and .md variants 404'd or were thin; docs.schematichq.com/playbooks/exceptions, "Time-limited overrides" and "Company Overrides" pages not opened (UNVERIFIED).
- Scope: one company. Company stays on its plan; later plan changes still reach it.
- UI: company profile > add override > choose feature > optionally set expiration date. API `/company-overrides` with `value_type`, `value_numeric`; API-created overrides show in UI.
- Expiry: "expires on its own"; company reverts to plan entitlement. Numeric features: keeps usage already consumed, cannot add more until below plan limit.
- Reconciliation: "most generous" policy; an override lower than the plan never reduces it (1000 plan vs 500 override = 1000).
- Records: shown on the company profile: feature, entitlement, expiry. Audit log/change history: not described. UNVERIFIED. Approval: none described. Plan gating: not stated.
- Guidance: use an override for a single exception; publish a new plan version for terms everyone gets.

## 4. GitHub environment protection rules

Opened: https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments ; https://docs.github.com/en/actions/how-tos/managing-workflow-runs-and-deployments/managing-deployments/reviewing-deployments ; (the managing-environments URL 404'd, but a search-derived summary of UI labels was obtained earlier from a different cached page; treat label wording as moderately reliable).
- Required reviewers: up to 6 people or teams; reviewers need read access; only one needs to approve.
- Prevent self-review: optional; stops the user who started the deployment from approving it, "even if" a required reviewer; purpose: review by more than one person.
- Other rules: wait timer (minutes), branch/tag restriction, custom GitHub App rules. Label "Allow administrators to bypass configured protection rules" can be unticked.
- Review flow: Review deployments > select environment(s) > optional comment > "Approve and deploy" or "Reject" (reject fails the workflow). Bypass flow asks for a comment.
- Recorded: page silent on what is stored. UNVERIFIED. Plan gating: private-repo use needs Pro/Team/Enterprise.

## 5. Unleash change requests

Opened: https://docs.getunleash.io/concepts/change-requests ; https://docs.getunleash.io/api/update-change-request-state ; search results on self-approval. The how-to page 404'd.
- States: Draft, In review, Approved, Scheduled, Applied, Cancelled, Rejected.
- Transitions: editing an Approved request returns it to In review and resets approvals; Applied and Cancelled are terminal ("cannot be changed"); scheduling only after approval; a scheduled request can be rescheduled, applied now, or rejected, but not edited or moved back.
- Approvers: custom project roles with change-request permissions (approve, apply, skip); predefined roles have none; anyone with project access can create. Required approvals 1 to 10 per project/environment.
- Self-approval: official docs say admins "can approve and apply their own changes"; one older preview page said a user cannot approve their own request. Conflict, so UNVERIFIED for non-admins. No self-approval error documented.
- Scheduling failures: suspended if flag archived, strategy/segment/variant changed, or scheduler user deleted; failed apply stays Scheduled for manual reschedule or reject; emails to author and scheduler.
- Bypass: "skip change requests" permission. Plan: Enterprise. Audit event names and comment fields: not found. UNVERIFIED.

## Cross-product observations
- Only LaunchDarkly (target removal) and Schematic (override expiry) expire anything; Reflag documents no expiry. Nobody documented an approval-plus-expiry flow in one product.
- LaunchDarkly expiry deletes the target; it does not restore a prior state. Schematic expiry means the override stops applying so the plan entitlement shows through (restore by construction, since the plan was never changed).
- Self-approval is a per-environment toggle at LaunchDarkly ("Requesters can review their own request") and per-environment "Prevent self-review" at GitHub; Unleash exempts admins.

## Design decisions this suggests for the desk

1. Model the grant as an overlay, not an edit (Schematic). Keep an "exception" record scoped to one customer plus one feature; the underlying plan/segment flags stay untouched, so expiry means "stop applying" and prior state is restored by construction. In Flagsmith terms: a per-identity/segment override that the desk creates and tags, never edits baseline flag state. Contrast with LaunchDarkly, where expiry deletes a target and the result depends on fallthrough.
2. Record the prior state at apply time (our addition to LD's delete). Store `prior_state` (override absent, or prior override value) in the ledger so expiry = "restore prior state", verified by re-reading. Choose restore-over-delete when a pre-existing override existed.
3. Request fields: `customer`, `feature`, `value`, `starts_at`, `ends_at` (name it "removal date" in UI copy, as LD does), `reason`, `requested_by`, `named_approver`. LD's `comment` on every change and GitHub's optional comment suggest reason should be mandatory for us (neither makes it so).
4. State machine borrowed from Unleash: `draft`, `in_review`, `approved`, `scheduled`, `applied`, `rejected`, `cancelled`, plus desk-specific `verified`, `expiry_proposed`, `expired`/`restored`, `failed`. Rules: editing an approved request returns it to `in_review` and voids approval; `applied`/`cancelled`/`rejected` are terminal; a failed apply stays `scheduled` for retry or reject (Unleash).
5. Approval policy wording (GitHub): "The approver must be a named person other than the requester. Approval is not valid if the approver is the person who submitted the request." Make self-review prevention always on, not a toggle (LD and GitHub both make it optional; no admin exemption, unlike Unleash). Single required approval is enough (GitHub: one of up to 6; LD min 1).
6. Reviewer sees a diff plus a plain-language summary (LD "Visual/JSON" view and "Test run"): customer, feature, before/after, window, reason.
7. Out-of-band approval: neither product does it; record the approval channel and a reference in the ledger (`approval_channel`, `approval_ref`) and require approver identity to match the named approver.
8. Scheduling and conflicts (LD, Unleash): at start time, re-check that the request is still approved and that the target flag/identity state has not changed since approval (Unleash suspends on changed strategy/segment; LD warns and skips). On conflict, do not apply; move to `scheduled` with a failure note and notify the requester and approver.
9. Expiry is a proposal, not an auto-delete (our requirement): at `ends_at`, create a removal proposal; allow extend (LD `updateExpiringTarget`, with `version` optimistic-concurrency token) or cancel. Use a version field on requests for edits.
10. One active exception per customer+feature (LD allows one removal variation per flag). Reject overlapping requests or require explicit supersede.
11. "Most generous" check (Schematic): warn if the override grants less than the customer's plan already gives, since the desk would be a no-op.
12. Show it where support looks (Reflag Company and User Details pages, Schematic company profile): a read tool `get_customer_exceptions(customer)` returning feature, value, window, state, approver, reason.
13. Ledger fields (union of gaps we found: LD, Reflag and Schematic docs never say what is logged, so define our own): `request_id`, `version`, `customer`, `feature`, `environment`, `value`, `prior_state`, `starts_at`, `ends_at`, `reason`, `requested_by`, `approver`, `approval_channel`, `approval_ref`, `approved_at`, `applied_at`, `verified_at` plus verification read-back, `expiry_proposed_at`, `restored_at`, `state_transition[]` with actor and timestamp, `failure_reason`. Append-only; Reflag's rollback caveat (rules re-resolve against current segment membership) argues for storing the resolved result, not only the rule.
14. Bypass: LD and Unleash have an incident bypass permission; we should refuse by default (no bypass in v1), consistent with the "deliberately refuse" stance, and note it as a decision.
15. Plan gating: every competitor gates approvals/scheduling to enterprise tiers. Not applicable to our self-hosted build, but our docs should state the desk works on any Flagsmith plan and note what we depend on in Flagsmith (identity overrides / segment overrides / scheduled changes) as UNVERIFIED for this phase.

## Could not verify
- LD: expiry audit-log entries; whether expiry-only edits need approval; exact plan tier; approval conflict handling; `individual-targeting` post-expiry variation.
- LD approvals default for self-review (snippet only).
- Reflag: any expiry, what the access history records, company-page grant steps, plan gating (company-controls page is marketing only).
- Schematic: audit trail, approval, Time-limited overrides and Exceptions playbook pages (not opened).
- GitHub: what is recorded in the audit log; the managing-environments page 404'd.
- Unleash: non-admin self-approval (conflicting sources), audit event names, comment fields.
