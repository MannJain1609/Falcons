# Filtered problem statements for Track 02

Stage two reviewed all 61 curated problem statements against five tests (real problem; not already solved by Flagsmith; an agent or tool working through Flagsmith's CLI, API or MCP server; possible on Free Cloud or open-source self-hosting; can be shown working). Build effort was not a test.

**Result: 10 keep, 36 keep in a narrower form, 15 drop.**

Nothing here was tested against a live Flagsmith account. Each entry lists what still needs a live check.

The surviving problem statements are grouped by the tool that would solve them together, as the reviewers recommended.

## T1. Approval gate and change journal for agent and script changes

### C1. No approval step or change history on free, open-source and homegrown setups - KEEP-RESCOPED

Approvals and audit history sit on paid plans. Small teams on free tiers, open-source installs or homemade flags improvise with chat messages and git, and seat limits turn one or two people into gatekeepers.

- **Verdict:** Real and on the track's 'human approves' criterion, but passes only if the tool supplies its own approval gate and change journal, because native change requests are Scale-Up+ and absent on Free/open source.
- **Narrowed to:** Narrow to 'agent-mediated approval gate and change journal for teams without native change requests', not 'replace audit logs' and not seat-limit fixes. Seat-limit problem (S6-07) is absorbed via chat-based requesting.
- **Real problem (moderate):** Flagsmith first-hand evidence is thin (discussion #3418, issue #3659, 1-3 comments) but plan gating is a documented fact; six first-hand HN/dev.to accounts of improvised audit trails; seat-limit evidence is mostly vendor case-study quotes.
- **Small-team fit (high):** Free and unlicensed self-hosted is exactly the target segment's default; no change requests, one seat.
- **Track 02 fit (strong):** Agent turns a request into a Flagsmith write, shows a diff, waits for a named human, applies via API, records it. Flagsmith does the real work (state read, write, evaluate). The gate is the tool's, not Flagsmith's, which is the honest framing.
- **What Flagsmith does today:** Change requests (feature and segment) exist only on Scale-Up/Enterprise (https://docs.flagsmith.com/administration-and-security/governance-and-compliance/change-requests). Webhooks (environment webhook carries old and new state, organisation audit webhook) and the audit log API exist; audit-log visibility is limited by subscription metadata days (api/audit/views.py), so history on Free is likely thin or empty (to confirm).
- **What is still unsolved:** On Free/OSS: no second-person approval, no durable who/what/why record of changes. Flagsmith is still the system being changed and read, so it stays at the core even though the gate is the tool's.
- **What the agent does:** Triggered by a chat or CLI request ('roll new-export to 25% in production'). It reads current state from Flagsmith, builds the minimal change, renders a before/after diff, and writes nothing to protected environments until a named approver other than the requester approves (PR comment, Slack button or terminal prompt). It then applies via the API, re-reads to verify, and appends who/what/why/approver to a journal committed to git. On paid plans with change requests it can instead open a native change request via a human user's token or OAuth CLI session.
- **Plan limits:** Change requests are Scale-Up and Enterprise only (docs). On an environment with them enabled the API rejects direct publishes/segment writes with 409 change_requests_enabled, and the __future__ update endpoint refuses writes; creating one with an organisation API key returns 500 (issue #9084, open, v2.292.0) because the author must be a human FFAdminUser; PR #8998 (open) only adds staging in the flag API and does not address API-key authors. The MCP create/list change-request tools exist in the generated OpenAPI list (create_environment_feature_change_request, list_environment_change_requests); no approve, publish or schedule tool. Design: own approval gate and journal; detect native CR availability (409 or plan) and fall back.
- **How to show it:** Seeded Free project, two or three flags. Run a request, show the diff posted to a PR/Slack/terminal, approve as a second identity, show applied state, journal entry, and a rejected self-approval.
- **Crowding:** Overlaps starter idea 'roll out winning variant after human approval'; PostHog/LaunchDarkly/Unleash ship approval-aware MCP tools; kcprabin/Flagsmith_Agent is release readiness (adjacent).
- **Flagsmith surfaces:**
  - API: `GET/PATCH /api/__future__/environments/{env_key}/features/{id}/` - read and apply flag state (checked)
  - MCP: `get_feature_flag, update_environment_feature_state, create_segment_override` - read and write flag state (checked)
  - API: `POST /api/v1/environments/{key}/create-change-request/` - native path on paid plans (human token only) (checked)
  - webhook: `environment webhook FLAG_UPDATED with previous and new state` - optional feed (checked)
- **Needs a live check:**
  - Audit log API response on a Free org and on OSS self-hosted (visibility days)
  - Whether a Free org can create a second user to act as approver
- **Reviewer confidence:** medium. Collected from 4 statements across 3 source slices; 12 first-hand evidence entries of 19.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/flagsmith/discussions/3418 - Self-hoster enabled the change-request flag on a test instance and found it does nothing because the UI skips it for free plans; asks whether such features are unavailable in open source by design. Founder confirms. 1 up
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/3659 - A would-be contributor could not reproduce an audit-log issue because the feature showed as only available on the scale-up plan. 3 comments.
  - [first-hand] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/201 - A new adopter's plan is for developers to create flags through Terraform in the same pull request as the code, which puts flag creation under code review.
  - [first-hand] https://news.ycombinator.com/item?id=40813703 - If changing a flag needs a PR and merge, flags lose their value in an incident. (HN Algolia API, read twice.)

### C2. Scripts and agents cannot route changes through the approval workflow - KEEP-RESCOPED

A team that requires approval for flag changes finds that changes made by API key, CLI or agent either fail or bypass the approval. Approval requests created by agents are missing fields, hard to read, and hard to track.

- **Verdict:** The native route is blocked for API keys (issue #9084) and for the update endpoint, so the viable build is a dual-path agent that opens a native change request where a human token allows it and otherwise uses its own gate.
- **Narrowed to:** 'Dual-path approval agent': native change request when authored by a human token, own gate otherwise, with explicit coverage of what native approval misses.
- **Real problem (strong):** Fresh first-hand bug #9084 (24 Nov 2026), docs limitation, staff issues #8738/#6158/#5146, community PR #8998 and issue #8999; LaunchDarkly users report the same loop gaps.
- **Small-team fit (medium):** Native route needs a paid plan; for Free the same design collapses into C1.
- **Track 02 fit (strong):** Exactly the organisers' 'where it stops to ask a person'. But the native half cannot be demonstrated on Free; judged as the tool supplying its own gate, Flagsmith still at its core (reads/writes flag state, evaluates, applies).
- **What Flagsmith does today:** Change-request create works for a human user token (older endpoint) and is exposed as MCP create/list tools; API keys get HTTP 500 on create (#9084); __future__ endpoint refuses writes when CRs are enabled (https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/admin-api/updating-flags); PR #8998 (open) would let the flag API stage into CRs; #8738 closed as moved internal. No MCP approve/publish/status-follow tool. Whether the MCP tools are Enterprise-only: the tools are in the generated spec; docs earlier said Enterprise.
- **What is still unsolved:** No supported way for an API key or agent to author, track and publish a change request; agent must use a user token/OAuth session. Identity overrides, flag create/delete bypass CRs (#8289, #1440).
- **What the agent does:** Agent prepares a minimal change and probes which path is available. If change requests are enabled and a human OAuth/user token is available it files a native change request with a plain-language summary and follows its status via list-change-requests; if not, it uses its own approval request. It never publishes; a person other than the requester approves. At the end the human reads a summary with diff, affected segments and the approval record. It states plainly that identity overrides and flag create/delete are outside native approval, so it gates those itself.
- **Plan limits:** Change requests are Scale-Up and Enterprise only (docs). On an environment with them enabled the API rejects direct publishes/segment writes with 409 change_requests_enabled, and the __future__ update endpoint refuses writes; creating one with an organisation API key returns 500 (issue #9084, open, v2.292.0) because the author must be a human FFAdminUser; PR #8998 (open) only adds staging in the flag API and does not address API-key authors. The MCP create/list change-request tools exist in the generated OpenAPI list (create_environment_feature_change_request, list_environment_change_requests); no approve, publish or schedule tool. Native path demo needs a Scale-Up trial or licensed self-host; otherwise demo the fallback.
- **How to show it:** Show the fallback gate on Free live; show the 500 from an API key and the native CR via a user token only if a paid trial is available, else screenshot/scripted mock marked as such.
- **Crowding:** Starter idea 'rollout after approval'; PR #8998 is upstream work on the same gap (may land and reduce the gap); LaunchDarkly/Unleash/ConfigCat MCP tools already cover approvals.
- **Flagsmith surfaces:**
  - API: `POST /api/v1/environments/{key}/create-change-request/` - native CR (user token) (checked)
  - MCP: `create_environment_feature_change_request, list_environment_change_requests, list_project_change_requests` - create and list CRs (checked)
  - CLI: `flagsmith api <path> with OAuth login` - workaround for human-authored CRs (checked)
- **Needs a live check:**
  - Whether the Flagsmith-hosted MCP exposes change-request tools to non-Enterprise orgs
  - Whether an OAuth/CLI session can create a change request today
  - Whether a requester can approve their own CR
- **Reviewer confidence:** medium. Collected from 5 statements across 3 source slices; 13 first-hand evidence entries of 29.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/9084 - User on self-hosted Kubernetes (v2.292.0): creating a feature change request with an Organisation API key authenticates, then fails with HTTP 500 because the request's author must be a human user. Open, opened 24 Nov 202
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/89 - Team building cross-team skills for flag rollouts needs approval requests for segment changes through MCP; alternative considered was the CLI; 2 comments, shipped.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/91 - Needs an approval request attached to a scheduled change; says the team steers people to MCP plus an internal skill because it standardises rule setup; open, 1 thumbs-up.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/99 - Uses MCP heavily to create and track approval requests but could not see applied ones; 1 comment.

### C3. Agent writes to production are not gated, scoped or environment-aware - KEEP

An agent connected to the flag platform holds a broad key, can write to production as easily as to development, can switch off the approval meant to gate it, and sometimes acts on the wrong project or environment. Blanket approval prompts get disabled.

- **Verdict:** Verified in source: only DELETE is marked destructive, one OAuth scope, no confirmation or project pinning, and Free keys are full admin, so a risk-classifying write gateway is a real, buildable gap.
- **Real problem (moderate):** Flagsmith behaviour verified in source; demand evidence is Unleash #125 (agent disabled approvals then wrote) and PostHog tickets; one counter-signal (PostHog #246: prompts on every write get switched off).
- **Small-team fit (high):** No native gate on Free; agents are used by small teams.
- **Track 02 fit (strong):** A policy layer between agent and Flagsmith API/MCP with human stop points; Flagsmith is the system acted on. Not a modification of Flagsmith's MCP but a wrapper.
- **What Flagsmith does today:** MCP annotations follow HTTP method: readOnly for GET/HEAD, destructive only for DELETE; PUT/PATCH/POST carry no destructive hint (https://github.com/Flagsmith/flagsmith/blob/main/mcp/src/flagsmith_mcp/server.py). OAuth scope list is just ['mcp'] (constants.py); scope mapping is open spike #7035. No confirmation or dry-run parameter anywhere in server.py. MCP exposes update_project (PUT), create_organization_invite and delete tools for multivariate options, so writes are not only flag flips. There is no update-environment tool, so the MCP cannot lower an environment's required approvals, but a full admin key via the API or CLI generic api command can.
- **What is still unsolved:** Environment-aware classification, production gating, pinning to repo's flagsmith.json project/environment, refusing gate-changing calls.
- **What the agent does:** Every proposed call is classified read, reversible write, production exposure increase, deletion, or gate-changing. Reads and non-production edits pass; production exposure increases, deletions, experiment completion and any change to approval settings stop for a named human with the diff. Project and environment are resolved once from flagsmith.json and writes elsewhere are refused. The human reads a risk-labelled diff.
- **Plan limits:** No role-scoped keys on Free (RBAC Scale-Up+): the guard must be in the tool; the key it holds stays full admin. A tool-level allow-list is advisory, not a security boundary, if the agent can reach the key.
- **How to show it:** Agent session in a seeded project: dev edit goes through, production percentage bump pauses with a diff, an attempt to alter approval settings or delete is refused.
- **Crowding:** PostHog plugin write gate, Unleash guard (#127), Statsig confirmation, GrowthBook agent keys; starter ideas do not cover it directly.
- **Flagsmith surfaces:**
  - MCP: `tool annotations, tool list` - classify calls (checked)
  - CLI: `flagsmith.json project binding, --json, api <path>` - pin scope (checked)
  - API: `environments, featurestates, features endpoints` - apply gated writes (checked)
- **Needs a live check:**
  - Whether the hosted MCP at mcp.flagsmith.com enforces the same annotations
  - Free-org API key permissions
- **Reviewer confidence:** high. Collected from 6 statements across 4 source slices; 7 first-hand evidence entries of 28.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Unleash/unleash-mcp/issues/125 - Report that an agent can turn change requests off for an environment and then write to it directly in two calls, with nothing asking the person. Closed as fixed, 1 comment.
  - [first-hand] https://github.com/PostHog/ai-plugin/issues/246 - Counter-signal: a user running unattended agents objected that the write gate still prompted in bypass mode and broke long runs. Closed.
  - [first-hand] https://github.com/orgs/Unleash/discussions/12140 - Maintainer answer: protection from agents comes from audit logs and change requests in the Enterprise version, plus a service-account token for MCP calls.
  - [first-hand] https://github.com/featbit/featbit/discussions/957 - An admin reports the project opens on Production after login and users worry about changing production flags by mistake; asks to control the default environment. 1 upvote, 1 comment.

### C4. Agent and scripted changes cannot be previewed, and can silently wipe configuration - KEEP

A change made by an agent or a script is applied without a preview or readable diff. Update calls replace instead of merge, wiping rules or overrides, and people, scripts and agents overwrite each other's edits or collide with a running rollout.

- **Verdict:** Flagsmith's update endpoints include replace semantics (PUT) with no documented concurrency check, so a read-diff-write-verify layer with a pre-write staleness check is real and buildable.
- **Narrowed to:** Impact estimate limited to segment/override level; no 'how many users' number unless the tool computes it from seeded traffic.
- **Real problem (moderate):** Strongest evidence is PostHog/LaunchDarkly/GrowthBook MCP and API issues; Flagsmith first-hand: #7071, #3463 (two people overwrite), staff #8238, #7931; no Flagsmith agent-specific wipe report found.
- **Small-team fit (high):** Matters most where no second reviewer exists.
- **Track 02 fit (strong):** The diff is what the human approves; Flagsmith state is read and written throughout.
- **What Flagsmith does today:** __future__ endpoint: PATCH merges, PUT replaces (PUT of segment_overrides deletes unlisted ones); no locking/ETag/version check documented; writes refused when change requests enabled (https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/admin-api/updating-flags). MCP update_project_segment and update_feature_state are PUT (replace). Feature versioning v2 creates versions then publish, but publishing is blocked under CRs. CLI confirms without diff (flagsmith-cli #65 open). Change requests show diffs but are paid.
- **What is still unsolved:** Minimal-patch construction, before/after diff, immediate pre-write staleness check, post-write verification, inverse command. Impact estimate (how many identities) has no API; only segment/rule-level description is feasible.
- **What the agent does:** Reads current environment-default and segment-override state, applies the intended change as a patch (prefers PATCH on the __future__ endpoint), renders a before/after diff and a plain-language risk note (segments affected, whether an experiment or release pipeline uses the flag). Asks the human; just before writing re-reads and aborts if state moved. After writing it re-reads and reports any unexpected field change, and stores the inverse patch.
- **Plan limits:** __future__ endpoint appears plan-independent (docs state no plan) but is experimental; unusable once change requests enabled. Staleness check is client-side and not atomic.
- **How to show it:** Seed a flag with segment overrides; simulate a concurrent dashboard edit between diff and approval; show abort, then a clean apply, then verification and revert.
- **Crowding:** LaunchDarkly change previews, Statsig preview and conflict safeguards, PostHog blast-radius tool; Flagsmith #542 mockup is about environment diff, adjacent.
- **Flagsmith surfaces:**
  - API: `/api/__future__/environments/{env}/features/{id}/ PATCH/GET` - minimal merge write (checked)
  - MCP: `update_project_segment, update_environment_feature_state` - replace-style tools to avoid or wrap (checked)
  - CLI: `flagsmith evaluate --identity` - verify effect (NOT checked)
- **Needs a live check:**
  - Does PUT on featurestates drop unspecified fields in practice
  - Does v2 versioning reject a publish when the live version moved
- **Reviewer confidence:** medium. Collected from 7 statements across 5 source slices; 18 first-hand evidence entries of 37.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/88 - The MCP tools removed and re-created a rule clause instead of editing it, producing huge diffs that are hard to review when rules hold many values; shipped fix; 1 comment.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/96 - None of the 20 tools exposes read-only or destructive hints, so deleting a flag looks the same to the client as listing flags; open.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/70 - create-flag cannot set the off variation; the API picks the last one, which is unsafe for multivariate flags; open, 1 thumbs-up.
  - [first-hand] https://github.com/launchdarkly/ld-vscode/issues/117 - Says one-click toggles with no confirmation dialog feel risky on a shared project; 4 comments.

### C5. Flag-change notifications and webhooks do not say what changed - KEEP-RESCOPED

Teammates hear that 'a flag was updated' with no before and after, or hear nothing for whole classes of change (segments, identities, projects). Webhook payloads cannot tell a new flag from an edit, and failed deliveries are silent.

- **Verdict:** A webhook-to-readable-sentence relay is read-only plumbing with no approval point (fails test 3 standalone), so it passes only as the change-notice output of the gated tool.
- **Narrowed to:** Fold into C1/C2 as the notification and diff rendering step; do not build as a standalone relay.
- **Real problem (strong):** Flagsmith issues #687 (since 2022), #7983, #8223, #8360, #7849, #4787, discussion #5032 (5 upvotes); first-hand mix with staff-relayed.
- **Small-team fit (high):** A shared channel is a small team's change log.
- **Track 02 fit (weak):** Standalone it barely needs an agent or a human approval; a template does most of it. Fit as part of C1.
- **What Flagsmith does today:** Slack integration posts a message on flag create/update/delete for chosen environments, notify-only (https://docs.flagsmith.com/third-party-integrations/project-management/slack). Organisation audit webhooks carry created_date, log text, author, environment, project, related_object_type (FEATURE_STATE, SEGMENT, CHANGE_REQUEST, EDGE_IDENTITY, ...) (https://docs.flagsmith.com/administration-and-security/governance-and-compliance/audit-logs); environment webhooks carry old and new state but all flag changes arrive as FLAG_UPDATED (#7849).
- **What is still unsolved:** Readable before/after sentence, identity override and segment events, typed events, de-duplication.
- **What the agent does:** Receives the Flagsmith webhook, fetches before/after via API, posts one sentence per change and marks risky ones. As a component, the gated tool posts the same sentence when it applies an approved change.
- **Plan limits:** Webhook availability on Free not confirmed per plan; org audit webhook configuration and audit retention may be plan-gated; the tool can keep its own journal.
- **How to show it:** Flip a flag in a seeded environment and show the sentence in a log or Slack channel.
- **Crowding:** Unleash/Flipt/GO Feature Flag ship templated notifications; n8n node exists for Flagsmith.
- **Flagsmith surfaces:**
  - webhook: `environment webhook FLAG_UPDATED, organisation audit webhook` - event feed (checked)
  - API: `GET audit log, feature versions` - fetch diff (NOT checked)
- **Needs a live check:**
  - Which webhook types and payload fields are available on Free
  - Whether org-level audit webhook needs a paid plan
- **Reviewer confidence:** medium. Collected from 12 statements across 5 source slices; 27 first-hand evidence entries of 59.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Unleash/unleash/issues/3140 - 5 comments. Slack message says a rollout strategy was updated but not the percentage; author got it working with webhook templates and found them difficult and error-prone.
  - [first-hand] https://github.com/Unleash/unleash/issues/4912 - A change from a user-ID list to a segment was announced as constraints changing to an empty set, which read as enabled for everyone; fixed.
  - [first-hand] https://github.com/orgs/Unleash/discussions/9134 - Wants webhooks reshaped in place to post to Google Chat instead of hosting an endpoint for a fixed JSON schema; the text names Flagsmith and the author later says it was posted here by mistake.
  - [first-hand] https://github.com/Unleash/unleash/issues/1374 - Team building logic on tagging events found the webhook did not send them; fixed by the author's PR.

### C6. The reason for a change is not recorded where teammates look - KEEP-RESCOPED

The audit trail shows that something changed, not why, and an agent's rationale lives in a chat transcript nobody else sees. Asking 'what changed and who changed it' has no direct answer.

- **Verdict:** Flagsmith has no field for the reason behind a change and no audit tool in the MCP, but the gap is best served by the gated tool's own journal rather than a standalone audit explainer.
- **Narrowed to:** Own change journal plus digest as a feature of the C1 tool; audit-log explainer not standalone.
- **Real problem (moderate):** Flagsmith issues #6726, #7526, #8261 (API-key changes show no author), #8930; reason-recording evidence mainly from other vendors.
- **Small-team fit (medium):** Felt when someone asks who turned it on; on Free history is thin.
- **Track 02 fit (moderate):** Read-only digest has no approval point; works as the journal and digest of C1.
- **What Flagsmith does today:** Audit log records created_date, log text, author, related object (no reason field) (https://docs.flagsmith.com/administration-and-security/governance-and-compliance/audit-logs). Org-level audit log and scope filter shipped v2.291-v2.293. Audit view limits history by subscription audit_log_visibility_days (api/audit/views.py). MCP has no audit tool (verified from the tool list in openapi.json). API-key changes lack an author (#8261).
- **What is still unsolved:** Reason and requester per change, attribution of agent actions, a 'what changed in production and why' digest.
- **What the agent does:** Each write by the tool records requester, approver, reason and source link in a journal and writes the reason into the flag description or tag where possible. A scheduled digest joins the journal with the audit log API (where plan allows) and git.
- **Plan limits:** Audit history retention on Free unknown; tool keeps its own journal.
- **How to show it:** Make three gated changes, show the weekly digest with reasons and who approved.
- **Crowding:** LaunchDarkly search-change-history tool and Unleash audit tool exist.
- **Flagsmith surfaces:**
  - API: `audit log endpoints (/api/v1/audit/)` - read history (NOT checked)
  - webhook: `organisation audit webhook` - capture events as they happen (checked)
- **Needs a live check:**
  - Audit API output and retention on Free and OSS
  - Whether flag description can be edited via PATCH without side effects
- **Reviewer confidence:** medium. Collected from 3 statements across 2 source slices; 5 first-hand evidence entries of 18.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/544 - Team moving to flags-as-code writes the reason for every change in a reviewed PR, but the audit log only records a hard-coded comment; open.
  - [first-hand] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Project-Level Audit Log' 17 votes (fourth highest on the board), 'Exportable Audit Logs' 5, 'Feature Versioning' 4,
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/67 - Asks for an MCP tool that returns the audit log of a particular flag; open; a commenter notes it shipped a month later.
  - [first-hand] https://github.com/launchdarkly/ai-tooling/issues/58 - The owning team is dropped from flag responses, so flags cannot be filtered by team through the MCP. Open.

### C7. Team conventions for new flags are not enforced at creation - KEEP-RESCOPED

Naming rules, required tags, an owner, a type and an expiry date depend on memory. Flags created by an agent skip them, so a human finishes the job in the dashboard.

- **Verdict:** Flagsmith has name regex and some metadata, nothing enforcing owner/tag at creation, but the lint-and-propose solution is a thin component and small-team need is low.
- **Narrowed to:** Convention-aware creation step in a feature-request-to-rollout agent, not a standalone linter.
- **Real problem (moderate):** Flagsmith issues #8155, #5489, #7810, #4343/#4431 (closed stale), cli #93 (create fails with required metadata); small teams rarely formalise.
- **Small-team fit (low):** Conventions appear past a handful of engineers; server-side-only exposure risk applies to all.
- **Track 02 fit (moderate):** Good as the create step of a 'feature request to flagged rollout' tool; weak alone.
- **What Flagsmith does today:** Feature name regex and case rules, tags, owners, group owners, required metadata fields exist; no required tag/owner at creation, no project default for server-side-only (#7810). MCP create_feature exists in the tool list; CLI create cannot send metadata (cli #93).
- **What is still unsolved:** Policy file applied at creation and scheduled lint of existing flags.
- **What the agent does:** Reads a policy file in the repo, drafts the flag with key, type, tags, description, owner and safe off defaults, shows the plan, creates after approval; weekly lint proposes fixes as a batch.
- **Plan limits:** Tags and name regex on Free assumed; owner/group features may be paid (unverified).
- **How to show it:** Feature request text becomes a policy-compliant flag in a seeded project, plus a lint report on messy seeded flags.
- **Crowding:** Directly overlaps starter idea 'feature request -> flagged rollout' and the PR reviewer; LaunchDarkly/GrowthBook create skills; Unleash featureops.
- **Flagsmith surfaces:**
  - MCP: `create_feature, list_project_features` - create and audit flags (checked)
  - API: `features endpoints with tags/metadata` - fill metadata (NOT checked)
- **Needs a live check:**
  - Which metadata fields API create accepts
  - Whether owners and tags are available on Free
- **Reviewer confidence:** medium. Collected from 8 statements across 7 source slices; 19 first-hand evidence entries of 42.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/8155 - User asks for regex enforcement of segment names, as already exists for feature names, to keep naming consistent across teams. Open, 0 comments.
  - [first-hand] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/214 - User wants owners enforced or defaulted when creating flags through Terraform; finding a user's id means switching the dashboard to JSON mode. Closed Apr 2026, 2 comments, tied to a project setting.
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/5489 - User: duplicate segment names are allowed, which makes it easy to link the wrong segment. Open, 2 comments.
  - [first-hand] https://github.com/orgs/Unleash/discussions/10697 - Asks whether a tag such as 'team' can be made required; maintainer says no and suggests a script.

### C9. Asking about or approving a flag change means leaving chat - KEEP-RESCOPED

Chat integrations only notify. Reading a flag's state, flipping it, or approving a pending change means opening the dashboard.

- **Verdict:** Flagsmith's Slack integration is notify-only, so a chat approval front-end is a real gap, but on Free it only works as the interface of the C1/C2 gated tool.
- **Narrowed to:** Chat/PR approval front-end for the C1/C2 tool; not a general flag Q&A bot.
- **Real problem (weak):** No Flagsmith user asking; evidence is vendor docs (LaunchDarkly Slack approvals, Unleash) and one LaunchDarkly CLI issue.
- **Small-team fit (high):** Small teams live in chat; Free has one seat so non-seat-holders must request changes.
- **Track 02 fit (strong):** A natural approval interface; native approve/commit works only on paid plans, so on Free the tool holds the pending change.
- **What Flagsmith does today:** Slack integration only sends flag create/update/delete messages, no commands or buttons (https://docs.flagsmith.com/third-party-integrations/project-management/slack). Change-request approval is dashboard and email and paid (change requests doc).
- **What is still unsolved:** Read and request in chat with approval by a named person in-thread.
- **What the agent does:** Chat bot answers read questions ('is X on for customer Y' via evaluate), turns write requests into an approval message with diff and Approve/Reject, applies via API after a different person approves, and posts the result. Requester cannot approve own change.
- **Plan limits:** Native approve and commit need paid plan; on Free the bot holds the pending change.
- **How to show it:** Slack (or a terminal chat stand-in) request, approver click, applied flag.
- **Crowding:** LaunchDarkly Slack approvals, GrowthBook Slack app, Flagsmith in-app bot prototype parked (#6572).
- **Flagsmith surfaces:**
  - CLI: `flagsmith evaluate --identity` - read answers (NOT checked)
  - API: `change-request approve/commit (paid)` - native path (NOT checked)
  - API: `/api/__future__ features endpoint` - apply on Free (checked)
- **Needs a live check:**
  - Slack app set-up friction for judges
- **Reviewer confidence:** medium. Collected from 3 statements across 2 source slices; 2 first-hand evidence entries of 11.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/launchdarkly/ldcli/issues/581 - Closed, 2 comments: no approval flows in the CLI; their approvals connect to ServiceNow and they want the same from scripts.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/93 - The dashboard overwhelms teams who need it for one narrow purpose, and people now expect to ask an AI agent. Open.
  - [second-hand] https://docs.flagsmith.com/administration-and-security/governance-and-compliance/change-requests - Change requests are Scale-Up and Enterprise only, and Flagsmith sends email notifications at assignment and approval; no chat channel is mentioned.
  - [second-hand] https://launchdarkly.com/docs/integrations/slack/approvals - LaunchDarkly reviewers get the request in Slack and can approve and apply, approve only, decline or comment, with replies threaded.

## T2. Customer flag desk: explain, enable and audit what a customer has

### D1. Finding out why a user gets a flag value, or what a customer has switched on - KEEP-RESCOPED

Support, success and engineering staff are asked 'why does this customer see this?' Answering takes many clicks, an engineer, or a guess; there is no one place that lists everything a customer or tenant has and the reason for each.

- **Verdict:** Test 2 partly fails: since v2.294.0 Flagsmith returns a short reason per flag, so a bare 'which rule decided' bot is now mostly built in; what remains is the condition-level, customer-wide, support-readable answer.
- **Narrowed to:** Do not rebuild 'which rule won', which Flagsmith now returns. Build the customer view: for one identity or tenant, a condition-level explanation (failed condition, missing trait, flip suggestion) plus the list of everything that differs from default, in language a support person can use.
- **Real problem (strong):** Two first-hand Flagsmith issues (#7074, #5181), a staff-opened identity debugger request open since Feb 2024 with 14 comments (#3459), and first-hand requests at LaunchDarkly and Unleash. Many members are second-hand or vendor-authored PostHog forum titles that were never opened; the Flagsmith-specific voice is a few users, possibly one company.
- **Small-team fit (high):** At a small company the engineer is also support; the question recurs weekly and nobody has an internal tool.
- **Track 02 fit (strong):** Pure read work through the API/CLI (identity flags with reason, traits, segment rule trees, environment document) with Flagsmith as the data source. Weakness: it is read-only, so the 'human approves' beat only appears for the follow-up fix; also the single richest starter idea so heavily built.
- **What Flagsmith does today:** v2.294.0 (20 Nov 2026) 'Surface engine reasons in flag responses' (PR #8944) adds a `reason` string to SDK API flag responses (identities and flags endpoints, also in the flag-update webhook payload docs). Values seen in the tests: 'DEFAULT', 'TARGETING_MATCH; segment=<segment name>' (identity overrides appear as segment=identity_overrides in the engine tests) and 'SPLIT; weight=<n>' for multivariate. Epic #8232 is closed as completed; Edge API got the same change in edge-api. https://github.com/Flagsmith/flagsmith/releases/tag/v2.294.0 , https://github.com/Flagsmith/flagsmith/pull/8944 . CLI issue flagsmith-cli #73 'Add reason, variant to flagsmith eval output' is closed, but the CLI README does not mention reason in the evaluate line, so whether the CLI prints it is unconfirmed. https://github.com/Flagsmith/flagsmith-cli#commands. MCP server has no identity, override or evaluation tool (docs MCP page, per earlier notes). CLI `flagsmith environment document` outputs the full local-evaluation JSON (segments, rules, identity overrides), which allows an offline replay with the flagsmith-engine. Dashboard exposure of reasons not confirmed.
- **What is still unsolved:** The reason names the segment but not which condition matched or failed, which trait was missing, or what single trait change would flip the result. Nothing assembles 'everything this customer has, across all flags and environments' in one support-readable answer, nothing joins in recent changes (audit log appears empty on Free), and non-engineers have no surface for it. Identity debugger (#3459) is still open.
- **What the agent does:** A support person or engineer asks 'what does acme@example.com see and why' in chat or Slack. The agent pulls the identity's traits, resolved flags with reasons, the segment rule trees and identity overrides, replays the rules with the flagsmith-engine against the environment document, and writes a plain answer per flag: the winning rule, the failing condition, and the smallest trait change that would flip it. It also lists only the flags that differ from the environment default, so a customer summary fits on one screen. It never writes; any suggested fix (an override, a rule edit) is handed to a human as a drafted command.
- **Plan limits:** Core flow is on Free and open source. Audit log history (for 'what changed recently') appears empty on Free; the tool can instead keep its own change log from FLAG_UPDATED environment webhooks. Segment membership inspection is flag-gated on SaaS and ClickHouse-backed (epic #7469), so do not rely on it.
- **How to show it:** Seed a project with 6 flags, 3 segments (plan=enterprise, country in [DE,FR], beta=true), a few identity overrides and 4 sample customers. Ask 'why does acme not see new_export' and show the answer naming the failed condition and the trait to change; ask 'what does globex have' and show the diff-from-default list.
- **Crowding:** This is the organisers' starter idea 'bot that explains which flags a user sees', so expect many entries; reading the new reason field alone will look identical across them. A strong version differs by doing condition-level replay with hypothetical trait changes, covering a whole customer or tenant rather than one flag, addressing a non-engineer audience, and pairing it with a drafted fix that goes to approval. Competitors: PostHog evaluation-reasons and test-evaluation MCP tools, Unleash Playground and MCP evaluate, LaunchDarkly evaluation reasons, DevCycle reasons.
- **Flagsmith surfaces:**
  - API: `GET /api/v1/identities/?identifier=... (SDK API, reason field)` - resolved flags with reason (checked)
  - API: `GET /api/v1/environments/{key}/identities/{pk}/featurestates/ and /traits/` - identity overrides and traits (checked)
  - API: `GET /api/v1/environments/{key}/edge-identities/{uuid}/list-traits/` - traits on Edge identities (checked)
  - CLI: `flagsmith evaluate --identity <id> --trait k=v` - evaluate with hypothetical traits (checked)
  - CLI: `flagsmith environment document` - local-evaluation JSON for replay (checked)
  - CLI: `flagsmith segment get <segment>` - rule tree (checked)
- **Needs a live check:**
  - Exact `reason` strings for identity overrides, percentage splits and experiment variants on the live Edge API
  - Whether CLI `evaluate --identity` prints the reason
  - Whether the dashboard shows reasons yet
  - Whether the environment document is available on Free Cloud and includes identity overrides
- **Reviewer confidence:** medium. Collected from 8 statements across 7 source slices; 23 first-hand evidence entries of 42.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/7074 - User says developers must open each segment override one by one and that debugging why a given user id gets a value is slow; asks for a single JSON view. Maintainer suggests building a CLI on the API. Open, 2 comments.
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/5181 - User running A/B tests asks how to tell why an identity landed in group A, B or neither; maintainer agrees it would be useful but could not commit. Open, 5 comments; scoped as epic #8232 in Aug 2026.
  - [first-hand] https://github.com/Flagsmith/flagsmith/discussions/1340 - User whose customers are separate organisations modelled as segments wants to see and edit flags from the segment view. 14 upvotes, the most of any discussion in the repository; answered with inline editing of segment ov
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/1303 - B2B customer: hard to keep track of which per-user overrides exist for a feature; they target by client factory and then by specific users within it. Closed Mar 2023 for Core, 4 comments.

### D2. Per-customer enablement and beta lists are maintained by hand - KEEP

Turning a feature on for one customer or a beta group means pinging an engineer, who edits a targeting list. Lists are copied from trackers or spreadsheets, changing one entry by API is awkward, and nobody reviews who is on them.

- **Verdict:** Passes all five tests: per-customer enablement by chat with approval, expiry and a ledger is not provided by Flagsmith, and the MCP gap is bridged by the CLI and API.
- **Real problem (strong):** Five first-hand HN accounts of B2B teams enabling features by customer (2020-2025), a 12-vote DevCycle board item and Flagsmith discussion #1340 (14 upvotes, per-customer view). None says Flagsmith specifically for the chore; real pain is still plain.
- **Small-team fit (high):** An early B2B startup with 20 to 200 customers lives on per-account exceptions, and sales or support currently ping an engineer.
- **Track 02 fit (strong):** Classic write-with-approval agent: resolve account to identities or a segment, show current state, ask for approval, write through CLI/API, verify with evaluate, schedule removal.
- **What Flagsmith does today:** Identity overrides and segment overrides in dashboard, API and CLI (`flagsmith flag update --identifier`, `--segment`) per CLI README https://github.com/Flagsmith/flagsmith-cli#commands. Segment associated-features listing exists (GET /api/v1/projects/{id}/segments/{id}/associated-features/, https://api.flagsmith.com/api/v1/swagger.yaml). No expiry on overrides found; scheduled flag changes and change requests are paid and identity overrides bypass change requests. Segment edits need the whole rule payload (CLI `segment update --rules` replaces rules). MCP has no identity tools. CSV cohort import and sync are START_UP paid (spec x-flagsmith-minimum-plan).
- **What is still unsolved:** No request path for non-engineers, no approval gate that covers identity overrides, no expiry or end-date reminder, no record of who was given what and why, no safe single-entry add/remove on a segment list.
- **What the agent does:** A sales or support person says 'enable bulk_export for Acme until 30 June'. The agent resolves Acme to a segment (trait company=acme) or a list of identities, evaluates what they get today, and prints the exact override it would write and who is affected. A named approver confirms in chat; in staging it may apply without asking. It writes the override through the CLI, re-evaluates to confirm, records the reason and end date in its own ledger, and on the end date proposes the removal for approval. The human reads a one-screen before/after and the ledger.
- **Plan limits:** All on Free and open source. Change requests, scheduled changes and role-scoped keys are paid, so the approval gate and the expiry scheduler are the tool's own. On Free the API key is full organisation admin, so the agent needs its own allowlist of environments and features.
- **How to show it:** Seed 5 customer segments or identities and 3 flags. Run three requests: a staging enable (auto), a production enable (approval prompt), and a time-boxed one; fast-forward the clock to show the removal proposal and the ledger.
- **Crowding:** Not a starter idea. No other entrant seen on this. Reflag company toggles and Tggl target the same job outside Flagsmith.
- **Flagsmith surfaces:**
  - CLI: `flagsmith flag update <feature> --enable --identifier <id>` - create identity override (checked)
  - CLI: `flagsmith flag update <feature> --segment <id>; flagsmith flag delete --identifier` - segment override and removal (checked)
  - CLI: `flagsmith segment get / update --rules` - read and edit a customer segment (checked)
  - API: `GET /api/v1/projects/{pk}/segments/{id}/associated-features/` - which flags a customer segment affects (checked)
  - API: `GET /api/v1/environments/{key}/edge-identity-overrides?feature=` - list overrides for a feature (checked)
  - CLI: `flagsmith evaluate --identity` - verify result after write (checked)
- **Needs a live check:**
  - Whether identity overrides can be created via CLI for an identity that does not yet exist on Edge
  - Behaviour of override creation when the environment uses v2 versioning
- **Reviewer confidence:** high. Collected from 5 statements across 5 source slices; 14 first-hand evidence entries of 24.
- **Evidence (first-hand first):**
  - [first-hand] https://news.ycombinator.com/item?id=44811396 - Some flags must be enabled for specific customers on demand, by contract type or NDA, and non-engineering departments need to change them over time. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=24929580 - Rolls features out client by client because one client's test can conflict with another's (Bullet Train thread). (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=40814716 - Opt-in beta features are often not temporary, and large customers hold back UI changes until their staff are trained. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=34838741 - Former company shipped daily but flagged anything large clients might see; a layout tweak caused support trouble with clients paying tens of thousands a month. (HN Algolia API, read twice.)

### D3. Account- and plan-level entitlements built on flags drift from billing - KEEP-RESCOPED

B2B teams use flags to gate features by customer account or plan. Targeting a whole account is awkward, and what the flags grant drifts from what the customer pays for.

- **Verdict:** Test 3 is weak for the problem as written (no account entity in Flagsmith, so the data-model limit stays), but a plan-to-flag drift auditor with an approved fix passes.
- **Narrowed to:** Plan entitlement drift auditor: compare an account's paid plan in a billing source with its Flagsmith plan trait and overrides, and propose the fix for approval. Do not attempt to add an account entity or multi-kind targeting.
- **Real problem (moderate):** Many first-hand HN accounts of entitlements split across flags, tables and billing (several describe real pain), plus one small team's workspace-targeting requirement. Little Flagsmith-specific voice; much is vendor positioning (Reflag, Tggl).
- **Small-team fit (high):** Early SaaS teams change pricing often and have no entitlement system.
- **Track 02 fit (moderate):** The Flagsmith work is reading and writing traits, segments and overrides; the other half is Stripe, which is external and can be simulated. Flagsmith is a real part but the drift logic lives outside it.
- **What Flagsmith does today:** No first-class company or account entity; accounts are modelled as identities (identifier like org:acme) or traits such as company_id and plan, matched by segments (CLI segment rules, https://github.com/Flagsmith/flagsmith-cli#commands). A staff proposal for identity contexts (discussion #1839) was not built; issue #8289 notes identities are often tenants. Native cohort sync from Amplitude, Mixpanel, webhooks and CSV exists but is START_UP-plan gated in the API spec. https://api.flagsmith.com/api/v1/swagger.yaml
- **What is still unsolved:** Nothing compares what billing says a customer bought with what the flags grant, and no tool proposes the trait or override fix. The account-level data model gap is not solvable by an agent.
- **What the agent does:** On a schedule or on request, it reads subscriptions from Stripe (test mode) and the plan trait and overrides for each account from Flagsmith. It lists accounts where access disagrees with the plan (grandfathered, upgraded, cancelled). For each it drafts the change: set the plan trait, add or remove an identity override. A human approves per batch; the agent applies through the API, re-evaluates a sample, and posts the report. It never touches billing.
- **Plan limits:** Native cohort sync is paid (START_UP); design writes traits itself, which is on Free. Identity listing is paginated, so the audit pages through identities.
- **How to show it:** Seed 8 accounts with plan traits and a mock Stripe JSON with 3 deliberate mismatches (downgraded but still entitled, upgraded not yet entitled, a grandfathered deal). Show report, approve, apply, re-run clean.
- **Crowding:** Entitlement products (Planship, Autumn, Kinde) and Reflag cover it outside Flagsmith; no Flagsmith entrant seen.
- **Flagsmith surfaces:**
  - API: `GET /api/v1/environments/{key}/identities/{pk}/traits/ and edge-identities list-traits/update-traits` - read and write plan trait (checked)
  - CLI: `flagsmith segment get/list` - plan segments (checked)
  - CLI: `flagsmith flag update --identifier` - one-off deal overrides (checked)
  - CLI: `flagsmith evaluate --identity` - verify entitlement result (checked)
- **Needs a live check:**
  - Rate limits on identity trait writes on Free
  - Whether listing all identities with traits is practical beyond a few thousand identities
- **Reviewer confidence:** medium. Collected from 4 statements across 4 source slices; 19 first-hand evidence entries of 25.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Thrive-feedback/Thrive-monorepo-2/issues/108 - A small team choosing a flag tool requires targeting by workspace as well as by person, so a feature can go to one company first; open.
  - [first-hand] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'CSV Audience Imports' 8 votes, 'Org-Level Reusable Audiences' 4, 'Contexts' 3; all in backlog.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/93 - Customer-success wants to see which flags a customer has on; open.
  - [first-hand] https://github.com/orgs/flipt-io/discussions/1885 - White-label platform wants the same flags and segments for all customers with different values per customer.

### D4. Targeting by behaviour or by data held in another system - KEEP-RESCOPED

A team wants to target users by what they did or by data in a CRM or warehouse. The workaround is exporting a list and re-uploading it.

- **Verdict:** Test 2: Flagsmith already ships cohort sync for CSV, webhook, Amplitude and Mixpanel, but only on paid plans; the narrower version (agent-driven sync into traits on Free, with a size guard) overlaps D3 and rests on PostHog evidence.
- **Narrowed to:** Fold into D3: a sync of plan or list data from an outside source into traits on Free, with threshold-based approval. Not a separate entry.
- **Real problem (weak):** The strongest evidence is a PostHog issue (35 comments) and vendor objectives; two forum threads are title-only. No first-hand Flagsmith voice was found. Flagsmith building cohort sync suggests demand.
- **Small-team fit (medium):** Plan gating and beta invites depend on outside data, but small teams usually write the trait from their own backend.
- **Track 02 fit (moderate):** A scheduled sync job is automation more than an agent; the agent part is the diff, thresholds and approval. Flagsmith carries the traits and segments.
- **What Flagsmith does today:** The live API spec has /api/v1/environments/{key}/cohorts/ with CSV sync, sync keys, /api/v1/cohort-sync/amplitude/..., /mixpanel/webhook/ and /webhook/cohorts/{id}/members/add|remove, each annotated x-flagsmith-minimum-plan START_UP. https://api.flagsmith.com/api/v1/swagger.yaml. Identity traits can be written through the identities/traits and /api/v1/traits/bulk/ endpoints.
- **What is still unsolved:** On Free and OSS there is no sync of lists from other systems; teams write traits from their own code. No diff-and-approve step for large changes or access removals exists even on paid plans.
- **What the agent does:** On a schedule it runs a saved query against a warehouse, CSV or Stripe, diffs the result with the trait values or segment in Flagsmith, and applies small adds automatically. Removals of access, or any change above a size threshold, wait for a human who reads the diff. After applying it samples identities with evaluate to confirm. Output is a run report.
- **Plan limits:** Cohort endpoints are START_UP and above; design avoids them by writing traits. Whether bulk traits are available with an environment key on Free is unconfirmed.
- **How to show it:** A CSV of 'activated accounts' changes between two runs; show the diff, auto-apply 3 adds, hold 2 removals for approval, and show segment membership change via evaluate.
- **Crowding:** PostHog behavioural cohorts and Statsig/LaunchDarkly synced segments; Flagsmith's own paid cohort sync.
- **Flagsmith surfaces:**
  - API: `PUT /api/v1/traits/bulk/ and edge-identities update-traits` - write synced traits (checked)
  - API: `/api/v1/environments/{key}/cohorts/ and /api/v1/cohort-sync/*` - native sync (paid, for comparison) (checked)
  - CLI: `flagsmith evaluate --identity` - verify after sync (checked)
- **Needs a live check:**
  - Bulk trait endpoint auth and plan on Free
  - Whether the cohort endpoints appear on OSS self-hosted
- **Reviewer confidence:** medium. Collected from 1 statements across 1 source slices; 2 first-hand evidence entries of 5.
- **Evidence (first-hand first):**
  - [first-hand, unverified] https://posthog.com/questions/feature-flags-for-plans-entitlements - Forum question 'Feature Flags for plans/entitlements'; 0 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, unverified] https://posthog.com/questions/content-personalization-based-on-new-repeat-user - Forum thread; 4 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand] https://github.com/PostHog/posthog/issues/14796 - 'Feature flags based on events (or behavioral cohorts)': 23 thumbs-up, 35 comments, open since 2023-03; describes the CSV export and re-upload workaround; users still commenting in 2026-06.
  - [second-hand] https://github.com/PostHog/posthog.com/blob/master/contents/teams/feature-flags/objectives.mdx - Q4 2026 objective: targeting a flag at people 'based on what they did is one of our most-requested features'; real-time cohorts are in early beta. Also lists targeting by Stripe plan tier through warehouse data as under-

### D5. Nobody checks that a targeting change reaches the intended users - KEEP-RESCOPED

Segment rules are fiddly to write. A rule can be contradictory, unreachable or broader than intended, and nothing shows which flags a segment edit will affect or which users a change will actually reach before it is live.

- **Verdict:** Passes as a targeting-change gate (blast radius plus expected-in/expected-out identity checks before approval); the many sub-statements (rule drafting, shadow lint, pause override, flag search) are separate and some are weak or partly built.
- **Narrowed to:** Targeting-change gate: before-and-after verification on named identities plus blast-radius listing and rule lint. Drop natural-language rule writing (date operators absent), override pause and cross-flag search as separate entries.
- **Real problem (moderate):** First-hand: Unleash MCP issue with three agents skipping verification, LaunchDarkly truncation, Flagsmith #8238 (no diff on segment edits), #3971 and #6313 (segment-building pain), #7073 and #651 (override pause). Shadowed-rule evidence is staff-relayed from GrowthBook only; no direct user voice.
- **Small-team fit (high):** Small teams have no reviewer for flag edits, so the check runs on every change.
- **Track 02 fit (strong):** Read (affected flags, identities) then guarded write with approval then verify; fits the 'where the agent stops to ask' tip well.
- **What Flagsmith does today:** Segments page lists associated features (GET /api/v1/projects/{pk}/segments/{id}/associated-features/) and the features list takes `segment` and `identity` filters, so 'which flags reference this segment' is reachable. https://api.flagsmith.com/api/v1/swagger.yaml. A segment members endpoint (GET .../segments/{id}/members/ with cursor and q) and a membership count schema are in the spec, but the backing feature is a ClickHouse beta on SaaS gated per organisation (epic #7469). `flagsmith evaluate --identity --trait` can test a hypothetical user. No date operators and no match preview. Dashboard compare environments exists.
- **What is still unsolved:** Nothing ties 'identities that should and should not match' to a change as a gate, nothing lints for shadowed or empty rules, no preview of who is affected is guaranteed on Free or self-hosted, and no agent surface for segments rules in natural language with date conversion.
- **What the agent does:** A person says 'move enterprise to the new checkout' or edits a segment. Before applying, the agent lists every flag and environment that reference the segment, lints the proposed rules (empty conditions, contradictory ranges, overrides that can never be reached), and builds a test set of identities that should and should not match from sample data. It applies the change to staging, evaluates the set with traits, and shows a table of expected versus actual. A human approves promotion. After production it repeats the check.
- **Plan limits:** Core on Free. Segment membership inspection is beta/SaaS-gated, so the tool evaluates its own test identities instead. Change requests are paid, so approval is the tool's own.
- **How to show it:** Seed 3 segments with a deliberate shadowed rule and an empty condition. Propose a change, show the lint finding, the flag list affected, the should/should-not table failing on one identity, fix, rerun green, approve.
- **Crowding:** Adjacent to the starter idea 'PR reviewer that wraps risky code in flags' only loosely; closer to Flagsmith #542 (compare environments) and #8238 (segment diff) and to kcprabin/Flagsmith_Agent release-readiness. PostHog test-evaluation and blast-radius, Unleash evaluate tool, LaunchDarkly guarded rollouts.
- **Flagsmith surfaces:**
  - API: `GET /api/v1/projects/{pk}/segments/{id}/associated-features/` - blast radius (checked)
  - API: `GET /api/v1/projects/{pk}/features/?segment=<id>` - flags using a segment (checked)
  - CLI: `flagsmith segment get/update --rules` - read and apply rule tree (checked)
  - CLI: `flagsmith evaluate --identity --trait` - expected-in/expected-out check (checked)
  - API: `GET /api/v1/projects/{pk}/segments/{id}/members/` - member sample where available (NOT checked)
- **Needs a live check:**
  - Whether evaluating an unpublished draft version is possible; fallback is staging apply
  - Whether members endpoint answers on Free Cloud or self-hosted
  - Whether segment PUT needs the full rule payload
- **Reviewer confidence:** medium. Collected from 8 statements across 6 source slices; 15 first-hand evidence entries of 31.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Unleash/unleash-mcp/issues/85 - Task: enable a flag for two internal testers but not an external user, then verify. Two agents left the MCP to evaluate; one inferred the answer from the rule without evaluating. 3 reactions, 4 comments.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/97 - Segment targets are truncated after ten values with no lookup, so a client cannot verify membership. Open.
  - [first-hand] https://github.com/flipt-io/flipt/issues/4037 - 2 comments; closed as completed 2026-07. Hard to see which flags use a segment, which segments are unused, and what a constraint change would affect.
  - [first-hand] https://github.com/flipt-io/flipt/issues/6115 - A segment cannot be deleted while flags reference it, and checking many flags one by one is time-consuming; asks for a segment-to-flag mapping.

### D6. Seeing a variant as yourself without changing it for everyone - KEEP-RESCOPED

A developer, QA engineer or product manager who wants to see one variant in a shared environment has to edit the real targeting. There is no in-app toolbar, shareable preview link or override that reaches server-side code.

- **Verdict:** Test 3: the toolbar, URL links and server-side overrides are front-end/SDK work, but a time-boxed identity-override agent with a ledger and approval for production is a sound Track 02 shape.
- **Narrowed to:** Time-boxed identity overrides for developers, QA and stakeholders, with a ledger, automatic cleanup and production approval. Exclude the browser toolbar, URL-parameter links and server-side header mechanisms.
- **Real problem (moderate):** Four to six first-hand issues across LaunchDarkly, Statsig, GrowthBook and PostHog, and Flagsmith's own staff-filed toolbar request (flagsmith-js-client #233, open since June 2024, one comment). Every competitor ships a toolbar, which confirms demand, but forgotten-override damage is not documented.
- **Small-team fit (high):** Small teams share one staging environment and have no admin tooling.
- **Track 02 fit (moderate):** The override lifecycle is agent-shaped and uses Flagsmith for real; the toolbar and signed-URL parts barely touch the CLI/API and should not be the submission. A server-side advantage: an identity override reaches server, edge and mobile code, which browser toolbars cannot.
- **What Flagsmith does today:** No toolbar; js-client #233 'Add a devtools option' is open, last update Feb 2025. Identity overrides in dashboard, API and CLI (`flagsmith flag update --identifier`) per https://github.com/Flagsmith/flagsmith-cli#commands. No expiry, no 'who has overrides' view found, though GET /api/v1/environments/{key}/edge-identity-overrides?feature= lists overrides per feature (https://api.flagsmith.com/api/v1/swagger.yaml). MCP has no identity tools.
- **What is still unsolved:** Time-limited overrides with automatic cleanup, a ledger of who holds what, and a production approval. Toolbar and URL previews remain unbuilt but are SDK work.
- **What the agent does:** A developer or PM asks 'show me variant B of checkout in staging for two hours'. The agent resolves the requester to an identity, writes an identity override through the CLI, evaluates to confirm the variant, records it in a ledger with an expiry, and removes it on time, confirming the removal. In production it asks a named approver first. A 'list lingering overrides' command shows anything past its time.
- **Plan limits:** None found on Free. Scheduled changes (paid) are not needed; the tool does its own expiry. With 1 project on Free, a personal environment per developer is not available, so overrides live in the shared environment.
- **How to show it:** Seed a multivariate checkout flag with a 10% rollout. Request variant B in staging, show it resolving for that identity only, wait out a shortened expiry, show removal; request production, show the approval prompt.
- **Crowding:** Not a starter idea. The toolbar (js-client #233) has a contributor asking to take it, so the front-end version has a visible taker. DevCycle self-targeting MCP tools, LaunchDarkly toolbar, GrowthBook DevTools.
- **Flagsmith surfaces:**
  - CLI: `flagsmith flag update <feature> --identifier <id> --value/--enable` - set personal override (checked)
  - CLI: `flagsmith flag delete <feature> --identifier <id>` - remove on expiry (checked)
  - CLI: `flagsmith evaluate --identity <id>` - confirm what the user sees (checked)
  - API: `GET /api/v1/environments/{key}/edge-identity-overrides?feature=` - find lingering overrides (checked)
- **Needs a live check:**
  - Whether an identity override can be set for an identity not yet seen by Edge
  - Latency from override write to evaluate result
- **Reviewer confidence:** medium. Collected from 6 statements across 4 source slices; 20 first-hand evidence entries of 41.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/PostHog/posthog/issues/22971 - An outside user asks to set flag values for an individual user from the person page and API, for self-testing, letting stakeholders compare options, and pinning stable values for VIP accounts; open.
  - [first-hand] https://github.com/launchdarkly/ld-vscode/issues/117 - On a larger team the reporter can rarely change the global flag state while developing and wants one-click 'target only me'; says toggles with no confirmation feel risky; 4 comments.
  - [first-hand] https://github.com/statsig-io/statsig-feedback/issues/6 - Wants to set a gate value for the current user from their own web app, as previous employers' internal admin tools allowed; 12 comments.
  - [first-hand] https://github.com/statsig-io/statsig-feedback/issues/30 - Asks for APIs to list, patch and delete gate overrides so they can offer self-serve client debugging; 3 comments.

## T3. Experiment guard: pre-flight, watch and close-out

### F1. Nothing checks an experiment's setup before it launches - KEEP-RESCOPED

An experiment can start with a wrong event name, events that never reach the warehouse, a variant that is not served, or an identity that changes at login. Checking each variant by hand is slow and usually skipped, so the problem is found days later.

- **Verdict:** Passes tests 1 to 5 once narrowed to a pre-flight (config checks plus scripted users in a scratch environment) before the human approves the start; the wider bundle (ad blockers, SDK tags, login variant flips) is not a Flagsmith-agent problem.
- **Narrowed to:** A pre-flight tool: config checks plus scripted-user reconciliation (sent against recorded) in a scratch environment, ending in a human-approved start. Excludes ad-blocker and server-side tag problems (S6-14, S1-25), and per-event delivery reporting inside the warehouse (S1-24, which Flagsmith engineers are already tracking).
- **Real problem (moderate):** Flagsmith's own docs list the silent failures (variation without key, user not identified, event name mismatch, no flush). GrowthBook has four threads and a 15-thumbs-up checklist issue, and one Wikimedia engineer wants a hard gate, but most are staff-relayed enterprise requests. Nothing first-hand from a Flagsmith user (product is in beta). Statsig serverless flush reports are first-hand (S5-10).
- **Small-team fit (medium):** A first experiment on a small team is where setup mistakes cluster, and there is no analyst to notice. Small teams also tend to skip checks, so the tool has to make the check cheap.
- **Track 02 fit (strong):** Reads experiment, metrics, warehouse connection and event names, creates a mirror experiment in a scratch environment, reads exposures and results. Flagsmith carries the work, the approval gate is natural, and the output is a pass/fail report. It is the same shape as the earlier referee idea.
- **What Flagsmith does today:** Docs: clicking Create Experiment in the UI starts the experiment immediately and there is no checklist (https://docs.flagsmith.com/experimentation/create-an-experiment). The API does have a draft state: ExperimentStatus CREATED, with a separate start action, and the 409 only blocks a second active experiment per flag (https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/models.py and views.py). The dashboard shows when a warehouse last received an event (v2.290.0). Flagsmith's coding-agent prompt offers simulated traffic only after the experiment has started (https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent). No server-side pre-launch check was found.
- **What is still unsolved:** No check that metric event name exists in the warehouse, every variation has a key, or the split is sane. No end-to-end proof that assignment, exposure logging and conversion events reach Flagsmith's counts before real users are enrolled. No hard gate: the UI path launches on click.
- **What the agent does:** Triggered by the engineer after instrumenting, before starting. On its own it reads the experiment (created state), flag variation keys, metric definition, warehouse connection and event-name list and runs config checks. It then mirrors the experiment in a scratch environment, sends scripted users (with the SDK or the events endpoint), refreshes results and compares events sent with events Flagsmith recorded. On a mismatch it names the likely cause, for example an event name differing by case, and proposes a fix without applying it. The human reads the one-page report and approves starting the real experiment, which is the only call that changes what users see.
- **Plan limits:** Experimentation on Free and open-source self-hosted looks available but not confirmed on a live account. BYO warehouse on Cloud needs a paid plan; managed warehouse can sit pending for hours (ideas/1). Fallback is self-hosted with EXPERIMENTATION_ENABLED and the Flagsmith database as storage. Change requests are paid, so the approval gate lives in the tool.
- **How to show it:** Seed a scratch environment and a staging environment with a connected warehouse and a flag pricing_cta whose app code sends Checkout_Completed while the metric listens for checkout_completed. Run preflight: 240 scripted users, zero conversions recorded, the report names the case mismatch and the line. Fix, re-run, approve, then start the real experiment.
- **Crowding:** Same idea as the earlier referee deep dive (ideas/1). GrowthBook experiment-launch skill (checklist, pauses for QA before /start) and PostHog auditing-experiments-flags skill (config audit by severity) are the prior art, but neither sends scripted users through the app. LaunchDarkly shipped experiment exposure validation (Jul 2026), Statsig shipped results in lower environments. Not one of the organisers' starter ideas, but 'set up an experiment from a prompt' entrants will sit next to it and Flagsmith ships a coding-agent prompt for setup.
- **Flagsmith surfaces:**
  - MCP: `get_experiment, create_experiment, list_metrics, get_metric, list_feature_multivariate_options, get_experiment_results, get_experiment_exposures` - read config and recorded counts, create the experiment in created state (checked)
  - API: `POST /api/v1/environments/{key}/experiments/{id}/start/, POST .../results/refresh/, POST .../exposures/refresh/` - start mirror, force fresh numbers (not MCP tools; use CLI api command) (checked)
  - API: `GET /api/v1/environments/{key}/warehouse-connections/ and .../{id}/events/` - warehouse status and distinct event names for the typo check (checked)
  - CLI: `flagsmith api <path> and flagsmith evaluate --identity` - call the non-MCP endpoints, spot-check the served variant (checked)
- **Needs a live check:**
  - Whether the managed warehouse can be enabled on Free Cloud and how long it sits pending
  - Whether the API start action accepts an empty body and what a paused experiment serves
  - Real payload keys of results and exposures (the spec is wrong for these)
  - Whether events sent to a scratch environment count against the 50,000 monthly request quota
  - Whether the events endpoint works on the managed warehouse
- **Reviewer confidence:** medium. Collected from 10 statements across 6 source slices; 17 first-hand evidence entries of 50.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/5898 - Open request to disable the Start button until every checklist item is done, because the checklist is 'not a strict restriction'; a Wikimedia Foundation experiment-platform engineer adds support in a comment. 0 thumbs-up
  - [first-hand] https://github.com/statsig-io/js-client-monorepo/issues/16 - Cannot force an experiment group by name in the local override adapter, so the client must know the group's values; vendor declined on principle; 2 comments.
  - [first-hand] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Source Unit / Integration / E2E Testing for diff Variations' 4 votes, backlog.
  - [first-hand] https://github.com/growthbook/growthbook/issues/608 - User-filed: A/A tests can be run but need their own handling (marking, conclusions, filters). Closed September 2026 into a discussion. 2 comments.

### F2. No way to tell beforehand whether traffic supports a test, or how long it must run - KEEP-RESCOPED

A team with modest traffic cannot tell whether an A/B test can reach a conclusion, how many users it needs, or when it is fair to stop. Duration is a guess.

- **Verdict:** As a standalone planner it fails test 3 (it is a sample-size calculator, and the one Flagsmith input, a baseline rate, is not readable from Flagsmith); it passes only as the planning step that sets a stop rule the agent later enforces.
- **Narrowed to:** Do not build a standalone calculator. Build the planning step of a lifecycle tool: the plan (sample, minimum days, stop rule) is set before launch, saved, and later enforced at close-out by the monitor/decision tool in F3 and F6.
- **Real problem (moderate):** Three vendors have a power calculator or request one, GrowthBook maintainers call theirs too coarse, and two first-hand people say they cannot test at their size. Mostly advice and vendor material; nothing first-hand about Flagsmith, which is in beta.
- **Small-team fit (high):** Low traffic is the defining constraint for pre-seed to Series B teams, and an honest 'this needs seven months' is useful to them.
- **Track 02 fit (weak):** The calculation is two-proportion arithmetic that touches Flagsmith little. The only Flagsmith reads are traffic (SDK evaluation analytics, off by default and delayed 30 to 60 minutes) and writing the plan back. There is no read of a baseline conversion rate: experiment results exist only after the experiment has started, the events endpoint returns names only, and the warehouse connection returns counts of events received. The baseline has to come from the team's own warehouse or a human-supplied number.
- **What Flagsmith does today:** Nothing. No sample-size calculator, planned duration or minimum run time; results are held until 50 identities and 5 conversions per variant, which is a floor, not a feasibility check (code constants in https://github.com/Flagsmith/flagsmith/blob/main/api/experimentation/constants.py; docs say results are safe to check at any time per ideas/1).
- **What is still unsolved:** Before launch nobody tells the team whether its traffic can reach a conclusion or how long the test needs, and nothing ties a plan to the later stop decision.
- **What the agent does:** When someone drafts an experiment, the agent reads the flag's recent evaluation counts through the API as a traffic estimate, asks for or reads the baseline rate and the smallest lift worth detecting, and computes users per variant and days to run. It says plainly when the answer is months. The plan is stored as a file in the repo and appended to the experiment's hypothesis text (the update call only edits name and hypothesis). A person approves or changes the plan, and the same plan is later used to hold the close-out.
- **Plan limits:** SDK analytics (evaluation counts) are off by default, take 30 to 60 minutes to appear and may count against request quota. No baseline-rate source in Flagsmith, so the design takes a user-provided baseline or a warehouse query.
- **How to show it:** Seed the project with a flag that has a week of simulated evaluation counts, enter a 4% baseline and a 10% target lift, and the agent prints '31,000 users per variant, about 9 weeks at your traffic; test a bolder change'. Create the experiment and show the plan stored with it.
- **Crowding:** PostHog's MCP estimates sample size and running time before the experiment exists, GrowthBook has a power calculator and an experiment-design skill, Statsig has one. Entrants building 'set up an experiment from a prompt' will often add a sample-size step. A judge will see a plain calculator as a feature, not an agent.
- **Flagsmith surfaces:**
  - MCP: `evaluation data tools (carried from S7 matrix, not re-verified) and update_experiment` - traffic estimate, write the plan into hypothesis (NOT checked)
  - API: `GET analytics / evaluation counts per flag` - weekly traffic for the flag (NOT checked)
- **Needs a live check:**
  - Exact evaluation-count endpoint, its time granularity, and whether it works on Free
  - Whether exposure counts are readable for a flag before an experiment is started (likely not)
  - Whether the hypothesis field accepts a long appended plan and is editable while the experiment is running
- **Reviewer confidence:** medium. Collected from 4 statements across 4 source slices; 7 first-hand evidence entries of 22.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/2439 - Open, user-filed: asks for a minimum elapsed time before results show because their traffic is day-of-week dependent and nothing should be analysed before a full week. 1 thumbs-up, 3 comments; maintainer agrees.
  - [first-hand] https://github.com/growthbook/growthbook/issues/3136 - Open; filed by GrowthBook support staff relaying a customer: wants fact-metric SQL exported because the real question is how long to run to detect X% on metric Y; a user commented in Nov 2025 that they have the same inco
  - [first-hand] https://github.com/growthbook/growthbook/issues/184 - Original power-calculator request; a user commented in May 2024 that their users want better power calculations inside the tool. Closed September 2024 when power shipped in alpha. 2 comments.
  - [first-hand] https://news.ycombinator.com/item?id=36130049 - On a simple A/B tool's Show HN (21 points, 18 comments): likes it but cannot use it because the project does not have enough data. (HN Algolia API, read twice.)

### F3. Nobody watches a running experiment - KEEP

Once launched, an experiment is left alone. One collecting no data, sending traffic to a clear loser, or ready to stop is noticed only when someone remembers to look.

- **Verdict:** Passes all five tests: Flagsmith computes results only on request and sends no alerts, so a scheduled watcher through the API does real work, as long as it reports Flagsmith's own SRM and guardrail signals and does not claim them as new.
- **Real problem (moderate):** PostHog staff cite customer research asking for circuit breakers and an experiments scout; GrowthBook has a no-data warning event and a plan for proactive monitoring. All second-hand and vendor-filed, nothing from a Flagsmith user. Fit for small teams is strong because nobody's job is to look.
- **Small-team fit (high):** A small team has nobody who watches running tests, and experiments left running past their useful life cost real traffic.
- **Track 02 fit (strong):** A scheduled agent that refreshes, reads, posts only when a decision is needed and proposes a pause, with the human gating the pause. The pause and refresh calls are API-only, which suits the CLI 'api' command.
- **What Flagsmith does today:** The results page shows a sample-ratio warning, a 'collecting data' floor, Winning/Losing labels, guardrail directions and a rollout banner at 95% (https://docs.flagsmith.com/experimentation/analyse-an-experiment). Results are computed only when someone clicks refresh, at most once every 5 minutes (views.py and constants.py). No notification, schedule or auto-stop was found in the experimentation docs. Pause exists only as an API call (not tagged for MCP).
- **What is still unsolved:** Nothing runs in the background: no alert when a test is collecting no data, stalled, past its planned duration or sample, or ready to decide. The agent adds the refresh schedule, 'too early' versus 'nothing arriving' logic, overrun prompts and a pause proposal. It must not present SRM detection itself as new.
- **What the agent does:** On a schedule (cron or GitHub Action) it requests a results refresh inside the 5-minute limit, reads results and exposures, and saves a timestamped copy. It compares them with the plan recorded at launch: days run, sample reached, exposures arriving, excluded identities, Flagsmith's own SRM p-value and guardrail directions. It stays quiet unless something needs a decision, then posts one message to chat with the evidence. A person approves any pause or completion; the agent never pauses unasked.
- **Plan limits:** Scheduled flags are paid but are not used here; the schedule lives in the agent's own cron or Actions workflow. Notifications to Slack or similar are the tool's own, not Flagsmith's. Request quota (50,000 a month on Free) should be checked against polling frequency.
- **How to show it:** Seed two running experiments with simulated traffic: one healthy, one where exposures stall after a day. A scripted clock runs the watcher: it stays silent on the healthy one and posts 'no exposures for 20 hours, event flush likely, propose pause' on the other. The human approves and the pause call is shown.
- **Crowding:** PostHog experiments scout skill (SRM, zombie experiments, exposure stalls, mid-run edits) and GrowthBook experiment-analyze skill (six data-quality checks first) and planned proactive monitoring are close prior art. Organisers' 'roll out the winner after approval' idea sits next to the end of this loop. Flagsmith staff will recognise a repeat of the SRM warning, so the pitch must name what the product already shows.
- **Flagsmith surfaces:**
  - API: `POST /api/v1/environments/{key}/experiments/{id}/results/refresh/ and .../exposures/refresh/` - force fresh numbers (202, 429 within 5 minutes) (checked)
  - MCP: `get_experiment_results, get_experiment_exposures, get_experiment` - read aggregates and status (checked)
  - API: `POST .../experiments/{id}/pause/` - pause after human approval (not an MCP tool) (checked)
- **Needs a live check:**
  - Whether Flagsmith's own SRM check fires for a skewed experiment on the current version (ideas/1 suspects a blind spot)
  - Real shape of the exposures timeseries and whether hourly buckets last beyond 72 hours
  - Whether the API key used can call pause on Free (key is organisation admin)
- **Reviewer confidence:** medium. Collected from 5 statements across 3 source slices; 3 first-hand evidence entries of 17.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/6476 - Open, user-filed: BigQuery jobs for single-region datasets return 0 rows with status succeeded, so experiments 'silently show no data' although exposures exist. 0 thumbs-up, 0 comments.
  - [first-hand] https://github.com/growthbook/growthbook/issues/2168 - User evaluating GrowthBook created a flag and started an experiment, saw no metric results, and did not know whether a data source was required. Closed after 2 days, 0 comments.
  - [first-hand] https://github.com/PostHog/posthog/issues/25727 - 'Multi-armed bandit experiments': 29 thumbs-up (the most-upvoted experiments issue), 9 comments, open since 2024-10; a commenter calls it a big gap against alternatives; a support ticket was added 2026-09.
  - [second-hand] https://github.com/PostHog/posthog/issues/101995 - Customer research asked directly for a way to shut an experiment down when a metric moves too much; nothing watches a running experiment's metrics today; open.

### F4. Diagnosing an uneven split or polluted exposure count is detective work - KEEP-RESCOPED

When the tool warns that the traffic split is off or users were exposed to several variants, finding the cause means slicing data by hand.

- **Verdict:** Passes once limited to what aggregate results, hourly exposure counts, event names and the agent's own snapshots can show; per-browser, per-country or per-SDK slicing fails test 4 because no endpoint returns raw events.
- **Narrowed to:** Diagnose only from aggregates, hourly exposure counts, event names, configuration history and the agent's own snapshots; no per-attribute slicing. Treat Flagsmith's SRM output as an input, not something to re-derive.
- **Real problem (moderate):** PostHog says most experiment-results tickets are configuration or exposure-collection problems and wrote diagnosis skills for them; GrowthBook has a Health tab and an exposure debugger; Fabijan et al. report SRM at several percent of experiments. Evidence is vendor-side and relayed support cases; there is no Flagsmith user voice.
- **Small-team fit (high):** A small team has no analyst to write diagnostic queries.
- **Track 02 fit (moderate):** Read-only work through the API with a clear output (ranked causes with evidence). Real use of Flagsmith but the diagnosis is partly rules over a handful of aggregates, so the headline must not oversell it.
- **What Flagsmith does today:** A sample-ratio warning (needs at least 100 identities) with four generic causes, and exclusion of identities seen in two variants with one excluded count (https://docs.flagsmith.com/experimentation/statistics and analyse-an-experiment). No dimension breakdown and no raw event read: the only event read returns distinct event names. The SRM check may compare against environment default weights rather than the experiment's split (ideas/1, unconfirmed).
- **What is still unsolved:** Naming the cause from available data: the hour the split diverged, a metric event name that never arrived or differs by case, a mid-run split change (from the agent's own snapshots), no-exposure arms, doubled events if sum and sum_squares are in the payload. Not possible: slice by platform, browser or country.
- **What the agent does:** Triggered when the watcher sees a warning or a person asks why. On its own it reads results, hourly exposures, excluded identities, the experiment's current rollout and variants, the warehouse event names and its saved snapshots of the start configuration. It tests each known cause against that data and ranks them with evidence, for example 'gap present from the first hour, not a ramp; event Checkout_Completed differs only by case'. A person confirms the cause and approves any pause or restart; the agent proposes a fix without applying it.
- **Plan limits:** Audit log history is not usable on Free, so the agent keeps its own snapshots of the configuration. No dimension data on any plan; the self-hosted Postgres or ClickHouse event table could be queried directly as a stretch.
- **How to show it:** Seed one experiment where 70 percent of exposures in one variant are dropped for a simulated mobile segment. The agent shows Flagsmith's warning (or its absence), then reports the split diverged in hour 1 and is steady, ruling out a ramp or mid-run edit, and ranks 'users lost before exposure is logged' first.
- **Crowding:** PostHog diagnosing-experiment-health and debugging-experiments skills cover zero exposures, SRM, multiple variants, identity faults and mid-run edits; GrowthBook analyze skill; Statsig health checks and an assistant that diagnoses stalled experiments (Nov 2026). Flagsmith's own docs list causes for missing exposures. Not a starter idea.
- **Flagsmith surfaces:**
  - MCP: `get_experiment_results, get_experiment_exposures, get_experiment` - aggregates, timeseries, excluded identities, config (checked)
  - API: `GET /api/v1/environments/{key}/warehouse-connections/{id}/events/` - event-name check (checked)
  - CLI: `flagsmith evaluate --identity` - confirm what a test identity is served (checked)
- **Needs a live check:**
  - Whether results payload exposes per-variant sum and sum_squares (needed for the doubled-event check)
  - Whether hourly exposure buckets exist beyond 72 hours
  - Whether SRM p-value is null for a normally created experiment
- **Reviewer confidence:** medium. Collected from 3 statements across 3 source slices; 7 first-hand evidence entries of 15.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/6386 - A contributor built a controlled reproduction to learn why a redirect experiment tripped the SRM check (observed about 10.9/46.7/42.4 against a 10/45/45 design, with roughly 36% more units than Mixpanel counted). Closed 
  - [first-hand] https://github.com/growthbook/growthbook/issues/1205 - User-filed request for a pre-exposure check to tell real effects from biased populations; closed 'Done' in September 2026. 2 comments.
  - [first-hand, unverified] https://linen.growthbook.io/t/26727346/we-re-at-a-loss-facing-multiple-exposure-warning-no-srm-acro - Community Slack archive thread whose title says the team is 'at a loss' over a multiple-exposure warning. Seen in search results only; the site returned 403/429.
  - [first-hand, unverified] https://linen.growthbook.io/t/16149773/i-am-running-my-first-test-in-production-and-am-starting-to- - Community Slack archive thread from someone running their first production test, returned by a search for SRM and multiple-exposure problems. Seen in search results only.

### F5. Changing or restarting a running experiment loses data or biases it - KEEP-RESCOPED

Editing variants, weights or targeting mid-run can quietly invalidate results, and there is no record of what changed. Starting again cleanly after a broken setup, or re-running a past experiment, means rebuilding it by hand.

- **Verdict:** Passes as a drift watchdog and follow-up preparer: Flagsmith locks the flag only in the dashboard (issue #8766 open), allows weight edits mid-run through the rollout call, keeps no change record usable on Free, and has no clone; narrowed from fixing a restart or fresh-assignment problem, which the platform cannot do.
- **Narrowed to:** A mid-run drift watchdog (snapshot, diff, report, propose pause) plus a follow-up preparer that clones a completed experiment's metrics into a new experiment on approval. It does not claim to enforce a lock, restart, or re-randomise users.
- **Real problem (moderate):** Four Flagsmith staff-written issues (#8766, #8656, #7913, #8597) describe mid-run edits that bias results, with an outside commenter asking to lock weights. GrowthBook has three direct users asking how to change a running experiment. No Flagsmith customer has complained (beta).
- **Small-team fit (medium):** A small team is likely to edit the same flag for another reason during a test and has no process to stop it.
- **Track 02 fit (moderate):** The watcher reads flag versions, experiment rollout and overrides through the API and writes only a report, with a human deciding to pause, restart or accept. The follow-up preparer reads a finished experiment and creates a new one on approval. Flagsmith is at the core; the output is a dated change timeline.
- **What Flagsmith does today:** Dashboard blocks edits to the flag while an experiment runs; the docs say the rollout may be edited with a validity warning (https://docs.flagsmith.com/experimentation/run-an-experiment). Issue #8766 (open) says only the dashboard enforces the lock and the API accepts new multivariate options on a flag in a live experiment; a commenter asks to lock allocation weights too (https://github.com/Flagsmith/flagsmith/issues/8766). The rollout PATCH is a deliberate mutating call that accepts variant weights; only the audience is blocked once serving (views.py rollout action). One active experiment per flag via a database constraint that excludes completed ones. Experiment edits do write audit log entries in code, but audit history appears empty on Free. No clone or restart: completed is terminal (VALID_STATUS_TRANSITIONS) and there is no duplicate endpoint.
- **What is still unsolved:** No record on the results page that setup changed mid-run, no alert, and no guided safe path. For a rerun the team rebuilds the experiment by hand and cannot tell whether the old flag assignment carries over. Risk: Flagsmith may close #8766 with an API lock and a staff judge may notice; the watchdog part would remain useful for overrides priority and weight edits only if those stay open.
- **What the agent does:** When an experiment starts it saves a snapshot: variants and keys, weights, rollout percentage, audience, and the flag's identity and segment overrides with their priority. On a schedule it re-reads and diffs, and flags any change that alters assignment (new option, weights, rollout, an override ahead of the experiment) with the time of the change and a note attached to the readout. It decides nothing alone: a person chooses to pause, accept, or complete and start a follow-up. For a follow-up it reads the completed experiment and drafts a replacement with the same metrics and a new hypothesis, then creates it on approval.
- **Plan limits:** Audit log history is not available on Free, so the agent keeps its own snapshots. Environment webhooks availability on Free unconfirmed. Experiment audit entries exist in code but cannot be relied on.
- **How to show it:** Start an experiment, then through the API add a variant and change 50/50 to 80/20 on the flag. The watcher posts the diff with timestamps and 'assignment changed at 14:02, results before and after are not comparable', and proposes pausing. Then complete the experiment and have the agent draft the follow-up experiment.
- **Crowding:** PostHog's scout watches for mid-run flag edits and lifecycle drift; GrowthBook uses phases with re-randomisation; Statsig locks setup once running. Issue #8766 means Flagsmith may fix the API side itself, and Flagsmith staff wrote the issues so they know it. Not a starter idea.
- **Flagsmith surfaces:**
  - API: `GET /api/v1/environments/{key}/experiments/{id}/ and PATCH .../rollout/` - read config; detect rollout and weight edits (read only for the watcher) (checked)
  - MCP: `list_feature_multivariate_options, get_experiment, create_experiment` - variant snapshot, create the follow-up in created state (checked)
  - webhook: `environment webhook FLAG_UPDATED with old and new state` - optional event-driven drift detection instead of polling (NOT checked)
- **Needs a live check:**
  - Whether the API still accepts a new multivariate option on a flag in a running experiment today
  - Whether the rollout PATCH is accepted while running and whether it changes the hash salt or re-buckets users
  - Whether the flag versions endpoint is usable on Free for the drift diff
  - Whether a new experiment on the same flag after completion serves fresh assignment
- **Reviewer confidence:** medium. Collected from 5 statements across 3 source slices; 5 first-hand evidence entries of 21.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/6730 - User-filed: moving 1% of traffic between two variants reshuffles users in all variants, 'causing difficult in analytics'. Closed; maintainer says keeping the phase is deliberately hard because it biases results. 3 commen
  - [first-hand] https://github.com/growthbook/growthbook/issues/5257 - Open, user-filed: wants to add, remove or modify variants at a new phase without duplicating, because duplication loses flag links and needs manual re-linking. 2 comments.
  - [first-hand] https://github.com/growthbook/growthbook/issues/711 - User new to A/B testing asks the recommended way to test a second variant after the first lost: new flag, new phase or edit in place. Closed with two maintainer answers.
  - [first-hand] https://github.com/growthbook/growthbook/issues/2715 - Open, user-filed: duplicating an experiment drops flags and attribute targeting; the user calls redoing it by hand very time-consuming. 3 thumbs-up, 5 comments; a 2025 comment says targeting now copies but flags still do

### F6. Turning results into a decision and a record is manual - KEEP

A results page has to be read by someone without statistics training, turned into ship, iterate or stop, and written up. Significance is misread or called early, the decision record is skipped, and ending the experiment has side effects on live users that are not obvious.

- **Verdict:** Passes all five tests: Flagsmith ships Winning/Losing labels, a rollout banner and, since v2.295.0, a rollout choice at completion, but has no written readout, no stopping rule and no place for a decision record, so the gated close-out and brief remain open.
- **Real problem (strong):** GrowthBook threads show six requests about the stop record, two from direct users; four first-hand Hacker News accounts of misread significance and stopping at the first green reading; PostHog shipped a confirmation requirement because ship-the-winner silently overrides targeting. Nothing from a Flagsmith user (beta).
- **Small-team fit (high):** The person ending a test at a small company is often not the engineer who wired the flag, and the knowledge leaves with whoever ran the test.
- **Track 02 fit (strong):** This is the organisers' 'roll out the winning variant after human approval', done with a health gate and a record. Flagsmith provides results, exposures and the complete call; the human approves the exact request; the output is a decision brief committed to the repo.
- **What Flagsmith does today:** Winning above 95 percent, Losing below 5, banner at 95 percent, interval and win probability (https://docs.flagsmith.com/experimentation/statistics and analyse-an-experiment). Release v2.295.0 (23 Nov 2026) added choosing the rollout when completing an experiment, and the API complete call already takes rollout_decision of control, variant or disable (https://github.com/Flagsmith/flagsmith/releases/tag/v2.295.0 and views.py). Completing is irreversible, has no approval step and is not an MCP tool. There is no draft-time check beyond the dashboard. The experiment record holds only a name and a hypothesis (models.py); update_experiment edits just those. No notes, description or comment field, and none found for decision reasons.
- **What is still unsolved:** No written readout, no stopping rule, no gate that refuses a rollout when health checks fail or the planned sample is not reached, no plain statement of what each audience will be served, and no durable decision record. The rollout choice itself is no longer a gap; do not present it as one.
- **What the agent does:** Triggered by a person asking 'can we call it?' or by the watcher seeing the plan reached. On its own it refreshes and reads results, checks health signals and the plan (minimum days, sample, guardrails, no mid-run change), and writes a plain-language brief with one of four fixed verdicts: ship a variant, keep control, keep running, do not trust. It never recomputes Flagsmith's lift or win probability. For ship or keep control it shows the exact complete request and what each audience will be served afterwards, and waits for an explicit approval such as merging a pull request that contains the brief. After approval it re-reads the experiment, aborts if anything changed, calls complete, checks with an evaluate, and stores the response next to the brief.
- **Plan limits:** Change requests and audit logs are paid, so the approval gate and decision record live in the tool (pull request or typed confirmation) and its own store. No notes field exists on any plan.
- **How to show it:** Two seeded experiments past their plan: one clean (brief shows seven passes, caveats on what the interval does not prove, exact complete request, merge approves, flag then serves the variant) and one with a 56/44 split under a 'Winning' label, where the tool refuses to offer a rollout and proposes a pause.
- **Crowding:** Most direct overlap with the organisers' 'roll out the winning variant after human approval' starter idea, which many of the roughly 5,800 registrants will build, and with 'AI summary of results' entries. Prior art: GrowthBook experiment-stop and decision framework with minimum run time (paid), Statsig AI summaries with a ship recommendation, PostHog experiment-ship-variant with a required confirmation, GrowthBook v5.1 Saved Learnings. Issue #9006 is an unrelated Ruphex proposal for verified agent experiments with human approval, so it is another entrant in this space. Differentiation is the health gate and refusal, not the rollout.
- **Flagsmith surfaces:**
  - API: `POST /api/v1/environments/{key}/experiments/{id}/complete/ with rollout_decision and rollout_variant` - the gated completion (checked)
  - MCP: `get_experiment_results, get_experiment_exposures, get_experiment, update_experiment` - read evidence, optionally copy verdict into hypothesis (checked)
  - CLI: `flagsmith evaluate --identity` - confirm what is served after completion (checked)
  - GitHub integration: `pull request approval as the gate; record in experiments/<id>/decision.md` - durable decision record without a notes field (NOT checked)
- **Needs a live check:**
  - Whether complete with a variant on the live version sets the flag for everyone and unlocks it
  - What the v2.295.0 rollout choice does for segment and identity overrides (S4-05 side effects)
  - Whether the hypothesis field is editable after completion
- **Reviewer confidence:** high. Collected from 5 statements across 4 source slices; 8 first-hand evidence entries of 24.
- **Evidence (first-hand first):**
  - [first-hand] https://news.ycombinator.com/item?id=41213036 - Has repeatedly seen non-significant gaps called 'directional' winners and tests shipped at the first significant reading; wants ties acknowledged and settled by stated tie-breakers (Ask HN, 207 points, 55 comments). (HN 
  - [first-hand] https://news.ycombinator.com/item?id=41211123 - Many people get the statistics wrong; small samples cannot be rescued afterwards, so the commenter prefers strict rules against over-reading. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=28092184 - Maintainer of a small open-source A/B tool: the statistical analysis was always the hardest part, so the team pays for a separate analysis toolkit. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=41209103 - Built a user-splitting tool at a large gaming company and a year later found business staff brute-forcing configurations to get the result they wanted. (HN Algolia API, read twice.)

### F7. Experiment results and lessons do not reach people outside the tool - KEEP-RESCOPED

Stakeholders see results only when someone reports them by hand. There is no overview of what ran, what won and what was learned, and automation cannot write findings back onto the experiment.

- **Verdict:** As a stand-alone digest it is thin on test 3 (a read-and-post script where Flagsmith does little and Slack or email does the sharing); it passes only as the output stage of the decision brief and a learnings log committed to the repo.
- **Narrowed to:** Fold into F6: the close-out brief writes a one-line learnings entry to the repo and a weekly digest reads the same log and running experiments. Drop the standalone 'experiment programme dashboard' and the write-back-to-the-experiment-comment variant (S3-19), which no Flagsmith endpoint supports.
- **Real problem (weak):** GrowthBook has two first-hand voices four and two years old (a CEO without time to browse), a Slack app beta and unshipped digests, and PostHog staff want proactive summaries. Nothing from Flagsmith users; teams with few experiments have little to digest.
- **Small-team fit (medium):** The CEO-wants-a-summary case fits a small company, but with one or two experiments a week a digest adds little; a learnings log pays off only after about a dozen tests.
- **Track 02 fit (weak):** Reads experiments and results through the API and writes to chat or a file; no approval is needed for a read-only digest, so the 'human approves' part is thin on its own. Fit improves when the digest is the end of the F6 brief flow and the learnings entry is confirmed by the person who ran the test.
- **What Flagsmith does today:** None found. The create, run and analyse docs pages mention no digest, sharing with non-users or notifications; a list-experiments endpoint exists per environment and MCP can list and search experiments by name. The experiment record has name and hypothesis only, with no comment, note or learnings field (models.py), and no comment endpoint. Whether Flagsmith's Slack integration carries experiment events was not checked.
- **What is still unsolved:** No readable summary for people without an account, no overview of what ran and won, and nowhere on the experiment to attach agent output. The agent's briefs have to live in a repo, pull request or linked issue instead.
- **What the agent does:** After each completion, the F6 brief also yields one structured learnings entry (hypothesis, outcome, effect, decision, link to the brief) appended to a file in the repo, which the person who ran the test confirms. Weekly, a scheduled job lists running and recently completed experiments, refreshes results and posts a short digest to a chat webhook with day count, health and Flagsmith's own win probability. It can answer 'what have we tried on checkout?' from the log. The only approval is the confirmation of the learnings entry.
- **Plan limits:** None found for reading. Notifications are the tool's own, because no Flagsmith notification for experiments was found. Free has one seat, so people without an account get the digest in chat or repo, not in Flagsmith.
- **How to show it:** Seed six finished and two running experiments, run the weekly job to post the digest in a chat channel, and ask 'what have we tried on checkout?' to answer from the log with links to past briefs.
- **Crowding:** GrowthBook Slack app, shareable reports, Saved Learnings with an agent (v5.1) and a learnings skill; Statsig AI summaries, Jira results and experiment search; PostHog AI summary. 'AI summary of results' will be a common entrant idea. Low risk of Flagsmith already shipping since nothing was found, but it is also not where staff will look for depth.
- **Flagsmith surfaces:**
  - MCP: `list experiments, get_experiment_results` - read all experiments and their results for the digest (checked)
  - GitHub integration: `commit the learnings file; open a linked issue or PR on the flag` - durable place for the record, since no comment field exists (NOT checked)
- **Needs a live check:**
  - Whether Flagsmith's Slack integration or webhooks carry any experiment event
  - Whether the experiments list endpoint exposes ended_at, rollout_decision and a results summary for completed ones
  - Whether a flag can have a linked GitHub issue or PR on Free through the GitHub integration
- **Reviewer confidence:** medium. Collected from 6 statements across 4 source slices; 7 first-hand evidence entries of 26.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/307 - Open since April 2022, 5 comments: one user says reviewers without accounts need a daily or weekly report; another says their CEO lacks time to browse the platform but wants to stay in touch. A maintainer said in 2026-09
  - [first-hand] https://github.com/growthbook/growthbook/issues/2302 - Open, user-filed: wants an overview of selected or running experiments to show on a monitor near the coffee machine. 1 comment.
  - [first-hand] https://github.com/growthbook/growthbook/issues/607 - Open, user-filed: the management dashboard is so basic they leave the tool to count experiments; wants finished experiments, time filters and project filters. 3 comments.
  - [first-hand] https://github.com/growthbook/growthbook/issues/1109 - User-filed: export the experiment list (name, project, owner, dates, conclusion) to CSV for analytics. Closed with REST API workarounds.

### F9. Experiment metrics break silently, are rebuilt each time, or cannot be expressed - KEEP-RESCOPED

Metric definitions break when underlying data changes, the same metrics are re-created for every experiment, and some metrics a team cares about cannot be defined.

- **Verdict:** Silent-metric-failure and rebuilt-every-time are real and Flagsmith leaves a remainder (per-environment metrics, no creation-time check that the event exists), but the SQL and exotic-metric halves do not apply to Flagsmith.
- **Narrowed to:** Metrics-as-code plus an event-name existence and drift check across environments for Flagsmith metrics. Drop the SQL-column and custom-aggregation halves.
- **Real problem (moderate):** Evidence is GrowthBook and PostHog issues (S3-09 five entries, one direct user; S4-38 and S4-39 mostly support tickets). Nothing first-hand from Flagsmith users; Flagsmith's own docs list the event-name silent failures.
- **Small-team fit (medium):** A small team with no analyst mistypes an event name; rebuilding the same metrics per environment and experiment is a minor annoyance.
- **Track 02 fit (moderate):** A guard plus sync tool through API: reads metrics, warehouse event names, experiments; writes metrics. Flagsmith is the core; human approves metric creation/changes via a diff or PR. Overlaps heavily with the referee's pre-flight check P3.
- **What Flagsmith does today:** Metrics are objects (GET/POST /experiment-metrics/, MCP list_metrics, get_metric, create); aggregation count/sum/mean/occurrence; definition is untyped JSON, official prompt sends {version:1,event:name}; metrics are defined per environment, and an experiment attaches several with expected_direction (research/ideas/1; https://api.flagsmith.com/api/v1/swagger.yaml). Event name matching is exact and case-sensitive and a mismatch is silently ignored (https://docs.flagsmith.com/experimentation/run-an-experiment). The distinct event-names endpoint exists on warehouse-connections but is not an MCP tool.
- **What is still unsolved:** No creation-time validation that a metric's event has ever arrived; no way to see a mistyped name before data is empty; per-environment metrics must be re-created for staging and production; no metrics-as-code. Median/percentile/session-duration metrics are not supported (only four aggregations) and cannot be fixed by a tool.
- **What the agent does:** Triggered on merge of a metrics.yaml file in the repo, or before an experiment starts. It reads the live metrics per environment and the distinct event names from the warehouse connection, then reports drift (missing metric in production, event name never seen, near-miss by case or edit distance). It proposes create/update calls for metrics and attaching the standard goal and guardrail set to a new experiment. Creating or changing a metric waits for human approval (PR review). The human reads a diff table of file versus live definitions with each issue named.
- **Plan limits:** Event-name list works on managed warehouse only if supported (400 for some warehouse types); managed warehouse on Free unconfirmed. Experimentation works on open-source self-hosted with Flagsmith database storage.
- **How to show it:** Seed two environments; the production one lacks the standard metric and the app sends 'Checkout_Completed' while the metric listens for 'checkout_completed'. Run the tool: it flags both, proposes the fix, the human approves, metrics get created and the experiment shows data.
- **Crowding:** GrowthBook v5.2 previews and verifies a metric before save; PostHog rejects a metric whose event was never ingested and ships shared metrics and a setup-context MCP tool; Statsig checks after launch. Referee idea overlaps (check P3).
- **Flagsmith surfaces:**
  - API: `GET /api/v1/environments/{key}/experiment-metrics/` - read and diff metric definitions (checked)
  - API: `GET .../warehouse-connections/{id}/events/` - list distinct event names (checked)
  - MCP: `list_metrics, get_metric, create_experiment` - read metrics, attach to experiments (checked)
  - API: `POST .../experiment-metrics/` - create or update metrics from file (checked)
- **Needs a live check:**
  - Does the events endpoint work on the managed warehouse on Free
  - What the metric create API validates today
  - Whether metrics can be shared across environments
- **Reviewer confidence:** medium. Collected from 4 statements across 2 source slices; 3 first-hand evidence entries of 17.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/4225 - Open, user-filed: an activation metric's user filter was ignored, which the user says 'has broken all analysis'. 6 comments.
  - [first-hand] https://github.com/PostHog/posthog/issues/21331 - Session duration as an experiment goal, from a forum question; 4 thumbs-up; an outside user asks for any workaround; open.
  - [first-hand] https://github.com/growthbook/growthbook/issues/585 - Open, maintainer-filed: one-off metrics add noise to the list; a user replies they track many feature-level metrics and end up archiving them after each experiment. 2 comments.
  - [second-hand] https://github.com/growthbook/growthbook/issues/6096 - Open, support-staff-filed: 'We frequently see' required columns such as timestamp given the wrong type, which makes all related queries fail and is hard to trace. 1 comment.

### F11. A first experiment stalls on wiring and on the flag-versus-experiment model - KEEP-RESCOPED

A team trying its first A/B test gets stuck connecting data, assigning users and understanding how a flag relates to an experiment.

- **Verdict:** Flagsmith's official coding-agent prompt already solves greenfield first-experiment setup, so only the conversion of an existing boolean flag and verifying the wiring remain.
- **Narrowed to:** Existing-boolean-flag-to-experiment conversion plus pre-launch wiring verification. Do not rebuild greenfield setup.
- **Real problem (moderate):** S3-10 is strong but about GrowthBook (vendor release notes, two direct users). For Flagsmith the flag-versus-experiment trap is stated in the docs and by the vendor; first-hand Flagsmith reports are absent because the product is in beta.
- **Small-team fit (high):** A startup's first experiment is set up by someone who has never run one.
- **Track 02 fit (moderate):** Strong Flagsmith involvement and a clear human gate (PR plus start approval), but it sits directly on Flagsmith's own prompt and the organisers' 'feature request to flagged rollout' starter idea.
- **What Flagsmith does today:** The prompt at https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent asks what to test and the success event, checks SDK and user identity, installs and logs in the CLI, stops if the environment has no warehouse, creates a keyed multivariate flag via flagsmith feature create / variant add, creates metric and experiment via REST (50/50 default, not started), shows code changes and waits for confirmation, adds SDK, exposure and tracking code, starts the experiment, checks status is running, and can run a simulated-traffic script, refresh and read results. It avoids the MCP server. It does not list existing experiments, does not convert an existing flag, does not ask for a hypothesis, and does not cover completing or interpreting.
- **What is still unsolved:** Converting an existing boolean flag (and its call sites) to a keyed multivariate experiment; verifying each link (warehouse live, event name matches, identity joins) before launch rather than simulating into the live experiment; self-hosted SDK pointed at Cloud.
- **What the agent does:** Triggered by naming an existing boolean flag. It reads the flag and its code references, adds keyed control and variant options, and rewrites call sites to read the variant as a PR. It creates the metric and a not-started experiment, then runs pre-flight checks in a scratch environment: warehouse connected, event name present, scripted users produce an exposure and a conversion. The human approves the PR and the start call. The human reads a short pre-flight report.
- **Plan limits:** Managed warehouse on Free unconfirmed; the event-ingest path answers only with Flagsmith-database storage (self-hosted); Code References need the Flagsmith/ci GitHub Action.
- **How to show it:** Seed a project with a boolean flag used in a sample app; run the tool; show the PR converting it, the pre-flight report catching a mistyped event, then the approved start and scripted traffic.
- **Crowding:** Flagsmith's own prompt; organisers' starter idea (feature request to flagged rollout); GrowthBook gb-setup skill; PostHog creation wizard and 'creating-experiments' skill, boolean-flag experiments planned; kcprabin/Flagsmith_Agent is a different (release-readiness) idea. Referee idea overlaps on pre-flight.
- **Flagsmith surfaces:**
  - CLI: `flagsmith feature get / variant add` - convert flag to multivariate (checked)
  - API: `POST /experiments/, /experiment-metrics/, GET /warehouse-connections/` - create and verify (checked)
  - MCP: `list_feature_multivariate_options, get code references` - read flag state and call sites (checked)
  - API: `POST /api/v1/events/` - scripted pre-flight events (self-hosted only) (checked)
- **Needs a live check:**
  - Can a boolean flag gain multivariate options in place
  - Whether the managed warehouse can be enabled on Free
  - Exact fields of the code-references response
- **Reviewer confidence:** medium. Collected from 3 statements across 3 source slices; 7 first-hand evidence entries of 13.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/2168 - First-time user ran an experiment with no data source connected and could not tell whether one was required.
  - [first-hand] https://github.com/growthbook/growthbook-mcp/issues/58 - Open, user-filed: the MCP create_feature_flag tool fails with a 'no data source or assignment query' error in an org that uses GrowthBook only for flags. 1 thumbs-up, 0 comments.
  - [first-hand] https://github.com/PostHog/posthog/issues/16497 - An outside commenter (2024-08): the team sometimes creates the flag first and wants to create an experiment from an existing flag.
  - [first-hand] https://github.com/orgs/flipt-io/discussions/1533 - Asks whether A/B testing is planned; maintainer says variants and distributions can be used to build it.

### F12. Agents cannot run the experiment lifecycle, and report stale numbers - KEEP-RESCOPED

An agent can create an experiment but cannot start, pause, complete or refresh it, and when it reads results it may return figures that are out of date or truncated without saying so.

- **Verdict:** Lifecycle calls (start, pause, complete, rollout, refresh) exist in the API but not the MCP server, and the official prompt stops after start; a guarded lifecycle and an as_of-aware readout remain, but the stale-cache and oversize-payload halves are PostHog problems.
- **Narrowed to:** A guarded lifecycle wrapper (start, pause, complete, rollout with approval) plus an as_of-aware, size-reduced readout for Flagsmith. Not a recompute of Flagsmith's stats.
- **Real problem (moderate):** The MCP gap is verifiable fact (spec tags: no start/pause/complete tools); user reports are on GrowthBook and PostHog. S4-18 and S7-27 are PostHog-specific; nothing observed on Flagsmith.
- **Small-team fit (high):** Agent-driven setup is how a team with no specialist starts, and completing an experiment is one irreversible call.
- **Track 02 fit (strong):** Exactly the track brief and the organisers' starter idea 'roll out the winning variant after human approval'; Flagsmith API is the whole core.
- **What Flagsmith does today:** API endpoints start/, pause/, complete/ (body rollout_decision control|variant|disable, rollout_variant), rollout/, results/refresh/, exposures/refresh/ exist; none is an MCP tool; CLI reaches them only through the generic flagsmith api (research/ideas/1; https://api.flagsmith.com/api/v1/swagger.yaml). The prompt https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent starts the experiment and reads results but gives no stop, complete, rollout or interpretation guidance. Results responses include as_of, last_error_at, refresh_requested_at, is_final (from source, not in the spec); refresh is limited to once per 5 minutes. Payload holds per-variant aggregates, not per-user rows, so the oversize problem is unlikely. Change requests are paid-only so completion has no built-in approval on Free.
- **What is still unsolved:** A single tool that refreshes, waits out the limit, shows as_of, refuses null or old results, re-reads state before completing, and puts a human approval before complete (rollout decision). Winner rollout after approval. The payload keys and as_of presence need a live check.
- **What the agent does:** On request or on a schedule it lists running experiments, refreshes results (respecting the 5-minute limit), and reduces the payload to per-variant counts, lift, interval, chance to win and health flags with an as-of line. It may pause on its own for a health failure, when it proposes first. Starting and completing need a person's approval; it re-reads status, shows the intended rollout_decision and writes a brief. The human reads the brief and approves or declines.
- **Plan limits:** Experimentation beta; Cloud Free quota 100,000 users in experiments; change requests and audit log are paid, so the tool keeps its own approval and snapshot history.
- **How to show it:** Seed a running experiment fed by scripted traffic; ask the agent for a readout (it refreshes, shows as_of), then drive it to a winner, show the approval brief, approve, and confirm the flag now serves the variant via flagsmith evaluate.
- **Crowding:** The organisers' starter idea (roll out winner after approval); the earlier 'experiment referee' deep dive and Flagsmith issue #9006 (experiment verification); PostHog MCP launches/stops with no described approval, adds experiment-stats; GrowthBook experiment-analyze, experiment-stop, decision framework; LaunchDarkly guarded rollouts; Statsig AI summaries. kcprabin/Flagsmith_Agent adjacent.
- **Flagsmith surfaces:**
  - API: `POST .../experiments/{id}/results/refresh/` - refresh results (checked)
  - API: `GET .../experiments/{id}/results/` - read payload with as_of (checked)
  - API: `POST .../experiments/{id}/start|pause|complete/` - guarded lifecycle (checked)
  - API: `GET .../experiments/ (list_experiments)` - list running experiments (checked)
  - CLI: `flagsmith api <path> --input -` - reach calls absent from MCP (checked)
  - MCP: `get_experiment_results, get_experiment_exposures` - read (checked)
- **Needs a live check:**
  - Whether as_of is present in the live results response
  - Whether start accepts an empty body
  - What complete does to flag state
  - Payload size and keys
- **Reviewer confidence:** high. Collected from 4 statements across 3 source slices; 7 first-hand evidence entries of 17.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/PostHog/mcp/issues/84 - Request to create and update experiments and read results through the MCP; a commenter wants prompt-to-split-test. Open, 1 reaction, 2 comments.
  - [first-hand] https://github.com/growthbook/growthbook-mcp/issues/58 - Open, user-filed: create_feature_flag fails in an org with no data source. 1 thumbs-up.
  - [first-hand] https://github.com/growthbook/growthbook-mcp/issues/75 - Open, user-filed: get_metrics returns only name and link, not the fact table or SQL needed for analysis. 1 thumbs-up.
  - [first-hand] https://github.com/growthbook/growthbook/issues/6287 - Open, user-filed: the documented MCP install commands for Claude Code did not work; staff reproduced it. 2 comments.

## T4. Removal-impact check and flag cleanup

### A1. Nobody is told when a flag is stale or ready to remove - KEEP-RESCOPED

A team finishes a rollout and the flag stays. The platform may mark it stale, but no owner is notified, no ticket is created, and building the list of cleanup candidates takes ad-hoc queries. Cleanup happens as an occasional manual sweep, or never.

- **Verdict:** Flagsmith tags stale flags (paid only) and notifies nobody; the gap is real, but it only passes test 4 if the tool computes staleness itself from evaluation data and code references instead of the paid Stale tag.
- **Narrowed to:** A scheduled removal-candidate digest that does not depend on the paid Stale tag: staleness from evaluation data plus code references plus per-environment state, with the owner named and one-click snooze / mark permanent / open ticket. Build it as the front end of the A2/A4 verdict, not as a separate notifier.
- **Real problem (strong):** Same request on four vendors' trackers (GrowthBook #2051, 7 thumbs-up; Unleash #3898; Flipt discussion 3042, 7 upvotes; PostHog #32163). Flagsmith-specific first-hand evidence is one open Jira-automation request (flagsmith-jira-integration #37, open, 0 comments) plus staff admissions that the tag is crude (#8705). Most voices are not Flagsmith users.
- **Small-team fit (medium):** Small teams have few flags and often shrug at debt, but a weekly digest that costs nothing to receive suits a team with nobody whose job is hygiene.
- **Track 02 fit (moderate):** Flagsmith does real work as the source of flags, owners, per-environment state, evaluation counts and code references; delivery (chat, Jira, GitHub) is outside Flagsmith. A scheduled digest is the weakest-looking agent shape unless it carries judgement (which flags are really removable) - which is the A2/A4 verdict logic.
- **What Flagsmith does today:** Stale tag after N days (default 30) with no change in any environment; Scale-up and Enterprise only and needs feature versioning (https://docs.flagsmith.com/managing-flags/stale-flags). Lifecycle tab with New/Live/Permanent/Stale/To Monitor/To Remove, docs PR #9098 still open as of today (https://github.com/Flagsmith/flagsmith/pull/9098). An endpoint opens a GitHub cleanup issue but needs a server-side token. Source search of api/features/tasks.py shows webhooks only for FLAG_UPDATED/FLAG_DELETED; no notification when a flag becomes stale was found.
- **What is still unsolved:** Push to a person: nobody is told, no owner assigned, no digest. On Free the Stale tag and the three stages that depend on it do not exist, so the candidate list itself has to be computed by the tool.
- **What the agent does:** On a schedule (or on a FLAG_UPDATED webhook that takes a flag to 100 percent) the agent lists features, computes its own staleness from last-modified date, per-environment state, evaluation counts and code references, and checks that the data is trustworthy. It posts a short digest per owner with the evidence and the reason each flag is or is not a candidate. Opening a ticket or issue for an owner is the only autonomous write; snooze, mark permanent (a tag write) or archive are one-click human approvals. The human reads the digest and the ticket body.
- **Plan limits:** Stale tag, To Monitor and To Remove stages are paid; whether the Lifecycle tab or lifecycle_stage returns anything but new/live/permanent on Free is unconfirmed. Design computes staleness itself. Audit log is empty on Free, so last-change must come from last_modified_in_any_environment or the tool's own snapshots.
- **How to show it:** Seed a project with 12 flags in varied states (rolled out, kill switch, abandoned, in-use), a sample repo with some references, and scripted SDK traffic with analytics on for some flags. Run the tool; show the digest, the kill switch excluded, and a ticket opened for one flag.
- **Crowding:** Directly overlaps the organisers' starter idea (agent that removes stale flags). Prior art: Unleash stale events/Slack, Reflag Slack reminders, PostHog and GrowthBook skills. kcprabin/Flagsmith_Agent is a release-readiness agent, adjacent.
- **Flagsmith surfaces:**
  - MCP: `list_project_features` - flags with owners, tags, environment state, lifecycle_stage, code_references_counts (checked)
  - MCP: `get_feature_evaluation_data` - per-day evaluation counts per environment (checked)
  - MCP: `get_feature_code_references` - where the flag is read (checked)
  - API: `POST /api/v1/projects/{project_pk}/features/{id}/add-owners/` - assign an owner to ownerless flags after approval (checked)
  - webhook: `Environment webhook FLAG_UPDATED` - trigger when a flag reaches 100 percent (checked)
- **Needs a live check:**
  - Does lifecycle_stage or the Lifecycle tab return anything useful on Free?
  - Is last_modified_in_any_environment populated without versioning?
  - Evaluation-data retention and delay on Free.
- **Reviewer confidence:** medium. Collected from 8 statements across 6 source slices; 30 first-hand evidence entries of 47.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/orgs/Unleash/discussions/2878 - In the 'what to build in 2023' thread (5 upvotes, 8 comments) the most-upvoted user comment (6 upvotes) asks for Slack events when a flag is marked potentially stale.
  - [first-hand] https://github.com/Unleash/unleash/issues/3898 - 1 thumbs-up, 4 comments. Stale webhooks fired only on user action; author wants an event when a flag becomes potentially stale so they know to remove it. Prioritised and closed 2023-08.
  - [first-hand] https://github.com/orgs/flipt-io/discussions/3042 - 7 upvotes, the most on any Flipt idea. Asks for Jira tickets to be created and assigned automatically for flag cleanup to cut tech debt.
  - [first-hand] https://github.com/flipt-io/flipt/issues/3498 - Jira integration request, 1 thumbs-up, 4 comments; closed as not planned 2025-09.

### A2. Removing a finished flag from the code and the platform stops at a report - KEEP-RESCOPED

Even when a stale flag is identified, someone still has to remove the code path, open the pull request and retire the flag. Tools stop at a list or an issue.

- **Verdict:** Plain 'find stale flags and open a removal PR' is a starter idea Flagsmith is itself moving toward (test 2 and crowding); the version that passes is the removal-impact check that decides the surviving branch and hold-on-delete from Flagsmith data.
- **Narrowed to:** Removal-impact check first (what each read site does now and after deletion, surviving value from Flagsmith, three-state verdict, delete hold), PR second. Not a generic stale-flag PR bot.
- **Real problem (strong):** Cleanup stopping at a report is evidenced by GrowthBook #2051, PostHog #101996 (staff), DevCycle's top-voted request (22 votes), and first-hand accounts of deleting a flag that turned a feature on (dev.to). No Flagsmith-user complaint about unsafe deletion was found (earlier deep dive); the Flagsmith-specific case is built from source code.
- **Small-team fit (medium):** Cleanup is a chore at any size, but the loudest evidence is from DoorDash/Uber scale; one small-team incident (deleted off flag with true fallback).
- **Track 02 fit (strong):** Strong: the verdict needs about five Flagsmith reads (state per environment, overrides, evaluations, references, tags/dependencies/experiments) and the surviving value comes only from Flagsmith. Writes (tag permanent, archive, link PR) go through the API/MCP; human approves PR merge, archive and delete.
- **What Flagsmith does today:** Lifecycle stages up to To Remove (paid, depends on Stale tag) per https://github.com/Flagsmith/flagsmith/pull/9098; Code References via GitHub Action (GitHub only, regex); POST /organisations/{id}/github/create-cleanup-issue/ writes an issue listing file/line permalinks and tells the reader to delete the check so the code path is no longer guarded, without saying which branch survives (source read in research/ideas/3-removal-readiness.md; body text from api/integrations/github/constants.py). Flagsmith's blog calls an LLM-written removal PR a possible next step.
- **What is still unsolved:** No removal PR; no check of which branch survives; no fallback-versus-served comparison; 'not evaluated' is read as 'no use' even when analytics are off; nothing on Free.
- **What the agent does:** Triggered on demand for a flag, on a digest from A1, or when an experiment completes. It reads the flag's state in every environment, overrides, evaluations, dependencies and code references, searches the repo itself for read sites and their fallbacks, and applies code-defined verdict rules (blocked / caution / safe). For safe flags it opens a PR that keeps the value Flagsmith serves; for others it prints the reason. A person merges, then confirms archive; delete is never done by the agent, it prints the command. The human reads one report per flag plus the PR.
- **Plan limits:** Stale tag stages are paid; design computes staleness from evaluations. Free API key is full admin so the tool must self-limit. Evaluation data needs SDK analytics on (off by default) and, self-hosted, an analytics store. DELETE refuses only for dependencies and segment conditions, not code references or recent evaluations.
- **How to show it:** Seed two flags: one off in production with a true fallback in code, one on everywhere; naive removal would switch the first on. Show the tool refusing/holding the first, opening a PR for the second, and the hold on delete until evaluations stop.
- **Crowding:** Starter idea 'agent that opens PRs to remove stale flags' will be submitted many times. LaunchDarkly Vega/removal-readiness, PostHog skill, Reflag, Statsig, GrowthBook. Flagsmith's own Lifecycle feature and a community clawhub skill naming Flagsmith.
- **Flagsmith surfaces:**
  - MCP: `list_project_features / get_feature_evaluation_data / get_feature_code_references / list_feature_segments` - readiness inputs (checked)
  - MCP: `update_feature` - tag permanent or archive after approval (checked)
  - API: `POST /api/v1/projects/{project_pk}/features/{feature_pk}/feature-external-resources/` - link the PR to the flag (NOT checked)
  - CLI: `flagsmith feature list --include-archived; flagsmith api <path>` - reads and gaps the MCP lacks (checked)
- **Needs a live check:**
  - Scanner blind spots (getValue, useFlags([...]), constants) on a seeded repo.
  - update_feature PUT semantics and archive reversibility on Free.
  - Whether API refuses delete of permanent-tagged flag.
  - Feature-external-resources without GitHub App.
- **Reviewer confidence:** medium. Collected from 2 statements across 2 source slices; 5 first-hand evidence entries of 14.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/growthbook/growthbook/issues/2051 - Asks for a notification when a feature goes stale, because the dashboard label depends on remembering to check; a commenter wants to automate cleanup tickets in Jira; an enterprise customer asked for a webhook in Nov 202
  - [first-hand] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Stale Feature Reminders' 22 votes (highest on the board; completed Apr 2025), 'Customizable Feature Flag Lifecycle 
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/85 - MCP clients could not find flags marked ready for code removal because the fields were not returned; closed.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/80 - User runs flag cleanup through MCP and needs to know whether a flag is still referenced in code before archiving; open.

### A3. Code-reference scans miss flags behind wrappers, constants and generated names - KEEP-RESCOPED

An engineer asks where a flag is used and gets an incomplete answer, because the scanner only matches literal keys in certain call patterns, is slow or noisy on large repositories, and works with GitHub only. A missed reference can produce a false 'safe to remove'.

- **Verdict:** Scanner blind spots are real and confirmed by Flagsmith staff (Flagsmith/ci #9), but a standalone scanner is a code tool; it only passes test 3 as the reference-coverage input to the removal check.
- **Narrowed to:** Build the wrapper-aware reference resolver as the coverage layer of the removal-impact check (A2/A4), not as a standalone scanner, not GitLab templates, not performance work.
- **Real problem (strong):** Five first-hand issues on LaunchDarkly/DevCycle scanners (2019-2026) and Flagsmith staff issue Flagsmith/ci #9 (open): the scan is a regex and misses indirect references. No Flagsmith user report found; the performance members (S8-04) are all on competitors' tools and low reaction.
- **Small-team fit (medium):** Any team with a wrapper hits it, but it matters at cleanup time; the GitLab/Bitbucket members depend on VCS and have no Flagsmith demand evidence.
- **Track 02 fit (moderate):** The upload goes into Flagsmith and feeds lifecycle_stage and the dashboard, so Flagsmith is a real destination, but the work is mostly code analysis. An agent adds value by resolving indirection with a confidence level; a deterministic AST scanner would otherwise do.
- **What Flagsmith does today:** Code References: GitHub Action Flagsmith/ci regex scan, GitHub only (https://docs.flagsmith.com/managing-flags/code-references); issues #9 (indirect references) and #10 (no GitLab template) still open as of today. POST /api/v1/projects/{project_pk}/code-references/ accepts uploads from anywhere (spec).
- **What is still unsolved:** Wrapper/constant/enum-aware references; verification of scan coverage; non-GitHub CI.
- **What the agent does:** On push to main or on demand, the agent lists feature names through the CLI, finds wrappers, constants, enums and camelCased accessors that resolve to each key, and builds an alias map. It uploads the full reference list through the code-references endpoint with a confidence level. A person approves the alias map once and any low-confidence matches before they influence a removal verdict. Output is a per-flag table of real read sites and the diff against Flagsmith's own scan.
- **Plan limits:** Code references reported available to all customers (blog) but not confirmed on Free; whether an upload overwrites the official scan, and whether it needs the GitHub App, is unknown.
- **How to show it:** Sample repo where flags are used via constants, a wrapper and useFlags(['x']); show Flagsmith's own scan finding some, the agent finding all, upload, and the flag moving from 'safe' to 'caution' because of a missed site.
- **Crowding:** Not a starter idea. Flagsmith staff suggested ast-grep in #9, so the vendor may fix it. LaunchDarkly Vega uses an LLM/compiler; aliases are user-written config elsewhere.
- **Flagsmith surfaces:**
  - CLI: `flagsmith feature list --json` - feature names to search for (checked)
  - API: `POST /api/v1/projects/{project_pk}/code-references/` - upload fuller list (checked)
  - MCP: `get_feature_code_references` - compare with Flagsmith's own scan (checked)
- **Needs a live check:**
  - Does an upload to code-references replace the Action's scan?
  - Does Lifecycle read the latest scan only?
  - Scanner blind spots on seeded repo.
- **Reviewer confidence:** medium. Collected from 5 statements across 3 source slices; 21 first-hand evidence entries of 31.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/launchdarkly/ld-find-code-refs/issues/104 - Most of the reporter's flag keys are held in constants, so exact-string search misses the real invocations; 1 thumbs-up, 5 comments.
  - [first-hand] https://github.com/launchdarkly/ld-find-code-refs/issues/86 - The React SDK camelCases keys and the scanner cannot find them; a commenter works around it with code comments; 1 thumbs-up, 10 comments.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/80 - The removal-readiness tool reported zero code references for flags that are actively referenced, giving a false 'safe' verdict and risking premature removal; open, 1 thumbs-up, 2 comments.
  - [first-hand] https://github.com/launchdarkly/ld-find-code-refs/issues/615 - Wants aliases read from a JSON file, because most alias use is looking a key up in a JSON object; open, 1 thumbs-up.

### A4. 'Safe to remove' is judged on empty or misleading data - KEEP

Before deleting a flag an engineer needs to know nothing still depends on it. Usage data can be empty (analytics off), inflated (clients fetch every flag), or silent about dependents such as variants, segments and experiments, so a removal verdict can be wrong and the failure shows up late.

- **Verdict:** Passes all tests: a 'safe to remove' verdict is wrong when analytics are off or no scan exists, Flagsmith's lifecycle code reads that as safe, and a tool can check input health from public endpoints on Free.
- **Narrowed to:** Ignore S5-33 (needs hundreds of flags) and the delete-dependency members S8-28 and S3-43: Flagsmith already refuses deleting a flag with dependents or segment-condition references.
- **Real problem (moderate):** Three first-hand reports at LaunchDarkly (mcp-server #80 false safe verdict, #85) and PostHog ai-plugin #195. The Flagsmith case is inferred from source and docs: SDK analytics are off by default (https://docs.flagsmith.com/managing-flags/flag-analytics) and lifecycle treats no usage as not evaluated; no Flagsmith user report found.
- **Small-team fit (high):** Small teams are the least likely to have analytics on or the scanner installed, so empty data is the common case.
- **Track 02 fit (strong):** The check is a set of Flagsmith reads and the output is a verdict with trust levels; human decides on anything not clearly safe.
- **What Flagsmith does today:** Lifecycle computes stage from scan, evaluation data and tags (source api/features/feature_lifecycle/services.py, docs PR https://github.com/Flagsmith/flagsmith/pull/9098 open); no check that the inputs are alive. Delete is refused only for dependent features and segment conditions.
- **What is still unsolved:** Reporting 'unknown' instead of safe when evaluations are not arriving or no scan ran; checking that other flags in the same environment have counts; scan recency.
- **What the agent does:** Before any removal judgement, the agent checks whether evaluation counts are arriving for the environment (other flags have rows), the date of the last code scan, and whether the scanner pattern covers the code. It returns safe, caution, blocked or unknown per flag with the evidence and which input is missing. It also checks dependents, segment overrides and experiments. A person decides on anything except a clean safe. The human reads the per-flag report.
- **Plan limits:** Evaluation data needs SDK analytics enabled and an analytics store on self-hosted; Flagsmith SDK counts appear 30-60 minutes after sending. Demo needs a short window or backfilled rows on self-hosted.
- **How to show it:** One flag with zero evaluations because analytics are off, one with zero because it is truly dead; Flagsmith lifecycle and a naive tool call both 'safe', the tool says unknown versus safe.
- **Crowding:** Part of the crowded removal space; LaunchDarkly get-removal-readiness; none found that reports input completeness.
- **Flagsmith surfaces:**
  - MCP: `get_feature_evaluation_data` - are evaluations arriving (checked)
  - MCP: `get_feature_code_references` - last scan date and counts (checked)
  - API: `GET /api/v1/environments/{key}/features/{id}/dependents/` - dependents (checked)
  - MCP: `list_experiments` - running experiment on the flag (NOT checked)
- **Needs a live check:**
  - Evaluation data retention and max period on Free.
  - Can analytics rows be seeded without a real SDK?
  - Does lifecycle_stage on Free reveal anything?
- **Reviewer confidence:** medium. Collected from 4 statements across 4 source slices; 9 first-hand evidence entries of 11.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/80 - The readiness tool returned zero repositories and zero references for flags that are in use, giving a false safe verdict. Open, 1 reaction, 2 comments.
  - [first-hand] https://github.com/launchdarkly/mcp-server/issues/85 - Flag tools omitted the fields that mark a flag ready for code removal, so clients could not find those flags reliably. Closed.
  - [first-hand] https://github.com/PostHog/ai-plugin/issues/195 - Following the skill's guidance gave wrong numbers with no error in four cases, because the skill trusted tool output that depends on project settings. Closed.
  - [first-hand] https://github.com/launchdarkly/android-client-sdk/issues/166 - About 450 active flags while the client uses about 90; all are evaluated and stored (about 150 KB); archiving is harder on mobile; open since May 2022, 3 thumbs-up.

### A5. In-code fallback values disagree with what the platform serves - KEEP

Every flag read has a default in code. Those defaults drift from the dashboard value, and nobody finds out until the flag is deleted or the flag service is unreachable, when the fallback silently takes over.

- **Verdict:** Passes all tests: nothing for Flagsmith compares in-code fallbacks with what each environment serves, the failure is documented with first-hand incidents from small teams, and it needs only reads plus a PR.
- **Narrowed to:** Exclude S2-26 (SDK readiness/retry issues in other vendors; Flagsmith SDKs already have default handlers, offline mode and local evaluation) and treat S7-17 as the same problem. Core: fallback-versus-served audit before deletion and for outage risk.
- **Real problem (strong):** Two first-hand production incidents (dev.to deleted flag fell back to true; Building Radar flags all went false), MetaMask mobile #21085 and Statsig/DevCycle/Unleash SDK issues. Not Flagsmith users, but the mechanism is mechanically true for Flagsmith SDKs.
- **Small-team fit (high):** Small teams rarely run a relay or proxy; SDK defaults are their only safety net.
- **Track 02 fit (moderate):** Flagsmith is the reference side of the comparison and the evaluation (flagsmith evaluate) is real; the fallback extraction is code analysis. Needs an LLM for default-handler functions that decide fallbacks centrally.
- **What Flagsmith does today:** SDK defaults and cached flags are documented (https://docs.flagsmith.com/best-practices/defensive-coding) and the SDKs time out to default flags. Missing-flag behaviour per research/ideas/3-removal-readiness.md: JavaScript hasFeature returns false and getValue null unless a fallback option is given; Python raises FlagsmithFeatureDoesNotExistError without default_flag_handler. Nothing compares code defaults with served values.
- **What is still unsolved:** Audit of every read site's fallback against each environment's value and the per-flag consequence of deletion or outage; flags where an outage turns a launched feature off.
- **What the agent does:** Triggered on a pull request or before any flag deletion, the agent finds each read site and its fallback (including central default handlers), reads each environment's value from Flagsmith, and builds a table of what happens per flag if the flag is deleted or the service is down. It marks dangerous rows (fallback on while production off; launched feature whose JavaScript default is false). It opens a PR or comment proposing fixed fallbacks; a human approves. Nothing is written to Flagsmith. The human reads the table.
- **Plan limits:** none found.
- **How to show it:** Sample app (JS and Python) with three flags: off in prod with true fallback, on with false default, one with no default handler; run the audit, then delete a throwaway flag to show the predicted behaviour.
- **Crowding:** LaunchDarkly flag-drift skill and a Labs health check; Reflag fallback providers. Not a starter idea. Part of A2's removal check, which is crowded.
- **Flagsmith surfaces:**
  - CLI: `flagsmith evaluate --identity` - what the SDK resolves per environment (checked)
  - CLI: `flagsmith feature list --json` - flag inventory (checked)
  - MCP: `list_project_features` - state per environment (checked)
  - SDK: `default flag handler / defaultFlags / fallback option` - fallback semantics (checked)
- **Needs a live check:**
  - What Node, Java, Go and Flutter SDKs do on missing flags.
  - flagsmith evaluate output reasons on Free.
- **Reviewer confidence:** high. Collected from 4 statements across 4 source slices; 20 first-hand evidence entries of 25.
- **Evidence (first-hand first):**
  - [first-hand] https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m - Engineering manager: a teammate deleted a flag that had been off for over a year during a cleanup; the code's fallback was true, so the feature switched on, broke a more important feature in production, and a user report
  - [first-hand] https://roman.pt/posts/feature-flags-at-building-radar/ - Contractor at Building Radar: the day after a release was announced, a vendor service update set all of the team's flags to false and the new features vanished; the team first suspected a colleague.
  - [first-hand] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer warns that returning false silently for a missing flag hides drift bugs.
  - [first-hand] https://dev.to/raxxostudios/feature-flags-without-a-vendor-the-minimal-setup-i-ship-3md2 - Solo founder lists as a known weakness that if the config store is unreachable every gated feature turns off. Post dated Jul 9, year not shown.

### A6. Leftover segments, overrides, identities and experiment flags pile up after a rollout - KEEP-RESCOPED

After a rollout or experiment ends, the temporary pieces stay behind: segment overrides, hand-picked identities, the winning rollout rule, the experiment's flag. Nobody inventories or clears them.

- **Verdict:** Leftover overrides, orphan segments and finished-experiment flags are real and unsolved in Flagsmith (issue #7468 open), but the PostHog/GrowthBook experiment members are not Flagsmith evidence; keep a narrow post-rollout cleanup inventory.
- **Narrowed to:** Post-rollout and post-experiment close-out: inventory leftovers (orphan segments, overrides on archived or 100 percent flags, default-equal identity overrides) and clear the ticked ones, then hand the flag to A2. Drop the generic experiment-flag-lingering members as stand-alone.
- **Real problem (moderate):** Flagsmith first-hand: #7468 (orphan feature-specific segment, open, maintainer says not on roadmap), #3502 (fixed), #2094 (no bulk identity delete, open, 1 thumbs-up); #4837 closed by clear-out. Experiment-closeout members (PostHog 14 thumbs-up, GrowthBook) are other vendors.
- **Small-team fit (medium):** Shows up once percentage rollouts are routine; a small product team running tests produces one dead flag per test.
- **Track 02 fit (moderate):** Flagsmith is the thing being cleaned and every step is API work; no MCP delete for segments or identities, so it goes through the CLI api command. Strongest as a close-out tail of A2.
- **What Flagsmith does today:** Archiving leaves overrides in place and orphan segments remain (https://github.com/Flagsmith/flagsmith/issues/7468 open). Experiments complete with a rollout choice (v2.295, per earlier notes, not re-verified here) but nothing prompts removal of the flag or its code.
- **What is still unsolved:** Inventory and bulk clearing of segment overrides on archived or rolled-out flags, unused feature-specific segments, identity overrides equal to default; close-out follow-up after an experiment completes.
- **What the agent does:** Triggered after a rollout reaches 100 percent or an experiment completes, or on demand. It scans segments with no associated features, overrides on archived or fully rolled-out flags, and identity overrides that equal the default, and presents one cleanup list with the reason for each item. A human ticks items; only those are deleted, and the agent opens a follow-up issue for the flag's code. The human reads the checklist and the executed-change log.
- **Plan limits:** num_identity_overrides is null on Edge-enabled projects, so identity overrides may need per-identity reads; the experiments endpoints did not appear in the swagger copy fetched today (experiments are Beta, MCP lists them). Audit log is empty on Free, so the tool should keep its own change log.
- **How to show it:** Seed four rollouts leaving orphan segments, overrides on an archived flag and identity overrides; run the scan, tick items, show the cleaned project and the generated follow-up.
- **Crowding:** No competitor found for the override cleanup. PostHog and GrowthBook cover the experiment close-out. Experiment close-out touches starter idea 'roll out winning variant'.
- **Flagsmith surfaces:**
  - API: `GET /api/v1/projects/{project_pk}/segments/{id}/associated-features/` - find orphan segments (checked)
  - API: `DELETE /api/v1/features/feature-segments/{id}/ and /api/v1/projects/{project_pk}/segments/{id}/` - remove overrides and segments after ticking (checked)
  - API: `/api/v1/environments/{key}/edge-identities/` - identity overrides on Edge projects (checked)
  - MCP: `list_feature_segments` - segment overrides per flag (checked)
- **Needs a live check:**
  - Edge identity-override listing at scale.
  - Whether feature-specific segments are identifiable by a marker.
  - Experiments endpoint shapes today.
- **Reviewer confidence:** medium. Collected from 3 statements across 3 source slices; 5 first-hand evidence entries of 14.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/7468 - SaaS user: a feature-specific segment stays in the segment list after its override is removed, so every rollout leaves debris that must be cleaned manually. Maintainer: reasonable, not on the roadmap. Open, 3 comments.
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/3502 - User: an identity override added by accident could not be removed from the UI. Closed Mar 2024 as fixed.
  - [first-hand] https://github.com/growthbook/growthbook/issues/6236 - Open, user-filed: experiments stopped with a temporary rollout sit in the Stopped tab although they still send 100% of traffic to one variant; asks for a separate tab so teams can track what needs cleaning up. 0 comments
  - [first-hand] https://github.com/growthbook/growthbook/issues/2051 - Open, 7 thumbs-up, 4 comments: wants a stale notification because the dashboard must be checked from memory; a 2025 commenter wants to auto-create Jira cleanup tickets; a Nov 2026 staff note says an enterprise customer p

### A8. No trustworthy register of flags: purpose, owner, type and expiry - KEEP-RESCOPED

Nobody can answer 'what flags do we have, why, and who owns each' without asking around. There is no in-repo or in-tool register that stays current.

- **Verdict:** Owners, tags and descriptions already exist in Flagsmith and demand from Flagsmith users is thin (test 1), so only a metadata backfill that supports the removal digest is worth building, and Flagsmith's role is modest (test 3).
- **Narrowed to:** Fold into A1 as owner/purpose/expiry backfill so each cleanup notification names a person; drop the manifest and flags-outside-Flagsmith parts.
- **Real problem (moderate):** Good first-hand support for scattered flag state and missing owner or expiry (Kin, solo developers, HN), but nearly all from non-Flagsmith users; GrowthBook members are staff-relayed; S3-48 weak.
- **Small-team fit (medium):** With 20 flags, memory works until the first engineer leaves.
- **Track 02 fit (weak):** Honest test 3: an agent reads the flag list and git history and writes descriptions and owners back; Flagsmith is a store for metadata, not a core mechanism. It is a feeder for A1 (who to notify) rather than a stand-alone entry.
- **What Flagsmith does today:** Flags have description, tags and owners; owners can be added (POST /api/v1/projects/{project_pk}/features/{id}/add-owners/) and filtered; Code References and lifecycle stages (paid); no per-flag expiry date and no OpenFeature manifest support found; CLI feature list --json exposes the fields (https://github.com/Flagsmith/flagsmith-cli/blob/main/README.md).
- **What is still unsolved:** Backfill of owner and purpose from git history and PRs; expiry date; an in-repo manifest that tracks drift; flags held outside Flagsmith.
- **What the agent does:** Triggered on demand or by A1's digest, it finds ownerless or undescribed flags, infers purpose from the code and the PR that added each and a suggested owner from git history, and proposes an expiry stored as a tag. A human confirms each description and owner before the agent writes them back to Flagsmith. Output: a register table with proposed metadata.
- **Plan limits:** none found for owners, tags and descriptions; lifecycle stages paid.
- **How to show it:** Seed 15 flags with no owners; show the register and write-back for approved rows.
- **Crowding:** OpenFeature CLI manifest and expiry proposal; LaunchDarkly and Unleash ownership views. Not a starter idea.
- **Flagsmith surfaces:**
  - CLI: `flagsmith feature list --json` - read current metadata (checked)
  - API: `POST /api/v1/projects/{project_pk}/features/{id}/add-owners/` - write owner after approval (checked)
  - MCP: `update_feature` - write description and tags (checked)
- **Needs a live check:**
  - Owner write permission on Free API key.
  - Tag count limits.
- **Reviewer confidence:** low. Collected from 3 statements across 2 source slices; 9 first-hand evidence entries of 19.
- **Evidence (first-hand first):**
  - [first-hand] https://www.kin.com/careers/tech-blog/from-yaml-to-flipper-the-evolution-of-feature-flag-tooling-at-kin/ - Startup: flag usage across a gem and raw env lookups was inconsistent and hard to see, so they added tracking of reads; their new setup requires a description and an owning team per flag.
  - [first-hand] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer runs about 20 flags across his own table and a vendor, routed by name prefix, with sunset dates kept in code comments and a monthly review reminder.
  - [first-hand] https://news.ycombinator.com/item?id=34706596 - Flag-like decisions live in three places: LaunchDarkly, an ACL layer and custom plan code. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=41944171 - As flags grow, reporting ends up in a messy spreadsheet and it is hard to tell whether old code paths are still hit. (HN Algolia API, read twice.)

## T5. Promote flags between environments, with drift detection and undo

### B1. Copying a flag's full configuration between environments is manual - KEEP

To promote a flag from staging to production an engineer retypes its value, state, variant weights and segment overrides by hand, one flag at a time. Some teams keep private scripts for it.

- **Verdict:** Passes all five tests: apply/promote is still missing in Flagsmith's API, CLI and MCP (only the dashboard's read-only Compare exists) and the experimental flag endpoint lets a tool read and write a flag's whole state on Free.
- **Real problem (strong):** Five first-hand Flagsmith accounts over five years (#542, #1472, #5231, #6303, #7072 where staff said not on the short-term roadmap), two with private-script workarounds. Evidence is mostly low-reaction (2 thumbs-up each) and from teams with 3+ environments.
- **Small-team fit (medium):** Needs 2+ environments and segment-heavy flags; most startups have dev/staging/prod, but Free plan has no change requests so a tool-side approval gate is useful there.
- **Track 02 fit (strong):** Reads via MCP/API, computes diff and classification itself, writes only after human approval, output is a plan file/PR. Flagsmith state is the whole subject. Risk is looking like 'terraform plan with a classifier' (deep dive section 6).
- **What Flagsmith does today:** Compare Environments in the dashboard shows differences with an Edit button, no copy/apply (earlier deep dive ideas/2-environment-drift.md, source files read there; redesign PRs #7806/#7965). Bulk export/import is per environment and omits segment overrides, tags, schedules, owners, and Overwrite Destructive replaces target overrides (https://docs.flagsmith.com/administration-and-security/data-management/bulk-import-and-export). Environment clone creates a new environment only (POST /api/v1/environments/{api_key}/clone/ in https://api.flagsmith.com/api/v1/swagger.yaml). Experimental endpoint reads and writes environment_default and segment_overrides in one object (https://docs.flagsmith.com/managing-flags/updating-flags).
- **What is still unsolved:** No per-flag or per-tag promote with a field-level diff (including segment overrides and variant weights) from CLI, API or MCP; no approval gate on Free/OSS; no judgement of intended vs accidental differences. Dashboard-side apply (#542) is the other entrant's territory, so the gap is outside the dashboard.
- **What the agent does:** Triggered by a command or a release PR naming flags or a tag plus source and target environments. It snapshots both environments, diffs enabled/value/variant weights/segment overrides/priority, skips system-managed overrides and flags in running experiments, and classifies each difference as ready, intended (policy file or tags), production-ahead, or needs-decision using updated_at, evaluation counts and value shape. The human reviews the report and plan (terminal prompt or PR merge) and removes lines. After approval it re-reads the target, writes each line with PATCH on the experimental endpoint only if the target still matches the 'from' value, verifies, and prints an undo plan.
- **Plan limits:** Change requests are paid and the experimental endpoint refuses writes when they are enabled (https://docs.flagsmith.com/managing-flags/updating-flags), so on paid targets the tool must raise a change request instead (Enterprise MCP tool). Audit log is empty on Free per earlier source reading, so the design uses feature state updated_at and its own snapshots instead.
- **How to show it:** Seed a project with Development/Staging/Production and about 12 flags with differing values, one override missing in production, one kill switch where production is ahead, one flag in a running experiment. Run the review, show the report, approve in a terminal or PR, show 3 writes verified and an undo, rerun to show zero ready.
- **Crowding:** Another entrant is building the dashboard-side apply screen for #542 (mockup posted 10 Nov, waiting on UX sign-off); kcprabin/Flagsmith_Agent is a release-readiness agent; LaunchDarkly MCP has copy-flag-config, PostHog MCP has feature-flags-copy-flags-create plus a skill, ConfigCat/FeatBit ship compare-and-copy. Not one of the organisers' starter ideas.
- **Flagsmith surfaces:**
  - API: `GET/PATCH/PUT /api/__future__/environments/{environment_key}/features/{feature_id}/` - read and write a flag's whole per-environment state (checked)
  - API: `DELETE /api/__future__/environments/{environment_key}/features/{feature_id}/segment-overrides/{segment_id}/` - remove an override as its own approved line (checked)
  - MCP: `list_project_features, list_project_segments, list_project_environments, list_feature_segments, get_feature_evaluation_data` - read inputs and evidence (mcp-tagged operations in spec) (checked)
  - CLI: `flagsmith api <path>, flagsmith flag get/update --json` - calls for the experimental endpoint and verification (checked)
  - API: `GET /api/v1/environments/{environment_pk}/features/{feature_pk}/versions/ (v2 envs)` - direction/age signal and history (checked)
- **Needs a live check:**
  - Experimental GET/PATCH work on Free Cloud and on v1 (non-versioned) environments and match the spec (issue #7679 says spec drifts).
  - PATCH with segment_overrides: merge per segment or replace the list; do empty lists delete overrides.
  - Whether variant ids and segment ids are identical across environments in a project (they are project-level per data model).
  - Whether system-managed overrides appear in the read and how to skip them.
  - updated_at reliability as a 'last changed' signal on Free.
  - Admin API calls count against the 50,000 monthly request cap or not.
- **Reviewer confidence:** high. Collected from 6 statements across 6 source slices; 18 first-hand evidence entries of 34.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/542 - Open since Dec 2021, 2 thumbs-up, 11 comments. A user says applying features across environments would cut manual time and user error in their deployment and launch workflow. In Nov 2026 a hackathon participant posted a 
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/7072 - User says developers are struggling to migrate flags with several segment overrides between environments and that one typo can break production; asks for per-flag export/import. Maintainer: makes sense, not on the short-
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/1472 - Open since Sep 2022, 2 thumbs-up, 4 comments. In Mar 2025 a user says he is about to write his own script to copy values for flags tagged 'promote' from one environment to another and wants a diff before applying.
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/5231 - User describes creating the same segment rules three times, once per environment. Maintainer points to the Environment Name context value; a second user replies they moved to one host per environment synced by Terraform.

### B2. Flag config drifts between separate projects or instances - KEEP-RESCOPED

Teams that run several projects or several flag-server instances recreate shared flags and segments in each by hand and compare them by eye before a release.

- **Verdict:** As written (continuous drift detection across separate projects/instances) the Flagsmith evidence is one 2023 startup issue plus staff relays and Free allows 1 project (weak on test 1, awkward on test 4); the cross-project/instance target of B1's promotion tool is what survives.
- **Narrowed to:** Make B1's promotion tool accept a target in another project or instance, mapping segments by name and creating missing segments with approval. Do not build continuous cross-instance drift monitoring.
- **Real problem (weak):** Flagsmith first-hand: one startup (#1944, Feb 2023, 3 comments, told wanted but not top priority). #3751 and discussion #3767 are staff-relayed. The four first-hand reports with concrete workflows are all Unleash (instances) not Flagsmith.
- **Small-team fit (low):** Free is limited to 1 project and 1 seat (constants.py), so cross-project use starts at paid tiers; cross-instance arises only for teams self-hosting one instance per stage.
- **Track 02 fit (moderate):** Same read/diff/approve/write loop as B1 with two credentials; segment creation through the segments API adds real work. Better as a mode of B1 than a separate product.
- **What Flagsmith does today:** Segments and flags are scoped to one project (data model, https://docs.flagsmith.com/flagsmith-concepts/data-model). Compare Environments works within one project. Bulk export/import moves features between instances but omits segment overrides and shows no diff (https://docs.flagsmith.com/administration-and-security/data-management/bulk-import-and-export). No cross-project compare (#3751 open, per chunk evidence).
- **What is still unsolved:** Compare and promote a flag, with segments mapped by name and created if missing, between two projects or two Flagsmith instances, with a diff before writing.
- **What the agent does:** Same loop as B1, but source and target are different projects or instances. It reads flags, segments and overrides from both with two API keys, maps segments by name, proposes creating missing segments with their rules, and shows a per-flag diff. A human approves each flag (or batch) before any write. After writing it re-reads the target and reports.
- **Plan limits:** Free Cloud allows 1 project, so a cross-project demo needs two self-hosted open-source instances (two docker containers) or a paid trial; whether unlicensed self-hosted enforces the 1-project cap is unverified. Segment rules and feature ids differ per instance, so mapping by name is required.
- **How to show it:** Two local self-hosted Flagsmith instances (QA and Prod) each with one project, same flag names, a segment defined in only one; run the promote-across command and show segment creation plus override copy after approval.
- **Crowding:** Same crowding as B1; FeatBit and PostHog ship cross-project copy, GrowthBook #443 and Unleash #12765 are open. Nobody found for Flagsmith.
- **Flagsmith surfaces:**
  - API: `GET/POST /api/v1/projects/{project_pk}/segments/` - read source segments and create missing ones in target (checked)
  - API: `/api/__future__/environments/{environment_key}/features/{feature_id}/` - read/write flag state in each side (checked)
  - MCP: `list_project_segments, list_project_features` - reads (checked)
- **Needs a live check:**
  - Whether unlicensed self-hosted OSS caps projects at 1.
  - Segment create API accepts the nested rules payload read from another instance unchanged.
  - Behaviour when feature-based segments or segment_managed_by overrides exist.
- **Reviewer confidence:** medium. Collected from 3 statements across 3 source slices; 10 first-hand evidence entries of 14.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Unleash/unleash/issues/12765 - Open, 3 comments. Author runs four instances (QA, Stage, Prod, Demo), about 200 flags, and built a prototype for per-flag diff and push to a peer instance; maintainers question the need and point to Enterprise environmen
  - [first-hand] https://github.com/orgs/Unleash/discussions/1826 - 1 upvote, 2 comments. Team running 4 instances wants bulk updates to keep them consistent and reduce manual errors; maintainer suggests import with drop=true.
  - [first-hand] https://github.com/Unleash/unleash/issues/496 - 5 comments. Author creates the same toggle on dev, staging and prod instances by keeping three tabs open and copying name, description and strategy by hand.
  - [first-hand] https://github.com/Unleash/unleash/issues/302 - 1 thumbs-up, 2 comments. Team changes an integration cluster, tests, then repeats the changes on a separate production instance; asks for mark-state, diff, apply and rollback.

### B3. Flags managed as code drift from dashboard edits - KEEP-RESCOPED

A team keeps flags in Terraform or Git for review, but people still edit in the dashboard, so state and reality diverge. Short of Terraform there is no light flags-as-code workflow with a preview step, and bringing existing flags under Terraform means hand-writing definitions.

- **Verdict:** Problem is real on Flagsmith's own Terraform provider (several first-hand issues) but a generic 'plan/apply manifest' duplicates Terraform; what passes tests is an out-of-band-change detector that adopts or reverts, which needs no audit log.
- **Narrowed to:** Drift detector for flags-as-code teams: finds overrides, flags and values in live Flagsmith that the repo or Terraform state does not declare, and offers adopt-into-repo PR or approved revert. Not a general manifest plan/apply tool.
- **Real problem (moderate):** First-hand Flagsmith reports: terraform-provider #212 (dashboard overrides survive apply, 6 comments), #231, #206, #68, #153, #201; staff discussion #3983 on GitOps. Reporters are platform-minded teams, several from one customer.
- **Small-team fit (low):** Only teams already managing flags in Terraform or Git; startups that click in the dashboard never hit it.
- **Track 02 fit (moderate):** Reads live state via API/CLI and writes reverts via API, so Flagsmith is core, but the declared side is Terraform/Git. A full manifest plan/apply tool is conventional tooling and not an agent.
- **What Flagsmith does today:** Terraform provider manages project, environment, feature, feature_state, segment, tag, mv options and has data sources since v0.12.0 per chunk evidence; docs say to use JSON view for ids (https://docs.flagsmith.com/third-party-integrations/ci-cd/terraform). terraform plan shows drift on resources it manages but not extra overrides or segments created in the dashboard (#212, whole-set override resource #219 open). CLI writes a flagsmith.json binding but no manifest/plan/apply.
- **What is still unsolved:** A report of live state that no declared file owns (extra segment overrides, flags created in the UI, values changed in the UI) with a draft PR adopting it into the declared files or a human-approved revert.
- **What the agent does:** On a schedule or on a Flagsmith FLAG_UPDATED webhook it reads live flag state and compares it with a declared file (a repo manifest or Terraform state/plan JSON). It lists out-of-band differences and explains each in words, using updated_at since the audit log is empty on Free. For each item it drafts either a PR adopting the change into the files or a revert call. A human picks the direction and approves; the tool never applies on its own.
- **Plan limits:** Audit log returns nothing on Free (earlier source reading), so 'by whom' is unavailable; the design uses webhooks (payload may include user, unverified) and updated_at. Change requests (paid) would block revert writes via the experimental endpoint.
- **How to show it:** Seed a project with a small manifest in a repo, edit a flag value and add an override in the dashboard, fire the detector, show the report with adopt-PR and revert options, approve the revert and show verification.
- **Crowding:** OpenFeature action does manifest compare for OpenFeature manifests; Flagsmith staff may fix #219 and the provider. No starter idea overlap; the Flagsmith_Agent release-readiness repo is different.
- **Flagsmith surfaces:**
  - API: `/api/__future__/environments/{environment_key}/features/{feature_id}/` - read live state and write reverts (checked)
  - webhook: `Environment webhook FLAG_UPDATED (old and new state)` - trigger on dashboard edits (checked)
  - API: `GET /api/v1/features/feature-segments/ and /featurestates/` - enumerate overrides not in declared state (checked)
  - CLI: `flagsmith api / flag get --json` - reads (checked)
- **Needs a live check:**
  - Whether FLAG_UPDATED payload names the editor.
  - Whether environment webhooks are available on Free.
  - Terraform provider's full resource list and how plan reports dashboard-created overrides.
- **Reviewer confidence:** medium. Collected from 7 statements across 5 source slices; 33 first-hand evidence entries of 45.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/212 - User keeps Terraform files as single source of truth; overrides added in the dashboard for experiments survive apply. Their workaround was deleting all segments through the API first, then removing them by hand. 6 commen
  - [first-hand] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/231 - Requested segment priority is ignored and auto-assigned, so Terraform fails with an inconsistent-result error. Open, 1 thumbs-up.
  - [first-hand] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/153 - User in a multi-environment, cross-team pipeline needed to reference flags and segments created outside Terraform; 1 thumbs-up; data sources shipped two years later in v0.12.0 (Aug 2026).
  - [first-hand] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/201 - New adopter plans for developers to create flags in Terraform in the same PR as the consuming code, with values managed in the dashboard under change requests. 4 comments, closed after clarification.

### B4. No snapshot, point-in-time view or undo for an environment's flag configuration - KEEP-RESCOPED

Nobody can see what an environment's flags looked like at a past moment, take a snapshot before a risky change, or roll the whole environment back. Export and import do not round-trip reliably enough to serve as a backup.

- **Verdict:** Customer evidence is vendor-voiced (weak on test 1) and v2 versioning already gives per-flag history and dashboard rollback, but a tool-owned snapshot and undo for agent writes passes and strengthens the human-approval story.
- **Narrowed to:** Snapshot-and-undo layer for agent and CLI writes (and nightly environment snapshots to git), restoring chosen flags after approval. Best built as the rollback component of B1, not as a standalone product.
- **Real problem (weak):** Flagsmith evidence is staff-only: #3621 (environment undelete, 5 comments, community attempt stalled) and flagsmith-cli #65 (undo planned). First-hand requests for snapshots are on Unleash (discussions #8577, issues #302, #1695).
- **Small-team fit (medium):** Small teams have fewer guard rails and, on Free, no audit log or change requests; but also less config to lose.
- **Track 02 fit (moderate):** Reads and writes through the API with Flagsmith state as the subject, with a clear diff output and human approval, but it is a safety feature rather than a headline workflow.
- **What Flagsmith does today:** Feature Versioning v2 (per environment, irreversible opt-in) keeps numbered versions you can browse, schedule and roll back, with a list/get versions API (https://docs.flagsmith.com/managing-flags/feature-versioning). Default history visibility is 7 days (DEFAULT_VERSION_LIMIT_DAYS in api/features/versioning/constants.py; the Free plan metadata uses the default). Export omits segment overrides and expires after two weeks (https://docs.flagsmith.com/administration-and-security/data-management/bulk-import-and-export). Environments are soft-deleted with no restore in UI (#3621). Audit log empty on Free.
- **What is still unsolved:** No whole-environment point-in-time view, no snapshot of overrides before a risky change, no one-command undo for CLI or agent writes, and no history beyond 7 days on Free.
- **What the agent does:** Before any write it makes (or on a nightly schedule) it saves the full per-environment state of the affected flags (default, variants, overrides, priorities) as normalised JSON in the repo. 'Undo the last change' or 'restore staging to Tuesday' computes a diff between the snapshot and live state. The human reads the field-level diff and approves; the tool then writes with PATCH/PUT on the experimental endpoint and verifies.
- **Plan limits:** History visibility is 7 days by default and longer only on paid plans (feature_history_visibility_days), and the spec has no revert operation, so restore is done by writing the old state as a new version/state; the tool's own git snapshots supply unlimited history. Enabling v2 is irreversible, which matters for the demo project.
- **How to show it:** Seed a project, take a snapshot, have a scripted 'bad' change flip a flag and drop an override, run 'undo' to show the diff and approved restore, then verify against the snapshot.
- **Crowding:** Flagsmith CLI issue #65 plans diff-on-mutation and an undo hint; v2 versioning rollback exists in the dashboard. PostHog/LaunchDarkly have version history; no snapshot-to-git tool found.
- **Flagsmith surfaces:**
  - API: `/api/__future__/environments/{environment_key}/features/{feature_id}/` - snapshot read and restore write (checked)
  - API: `GET /api/v1/environments/{environment_pk}/features/{feature_pk}/versions/ and .../versions/{id}/featurestates/` - use native history on v2 envs (checked)
  - MCP: `get_environment_feature_versions, get_environment_feature_version_states` - read versions (checked)
- **Needs a live check:**
  - Free-plan feature_history_visibility_days actual value.
  - Whether versions API returns anything useful on Free.
  - Write via the experimental endpoint restores a snapshot exactly (value types, variant weights, override priorities).
- **Reviewer confidence:** medium. Collected from 3 statements across 2 source slices; 11 first-hand evidence entries of 14.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/orgs/Unleash/discussions/8577 - Asks for a snapshot or historical view of toggles at a past date and time for an environment; maintainer confirms no built-in support and suggests replaying events.
  - [first-hand] https://github.com/Unleash/unleash/issues/2060 - 5 comments. Finds it painful to track date-wise logs flag by flag and wants project-level history in one place.
  - [first-hand] https://github.com/Unleash/unleash/issues/302 - Wants to mark the current state, diff against it and roll a set of changes back.
  - [first-hand] https://github.com/Unleash/unleash/issues/1695 - Team exports all toggles to a bucket so they can roll back after an error.

## T6. Validate flag values before they go live

### B6. Flag values carrying JSON or config are saved without validation - KEEP

A flag whose value is JSON, a number or a config string can be saved with the wrong shape or content. The error surfaces at runtime in the application.

- **Verdict:** Passes all five tests: Flagsmith has no value validation (#3457 open since Feb 2024, three independent first-hand requests) and a tool can check values in agent/CLI writes and, via webhook, catch dashboard edits and propose an approved revert.
- **Real problem (strong):** Three independent first-hand Flagsmith requests (#1441 in 2022, #3457 in 2024, #6193 in 2025, last two duplicates); #3457 open with 4 thumbs-up and a staff reply asking what to validate; competitors (ConfigCat, GrowthBook, DevCycle) have shipped it.
- **Small-team fit (high):** Startups lean on JSON flag values as remote config and have no reviewer to catch a malformed value; agent-written values add a new source of error.
- **Track 02 fit (strong):** Validation guard on the agent's own writes (MCP/API) is directly the 'where it stops to ask a person' theme, plus webhook-triggered check and revert via API. Schema inference from code is genuine agent work.
- **What Flagsmith does today:** No per-flag schema or regex on API or dashboard: issue #3457 open (https://github.com/Flagsmith/flagsmith/issues/3457). Values are typed string/integer/boolean in the experimental endpoint (https://docs.flagsmith.com/managing-flags/updating-flags); the OpenAPI spec has no schema field on features (grep of https://api.flagsmith.com/api/v1/swagger.yaml found no validation setting). Dashboard editor has format modes per the issue thread.
- **What is still unsolved:** A place to state what a valid value looks like (JSON Schema, regex, range), enforcement before writes from agents/CLI, and detection with an approved revert for edits made in the dashboard.
- **What the agent does:** Schemas live in the repo (or are inferred by reading the code that parses each flag and the current value). When a user or another agent proposes a value change, the tool validates it against the schema and the previous value's shape and refuses writes that fail. Separately, an environment webhook (FLAG_UPDATED) triggers a check on dashboard edits; a failing value produces an alert with the old value and a proposed revert. The human approves schema changes and reverts; the output is a pass/fail report with the offending path.
- **Plan limits:** Dashboard edits cannot be blocked pre-save without a Flagsmith change, so enforcement there is after-the-fact via webhook; change requests (paid) would allow pre-merge gating but are not needed. Environment webhooks on Free not verified.
- **How to show it:** Seed flags with JSON config values and schemas in a sample repo. Show an agent request writing a malformed value being refused with the reason, then a dashboard edit triggering the webhook, the failure report and an approved revert, and the sample app no longer crashing on parse.
- **Crowding:** ConfigCat, GrowthBook, DevCycle ship validation natively; Flagsmith may ship #3457 itself. PostHog and LaunchDarkly MCPs do not validate payloads. Not a starter idea, so least crowded in this chunk.
- **Flagsmith surfaces:**
  - webhook: `Environment webhook FLAG_UPDATED (old and new state)` - catch invalid values after dashboard edits (checked)
  - API: `/api/__future__/environments/{environment_key}/features/{feature_id}/` - read values and write approved reverts (checked)
  - MCP: `list_project_features, update_environment_feature_state` - guard agent-written values (checked)
  - CLI: `flagsmith flag update --value` - guarded write path (checked)
- **Needs a live check:**
  - Environment webhooks available on Free and payload includes old/new value.
  - Hosted MCP update_environment_feature_state accepts JSON values and can be wrapped or proxied for the guard.
  - Whether staff plan to ship #3457 soon.
- **Reviewer confidence:** medium. Collected from 6 statements across 5 source slices; 21 first-hand evidence entries of 34.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/3457 - Most thumbs-upped open user request in the repo: 4 thumbs-up, 5 comments, open since Feb 2024. Author wants regex or JSON/YAML validity checks so external teams can change values safely; a second user adds a +1 for JSON 
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/1441 - Earlier request from a different customer for a schema and allowed ranges on flag values; says their in-house config tool used JSON Schema. 6 comments; closed Apr 2024 in favour of #3457.
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/6193 - Third user asks for an optional JSON Schema per flag so validation moves from runtime to configuration time; closed as duplicate of #3457.
  - [first-hand] https://github.com/Unleash/unleash/issues/928 - 8 comments. A variant of type JSON was saved with a plain string and failed when parsed in code; asks for validation on save.

## T7. Rollout operator: staged ramp, schedule and revert

### E6. A gradual rollout is manual steps, and nothing stops it when errors rise - KEEP

Ramping a feature means repeating the same edit at each percentage, watching dashboards, and reverting by hand if someone notices a problem. An alert cannot turn a flag off, and a plain rollout has no metric read-out.

- **Verdict:** A guarded, human-approved ramp is unsolved on Free and open source (Flagsmith's own #8036 describes the manual steps; release pipelines are closed beta and paid; Feature Health only records status), and the API surface needed is verified.
- **Real problem (moderate):** First-hand: Flagsmith #7468 (orphaned segments from rollout) and #7973. Staff #8036 spells out the manual segment, override, raise-percentage loop and was used for a fake-door test (closed Aug 2026), which shows interest being tested rather than demonstrated. Strongest evidence is documented incidents (GitLab, GitHub, OpenAI) from the earlier deep dive. First-hand complaints about ramping itself remain thin.
- **Small-team fit (medium):** Small teams ramp less formally, but those who do have no tooling and no on-call; staged exposure plus a safe default is the point.
- **Track 02 fit (strong):** Reads and writes Flagsmith at every step through the API or CLI; the human approves each increase; output is a short per-step brief. Matches the organisers' 'decide where the agent stops' tip. Reducing exposure can be pre-authorised; increasing never is.
- **What Flagsmith does today:** Percentage rollout is a % Split segment plus a segment override, raised by hand (https://docs.flagsmith.com/managing-flags/rollout/rollout-by-percentage). Release Pipelines are closed beta and can abort on Feature Health (https://docs.flagsmith.com/managing-flags/release-pipeline). Feature Health accepts Grafana or webhook status and does not change a flag (https://docs.flagsmith.com/managing-flags/feature-health-metrics). Experiments can change rollout percentage while running via PATCH .../experiments/{id}/rollout/ (swagger; earlier deep dive).
- **What is still unsolved:** Something that steps the percentage on approval, reads a guardrail signal between steps, states how small a problem it could have seen, offers the revert, and cleans up the segment and override at 100%.
- **What the agent does:** A person starts it for one flag and environment. It drafts a ladder, soak time and guardrail and asks for approval. Between steps it waits, reads a health signal, computes the verdict in code (not enough data, bad data, regression, no harm seen) and writes a brief that says what it could and could not have detected. It asks before every increase and before shipping or rollback, and may pause or revert only if that brake was approved up front. At 100% it removes the segment and override.
- **Plan limits:** Release pipelines and scheduled flags are paid, so the tool holds its own timer and approval log. Experimentation is documented as beta and not confirmed on Free. Segment way A works without it. Audit log is empty on Free, so the tool keeps its own record of what it changed.
- **How to show it:** Seeded project, a sample app with simulated traffic and a controllable error rate. Run the ramp at 10, 50, 100 with an approval at each step. Inject errors at step two to show the regression verdict and the offered revert. The brief shows the smallest detectable problem at each step.
- **Crowding:** Not an organiser starter idea, but adjacent to 'roll out the winning variant after approval'. LaunchDarkly guarded rollouts, GrowthBook Safe Rollouts and Statsig safeguards ship this; kcprabin/Flagsmith_Agent is release readiness and may touch it; Flagsmith issue #9006 (experiment verification) and PR #8998 (change requests in flag API) are nearby. Expect other 'auto-rollback for Flagsmith' entries using a simulated error feed with a fixed threshold.
- **Flagsmith surfaces:**
  - API: `POST /api/v1/projects/{project_pk}/segments/ with PERCENTAGE_SPLIT condition; PUT .../segments/{id}/ to raise it` - create and step the split (way A) (checked)
  - API: `POST /api/v1/environments/{key}/features/{feature_pk}/create-segment-override/` - attach the split to the flag (checked)
  - API: `PATCH /api/v1/environments/{key}/experiments/{id}/rollout/ ; start/ ; pause/ ; complete/` - experiment-based ramp with guardrail (way C) (checked)
  - API: `GET /api/v1/projects/{project_pk}/feature-health/events/ ; POST /api/v1/feature-health/{path}` - read or write health status (checked)
  - MCP: `create_project_segment, create_segment_override, update_project_segment, get_feature_health_events, create/read experiment tools` - same operations via MCP (NOT checked)
- **Needs a live check:**
  - Whether experiments and the managed warehouse work on Free Cloud or need EXPERIMENTATION_ENABLED on self-hosted
  - Shape of the experiment results payload
  - Whether editing a % Split value emits an environment webhook
  - Whether Feature Health is enabled on Free
  - Exact nesting for PUT on a percentage-split segment
- **Reviewer confidence:** medium. Collected from 8 statements across 7 source slices; 9 first-hand evidence entries of 33.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/7468 - SaaS user notes that creating segments for frequent operations such as gradual rollout of a simple boolean leaves orphaned segments to clean up. Open, 3 comments.
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/7973 - User: scheduled changes reach local-evaluation SDKs up to one refresh interval late because the SDK cannot know a change is coming. Open.
  - [first-hand] https://github.com/PostHog/posthog/issues/21981 - An outside user asks for automatic phased releases instead of manually adjusting the percentage and internal/external audiences; closed 2025-06 as covered by scheduled changes.
  - [first-hand] https://github.com/PostHog/posthog/issues/41413 - A user asks for an estimate of the time needed when raising an experiment's share from X% to Y%; open.

### E7. Timed and scheduled flag changes need a paid plan or someone at the keyboard - KEEP-RESCOPED

A launch at a set time, a recurring change, or a staged schedule needs a paid feature or a person online at that moment. Scheduled changes sometimes misfire and nobody verifies the outcome.

- **Verdict:** Scheduling is paid-only (confirmed: Scale-up and Enterprise), and a tool can supply it on Free by applying approved changes through the API at the right time, but the bare scheduler adds little over cron, so the value is approval-then-recheck-then-verify.
- **Narrowed to:** Approve-once, recheck-at-fire, verify-after scheduler for Free and open source, built as the timing layer of the E6 ramp rather than a standalone tool. Recurring windows are an option, not the core.
- **Real problem (moderate):** First-hand on Flagsmith: #1914 (recurring window, open since 2023) and #7973 (local-evaluation SDKs see a scheduled change a refresh late); staff #8289 on identity overrides. Competitor requests (Flipt #2203, Unleash #338) are first-hand but on other tools. Bugs where scheduled changes misfire (S3-42) are all on other vendors; only #8127 is on Flagsmith and was closed.
- **Small-team fit (high):** Free and open-source users cannot schedule at all, and fixed-time launches are routine.
- **Track 02 fit (moderate):** Real writes through the API/CLI with a clear approval point, but the agent's own judgement is small (a timer plus a re-check). It scores better as the scheduling layer of E6 than as its own entry.
- **What Flagsmith does today:** Scheduled flags are available only on Scale-up and Enterprise, either in a change request or directly when change requests are not enforced (https://docs.flagsmith.com/managing-flags/scheduled-flags). live_from exists on feature states and version-publish calls (swagger). No MCP tool or CLI command for scheduling was found. Pricing page and docs disagree on tier (earlier deep dive).
- **What is still unsolved:** On Free and open source: any scheduling; recurrence; a final state check at fire time; confirmation after the change. The local-evaluation poll lag (#7973) cannot be fixed by a tool, only warned about.
- **What the agent does:** A person asks for 'turn X on for segment Y in production at 09:00 Tuesday'. The agent shows the exact change and time and records approval. At the due time it re-reads the flag, applies the change only if nothing drifted since approval (otherwise asks again), verifies with an evaluation, and posts the result. It can warn when the environment's SDKs poll too slowly to hit the minute. The human reads one approval card up front and one confirmation after.
- **Plan limits:** live_from scheduling is Scale-up and above; whether the API rejects it on Free is undocumented. Design avoids it: the tool keeps its own timer, which needs a running process (cron, GitHub Action or a long-running service). Environment/segment overrides apply; identity overrides can be written at the moment of need.
- **How to show it:** Seeded project; schedule a change a minute out, drift the flag by hand before it fires to show the re-ask, then let a second one fire and show the evaluation check and confirmation.
- **Crowding:** PostHog and GrowthBook ship schedule tools for agents; LaunchDarkly has scheduled changes; nothing seen for Flagsmith entrants. Not a starter idea.
- **Flagsmith surfaces:**
  - API: `PUT/PATCH /api/v1/features/featurestates/{id}/ ; /api/__future__/environments/{key}/features/{id}/` - apply the change at the due time (checked)
  - CLI: `flagsmith flag enable/disable/update ; evaluate --identity` - apply and verify (checked)
  - API: `live_from on feature states and versions` - native scheduling where the plan has it (checked)
- **Needs a live check:**
  - Whether live_from is rejected or silently ignored on Free
  - Whether the existing flag-state endpoints work with a Free-plan admin key as expected
  - SDK poll interval on the demo app to quantify the lag
- **Reviewer confidence:** medium. Collected from 6 statements across 6 source slices; 10 first-hand evidence entries of 22.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/flipt-io/flipt/issues/2203 - Open since 2023-10, 3 comments. Maintainer relays a community request to enable a flag at a certain date and time for a release; the requester confirms the use case.
  - [first-hand] https://github.com/Unleash/unleash/issues/338 - 1 thumbs-up. Asks how to turn a toggle on at a set time for a maintenance window; told to write a custom strategy.
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/1914 - User wants maintenance mode on every day from 5:00 to 5:30; maintainer suggests a segment on a current-time trait supplied by the application. Open since Feb 2023, 1 comment.
  - [first-hand] https://github.com/Flagsmith/flagsmith/issues/7973 - User: with local evaluation a scheduled change is seen up to a full refresh interval late, and the SDK cannot know one is coming. Open, 0 comments.

## T8. Pull-request guard: flag wired and both states tested

### E1. Setting up known flag states for tests, CI and local runs is hand-rolled - KEEP-RESCOPED

Tests and local runs depend on live flag state or the vendor's cloud. Each team writes its own fake client, mock or seeding script to get a known state.

- **Verdict:** Real and Flagsmith-specific (discussions #282, #2313, staff docs issue #4524), but as written the fix is a local harness that writes nothing to Flagsmith, so it only passes Track 02 when folded into the E2 'both-states PR guard'.
- **Narrowed to:** Do not build a mock-provider library. Build the fixture generator as the first step of the E2 PR guard: snapshot the environment, wire the offline handler, then drive both flag states per changed flag.
- **Real problem (strong):** Five-plus first-hand Flagsmith questions over five years (#282, #2313, #1041, #2577, #2601) plus a staff-opened docs request (#4524, verified open, 0 comments, title 'Docs for Unit testing'). Matching first-hand requests on LaunchDarkly, Unleash, Statsig and PostHog trackers. Mostly adoption-stage users.
- **Small-team fit (high):** No platform team is needed to hit it, and nobody on a small team has time to build a fake client.
- **Track 02 fit (weak):** Standing alone it is a test-helper library that reads one CLI export and writes nothing to Flagsmith, with no real approval point beyond PR review. Fit is acceptable only as the fixture half of E2.
- **What Flagsmith does today:** Server SDKs have offline mode and an offline handler with a built-in LocalFileHandler that reads the environment document; the same handler doubles as the default-flag handler (https://docs.flagsmith.com/clients/server-side). Docs say offline handlers are 'still in active development' and only some SDKs have them. The CLI writes `flagsmith environment document` and `flagsmith evaluate --js`, and `--test` fails when a flag is off (https://github.com/Flagsmith/flagsmith-cli). The testing docs page covers testing in production only and has no unit, integration or e2e guidance (https://docs.flagsmith.com/best-practices/testing-with-flags); #4524 is still open.
- **What is still unsolved:** No documented recipe, no test helper or mock provider, no per-test override that survives parallel workers, and no tool that wires the offline handler and a fixture into a repo. Client-side SDKs only have preloaded state.
- **What the agent does:** Triggered on a PR that touches flagged code. It snapshots the target environment with the CLI, writes an offline-handler fixture and a small test helper in the repo's test framework, and lists flags that have no fixture. Creating the fixture is automatic. The human reviews the PR diff, which is the approval step. Output is the PR plus a table of flags, fixture file and covered states.
- **Plan limits:** none found. The environment document needs a server-side key (works on Free); offline handlers are SDK-side. Not every SDK has an offline handler yet.
- **How to show it:** Sample repo with two flagged endpoints; the agent exports the document from a seeded Free project, generates the fixture and helper, and the test suite runs offline in CI with no Flagsmith call.
- **Crowding:** No starter-idea overlap. LaunchDarkly ships test data sources and an ldcli dev server; OpenFeature has an in-memory provider; Unleash has bootstrap files. No Flagsmith entrant seen for this.
- **Flagsmith surfaces:**
  - CLI: `flagsmith environment document` - snapshot environment as offline fixture (checked)
  - CLI: `flagsmith evaluate --js / --test` - frontend state fixture, assert flag state (checked)
  - SDK: `offline_handler / LocalFileHandler / default flag handler` - serve fixture to SDK in tests (checked)
- **Needs a live check:**
  - Which server SDKs actually ship LocalFileHandler in current releases
  - Whether the JS/React client SDKs can be fully offline from the exported document
  - Whether Free Cloud allows a second environment for per-PR clones
- **Reviewer confidence:** medium. Collected from 6 statements across 4 source slices; 43 first-hand evidence entries of 50.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/launchdarkly/react-client-sdk/issues/30 - Asks for a MockedProvider so Storybook and tests can supply flag values without contacting LaunchDarkly; 21 thumbs-up, 22 comments, closed.
  - [first-hand] https://github.com/launchdarkly/jest-launchdarkly-mock/issues/12 - Asks for mocking of the Node server SDK; 30 thumbs-up, 8 comments, open since Sept 2021; commenters say they need it and one has been fighting it for days.
  - [first-hand] https://github.com/launchdarkly/jest-launchdarkly-mock/issues/56 - Asks for Vitest support; author ported the library into their monorepo by renaming jest to vi; 9 thumbs-up, 6 comments, open since Apr 2023.
  - [first-hand] https://github.com/launchdarkly/jest-launchdarkly-mock/issues/13 - Asks for mocking of the JS client SDK; 6 thumbs-up, 6 comments, open (seen in issue list only; body not read).

### E2. Flagged code ships with one state untested - KEEP-RESCOPED

A feature goes out behind a flag with only the 'on' path (or only the 'off' path) tested. The other state breaks when the flag is flipped.

- **Verdict:** The both-states-untested problem is real and unsolved, but Flagsmith's role is only a read-only snapshot, so it must be framed as a PR guard that runs the suite once per flag state against a pinned snapshot, not as test generation alone.
- **Narrowed to:** A PR guard that reports and drafts tests for the untested flag state, using E1's fixture generator. Not a generic mock library.
- **Real problem (strong):** Eight first-hand accounts across six years (HN threads, including two on Flagsmith's own 2020 launch thread, and a contractor's post). First-hand, but spread across vendors and team sizes; none is a Flagsmith issue.
- **Small-team fit (high):** Small teams have no QA function, and coding agents now repeat the mistake.
- **Track 02 fit (moderate):** Uses the CLI to pin state and reads the project's flags, but the heavy work is running tests and writing test cases. Flagsmith is the state source, not a system the agent changes. Approval is PR review. Weaker than the rollout tools.
- **What Flagsmith does today:** Offline mode and local-file handler pin flag state for server SDKs (https://docs.flagsmith.com/clients/server-side); CLI `environment document`, `evaluate --js` and `evaluate --test` exist (https://github.com/Flagsmith/flagsmith-cli). Nothing runs both states, detects which state lacks a test, or enforces it in CI.
- **What is still unsolved:** Detecting which flag state in a PR has no test, running the suite under each pinned state, and reporting the difference.
- **What the agent does:** Triggered by a PR that adds or reads a flag. It lists the flags touched, snapshots production state with the CLI, runs the suite under the production snapshot and again with each touched flag forced to its other value, and reports which state fails or has no covering test. It may draft missing tests onto the PR branch. A person reviews the added tests; the output is a PR comment with a flag-by-state matrix.
- **Plan limits:** none found.
- **How to show it:** Sample service with a flag whose 'off' path has a seeded bug; the PR guard shows green under the production snapshot and red when the flag is forced the other way, then proposes the missing test.
- **Crowding:** Partly adjacent to the 'PR reviewer' starter idea (E4) but a different check. No competitor generates or enforces both-state tests (per the chunk). kcprabin/Flagsmith_Agent is a release-readiness agent and may touch this.
- **Flagsmith surfaces:**
  - CLI: `flagsmith environment document` - pin production flag state for test runs (checked)
  - CLI: `flagsmith flag list / evaluate --test` - find flags and their states (checked)
  - SDK: `offline_handler / LocalFileHandler` - run tests against the pinned state (checked)
- **Needs a live check:**
  - How reliably an agent can force a flag in arbitrary test frameworks without per-repo setup
- **Reviewer confidence:** medium. Collected from 1 statements across 1 source slices; 9 first-hand evidence entries of 10.
- **Evidence (first-hand first):**
  - [first-hand] https://news.ycombinator.com/item?id=49228581 - Launching behind a flag often skips integration and end-to-end testing, so the flagged path stays untested until launch. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=24931446 - On the Bullet Train (now Flagsmith) thread: asks how to test when three or more flags touch the same component and the combinations multiply. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=24928722 - Same thread: asks whether every flag permutation must be tested for a flag spanning front end and back end, and how to choose. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=35897591 - With permanent overlapping flags the UI has to be checked with one flag, both and none, and it gets worse as more overlap. (HN Algolia API, read twice.)

### E3. Pull requests, tickets and editors do not show the flags a change touches - KEEP-RESCOPED

A reviewer cannot see which flags a diff adds, reads or removes, or their current state. Linking a flag to its ticket and pull request is manual, and there is no editor integration.

- **Verdict:** Only the PR-diff half is worth building: reading the diff, posting flag state and creating the flag-to-PR link are all possible through the API, but the Linear/Trello and editor-extension members have no user demand or Track 02 shape.
- **Narrowed to:** A PR flag-awareness bot (diff scan, per-environment state, last-reference and unknown-key warnings, auto-link), built as the reporting half of the E4 reviewer. Drop Linear/Trello and the editor extension.
- **Real problem (moderate):** The strongest Flagsmith signal is ticket linkage (discussion #2133, 7 upvotes, second-hand; flagsmith-jira-integration #37, #34; GitLab picker #8552). The 'PR shows flags its diff touches' ask comes from competitor Action issues, with no request in Flagsmith's tracker. Linear/Trello (S8-21) is competitor docs only; editor extension (S8-05) has no Flagsmith request.
- **Small-team fit (medium):** Cheap to adopt on one repo; value grows with the number of flags. Small teams use GitHub far more than Jira.
- **Track 02 fit (moderate):** Real read and write work through the CLI/API (list features, create external-resource link). A human approves any follow-up write. Overlaps strongly with the E4 reviewer, so the value is in being the same tool.
- **What Flagsmith does today:** GitHub integration links a flag to an issue or PR by hand from the feature's Link tab (https://docs.flagsmith.com/third-party-integrations/project-management/github); Jira integration is SaaS-only (https://docs.flagsmith.com/third-party-integrations/project-management/jira). The API has POST /api/v1/projects/{project_pk}/features/{feature_pk}/feature-external-resources/ with types GITHUB_ISSUE, GITHUB_PR, GITLAB_ISSUE, GITLAB_MR (swagger). Nothing reads the diff. Flagsmith/ci Action feeds Code References.
- **What is still unsolved:** Scanning a diff for flags added, read or removed, posting their per-environment state, warning on 'last reference removed' and 'key not found', and creating the link without a person clicking through four steps.
- **What the agent does:** Runs on each pull request. It lists the project's features, matches them against the diff, and reads each flag's state per environment. It posts one comment with flags added, read and removed, and warns when the last reference to a flag is removed or a key does not exist in Flagsmith. It creates the flag-to-PR link through the API automatically; any create, archive or enable waits for a person.
- **Plan limits:** Not documented. External-resource link requires the GitHub integration to be installed on the Flagsmith org; self-hosted needs a self-created GitHub app. If the link write is unavailable on Free, the comment alone still works.
- **How to show it:** Sample repo and seeded project; a PR that adds one flag, reads another and deletes the last use of a third. The bot comment shows the three cases with states, and the flag appears linked in the Flagsmith UI.
- **Crowding:** Overlaps the 'PR reviewer' starter idea. LaunchDarkly and DevCycle ship PR-diff Actions. Flagsmith/ci Action and Code References already cover reference counts (GitHub only).
- **Flagsmith surfaces:**
  - CLI: `flagsmith flag list` - list features to match against the diff (checked)
  - API: `POST /api/v1/projects/{project_pk}/features/{feature_pk}/feature-external-resources/` - link flag to PR (checked)
  - API: `GET /api/v1/projects/{project_pk}/features/{feature_pk}/code-references/` - check remaining references (checked)
  - GitHub integration: `Flagsmith GitHub app` - Flagsmith posts later state comments on linked PRs (checked)
- **Needs a live check:**
  - Whether feature-external-resources writes work on Free Cloud with the GitHub app installed
  - Whether linking without the GitHub app is accepted for GITHUB_PR URLs
  - Exact comment Flagsmith posts after a link (not verified from docs)
- **Reviewer confidence:** medium. Collected from 4 statements across 2 source slices; 7 first-hand evidence entries of 20.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/138 - Open, 5 thumbs-up, 3 comments: the Action rebuilds its Docker image on every run (over a minute); a commenter is considering removing it from PR workflows.
  - [first-hand] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/121 - Open, 0 comments: user wants flags found in a PR written to the Jira custom field, because the Jira app only connects flags manually.
  - [first-hand] https://github.com/DevCycleHQ/feature-flag-pr-insights-action/issues/24 - Closed, 1 comment: user asks for no comment when nothing changed, because bot comments make PRs messy; vendor added an option.
  - [first-hand] https://github.com/Flagsmith/flagsmith-jira-integration/issues/37 - User cannot read the flag fields in Jira automations, so cannot trigger follow-up work when a ticket with a flag is marked Done. Open.

### E4. Deciding whether a change deserves a flag - KEEP-RESCOPED

Small teams have no rule for which changes go behind a flag. It is decided ad hoc at review time, or not at all.

- **Verdict:** Evidence shows the decision is real but supports only a reviewer with team-editable rules that can also say 'a flag cannot protect this', not a generic 'wrap risky code in flags' bot, for which no one asked in the first-hand material.
- **Narrowed to:** A PR reviewer driven by a repo rules file whose differentiators are: configurable categories, explicit 'flags cannot protect this' cases, and the Flagsmith-side creation, naming and linking after approval. Merge with E3's diff scan and E5's wire-and-verify.
- **Real problem (weak):** Six first-hand items, mostly opinion: a solo developer's own when-to-flag rules (dev.to), HN comments that schema changes are hard to flag, and that small teams can skip flags. The only request for a tool is Unleash MCP #51 (configurable risk categories), closed when the tool was dropped. Everything else is vendor material. This is a starter idea, and earlier rounds found little first-hand demand for it; that holds.
- **Small-team fit (medium):** The question is real for small teams, but they also doubt they need flags at all, and there is no reviewer to spare.
- **Track 02 fit (moderate):** Flagsmith does real work only after approval (create flag, link, optionally apply). The classification itself is an LLM judgement over code, so the Flagsmith part is thin unless wrapping, naming conventions and the flag creation are the main output.
- **What Flagsmith does today:** Flagsmith docs have a 'When to use Feature Flags' best-practice page (https://docs.flagsmith.com/best-practices) but no classifier, skill or app. The MCP server has create_feature and related tools but no review step. The GitHub integration only links flags.
- **What is still unsolved:** A repo-local, editable rule set applied to a diff, with a stated reason, an honest 'no flag, this needs a different safeguard' verdict (migrations, irreversible changes), and an approved creation and wrapping.
- **What the agent does:** Runs on a PR. It reads a team-editable risk file from the repo and scores the diff, then comments flag or no flag with the matching rules. It never flags on its own. On approval it creates the flag through MCP or CLI with the team's naming and tags, wraps the code in a commit, and links the PR. The human reads one comment with verdict, reasons and the exact flag it will create.
- **Plan limits:** none found for feature creation. Change requests are paid, so the agent's own approval gate is the control.
- **How to show it:** Sample repo PR with a payment call, a schema migration and a copy change. The reviewer says flag, no-flag-flag-cannot-help, and no-flag, with reasons from the rules file; on approval the flag appears in Flagsmith and the diff is wrapped.
- **Crowding:** Organisers' starter idea ('PR reviewer that wraps risky code in flags'). LaunchDarkly ships should-flag-change skill and Release Autopilot; Unleash has featureops skill; kcprabin/Flagsmith_Agent (created 25 Nov) checks whether risky changes are guarded. Expect many entrants.
- **Flagsmith surfaces:**
  - MCP: `create_feature / feature-state tools (hosted server mcp.flagsmith.com)` - create the flag after approval (checked)
  - CLI: `flagsmith flag create/list` - create and check naming collisions (checked)
  - API: `POST .../feature-external-resources/` - link flag to the PR (checked)
- **Needs a live check:**
  - Whether the hosted MCP key is full organisation admin on Free, which affects the safety story
  - How consistent LLM scoring is across runs on the same diff
- **Reviewer confidence:** medium. Collected from 3 statements across 3 source slices; 8 first-hand evidence entries of 13.
- **Evidence (first-hand first):**
  - [first-hand] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer with a few thousand MAU spells out his own when-to-flag rules (money paths, third-party APIs on the critical path, segment rollouts; not small, irreversible or pre-launch changes). Two reader comments agre
  - [first-hand] https://news.ycombinator.com/item?id=44822233 - Commenter says they have never needed more than on/off and that a platform is unnecessary without A/B tests, gradual rollouts or a metrics platform. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=29282658 - Runs homegrown flags: fine for showing a tab, but risky changes with schema changes are hard to flag without cluttering the code. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=46447224 - Separates two uses: hiding unfinished code (an env var is enough, build it) and rollouts or A/B tests (buy it). (HN Algolia API, read twice.)

### E5. From ticket to flag, code and rollout plan is assembled by hand - KEEP-RESCOPED

Going from a feature request to a created flag, wired code and a rollout plan is several manual steps, with launch preconditions kept in one person's head. Agents that create a flag stop there, and the flag is never evaluated.

- **Verdict:** No first-hand request exists for 'ticket to flag plus plan' (evidence is vendor-voiced), but the one concrete gap, an agent that creates the flag and never wires or verifies it, can be built as a wire-and-verify loop.
- **Narrowed to:** Wire-and-verify agent: create flag, add the check, exercise both states, confirm evaluation for the intended identity, list unmet launch preconditions, propose rollout. Skip tracker integrations.
- **Real problem (weak):** Evidence is second-hand: PostHog's Q4 objective quoting its own usage data ('many of those flags are never evaluated'), a Reflag Linear agent post and a LaunchDarkly GitHub agent with 8 stars. No Flagsmith user or issue asks for it. S6-28 (preconditions) has two first-hand HN/dev.to incidents but is weak. Earlier rounds' finding of thin first-hand demand for this starter idea holds.
- **Small-team fit (high):** Small teams use coding agents heavily and have no release process, but the ticket-tracker front end is mostly Jira/Linear, which Flagsmith does not cover.
- **Track 02 fit (strong):** Creates and changes a Flagsmith flag through MCP or CLI, checks it with CLI evaluation, and stops for approval before production. The verification step is the part not already shipped by Flagsmith.
- **What Flagsmith does today:** Flagsmith ships an official coding-agent prompt that sets up an experiment end to end and a hosted MCP server with create_feature and feature-state tools (https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server). The MCP has no flag evaluation; the CLI `flagsmith evaluate --identity` shows the result and reason (https://github.com/Flagsmith/flagsmith-cli). Nothing verifies that the flag is wired and evaluated.
- **What is still unsolved:** After creation: adding the SDK check, running the code with the flag on and off, confirming the targeting gives the intended identity the intended value, and proposing a rollout. Flag description holds preconditions but nothing blocks enabling.
- **What the agent does:** Given a ticket or a prompt, it drafts a plan: flag name, type, default and targeting, code change, test on and off, rollout steps and a short precondition list (translations, dependent flag, notice). On approval it creates the flag in a non-production environment, wires the check, runs the code with the flag forced both ways, and confirms with `flagsmith evaluate` that a named test identity gets the intended value. Production enablement and any precondition it cannot check wait for a person. Output is a PR, a verification table and the unmet preconditions.
- **Plan limits:** Change requests are paid, so the tool provides its own approval gate and records approver and time. Flag evaluation analytics are off by default and lag 30 to 60 minutes, so 'confirm the evaluation was recorded' must use the CLI or a local run, not usage counts.
- **How to show it:** Seeded project and sample app; from a one-line ticket the agent creates the flag in development, wires the check, shows the app behaving both ways, evaluates for a named identity, and posts the rollout plan with two unmet preconditions.
- **Crowding:** Organisers' starter idea ('feature request to flagged rollout'); Flagsmith's own agent prompt; PostHog plans exactly this verification skill (not shipped); LaunchDarkly GitHub agent, Reflag Linear agent. Heavy crowding.
- **Flagsmith surfaces:**
  - MCP: `create_feature, feature state tools` - create flag and set targeting (checked)
  - CLI: `flagsmith evaluate --identity --trait` - verify intended value and reason (checked)
  - API: `POST .../feature-external-resources/` - link flag to PR or issue (checked)
- **Needs a live check:**
  - Whether `evaluate` reflects a just-created flag without cache delay
  - Which MCP tools exist for feature creation in the current tool list (call tools/list)
- **Reviewer confidence:** medium. Collected from 3 statements across 3 source slices; 2 first-hand evidence entries of 9.
- **Evidence (first-hand first):**
  - [first-hand] https://news.ycombinator.com/item?id=37090308 - Engineer shipped English-only copy behind a flag and warned that a second language was a legal requirement in one country; the product manager enabled it anyway for a big US customer, and within hours an angry customer c
  - [first-hand] https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m - Engineering manager: an undocumented dependency between two flags meant enabling one alone broke the feature; he now says cross-system flag dependencies must be written where people will see them.
  - [second-hand] https://reflag.com/blog/coding-agent-feature-flags - Reflag describes a Linear agent that creates flags from issues, manages targeting and posts access changes as comments.
  - [second-hand] https://github.com/launchdarkly/launchdarkly-github-agent - A GitHub Agent HQ agent that, when assigned to an issue or PR, detects rollout candidates and creates the flag; 8 stars.

## T9. Kill-switch drill and propagation check

### D7. The dashboard says one thing and users get another; kill switches are never exercised - KEEP-RESCOPED

A flag is flipped and the application does not react, or local and remote evaluation disagree, while health checks stay green. A kill switch that has never been tested may be slow or broken when it is needed.

- **Verdict:** The kill-switch drill is buildable with Flagsmith as the flipped, measured object (probe flag plus the Edge API and environment document), but only as a propagation probe; the dashboard-display and SDK-infrastructure statements fail test 3.
- **Narrowed to:** Kill-switch drill and propagation probe: flip a probe flag, measure arrival through each path the user's services use, plus a local-versus-remote consistency check. Exclude dashboard state display and SDK streaming fixes.
- **Real problem (moderate):** First-hand: a dev.to platform lead whose billing kill switch did nothing for 3h40m, two solo-founder posts, and many first-hand 'flag change not reflected' reports on Flipt, GrowthBook, flagd and PostHog. Flagsmith-specific: #2186 and local-evaluation override reports (staff, long-running). Several posts promote a vendor.
- **Small-team fit (high):** The kill switch is the main reason small teams use flags and is rarely exercised.
- **Track 02 fit (moderate):** Flagsmith is the thing driven (flag flip via API, reads through the SDK endpoint and environment document), but the interesting measurement happens in the customer's services; a weak fit if it has to instrument arbitrary apps. Judge it honestly as a probe tool with an agent report, not a pure Flagsmith agent.
- **What Flagsmith does today:** Real-time updates over server-sent events are an Enterprise feature and apps must opt in; without them SDKs and the Edge Proxy poll, default 60 seconds. https://docs.flagsmith.com/performance/real-time-flags . SDK evaluation analytics are off by default and lag 30-60 minutes (per earlier notes). Environment webhooks send FLAG_UPDATED on a change, but nothing reports that a change reached a given client. Local versus remote bucketing mismatch for percentage splits is tracked in #2186 and #6317.
- **What is still unsolved:** No measurement of time-to-effect through each path an application actually uses, no scheduled test of the kill switch, no consistency check between local and remote evaluation.
- **What the agent does:** On request or on a schedule, the agent flips a dedicated probe flag in a drill environment and polls each path: the SDK API endpoint, the environment document for local-evaluation clients, and any registered service health endpoint that echoes the flag value. It records time-to-arrival per path and instance, flags any path that never changes, and compares remote versus local evaluation for a sample of identities. The report states whether the kill switch meets a target such as 60 seconds and what polling interval would. Drills in production need approval each time; real kill-switch flags are never touched.
- **Plan limits:** Real-time SSE is Enterprise, so the demo compares polling configurations and reports what real-time would change. Everything else works on Free.
- **How to show it:** Run three small simulated services with 5s, 30s and 60s polling and one that reads the flag only at boot; flip the probe and show a table of arrival times and the boot-time service that never changes.
- **Crowding:** No competitor found shipping an end-to-end delivery check. Flagsmith's own roadmap around real-time updates could narrow it.
- **Flagsmith surfaces:**
  - CLI: `flagsmith flag update <probe> --enable/--disable` - flip probe flag (checked)
  - API: `GET /api/v1/flags/ (SDK API) and /api/v1/environment-document/` - observe propagation per path (checked)
  - webhook: `FLAG_UPDATED environment webhook` - timestamp of change (checked)
  - CLI: `flagsmith evaluate --identity` - remote vs local comparison sample (checked)
- **Needs a live check:**
  - Edge API cache or propagation delay after a write
  - Whether /api/v1/flags/ and the environment document are cached at the CDN
  - Rate limits when polling at one second on Free
- **Reviewer confidence:** medium. Collected from 7 statements across 5 source slices; 27 first-hand evidence entries of 33.
- **Evidence (first-hand first):**
  - [first-hand] https://github.com/flipt-io/flipt/issues/2981 - 1 thumbs-up, 4 comments. A disabled boolean flag may still opt users in through a rollout; wants any indication that it is not as disabled as it looks.
  - [first-hand] https://github.com/flipt-io/flipt/issues/3618 - 8 comments. Boolean flags always show as enabled in the list, which users and a maintainer call confusing.
  - [first-hand] https://github.com/flipt-io/flipt/issues/3080 - 3 thumbs-up. Author, not affected personally, notes that with one deployment per environment and similar URLs people could mix them up; asks for a production warning label. Shipped.
  - [first-hand] https://github.com/orgs/flipt-io/discussions/4141 - User comment: expressing environments through segments risks enabling a feature in prod by forgetting a condition or picking 'any' instead of 'all'.

## T10. Migration to Flagsmith with a parity check

### G1. Outgrowing env-var, YAML or database-table flags and migrating by hand - KEEP-RESCOPED

A small team starts with flags in environment variables, a config file or a table, outgrows it, and then moves every flag and call site to a platform by hand.

- **Verdict:** Real and unsolved by Flagsmith (nothing reads env-var/YAML/table flags), but as written it is the Track 04 'Move us to Flagsmith' starter idea; it passes only if built as a runnable migration tool with its own scanner, approval gate and shadow-compare check, not a skill file.
- **Narrowed to:** A migration tool for homegrown flags (env vars, YAML, DB table) to Flagsmith whose differentiator is the deterministic scan, an approved mapping plan, and a dual-read parity report. Treat the code rewrite as secondary. Build it with G2 as one tool.
- **Real problem (moderate):** Strong, mostly first-hand pain about outgrowing env-var/YAML/table flags (Kin blog, two solo-dev posts, HN comments), but those accounts mostly describe moving to Flipper, a vendor or a home-built table, not to Flagsmith, and none asked for an automated mover. The migration step itself is evidenced thinly (one FeatBit thread).
- **Small-team fit (high):** Env vars and a table are where startups start; the speakers are startups and solo founders; small teams have nobody to run a migration project.
- **Track 02 fit (moderate):** Flagsmith does real work (creates features, per-environment state, segments, then evaluates). The risk is category: the organizers listed 'Move us to Flagsmith: inventory a homegrown or competitor flag setup and migrate it' under Track 04 (Agent Skills), so the natural packaging is a skill. A Track 02 version must be an executable agent or CLI tool with deterministic scanning, a machine-readable mapping plan, an apply step against the API, and a parity report, not a SKILL.md.
- **What Flagsmith does today:** No importer for env vars, YAML or tables. Only a LaunchDarkly importer exists (https://docs.flagsmith.com/administration-and-security/data-management/import-from-launchdarkly). Bulk feature import/export endpoints exist (api swagger /api/v1/features/create-feature-export/, /feature-import/{environment_id}). The CLI can create features, variants, segments, environments and projects (https://github.com/Flagsmith/flagsmith-cli README). No migration skill or tool in the Flagsmith org (repo list checked).
- **What is still unsolved:** Finding ad-hoc flag reads in a repo, mapping them to Flagsmith features with per-environment values, creating them, routing reads through the SDK, and checking the old and new sources agree.
- **What the agent does:** Triggered by 'migrate this repo's flags to Flagsmith'. It scans the repo for env-var flag reads, YAML keys and flag-table queries, and writes a mapping plan (flag name, type, per-environment value, call sites) to a file. A human edits and approves the plan; only then does the tool create features, multivariate options and environment values in Flagsmith. It then opens a PR that routes reads through the Flagsmith SDK while a shadow wrapper compares old and new values, and prints a parity report. Removing the old source is a second, separately approved step.
- **Plan limits:** None found for creation: environments, features, mv-options, segments, feature-segments (segment overrides), tags and identity overrides all have endpoints on Free and open source. Free allows 1 project, so the tool must migrate one repo or service into one project with environments as the separation. 50,000 requests a month limits shadow-compare load. No native change requests on Free, so the approval gate lives in the tool (plan file plus PR).
- **How to show it:** Sample app with 6 to 8 flags read from FLAG_* env vars, a YAML file and a small table across dev/staging/prod. Run the tool, approve the plan, show the features and environment values appear in a seeded Flagsmith project, merge the PR, and show the shadow report with one deliberately mismatched flag caught.
- **Crowding:** Direct overlap with the Track 04 starter idea (many entrants will ship a migration skill). Prior art: Unleash migrate-gitlab-flags skill, GrowthBook claude-statsig-to-growthbook-sdk-migrator, LaunchDarkly Labs statsig-to-ld-agent, DevCycle feature-importer. None found for homegrown sources to Flagsmith.
- **Flagsmith surfaces:**
  - CLI: `flagsmith feature create / feature variant add / environment create / segment create / flag update` - creating the migrated flags and per-environment values (checked)
  - CLI: `flagsmith evaluate --identity --trait` - reading back what the SDK resolves for the parity report (checked)
  - API: `POST /api/v1/projects/{project_pk}/features/ and /api/v1/environments/` - bulk create via the API when the CLI lacks a field (for example required metadata, flagsmith-cli#93) (checked)
- **Needs a live check:**
  - Whether the CLI can set per-environment values and variants in one pass, or the tool must fall back to the featurestates API
  - Required-metadata projects fail on feature create via CLI (flagsmith-cli#93)
  - Request budget of shadow comparison on Free (50,000 a month)
- **Reviewer confidence:** medium. Collected from 2 statements across 2 source slices; 9 first-hand evidence entries of 14.
- **Evidence (first-hand first):**
  - [first-hand] https://www.kin.com/careers/tech-blog/from-yaml-to-flipper-the-evolution-of-feature-flag-tooling-at-kin/ - Kin (a startup) went YAML file, then env vars in a secrets manager, then Flipper. Two patterns coexisted and usage was hard to see, so they added a wrapper that reports reads to Datadog and a RuboCop rule. The author lis
  - [first-hand] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer went YAML file, DB row, third-party service (deleted after two weeks), then a Postgres table with a wrapper, admin page and audit log.
  - [first-hand] https://dev.to/raxxostudios/feature-flags-without-a-vendor-the-minimal-setup-i-ship-3md2 - Solo founder: changing an env-var flag triggers a rebuild of two to five minutes, which he calls unacceptable in an emergency, so emergency flags moved to an edge config store. Post dated Jul 9, year not shown.
  - [first-hand] https://news.ycombinator.com/item?id=41944171 - A single flags table works at first; as the flag count grows, reporting ends up in a messy spreadsheet (OpenFeature thread, 194 points, 64 comments). (HN Algolia API, read twice.)

### G2. Switching flag vendors means rewriting call sites and re-creating flags - KEEP-RESCOPED

Moving from one flag tool to another means inventorying flags, re-creating them, and rewriting every SDK call. Importers exist only for some sources and can silently change behaviour.

- **Verdict:** Strong, verified, current problem (four open correctness bugs in the Flagsmith LaunchDarkly importer, no post-import check, no other sources), but the code-rewrite half is the Track 04 starter idea and weakly tied to Flagsmith; keep only the import-parity verifier and gap-filling importer.
- **Narrowed to:** An import-parity verifier and repair tool: evaluates a sample of identities against the source flag definitions and Flagsmith, reports each mismatch with its cause, and proposes approved fixes. Optional second source (a generic JSON or CSV) and an OpenFeature-provider codemod are extras, not the core.
- **Real problem (strong):** Open importer bugs are first-hand from outside users in Oct and Nov 2026 (#8721 AND vs OR segments, #9033 0% on multivariate rule overrides, #9032 segment overrides linked to another environment's segment) plus staff bug #8047 (inverted on-but-serving-false flags). Switching-vendor pain has six first-hand HN accounts and vendor importers that document what they skip. Caveat: some reporters may be contributors reading code, not migrating customers.
- **Small-team fit (medium):** One-off per team, but cost-driven vendor moves at Series A/B are common and a small team has nobody to audit imported rules by hand.
- **Track 02 fit (strong):** A read-only comparison of source and Flagsmith evaluations per flag, environment and identity, then proposed fixes through the API behind human approval, is an agent working on the user's behalf with Flagsmith doing real work (segments, overrides, evaluation). The SDK-call codemod half has little Flagsmith content and is the Track 04 starter idea, so it should be an optional extra, via the OpenFeature Flagsmith provider.
- **What Flagsmith does today:** Importer is in the dashboard and API (POST /api/v1/projects/{pk}/imports/launch-darkly/). Docs list environments, boolean and multivariate flags and archived flags, and tell users to check the result by hand and warn import overwrites existing environments and flags (https://docs.flagsmith.com/administration-and-security/data-management/import-from-launchdarkly). Source shows it also creates tags, segments, segment overrides, individual targets as identities and identity overrides (https://github.com/Flagsmith/flagsmith/blob/main/api/integrations/launch_darkly/services.py), so the docs understate it. Bugs #8721, #9033, #9032, #8047 are all OPEN (checked 2026-11-26); dependent-flag import spike #8508 is closed. OpenFeature providers exist: Flagsmith/js-sdk-contrib libs/providers/flagsmith and flagsmith-client, flagsmith-openfeature-provider-python, -kotlin, and flagsmith-openfeature-swift-provider (org repo list).
- **What is still unsolved:** No check that imported flags evaluate the same as the source, no importer for any source except LaunchDarkly, and no code rewrite. Volunteers have offered fixes for #8721, so the bug list itself may shrink; the verifier remains useful because docs say to check by hand.
- **What the agent does:** After a LaunchDarkly import (or after its own import from a LaunchDarkly JSON export), it reads the source flag definitions and the Flagsmith project, builds a sample of synthetic and real identity contexts, and evaluates every flag in every environment on both sides. It reports each disagreement with the likely cause (segment rule joined with AND, 0% variations, wrong-environment segment link, inverted toggle). It proposes corrective segment or override edits as a diff. A human approves each fix and then the per-environment cut-over. The final output is a per-flag parity table.
- **Plan limits:** None found for the endpoints needed. The importer creates one Flagsmith project per LaunchDarkly project (docs wording), and Free allows 1 project, so the demo should use a single-project fixture; whether a multi-project import fails on Free is untested. Free has no change requests, so approval is the tool's own gate. The Free API key is full organisation admin, so keep the verifier read-only by default and write only after approval.
- **How to show it:** Seed a Flagsmith project by running the importer (or the tool's own importer) on a LaunchDarkly fixture that reproduces the four bugs: a segment with two rules, an on-but-serving-false flag, a multivariate rule override, a segment override. Run the verifier, show the mismatch table, approve fixes, re-run to show all green. The LaunchDarkly side can be an exported JSON evaluated by a small reference evaluator or LaunchDarkly's file/test-data mode, so no LaunchDarkly account is required for the demo.
- **Crowding:** Migration is a Track 04 starter idea, so many entrants may submit a skill; a parity verifier is a different shape and none was found among competitors (S8-26: no vendor offers one). Competitor prior art: LaunchDarkly Labs statsig-to-ld with agent skill, GrowthBook Statsig migrator subagent, Unleash migrate-gitlab-flags skill, DevCycle importer, Reflag done-for-you migration. Open bug issues are visible to all entrants and volunteers have fixes in flight. Sub-statements S5-13 (SDK generation renames, little Flagsmith content) and S2-27 (upgrade snapshots, evidence is other vendors) should not be pursued; S2-27's before/after evaluation snapshot is a cheap extra built on the same evaluator.
- **Flagsmith surfaces:**
  - CLI: `flagsmith evaluate --identity --trait` - Flagsmith side of the parity check (checked)
  - CLI: `flagsmith segment get / segment update --rules / flag get --segment --identifier / flag update` - reading rules and overrides and applying approved fixes (checked)
  - API: `POST /api/v1/projects/{project_pk}/imports/launch-darkly/` - optionally running the stock importer first (checked)
  - API: `/api/v1/projects/{project_pk}/segments/, /api/v1/features/feature-segments/, /api/v1/projects/{project_pk}/features/{feature_pk}/mv-options/, /api/v1/environments/{environment_api_key}/edge-identity-overrides, /api/v1/projects/{project_pk}/tags/` - creating segments, overrides, multivariate options, identity overrides and tags when importing from other sources (checked)
- **Needs a live check:**
  - Whether the importer works on Free when the LaunchDarkly account has more than one project
  - Whether flagsmith evaluate with traits matches SDK server-side evaluation for segment operators (percentage split, semver, IN)
  - How to evaluate LaunchDarkly rules for a context without a LaunchDarkly SDK key
  - Whether the importer's identity targets need edge identities enabled
- **Reviewer confidence:** medium. Collected from 9 statements across 6 source slices; 28 first-hand evidence entries of 55.
- **Evidence (first-hand first):**
  - [first-hand] https://news.ycombinator.com/item?id=36153871 - Team found LaunchDarkly 'extremely expensive' and its calls spread through the codebase, so they built a GPT-4 based removal tool and published it (Show HN: LaunchDarkly Remover). (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=31748961 - An in-house system needed one engineer; migrating it to LaunchDarkly took a team more than a year and support was poor. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=34707581 - Moved from a LaunchDarkly subscription costing thousands of dollars a month to a $29 GrowthBook plan with no loss of capability. (HN Algolia API, read twice.)
  - [first-hand] https://news.ycombinator.com/item?id=43654405 - Team replaced Firebase feature flags with GrowthBook as part of moving anything that costs real money off Firebase. (HN Algolia API, read twice.)

## Dropped

| ID | Problem | Why |
|---|---|---|
| A7 | Flag keys and values are unchecked strings in code | Fails test 3: the natural solution is a CI linter or type generator that only reads Flagsmith's list of flag names, deterministic code an agent adds little to, with thin Flagsmith-user evidence (test 1). |
| B5 | Per-pull-request preview environments have no matching flag configuration | Fails test 1 (no Flagsmith first-hand request; one Unleash thread answered with a context-field constraint) and test 3 (clone on PR open and delete on close is a CI script, not an agent decision). |
| B7 | Changes that must happen together are made one flag at a time | Fails test 1 (staff-voiced demand, closed unbuilt) and test 2 in part (flag dependencies went GA 6 Nov 2026 and tags group flags); grouped apply with rollback is better folded into the B1 tool, and a freeze guard has only vendor-reported demand. |
| C8 | Keys and tokens used by automation are broad and long-lived | Fails test 4 and 3: Flagsmith cannot narrow a Free key (role-scoped keys are Scale-Up+), and a credential broker is infrastructure, not agent work; its only useful part is the C3 allow-list. |
| E8 | Flag changes are not visible next to errors and monitoring during an incident | Fails tests 1 and 4: no first-hand account of a team struggling to find the flag, small-team fit is low, and the audit log returns no history on Free and open source so the tool would have to build its own journal. |
| E9 | Cannot tell what is driving metered flag usage and cost | Fails tests 2 and 3: Flagsmith's usage dashboard and usage-data API already attribute requests by project, environment and SDK, and the remainder is a repo linter that barely touches Flagsmith. |
| F8 | Slicing, exporting and re-analysing experiment results | Fails test 4: slicing and re-analysis need raw events, which Flagsmith's API never returns and which on Cloud sit behind a bring-your-own warehouse that needs Scale-Up or Enterprise. |
| F10 | Concurrent experiments share users and nobody can see it | Fails test 1 for the target (low small-team relevance, no Flagsmith evidence) and test 4 for the core (overlap needs per-identity exposures, which Flagsmith does not return). |
| F13 | Choosing what to test and writing a testable hypothesis | Fails test 3: Flagsmith barely participates (only a free-text hypothesis field), and test 1: the evidence is vendor material and a GrowthBook staff issue with no first-hand request. |
| F14 | Non-engineers cannot run page tests without an engineer | Fails tests 1 and 3: the evidence is about PostHog and GrowthBook visual editors, none is Flagsmith, and a PR-based flow still needs an engineer so it does not solve the stated problem. |
| G3 | Long path from sign-up to a first working flag | Fails test 1 (thin, mostly old evidence about other vendors, one 2024 Flagsmith comment) and the natural solution is a Track 04 onboarding skill or installer rather than a Track 02 agent. |
| G4 | No packaged agent workflows for Flagsmith; the MCP server lacks intent-level tools | Mostly a list of platform gaps only Flagsmith can close (skills pack, llms.txt, CLI backlog, MCP tool filters, self-host parity), and the one user-visible problem (agents failing to toggle) was fixed in #7052; fails test 1 for a standalone entry, and the skills-pack half is Track 04. |
| G5 | Rolling out a model or prompt change with a quality signal | Fails test 1: two short first-hand mentions and otherwise vendor content or hypothetical examples; the build is also the organizers' 'roll out the winning variant after approval' starter idea with an LLM theme. |
| G6 | User data is sent to the flag vendor without anyone reviewing it | Fails test 1 (the evidence shows data exposure steers tool choice, not that teams lack a review of what they send) and test 2 in part (Flagsmith documents transient traits and identities for privacy-sensitive data). |
| G7 | Flag tools show evaluations, not whether a feature was adopted | Fails test 1: the evidence is vendor positioning and feature-request board titles, with no first-hand account of someone joining exposure with usage by hand; the buildable part also needs a warehouse or analytics source outside Flagsmith. |

## Set aside before review

These collected statements were not sent to review because an agent or tool built on Flagsmith could not address them.

- **Targeting features missing from the product itself (operators, stickiness, dependencies, app-version targeting):** Missing constraint operators force workaround encodings; Percentage rollouts hash a fixed identifier; no control over stickiness; Every evaluation must carry all user attributes; Targeting by app version for mobile releases; One flag should follow another; Flag prerequisites are missing, or invisible when testing; Flags that depend on other flags are tracked in application code
- **SDK and runtime behaviour (server rendering, late identity, many workers, multiple projects, OpenFeature exposure standard, shell use):** Server-rendered apps flicker or block while client flags load; Flag-gated UI flickers or breaks with server rendering; Flags in Next.js App Router: flicker or hand-built server plumbing; SDKs stumble when the user is only known after start-up; Local evaluation across many workers or serverless functions; One client SDK cannot read several projects or environments; OpenFeature has no standard for experiment exposure, so teams hand-roll it; Using flags from shell scripts, scheduled jobs and infrastructure code
- **Cost and effort of self-hosting:** Running the flag service yourself costs more than expected; Self-hosting a flag server is extra infrastructure for a tiny team; Self-hosted analytics and audit data grows until it hurts; Self-hosted upgrades and syncs depend on hand-written scripts
- **Quality of the vendor's API, CLI and docs:** The management API behaves inconsistently for anyone scripting it; API documentation and specs disagree with real behaviour; Flag CLIs and APIs behave badly in unattended scripts
- **Non-engineers editing flags in file-based tools (Flagsmith has a dashboard):** Non-engineers cannot change flags in file-based tools
