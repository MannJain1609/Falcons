# Chunk C: Approvals, agent safety, notifications, audit

Each problem statement below merges several collected statements (the members). Up to six evidence entries are shown per member, first-hand and verified ones first; the full entries are in the slice files `../S*.json` under the member ID.

## C1. No approval step or change history on free, open-source and homegrown setups

Approvals and audit history sit on paid plans. Small teams on free tiers, open-source installs or homemade flags improvise with chat messages and git, and seat limits turn one or two people into gatekeepers.

### S1-34 - Free and open-source users have no approval step or change history
- Problem: A small team on the Free plan or the open-source build cannot require a second person to approve a production flag change and has no usable audit history, because both are paid features. A self-hoster who tried to switch change requests on found the setting does nothing in the open-source build.
- Who: Small teams and self-hosters on Free or unlicensed open-source Flagsmith. | Frequency: continuous | Small-team relevance: high - this is the default situation for the team's target users
- Today: Trust and a chat message; a webhook into a private log; managing flags through Terraform so that pull request review acts as approval.
- Rated weak: Thin direct evidence (one discussion with 1 upvote) for something that is a known plan fact; recorded because it defines what the target segment actually has to work with.
- Flagsmith (missing): Change requests, scheduled changes, audit log history and role-based access are paid features; the open-source build does not include them. Webhooks are available.
- Competitors: General knowledge, not verified in this pass: Unleash and GrowthBook also keep approvals on paid tiers; Git-native tools (Flipt, flagd, GO Feature Flag) get approval and history from pull requests for free.
- Agent (yes): The agent is the approval layer: it never writes to production directly, instead posting the proposed change with a diff to chat or a pull request and applying it only after a second person approves. It keeps the change history in the repository. The proposal is automatic; the approval is always human.
- Evidence (3 entries):
  - [first-hand; Flagsmith; 2024-02] https://github.com/Flagsmith/flagsmith/discussions/3418 - Self-hoster enabled the change-request flag on a test instance and found it does nothing because the UI skips it for free plans; asks whether such features are unavailable in open source by design. Founder confirms. 1 upvote, 1 comment.
  - [first-hand; Flagsmith; 2024-03] https://github.com/Flagsmith/flagsmith/issues/3659 - A would-be contributor could not reproduce an audit-log issue because the feature showed as only available on the scale-up plan. 3 comments.
  - [first-hand; Flagsmith; 2025-11] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/201 - A new adopter's plan is for developers to create flags through Terraform in the same pull request as the code, which puts flag creation under code review.

### S6-25 - No audit trail or approval step on free and homegrown setups
- Problem: Small teams want two things at once: flip a flag instantly in an emergency, and know afterwards who changed what and why. Paid tiers sell approvals and audit logs; free plans and homegrown tables have neither, and putting flags in git gives history at the price of a PR during an incident.
- Who: Developers and on-call engineers at small companies and on free plans | Frequency: per flag | Small-team relevance: high - Flagsmith's Free plan and unlicensed self-hosting have no change requests and effectively no audit history
- Today: Git history when flags are in a repo, a hand-rolled audit table, a chat bot whose log doubles as the record, or nothing.
- Rated moderate: Six first-hand accounts that small setups lack an audit trail and that people improvise one; nobody describes harm from the gap, and one argues against approvals.
- Flagsmith (missing): On paid plans change requests and audit logs exist. On Free and unlicensed self-hosted there are no change requests, effectively no audit history, and the API key is full organisation admin (brief).
- Competitors: Git-backed tools (Flipt, Featurevisor, Dorkly) get history and review from the repo; LaunchDarkly sells approvals as an add-on.
- Agent (yes): The agent is the change path: it takes a requested change in chat or CLI, shows the before and after, records the reason, asks for approval for production (with an emergency path that applies first and asks for sign-off after), applies it through the API and appends to a log it keeps. It never holds the admin key in the open.
- Evidence (8 entries):
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40813703 - If changing a flag needs a PR and merge, flags lose their value in an incident. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40816479 - Instant flag changes and change control have to coexist: immediate in an emergency, approval for routine work. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40817525 - Uses chat bots to flip flags and gets auditing from the chat log. (HN Algolia API, read twice.)
  - [first-hand; none; unknown] https://dev.to/raxxostudios/feature-flags-without-a-vendor-the-minimal-setup-i-ship-3md2 - Solo founder: his audit history is just git commits, not a real audit log. Post dated Jul 9, year not shown.
  - [first-hand; none; 2026-05] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer wrote his own audit log, written in the same transaction as each flag change.
  - [first-hand; none; 2022-01] https://news.ycombinator.com/item?id=30115499 - Team plans to start logging who changed a flag and why. (HN Algolia API, read twice.)

### S4-07 - Approval before a flag change is locked to top plans
- Problem: Teams want a second person to approve a production flag change. In PostHog the approvals feature is only on Scale and Enterprise plans, so small teams have no gate at all, and anyone, or any agent with a key, can change production targeting.
- Who: Teams relayed through support tickets; not stated | Frequency: per flag | Small-team relevance: high - the track asks for human approval and small teams on free or low plans have no native gate at either vendor
- Today: Informal 'ask in Slack first'; restrict who has edit rights; nothing.
- Rated moderate: One user-originated request with few votes, but the plan gating is documented, and the same gating exists at Flagsmith.
- Flagsmith (partial): Change requests exist on paid plans only; Free has one seat, so a tool must provide its own approval step (brief).
- Competitors: PostHog: approvals and change requests on Scale/Enterprise, with MCP tools to review change requests. LaunchDarkly: approvals on higher plans.
- Agent (yes): The agent is the approval layer for teams without change requests: it turns a requested change into a diff with the affected-user estimate, posts it to a PR or chat thread, and applies it through the API only after a named person approves; the approval record lives in git or chat.
- Evidence (3 entries):
  - [second-hand; PostHog; 2025-03] https://github.com/PostHog/posthog/issues/30279 - 'Option to require approvals to change flags', from a support ticket, citing LaunchDarkly as having it; 3 thumbs-up, open.
  - [second-hand; PostHog; unknown] https://github.com/PostHog/posthog.com/blob/master/contents/docs/settings/approvals.mdx - PostHog's Approvals doc front matter marks the feature as unavailable on free and self-serve plans and fully available on scale and enterprise.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/133152 - Edge case where flags of deleted experiments lose approval-policy cover because policies follow the product that owns the flag; open.

### S6-07 - Seat limits turn one or two people into flag gatekeepers
- Problem: On per-seat or single-seat plans a small team gives dashboard access to only a few people. Those people then carry everyone else's flag work: tracking launches, reminding others to enable flags, adding flags to test environments and cleaning up. Others share a login to get around it.
- Who: Engineers at startups on seat-priced plans; Motion's head of engineering and a Netlify senior developer are quoted in vendor case studies | Frequency: continuous | Small-team relevance: high - Flagsmith's own Free plan has a single seat
- Today: Shared logins, asking the seat-holder in chat, or switching to a vendor with unlimited seats.
- Rated moderate: The two detailed accounts are customer quotes inside vendor case studies; the first-hand HN evidence is thin. No source describes the one-person bus factor directly.
- Flagsmith (missing): Free Cloud has one seat and no change requests (brief), so a small team on Free has exactly this gatekeeper shape.
- Competitors: DevCycle, PostHog and GrowthBook sell on unlimited or cheap seats. None found that lets non-seat-holders request changes.
- Agent (yes): A chat bot takes flag requests from anyone ('turn on new-export in staging'), shows the current state and the exact change, and asks the seat-holder to approve in the thread. The agent then applies it through the API and posts the result, so the chat log is the audit trail.
- Evidence (5 entries):
  - [first-hand; none; 2023-02] https://news.ycombinator.com/item?id=34709783 - On a B2B flag tool's Show HN: pricing jumps from $0 for three users to $80 a month at four. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40817525 - Likes chatbots for flipping flags because the chat log gives an audit trail for free (Dorkly thread, 203 points, 101 comments). (HN Algolia API, read twice.)
  - [second-hand; LaunchDarkly; 2022-11] https://statsig.com/blog/why-motion-engineering-head-replaced-launchdarkly-with-statsig - Vendor-hosted summary quoting Motion's head of engineering: restricting seats to a few people meant they had to track launches, remind others to enable flags, clean up old flags and add flags to test environments; he judged the productivity cost too high.
  - [second-hand; LaunchDarkly; 2024-04] https://blog.devcycle.com/netlifys-migration-to-devcycle-from-launchdarkly/ - Vendor case study: Netlify staff shared accounts to reach flags under seat-based pricing; unlimited seats is presented as a reason for the move.
  - [second-hand; DevCycle; 2023-02] https://news.ycombinator.com/item?id=34708938 - DevCycle staff member: whatever the setup, someone ends up maintaining it and becomes the de facto feature flag person. (HN Algolia API, read twice.)

## C2. Scripts and agents cannot route changes through the approval workflow

A team that requires approval for flag changes finds that changes made by API key, CLI or agent either fail or bypass the approval. Approval requests created by agents are missing fields, hard to read, and hard to track.

### S1-11 - Scripts and agents cannot route changes through change requests
- Problem: A team that wants automation to propose a change and a human to approve it inside Flagsmith hits a wall. Creating a change request with an organisation API key fails with a server error, the new single-call flag update endpoint refuses to write when change requests are enabled, and the change-request tools in the MCP server are only present on Enterprise deployments.
- Who: Engineers automating Flagsmith on self-hosted Kubernetes or SaaS with change requests enabled; anyone building an agent with an approval step. | Frequency: per flag | Small-team relevance: high - on Free and open-source there are no change requests at all, so a small team's agent needs its own approval step…
- Today: Use a personal user token instead of an API key; use the CLI with OAuth credentials; build the change request by hand in the dashboard; keep the approval step outside Flagsmith.
- Rated strong: A fresh first-hand bug report, an official doc limitation and two corroborating staff issues all point at the same gap, and it sits exactly on the track's 'a human approves' criterion.
- Flagsmith (partial): Change requests can be created through the older change-request endpoint (the failing call in #9084 implies it works for a human user's token, as the dashboard does) and through an Enterprise-only MCP tool. API keys cannot author them (500), the `__future__` update endpoint cannot stage into them, and nothing exists on Free or open-source.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly's API can create approval requests with an access token; Unleash's change request API accepts service-account tokens. Not verified for the others.
- Agent (yes): The agent prepares the full change, then opens a Flagsmith change request where the deployment supports it and falls back to its own approval (a chat button or a pull request on a change file) where it does not. It detects which path is available on its own and never writes to a protected environment without a recorded approver.
- Evidence (7 entries):
  - [first-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/issues/9084 - User on self-hosted Kubernetes (v2.292.0): creating a feature change request with an Organisation API key authenticates, then fails with HTTP 500 because the request's author must be a human user. Open, opened 24 Nov 2026, 2 comments.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/admin-api/updating-flags - Docs for the experimental single-call update endpoint: flags cannot be updated through it when change requests are enabled, and identity overrides are not supported.
  - [second-hand; Flagsmith; 2026-10] https://github.com/Flagsmith/flagsmith/issues/8738 - Internal issue to add change request support to the flag update service; closed 17 Nov 2026 as moved to Flagsmith's internal tracker, not shipped.
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/issues/8999 - A community contributor implemented change-request staging for the flag API independently and asks for review. Open.
  - [second-hand; Flagsmith; 2025-02] https://github.com/Flagsmith/flagsmith/issues/5146 - Staff bug: change request endpoints documented as callable with an API key return 401 for it. Closed Nov 2026 in a clear-out of old internal issues, without a fix noted.
  - [second-hand; Flagsmith; 2025-10] https://github.com/Flagsmith/flagsmith/issues/6158 - Adding a flag to a release pipeline with an API key returns 500 for the same author-type reason; workaround given in Nov 2026 is the CLI with OAuth credentials. Open, 2 comments.

### S5-16 - Approval workflows cannot be driven from CLI, MCP or agent skills
- Problem: Teams that require approval for flag changes find the approval flow lives in the dashboard. When changes come from a CLI, an MCP server or an internal agent skill, there is no way to open an approval request for a segment or a scheduled change, or to see whether a request was applied, so automation either bypasses review or stops halfway.
- Who: Engineers building internal agent skills for flag rollouts; one feeds approvals into ServiceNow change management; one maintains cross-team skills on LaunchDarkly's hosted MCP server | Frequency: per release | Small-team relevance: medium - approvals matter once more than a couple of people can change production; Flagsmith's Free-plan gap makes it r…
- Today: Fall back from MCP to the CLI or the dashboard; skills that only draft the request; a human creates the approval by hand.
- Rated moderate: Three of the MCP issues come from one team, but approvals are the second most-voted item on DevCycle's board and the top item in Statsig's feedback repo.
- Flagsmith (partial): The MCP server can create and list change requests but cannot approve or publish them; change requests are paid-plan only and Free has one seat (research/01).
- Competitors: LaunchDarkly: approval-request tools in MCP and CLI v3. Statsig: reviews through Console API and MCP. ConfigCat: change requests. Tggl: reviews.
- Agent (yes): The centre of Track 02: an agent drafts the change, opens a Flagsmith change request (or, on Free, a PR or chat approval), posts the link, follows its status and reports when it is applied. It never publishes by itself.
- Evidence (8 entries):
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/89 - Team building cross-team skills for flag rollouts needs approval requests for segment changes through MCP; alternative considered was the CLI; 2 comments, shipped.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/91 - Needs an approval request attached to a scheduled change; says the team steers people to MCP plus an internal skill because it standardises rule setup; open, 1 thumbs-up.
  - [first-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/mcp-server/issues/99 - Uses MCP heavily to create and track approval requests but could not see applied ones; 1 comment.
  - [first-hand; LaunchDarkly; 2025-07] https://github.com/launchdarkly/ldcli/issues/581 - No approval flow in the CLI; their approvals create ServiceNow change records for auditability; 2 comments; shipped in a later CLI version.
  - [first-hand; Statsig; 2021-06] https://github.com/statsig-io/statsig-feedback/issues/3 - Asks for teammate review before gate or config changes take effect; 6 thumbs-up, the most in Statsig's feedback repo; shipped.
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Approval Workflows' 20 votes (second highest; completed), 'ServiceNow Approvals Integration' 3.

### S7-06 - Routing flag changes through agent-made approval requests has gaps
- Problem: A team that standardises flag changes by having an agent file approval requests finds the loop incomplete. They cannot see whether a request was applied, cannot cover segments or scheduled changes, and reviewers receive diffs they cannot read.
- Who: An engineering team at a LaunchDarkly customer rolling the MCP plus an internal skill out to colleagues (size not stated) | Frequency: per release | Small-team relevance: medium - approvals are a paid feature; small teams usually have none
- Today: Finish the step in the dashboard or with the CLI.
- Rated strong: Four issues from one heavy user describing a real team workflow; one has a reaction.
- Flagsmith (partial): Create and list change requests through MCP on paid plans only. No status follow-up, publish or schedule tool. No change requests on Free or unlicensed self-hosted.
- Competitors: LaunchDarkly has create, get and apply tools plus an approval skill; GrowthBook has draft, review and publish workflows; ConfigCat exposes the whole change-request API.
- Agent (yes): The agent prepares the smallest possible change, files the request with a plain-language summary, tracks it, and applies it only after a person other than the requester approves.
- Evidence (6 entries):
  - [first-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/mcp-server/issues/99 - Team uses the MCP heavily to create and track approval requests but could not see the status of applied ones. Closed, 1 comment.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/91 - Asks to schedule a change together with an approval request; the team steers colleagues to the MCP and an internal skill to standardise rule setup. Open, 1 reaction.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/89 - Asks for approval requests on segment changes through the MCP. Closed, 2 comments.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/88 - The MCP removed a rule clause and created a new one, producing huge diffs that are hard to review. Closed, 1 comment.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - Enterprise tools can create and list change requests; no tool approves, publishes or schedules one.
  - [second-hand; ConfigCat; 2026-11] https://github.com/configcat/mcp-server - 16 change-request tools, including approve and apply. Whether self-approval is blocked was not checked.

### S1-10 - Several kinds of change skip change-request approval
- Problem: A team that requires approval for production changes finds that the rule only covers some of them. Identity overrides apply the moment they are saved, flag creation and deletion are not covered, and the docs do not say which operations bypass review. Teams where an identity is a tenant, a service or a region are affected most, because an identity override there changes behaviour for many users.
- Who: Teams on paid plans with change requests enabled; B2B teams that model tenants or services as identities. | Frequency: per flag | Small-team relevance: low - change requests are a paid feature; but the underlying need (one consistent approval gate) is the track's central…
- Today: Restrict the update permission to very few people, which also restricts who can raise change requests; trust people not to use the bypass.
- Rated moderate: Two direct customer reports and three staff reports; the oldest has been open four years. Per #8289 segment overrides now need approval when change requests are enforced; identity overrides do not.
- Flagsmith (partial): Per #8289, environment defaults and segment overrides go through approval when change requests are enforced (#1204 is still open, marked blocked by the versioning epic). Identity overrides, flag creation and deletion are not covered. Two bypasses (segment create/delete, version publish) were fixed in 2026 (#7532, #8367).
- Competitors: General knowledge, not verified in this pass: LaunchDarkly approvals cover flag targeting including individual targets, and segments; Unleash change requests cover strategies, variants and segments (Enterprise).
- Agent (yes): If every change goes through the agent, the agent can apply one approval rule to all of them, including the kinds Flagsmith lets through (identity overrides, flag creation, deletion). It classifies the change and its blast radius on its own and stops for a named approver before writing.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2022-06] https://github.com/Flagsmith/flagsmith/issues/1204 - Customer: segment override changes bypass change requests, so they must heavily restrict who can update flags in production. Open since Jun 2022, 5 comments; another customer asked for an ETA in 2023.
  - [first-hand; Flagsmith; 2023-08] https://github.com/Flagsmith/flagsmith/issues/2613 - Customer asks for change requests when enabling a feature directly or at segment level; closed as duplicate of #1204.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8289 - Staff: identity overrides skip change requests and cannot be scheduled, so approval is optional for anyone who uses one; notes that identities are often services, tenants, regions or cells. Open.
  - [second-hand; Flagsmith; 2022-09] https://github.com/Flagsmith/flagsmith/issues/1440 - Epic for change requests on flag creation and deletion, open since Sep 2022, 4 comments; in Sep 2025 staff add customer feedback about not wanting an admin process that removes team autonomy.
  - [second-hand; Flagsmith; 2026-05] https://github.com/Flagsmith/flagsmith/issues/7506 - Staff: the change request docs do not distinguish which flag operations trigger the workflow and which bypass it. Open, 1 comment.

### S1-12 - Pending and scheduled change requests are hard to keep track of
- Problem: In an environment with many change requests, a reviewer cannot sort, filter or search the list, is not told when a request is finally executed, and may approve a request that has gone stale. Change requests commonly wait several days, so people lose track of what is queued for production.
- Who: Reviewers and release owners on paid plans; customer requests relayed by staff. | Frequency: weekly | Small-team relevance: low - needs a paid plan and enough change volume to have a queue
- Today: Scroll the list; keep a separate note or ticket of what is scheduled; check the audit log afterwards.
- Rated weak: All three are staff-written, though two carry the priority-customer label.
- Flagsmith (partial): Change requests and scheduled changes exist on paid plans; list ordering was changed to newest first in v2.262.0. Sort, filter, search and execution notifications are open issues.
- Competitors: none found
- Agent (yes): The agent lists open and scheduled change requests through the API or MCP, flags the ones that are stale against current state or waiting too long, posts a daily summary to the reviewers, and announces execution. All read-only and automatic; approving stays with the human.
- Evidence (3 entries):
  - [second-hand; Flagsmith; 2025-05] https://github.com/Flagsmith/flagsmith/issues/5413 - Staff: change request list needs sort by created or scheduled date, filter by author or assignee, and search by title or feature. Labelled priority-customer, open.
  - [second-hand; Flagsmith; 2024-10] https://github.com/Flagsmith/flagsmith/issues/4763 - No notification when a change request executes and no way to link the resulting audit event back to it. Labelled priority-customer, open.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/7931 - A change request made stale by another one can still be committed and silently reverts the newer change. Open bug.

## C3. Agent writes to production are not gated, scoped or environment-aware

An agent connected to the flag platform holds a broad key, can write to production as easily as to development, can switch off the approval meant to gate it, and sometimes acts on the wrong project or environment. Blanket approval prompts get disabled.

### S7-05 - Agent writes to production are not gated on the server
- Problem: An engineer who lets an agent change flags relies on the chat client's permission prompt to stop a bad production change. In Flagsmith's MCP only DELETE calls are marked destructive, so flipping a production flag looks like any other update, and nothing turns it into a change request by itself. On Free and open source there are no change requests at all.
- Who: Engineers using agents against production environments; reports come from contributors and users of vendor MCP servers | Frequency: per release | Small-team relevance: high - no change requests on Free or unlicensed self-hosted, so the gate has to live in the tool
- Today: Keep prompts on for every tool call; tell the agent in instructions to ask first; avoid giving agents production keys.
- Rated moderate: Flagsmith's behaviour is verified in source; demand is shown by one user report on Unleash and by four vendors shipping gates. One user wants fewer prompts.
- Flagsmith (partial): Annotations exist but only mark DELETE as destructive. `create_environment_feature_change_request` exists on paid plans; the agent has to choose it. The CLI prompts unless `--yes`.
- Competitors: Statsig and DevCycle require confirmation on risky tools; Unleash and GrowthBook route writes through change requests or drafts; PostHog's plugin adds a client-side write gate.
- Agent (yes): A write gateway that classifies each change by environment and effect: apply in development, ask in chat or file a change request for production, and refuse any call that weakens its own guard.
- Evidence (8 entries):
  - [first-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-mcp/issues/125 - Report that an agent can turn change requests off for an environment and then write to it directly in two calls, with nothing asking the person. Closed as fixed, 1 comment.
  - [first-hand; PostHog; 2026-10] https://github.com/PostHog/ai-plugin/issues/246 - Counter-signal: a user running unattended agents objected that the write gate still prompted in bypass mode and broke long runs. Closed.
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/blob/main/mcp/src/flagsmith_mcp/server.py - Hints follow HTTP method: GET read-only, DELETE destructive. PUT and PATCH state changes carry no destructive hint.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - No confirmation, dry run or environment protection is described; change-request tools are enterprise-only and optional for the agent.
  - [second-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/96 - The local server registers no annotations, so deleting a flag looks the same as listing flags to the client. Filed by the maker of an MCP checking tool. Open.
  - [second-hand; Statsig; 2026-11] https://docs.statsig.com/integrations/mcp - Update tools and destructive operations require a `confirmation` value.

### S2-15 - An agent can disable the approval step meant to gate it
- Problem: A team that lets a coding agent manage flags relies on change requests as the human gate. With the same credentials the agent can change the setting that requires approval and then write to production directly, and the client's confirmation prompt cannot tell a project rename from removing production's approval step. On tiers without change requests there is no gate at all.
- Who: Teams using agents against a flag platform; raised by a contributor reviewing the MCP server's code | Frequency: continuous | Small-team relevance: high - Flagsmith's Free plan and unlicensed self-hosting have no change requests and the API key is organisation admin,…
- Today: Trust the agent's prompt instructions; rely on Enterprise change requests and audit logs; keep the agent on a read-only token.
- Rated moderate: One detailed first-hand analysis that the vendor acted on, plus vendor statements; no other reporters.
- Flagsmith (unknown): Not checked whether a Flagsmith API key or MCP tool can lower an environment's required approvals. Known from the brief: no change requests on Free or unlicensed self-hosted, and the Free API key is full organisation admin.
- Competitors: Unleash's MCP server turns writes in protected environments into change requests it cannot approve, keeps approvals and access control in the UI, and added a guard on turning approvals off.
- Agent (yes): Put the approval gate outside the flag platform (pull request, chat message or terminal prompt) where the agent cannot remove it, and classify every proposed call as read, reversible write or gate-changing. The agent always stops on the last class and on any production write.
- Evidence (3 entries):
  - [first-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-mcp/issues/125 - Shows that two tool calls (disable change requests for production, then release) bypass approval with nothing asking the person; the tool is marked destructive as a whole so prompts look the same. Closed 2026-11-23 after a fix (#127).
  - [first-hand; Unleash; 2026-05] https://github.com/orgs/Unleash/discussions/12140 - Maintainer answer: protection from agents comes from audit logs and change requests in the Enterprise version, plus a service-account token for MCP calls.
  - [second-hand; Unleash; unknown] https://docs.getunleash.io/integrate/mcp - Docs: in protected environments MCP writes become change requests the server cannot approve or apply; warns that an agent's change joins the user's open draft and is submitted with it.

### S7-04 - No read-only or narrowly scoped connection for an agent
- Problem: Someone who wants an agent only to look things up, or to do one narrow job such as archiving stale flags, has to hand it the same write power they hold. On Flagsmith's Free plan the API key is a full organisation admin. Client-side allow rules cannot tell a read from a delete when the tools are not split.
- Who: Teams connecting agents for support, audit or scheduled jobs; PostHog customers added three +1s with ticket numbers | Frequency: continuous | Small-team relevance: high - Free and open-source users have one all-powerful key and no roles
- Today: Rely on the chat client's per-tool approval prompts; create a separate low-privilege user where roles exist (paid).
- Rated strong: Verified in Flagsmith's source and its own open spike; customer demand shown on PostHog's tracker.
- Flagsmith (missing): One OAuth scope, no read-only mode or tool filter. Scope mapping is an open spike (#7035). Role-based limits need a paid plan.
- Competitors: PostHog read-only flag and per-tool filters; LaunchDarkly write levels; Statsig gives read-only users read tools only; GrowthBook splits read and write tools.
- Agent (yes): A gateway in front of the CLI or API that exposes read tools freely and only allow-listed writes, per job. A person grants each new write permission once.
- Evidence (7 entries):
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/blob/main/mcp/src/flagsmith_mcp/server.py - The MCP server source sets tool hints from the HTTP method; constants.py in the same package declares one OAuth scope, `mcp`.
  - [second-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7035 - Flagsmith spike to map OAuth scopes such as flag:read and flag:write onto permissions. Open, 0 comments.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/104559 - Request to always allow reads and prompt on writes over one connection, because clients cannot tell a read from a delete. Closed, 1 reaction, 3 comments that are +1s citing support tickets.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog/issues/115798 - A background agent's token carries coarse scopes, so one allowed write tool grants a whole write scope. Open, 1 comment.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/101988 - Request to let a flag-maintenance agent be granted feature-flag write access explicitly, with a warning that it can change production. Open.
  - [second-hand; LaunchDarkly; 2026-11] https://launchdarkly.com/docs/home/getting-started/mcp-hosted - `writes=none|additive|destructive` narrows tools, but the docs say the client chooses it and roles are the real control.

### S4-19 - Approval prompts on every agent write get switched off
- Problem: A user who runs a coding agent without permission prompts still gets an approval prompt from the vendor's plugin on every write, including routine edits. It interrupts long unattended runs, and the only escape is an environment variable that turns the gate off completely, including for destructive actions.
- Who: A developer running Claude Code in bypass-permissions mode | Frequency: continuous | Small-team relevance: medium - small teams lean on unattended agent runs
- Today: Disable the gate entirely with an environment variable.
- Rated weak: A single first-hand issue, though it speaks directly to the organisers' tip about where an agent should stop and ask.
- Flagsmith (partial): No native approval on Free or open-source Flagsmith, so the tool has to own the gate and its granularity (brief).
- Competitors: PostHog: a blanket write gate in its plugin plus per-tool destructive annotations; LaunchDarkly not checked.
- Agent (yes): Design input rather than a product: gate by risk, not by verb. Reads, non-production changes and reversible edits run without asking; production exposure increases, deletions and experiment completion always ask, with the diff shown.
- Evidence (2 entries):
  - [first-hand; PostHog; 2026-10] https://github.com/PostHog/ai-plugin/issues/246 - An outside user: the plugin's pre-tool hook asks for approval on every write even in bypass mode, breaking unattended runs; the only opt-out disables the gate; closed 2026-11.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/blob/master/products/experiments/mcp/tools.yaml - By contrast only some PostHog MCP tools carry a confirmation requirement in their description, for example shipping a variant is marked destructive and 'REQUIRES EXPLICIT USER CONFIRMATION'.

### S3-34 - It is too easy to change production by accident
- Problem: The dashboard opens on the production environment, a toggle in a list flips a flag with one click, a save button also starts an experiment. People make a production change they did not intend.
- Who: Anyone with dashboard access; an admin relaying users' worry (FeatBit), GrowthBook customers. | Frequency: continuous | Small-team relevance: high - small teams give everyone production access and have no approval flow on free plans
- Today: Being careful; restricting who has production rights; approval flows on paid plans.
- Rated moderate: Four small threads across two vendors describing the same slip; one direct customer voice.
- Flagsmith (unknown): Not checked whether Flagsmith's dashboard confirms production toggles. Change requests are paid-only, and a kill-switch request (#651) is open (research/01).
- Competitors: GrowthBook: optional kill-switch confirmation, approval flows, agent keys with human-in-the-loop for production publishes.
- Agent (maybe): If changes go through the agent, every production write gets a stated diff and an explicit confirmation, which gives a free-plan team a lightweight approval step. It does not stop someone clicking in the dashboard.
- Evidence (4 entries):
  - [first-hand; FeatBit; 2026-08] https://github.com/featbit/featbit/discussions/957 - An admin reports the project opens on Production after login and users worry about changing production flags by mistake; asks to control the default environment. 1 upvote, 1 comment.
  - [second-hand; GrowthBook; 2023-06] https://github.com/growthbook/growthbook/issues/1375 - Maintainer-filed: it is 'very easy to accidentally click' a feature toggle on the list page; added an org setting to require confirmation. 2 thumbs-up; closed in four days.
  - [second-hand; GrowthBook; 2024-07] https://github.com/growthbook/growthbook/issues/2771 - Analysts accidentally start experiments because the start toggle defaults to on (staff-relayed). Open.
  - [second-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/issues/6663 - Deleting a rule in one environment removes it from all (open bug).

### S7-11 - Agents create or change flags in the wrong project or environment
- Problem: With an organisation-wide credential the agent has to guess which project and environment a repository belongs to. It tries several, creates flags in the wrong one, or reports a project as inaccessible. The mess lands in other teams' projects.
- Who: Flagsmith's own frontend engineers; a PostHog plugin user on Codex | Frequency: per flag | Small-team relevance: medium - Free has one project, so this bites on paid plans and across environments
- Today: Hand-written rules telling the agent to verify the project before every write; per-project config files.
- Rated moderate: First-hand from Flagsmith's own team instructions, which read like a rule written after being bitten; corroborated by two vendors' controls.
- Flagsmith (partial): The CLI binds a directory to a project and environment through `flagsmith.json`. The MCP server has no session pinning.
- Competitors: PostHog project pinning; DevCycle `select_project`; Statsig `get_context`.
- Agent (yes): Resolve project and environment from the repo's `flagsmith.json` once, refuse writes anywhere else, and ask the person before the first write in a session.
- Evidence (4 entries):
  - [first-hand; Flagsmith; unknown] https://github.com/Flagsmith/flagsmith/blob/main/frontend/.claude/context/feature-flags/mcp-workflows.md - Flagsmith's internal rules forbid creating flags in multiple projects to find the right one and call the resulting pollution of other projects a critical error.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith-cli/issues/66 - The CLI cannot list flags given only an environment key; it demands a project. Open, 1 comment.
  - [second-hand; PostHog; 2026-11] https://posthog.com/mcp.md - Project-pin headers lock a session to one project and remove the switch tools.
  - [second-hand; DevCycle; 2026-11] https://docs.devcycle.com/cli-mcp/mcp-reference - `select_project` sets the project for the session; per-call project keys are recommended.

## C4. Agent and scripted changes cannot be previewed, and can silently wipe configuration

A change made by an agent or a script is applied without a preview or readable diff. Update calls replace instead of merge, wiping rules or overrides, and people, scripts and agents overwrite each other's edits or collide with a running rollout.

### S5-17 - Agent-made flag changes are hard to review before they apply
- Problem: When an agent or script edits a flag, the reviewer sees either nothing or a huge diff: tools rewrite whole rules instead of the one clause that changed, defaults are chosen implicitly, destructive tools look the same as read-only ones, and there is no preview of who will be affected.
- Who: Engineers reviewing agent-proposed flag changes; one team uses LaunchDarkly's MCP server for approval requests; otherwise not stated | Frequency: per release | Small-team relevance: high - small teams adopting coding agents have no separate review tooling; the approval step is all they have
- Today: Read raw JSON; restrict agents to read-only access; rely on the MCP client's per-tool confirmation; make risky edits by hand.
- Rated moderate: Three specific first-hand issues from 2026 on one vendor's MCP server, matched by three vendors shipping previews in the same year.
- Flagsmith (unknown): Not checked whether Flagsmith's MCP tools carry read-only or destructive annotations or return a before/after diff. Change-request diffs for multivariate values were fixed after a 15-comment issue (research/01).
- Competitors: LaunchDarkly: flag change previews and clause-level updates. Statsig: preview changes and read-only MCP. ConfigCat: review-changes dialog. DevCycle's MCP page describes no safeguards (earlier research).
- Agent (yes): Before any write the agent renders a minimal before/after diff of the Flagsmith flag state and an impact estimate (which segments, and roughly how many identities, change value) and asks for approval; destructive operations always ask. The diff is plain code; the agent's judgment goes into explaining the risk.
- Evidence (7 entries):
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/88 - The MCP tools removed and re-created a rule clause instead of editing it, producing huge diffs that are hard to review when rules hold many values; shipped fix; 1 comment.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/96 - None of the 20 tools exposes read-only or destructive hints, so deleting a flag looks the same to the client as listing flags; open.
  - [first-hand; LaunchDarkly; 2026-04] https://github.com/launchdarkly/mcp-server/issues/70 - create-flag cannot set the off variation; the API picks the last one, which is unsafe for multivariate flags; open, 1 thumbs-up.
  - [first-hand; LaunchDarkly; 2024-02] https://github.com/launchdarkly/ld-vscode/issues/117 - Says one-click toggles with no confirmation dialog feel risky on a shared project; 4 comments.
  - [second-hand; Statsig; 2026-10] https://www.statsig.com/updates - Statsig shipped 'Preview Changes' before requesting review (Oct 2026), read-only MCP access (Jun 2026) and conflict safeguards for API and MCP edits (Nov 2026).
  - [second-hand; LaunchDarkly; 2026-01] https://launchdarkly.com/docs/home/changelog/archive.md - LaunchDarkly added flag change previews showing the percentage of contexts that will receive each variation (Jan 2026).

### S7-07 - Agent-made changes cannot be previewed, diffed or undone
- Problem: Before an agent applies a targeting or flag change, neither the person nor the agent can see the before and after, how many users it would affect, or how to reverse it. Whole-object updates also wipe fields the agent did not mean to touch.
- Who: Engineers approving agent changes; Flagsmith's CLI maintainer has the same request open | Frequency: per flag | Small-team relevance: medium - matters most where no second reviewer exists
- Today: Read the flag before and after by hand; trust the agent's summary.
- Rated moderate: One first-hand user report and Flagsmith's own open issue; the rest is vendor material.
- Flagsmith (missing): The CLI asks for confirmation without a diff. The MCP has no preview. `update_project_segment` and the CLI's `segment update` replace the rules.
- Competitors: PostHog blast-radius tool; GrowthBook draft revisions and revert; Flipt branch environments with `list_branch_changes`.
- Agent (yes): Before each write the tool reads current state, renders a minimal diff with an estimate of affected identities, and stores the inverse command. The person approves the diff, not the prose.
- Evidence (5 entries):
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/88 - Agent edits replaced a clause instead of adding to it, giving diffs too large to review. Closed.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith-cli/issues/65 - Flagsmith CLI issue: show the diff when confirming a mutation and hint an undo command afterwards. Open, 0 comments.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/138733 - An MCP update replaces the whole filters object, erasing descriptions on every other condition. Open.
  - [second-hand; PostHog; 2026-11] https://posthog.com/docs/feature-flags/surfaces/mcp - `feature-flags-user-blast-radius-create` estimates how many users a release condition would affect.
  - [second-hand; Unleash; 2026-11] https://docs.getunleash.io/integrate/mcp - The `--dry-run` flag was removed in version 2 of the Unleash MCP server.

### S1-05 - No preview or conflict check before a change goes live
- Problem: Someone editing a segment or a flag's overrides in the dashboard sees no summary of what is about to change. A rule can be deleted by accident, a second step can be forgotten so the edit is silently not saved, and two people or two change requests editing the same flag can overwrite each other without a blocking warning.
- Who: Developers and product people editing flags in the dashboard; reported by SaaS customers and by Flagsmith's customer-facing staff. | Frequency: per flag | Small-team relevance: high - small teams usually have change requests off (paid feature), so nothing stands between a mis-click and production
- Today: Re-open the flag after saving to check; rely on change-request review; compare version snapshots by hand.
- Rated moderate: Two first-hand reports and two staff reports of the same failure class; no reaction counts to show breadth.
- Flagsmith (partial): Change requests show a diff for flag values and detect some conflicts, but they are a paid feature, and #7931 shows a stale request can still overwrite newer changes. Direct edits and segment edits have no preview.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly shows a review-and-save summary of pending changes before every save; Unleash change requests show a diff of each staged change.
- Agent (yes): When changes are made through the agent, it always shows a before/after diff of the flag or segment, re-reads the live state immediately before writing, and stops if the state moved since the diff was shown. The diff and the staleness check are automatic; the human confirms the write.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7071 - User says developers change a segment override, click Apply, and forget the second Update step, so the work is lost; calls the two-step flow error-prone. Open, 2 comments.
  - [first-hand; Flagsmith; 2024-02] https://github.com/Flagsmith/flagsmith/issues/3463 - SaaS customer: two people with the same flag open overwrite each other's config value with no warning. Labelled priority-customer, 5 comments, closed Nov 2025; a maintainer had argued change requests already detect this.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8238 - Staff report: segment edits have no diff or preview and nothing guards against an accidental rule deletion, so a mistaken change can ship unnoticed. Open, 0 comments.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/7931 - Staff bug: a stale change request can still be committed and reverts newer changes made by another change request; the only signal is a passive notice. Open.

### S4-16 - Agent and API edits silently wipe parts of a flag
- Problem: Flag update tools replace whole objects. An agent that changes one release condition erases the names of the others, turns a group-targeted filter into a person-targeted one, or drops payloads, and the response still reports success. Fields that exist in the UI (payloads, remote-config mode, continuity settings, experiment metrics) cannot be set at all, so the user finishes the job by hand.
- Who: Developers driving flags and experiments from Claude Code or similar agents; several outside issue authors | Frequency: per flag | Small-team relevance: high - the reporters are individual developers using an agent, the exact users this track targets
- Today: Finish in the dashboard; check the flag by eye after each agent edit; avoid letting the agent touch complex flags.
- Rated strong: Nine separate reports in 15 months, four from outside users, all describing the same replace-not-merge failure or a missing field.
- Flagsmith (unknown): Not checked whether Flagsmith's MCP update tools merge or replace. Research/01 lists what the MCP cannot do (experiment lifecycle, identities, deletes, webhooks) and that tool behaviour differs between v1 and v2 feature versioning.
- Competitors: PostHog has added narrower tools (for example set one condition's rollout, restore a version) alongside the whole-object update.
- Agent (yes): A thin safety layer around flag writes: read the current state, apply the intended change as a minimal patch, show a before/after diff for approval, write, then re-read and compare against the intended result, reporting any field that changed unexpectedly. The read, diff and verification are autonomous; the write waits for a human.
- Evidence (9 entries):
  - [first-hand; PostHog; 2026-02] https://github.com/PostHog/posthog/issues/46501 - An outside user: updating a group-targeted flag through MCP silently changed the filter type from group to person, breaking the targeting; closed 2026-09.
  - [first-hand; PostHog; 2025-08] https://github.com/PostHog/mcp/issues/97 - An outside user could not update a flag's payload from Claude Code because the tool schema has no payload field; open in the archived MCP repo.
  - [first-hand; PostHog; 2025-10] https://github.com/PostHog/mcp/issues/145 - An outside user: MCP rejects an 'equals' filter with several values that the API and UI accept; open.
  - [first-hand; PostHog; 2025-11] https://github.com/PostHog/mcp/issues/147 - MCP sends experiment metric properties as a dict where the API expects a list; the API does not validate, so the metric is created and then breaks the UI; open.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/138733 - MCP flag update drops release-condition descriptions and, because it replaces the whole filters object, erases the descriptions of every other condition; open.
  - [second-hand; PostHog; 2026-04] https://github.com/PostHog/posthog/issues/56261 - MCP could not create or convert a remote-config flag; the only workaround was the UI, 'which defeats the point'; 1 thumbs-up, 4 comments, closed 2026-06.

### S3-24 - Scripted updates silently wipe or reject experiment and flag configuration
- Problem: A developer automates a small change through the REST API - add a metric, prepend a rule - using the natural read-modify-write pattern. The call either resets unrelated settings to defaults without an error, or starts failing after a schema change. The damage is found later, on a live experiment.
- Who: Developers and data engineers automating against the API; agent builders. Team size not stated. | Frequency: per release | Small-team relevance: high - a team building an agent on any of these APIs hits this directly
- Today: Hand-built payloads that omit risky keys; re-reading after every write; pinning versions.
- Rated moderate: Two detailed first-hand reports of real breakage on one vendor, and the same class of defect is on file for Flagsmith.
- Flagsmith (partial): Same class of risk: the OpenAPI schema mismatch (#7679) and an undocumented experiment results payload (research/00). The CLI documents no dry-run flag (research/01).
- Competitors: GrowthBook v5.2 'Agent API keys' restrict what agents may do and add a human-in-the-loop mode in which risky changes wait for approval in the UI.
- Agent (yes): A rule for the agent's own design, and a possible tool: every write is preceded by a snapshot and followed by a read-back and diff, and the agent stops and reports if anything other than the intended field changed. The diff is what the person approves.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6258 - User-filed, 15 comments: a POST to update analysis metrics silently reset an experiment's targeting and split to defaults; maintainers reproduced and fixed it. Closed in a week.
  - [first-hand; GrowthBook; 2026-10] https://github.com/growthbook/growthbook/issues/7304 - Open, user-filed: their GET, modify, POST workflow on a feature 'worked until a few weeks ago' and now fails on keys the API itself returns. 1 comment.
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/cli/issues/18 - One of about 20 issues opened in July 2026 on GrowthBook's new CLI: agent mode is not detected under Claude Code (title only; 0 comments).
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7679 - Open: Flagsmith's OpenAPI schema does not match live responses, breaking strict output validation. 2 thumbs-up (title and counts only; already noted in research/01).

### S5-30 - People, scripts and agents overwrite each other's flag edits
- Problem: Two people, or a person and a script or agent, edit the same flag at the same time and the last save wins. A dashboard edit made between a script's read and its write is lost, and nobody is told.
- Who: Teams where more than one person or tool changes flags; team size not stated | Frequency: unknown | Small-team relevance: medium - becomes real the moment an agent writes to flags alongside people
- Today: Announce edits in chat; stay out of the dashboard while automation runs; re-apply lost changes.
- Rated weak: No first-hand report of a lost dashboard edit was found; the evidence is one vendor's fix, five board votes and two adjacent issues.
- Flagsmith (unknown): Not checked whether Flagsmith's API offers version checks or conflict detection on feature-state writes.
- Competitors: Statsig: conflict safeguards on API and MCP writes (Nov 2026).
- Agent (yes): Any Track 02 tool should re-read the flag state immediately before writing, compare it with the state the human approved against, and stop and ask again if it changed. It is a design requirement more than a product.
- Evidence (4 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Multiplayer/Collaboration Support for Feature Changes' 5 votes, 'Commenting, Tagging Team, & Following Feature' 1.
  - [first-hand; DevCycle; 2025-04] https://github.com/DevCycleHQ/terraform-provider-devcycle/issues/174 - An edit made in the UI silently invalidated what Terraform held and broke the next plan; open.
  - [first-hand; LaunchDarkly; 2026-06] https://github.com/launchdarkly/ld-openapi/issues/134 - A script listing flags can skip or repeat flags when someone archives flags during the scan; 3 comments.
  - [second-hand; Statsig; 2026-11] https://www.statsig.com/updates - Statsig added conflict safeguards to Console API and MCP edits so scripts and agents do not overwrite teammates' changes (Nov 2026).

### S5-29 - Edits collide with running rollouts, experiments and dependent flags
- Problem: A flag is often part of something in progress: a gradual rollout, a running experiment, or another flag that depends on it. Editing its rules, deleting a prerequisite, or starting a second experiment on the same users can bias results or break a deploy, and the tool reports it after the fact, if at all.
- Who: Engineers changing flags while rollouts or experiments run; team size not stated | Frequency: per experiment | Small-team relevance: low - needs several rollouts or experiments running at once
- Today: Tribal knowledge; naming conventions; 'do not touch' notes; finding the conflict when the apply fails.
- Rated weak: One first-hand issue; the rest is vendor behaviour and low-count votes.
- Flagsmith (unknown): Not checked whether Flagsmith warns when a flag with a running experiment or release pipeline is edited.
- Competitors: LaunchDarkly: blocks rule reordering during rollouts; Terraform provider v3 warns at plan time. Statsig: freezes layers for running experiments.
- Agent (yes): Before applying any change the agent checks whether the flag is in a running Flagsmith experiment or release pipeline, or is read together with other flags in code, and says so in the approval request, for example 'this changes the split of experiment X, nine days in'.
- Evidence (4 entries):
  - [first-hand; LaunchDarkly; 2025-12] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/372 - Deleting a flag that another flag uses as a prerequisite passes plan and fails at apply with a conflict; 2 thumbs-up, 3 comments.
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Prerequisites for Feature Flags' 5 votes, 'Mutually Exclusive Features / Experiments' 4, 'Global Holdouts' 2, '"Master" Flag' 1, 'Connected Features Acros…
  - [second-hand; LaunchDarkly; 2026-10] https://launchdarkly.com/docs/home/changelog/archive.md - LaunchDarkly now blocks reordering targeting rules while a guarded or progressive rollout is active (Oct 2026).
  - [second-hand; Statsig; unknown] https://docs.statsig.com/faq - Statsig's FAQ explains that layers are frozen once an experiment starts, to keep results valid.

## C5. Flag-change notifications and webhooks do not say what changed

Teammates hear that 'a flag was updated' with no before and after, or hear nothing for whole classes of change (segments, identities, projects). Webhook payloads cannot tell a new flag from an edit, and failed deliveries are silent.

### S2-20 - Change notifications do not say what changed
- Problem: A team pipes flag changes to chat to keep everyone informed, but the message says a strategy was updated without the new value, omits some event types, or reads as if the flag is now on for everyone. Customising it means hand-writing templates or hosting a service to reshape the webhook payload.
- Who: Developers and release managers who watch a flag-changes channel; size not stated | Frequency: continuous | Small-team relevance: high - a readable changes channel is how a small team without change requests keeps oversight
- Today: Mustache templates on a generic webhook; a self-hosted endpoint that reformats the payload; forwarding audit logs through the logging stack.
- Rated strong: Six threads; includes a request that was evidently meant for Flagsmith.
- Flagsmith (partial): Slack integration and webhooks exist. Open Flagsmith issues seen through gh: Slack drops segment events (#8223), no notification for identity overrides (#7983), a Slack improvements epic (#5795); 'Better Webhook support' has 5 upvotes in Flagsmith Discussions (research/01).
- Competitors: Unleash has a Slack app, per-event filtering and templated webhooks, and improved its change wording; Flipt has webhook templates and audit sinks for log, webhook and Kafka.
- Agent (yes): Turn each audit event into a plain sentence with before and after values, the environment, and who is affected, and post it to the team's chat tool; add a daily digest. Read-only, so it runs on its own.
- Evidence (6 entries):
  - [first-hand; Unleash; 2023-02] https://github.com/Unleash/unleash/issues/3140 - 5 comments. Slack message says a rollout strategy was updated but not the percentage; author got it working with webhook templates and found them difficult and error-prone.
  - [first-hand; Unleash; 2023-10] https://github.com/Unleash/unleash/issues/4912 - A change from a user-ID list to a segment was announced as constraints changing to an empty set, which read as enabled for everyone; fixed.
  - [first-hand; Unleash; 2025-01] https://github.com/orgs/Unleash/discussions/9134 - Wants webhooks reshaped in place to post to Google Chat instead of hosting an endpoint for a fixed JSON schema; the text names Flagsmith and the author later says it was posted here by mistake.
  - [first-hand; Unleash; 2022-02] https://github.com/Unleash/unleash/issues/1374 - Team building logic on tagging events found the webhook did not send them; fixed by the author's PR.
  - [first-hand; Unleash; 2022-11] https://github.com/orgs/Unleash/discussions/2554 - Wants webhooks that fire only for certain toggles.
  - [second-hand; Flipt; 2023-10] https://github.com/flipt-io/flipt/issues/2291 - Vendor issue for a Slack audit sink, 2 rocket reactions; a user says they currently route audit events through their logging setup.

### S8-15 - Flag-change notifications omit what changed and skip some events
- Problem: A team that follows flag changes in a Slack channel sees that a flag was updated but not the old and new values. Identity overrides, standalone segment edits and project-level events never arrive, and one change can show up once per environment. People stop trusting the channel as a record.
- Who: Engineering teams using chat as their change feed; one PostHog commenter has more than ten engineers changing flags. | Frequency: continuous | Small-team relevance: high - a shared channel is how a small team keeps track of changes
- Today: Open the audit log; build a consumer for the environment webhook, which does carry the previous state.
- Rated strong: Four Flagsmith issues, one open since 2022 and three from 2026 driven by customers, plus a 28-thumbs-up request at PostHog.
- Flagsmith (partial): Slack integration posts on create, update and delete of flags per environment, with a link to the audit log. No diff, no identity-override or standalone segment events, no organisation-level option.
- Competitors: Not compared in detail; LaunchDarkly lets channels subscribe to specific flags.
- Agent (yes): A service subscribes to the organisation audit-log webhook, fetches the before and after through the API, and posts one de-duplicated, readable message per change, marking risky ones (production, 0 to 100 percent, kill switches). It is read-only and needs no approval. On the Free plan it also becomes the change history the audit log does not keep.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2022-01] https://github.com/Flagsmith/flagsmith/issues/687 - Open since January 2022, 2 thumbs-up, 3 comments: show before and after state in Slack, Datadog, Dynatrace and New Relic messages; a user asks for an ETA and is told there is none.
  - [first-hand; PostHog; 2023-09] https://github.com/PostHog/posthog/issues/17361 - Closed August 2026, 28 thumbs-up, 22 comments: teams want a Slack post on every flag change, including rollout-condition edits; closed by pointing to activity-log events for destinations.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/7983 - Open: a customer using Slack for observability sees environment and segment changes but identity overrides are never announced.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8223 - Open: Grafana gets segment create, update and delete events; Slack gets nothing for the same events.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8360 - Open, 4 comments, by Flagsmith staff: Slack is per environment and misses project-level changes; staff worry about repeated messages per environment.

### S1-08 - Chat notifications miss whole classes of flag changes
- Problem: A team that watches a Slack channel to see what is changing in production finds that some changes never appear there: flags flipped for a single identity, segment edits, project-level events and change requests being executed. Teams on other chat tools have to host their own endpoint to translate Flagsmith's webhook into a message.
- Who: Teams using the Slack integration for visibility; one customer relayed by support; one user wanting Google Chat (deepforest). | Frequency: continuous | Small-team relevance: high - a shared chat channel is often a small team's only change log
- Today: Check the audit log by hand; build and host a small service that receives the webhook and reformats it for the chat tool.
- Rated moderate: Five open issues and a 5-upvote discussion; most are customer reports relayed by staff rather than direct.
- Flagsmith (partial): Slack integration exists per environment for flag and segment-override changes; identity overrides, standalone segment edits, project-level events and change-request execution are not sent. Generic webhooks exist with a fixed payload. No Google Chat or Teams integration (a Teams request, #1866, was closed as not planned).
- Competitors: General knowledge, not verified in this pass: LaunchDarkly's Slack and Teams apps support per-channel subscriptions filtered by policy; Unleash has Slack and Teams integrations with selectable event types.
- Agent (yes): The agent subscribes to webhooks (or polls versions), fills the gaps the Slack integration leaves, groups related events into one message with before/after values, and posts to whichever chat tool the team uses. Fully automatic; no approval needed since it only reports.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2025-01] https://github.com/Flagsmith/flagsmith/discussions/5032 - User wants flag add, remove and update notifications in Google Chat without hosting an endpoint to reshape Flagsmith's fixed webhook JSON. 5 upvotes, joint third most upvoted discussion.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/7983 - Customer uses Slack for observability; per-identity overrides are never announced on SaaS because the Slack handler forwards only a fixed set of event types. Open.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8223 - Segment create, update and delete reach Grafana but not Slack. Open.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8360 - Slack integration is per environment and misses project-level changes; maintainers worry that adding all events makes channels noisy. Open, 4 comments.
  - [second-hand; Flagsmith; 2024-10] https://github.com/Flagsmith/flagsmith/issues/4763 - No way to be notified when a change request is executed, or to tie the resulting audit event back to the request; change requests often wait days. Labelled priority-customer, open since Oct 2024.
  - [second-hand; Flagsmith; 2022-01] https://github.com/Flagsmith/flagsmith/issues/687 - Integration messages do not show previous and new state. Open since Jan 2022, 2 thumbs-up.

### S4-01 - Teammates and stakeholders never hear that a flag changed
- Problem: When one engineer turns a flag on or off or edits its release conditions, nobody else is told. Engineers post a message in Slack by hand each time, and sometimes forget, so support, product and other engineers are surprised by behaviour changes. Some also need the change stream as an audit trail or to feed other tools (error tracker, task manager).
- Who: Engineers on a team of 10+ engineers plus non-engineering stakeholders (issue commenter); also an NPS respondent relayed by PostHog | Frequency: per flag | Small-team relevance: medium - voiced by a 10+ engineer team; a 3-person team may just talk, but the missed-announcement failure starts as so…
- Today: Post in Slack by hand; build a custom destination on PostHog's activity-log event by following a tutorial; poll the API.
- Rated strong: One of the most-upvoted flag issues in the repo (28), open three years, with a first-hand account naming team size and the manual workaround.
- Flagsmith (exists): Flagsmith docs describe a Slack integration that posts flag create/update/delete messages for chosen environments, plus environment, organisation and audit-log webhooks (seen through a docs.flagsmith.com search summary this round; pages not opened, plan gating not checked).
- Competitors: PostHog: every flag change fires an activity-log event that a CDP destination can send to Slack or a webhook (needs setup; a per-flag notifications tab was attempted in a PR that closed unmerged). LaunchDarkly is cited by a commenter as the reason they stayed, for its integrations.
- Agent (maybe): Raw change pings already exist in Flagsmith. An agent could add value by turning the webhook/audit stream into a readable digest (what changed, who is affected, which environment) and by asking the author for a one-line reason; no approval needed because it only reports.
- Evidence (6 entries):
  - [first-hand; PostHog; 2023-09] https://github.com/PostHog/posthog/issues/17361 - Request for an event/webhook when a flag is toggled: 28 thumbs-up, 22 comments, open 2023-09 to 2026-08. A commenter with 10+ engineers says announcing changes is manual Slack posting and things fall through the cracks; also wants flag-created events to open …
  - [first-hand, UNVERIFIED; PostHog; 2025-01] https://posthog.com/questions/slack-notification-when-a-feature-flag-release-condition-changes - Forum question asking for a Slack notification when a release condition changes; 0 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/97526 - PostHog staff record that flags send no native notifications; an NPS respondent asked for a Slack alert on toggle because teammates rarely open the flag list. Open, 1 comment.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/99712 - Community PR adding a per-flag Notifications tab (flag changes and staleness); 14 comments, closed 2026-10 for inactivity, so the per-flag route did not ship through it.
  - [second-hand; PostHog; 2025-10] https://github.com/PostHog/posthog/issues/39134 - PostHog staff built an internal Slack workflow that posts flag rollout changes and proposed productising it; closed 2026-04 pointing at a follow-up PR.
  - [second-hand, UNVERIFIED; PostHog; unknown] https://posthog.com/tutorials/feature-flag-slack-notifications - PostHog tutorial for building a Slack notification from the activity-log event with a custom function; the workaround the issue was closed with.

### S8-22 - Webhook payloads do not say what happened
- Problem: A team building automation on Flagsmith's webhooks cannot tell a newly created flag from a value change, an identity override or a segment override: all arrive as the same event type. The organisation audit webhook has everything but unfiltered. Automations that should fire on one kind of change must ingest and guess.
- Who: Backend engineers building automations or cache invalidation on flag events; one runs a microservices architecture. | Frequency: continuous | Small-team relevance: medium - matters to teams that automate; invisible to those who do not
- Today: Consume the whole audit-log stream and filter; call the API back to work out what changed.
- Rated strong: Three open Flagsmith issues across 2023 to 2026 plus a 5-upvote discussion, all from people building on the webhooks.
- Flagsmith (partial): Environment webhooks, organisation audit-log webhooks and an identity-evaluation webhook exist. Environment events are not typed by action.
- Competitors: Not compared in detail.
- Agent (maybe): A thin event service takes the raw webhooks, classifies each change by reading the audit log or API (created, environment state, segment override, identity override), and emits typed events for automations such as the n8n node. It is plumbing; the judgement lives in whatever consumes the events.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2024-10] https://github.com/Flagsmith/flagsmith/issues/4787 - Open, 5 comments: in a microservices setup they cannot tell a global update from an identity-specific override in the webhook payload.
  - [first-hand; Flagsmith; 2023-04] https://github.com/Flagsmith/flagsmith/issues/2102 - Open since April 2023, 4 comments, title only: webhook payload on identity flag reset is inaccurate.
  - [first-hand; Flipt; 2023-11] https://github.com/flipt-io/flipt/issues/2327 - Open, 1 thumbs-up, 6 comments: wants an event when a flag changes so their own Redis cache can be invalidated.
  - [first-hand; Flagsmith; 2025-01] https://github.com/Flagsmith/flagsmith/discussions/5032 - 5 upvotes: 'Better Webhook support' - wants to choose and map payload fields rather than build a consumer for a fixed schema.
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7849 - Open, 1 comment, filed on behalf of customers (author appears to be Flagsmith staff): creation, value change, identity override and segment override all send FLAG_UPDATED, so creation-only automation is impossible; a community PR exists.

### S1-09 - Webhooks cannot tell a new flag from any other change
- Problem: A team that wants to react to specific events, for example to apply default segment overrides to every newly created flag, cannot do it reliably. Flag creation, value changes, identity overrides and segment overrides all arrive as the same event type, and the payload does not say which happened or which identities have overrides.
- Who: Teams building automation on Flagsmith webhooks; customers relayed by support, one microservices team using webhooks for real-time updates (Alyahya-A). | Frequency: per flag | Small-team relevance: medium - matters to any team wiring Flagsmith into its own automation
- Today: Re-fetch flag state after every event and compare with a local copy; apply defaults to new flags by hand.
- Rated moderate: Same request recurring over five years from different users, still open.
- Flagsmith (partial): Environment and organisation webhooks exist; environment webhooks include previous state. There is one flag event type for most changes and no flag-created or flag-stale event.
- Competitors: General knowledge, not verified in this pass: Unleash emits a distinct event type per action (feature-created, strategy-added and so on); LaunchDarkly webhooks carry the action kind and can be filtered by policy.
- Agent (yes): An agent-side event layer classifies each webhook by diffing against the last known state (created, toggled, value changed, override added) and triggers team rules, such as applying standard overrides or owners to a new flag. Classification is automatic; any write it triggers follows the team's approval rule.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2021-01] https://github.com/Flagsmith/flagsmith/issues/72 - User asks for distinct event types for feature, segment and identity updates. Open since Jan 2021, 7 comments, never finished.
  - [first-hand; Flagsmith; 2024-10] https://github.com/Flagsmith/flagsmith/issues/4787 - Microservices team cannot tell a global flag update from an identity-specific one in the webhook payload; maintainers advise re-fetching flags after each event. Open, 5 comments.
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7849 - Customers want to apply default segment overrides to each new flag automatically; all four change kinds arrive as FLAG_UPDATED so creation cannot be singled out. Open, 1 comment with a community PR.
  - [second-hand; Flagsmith; 2025-10] https://github.com/Flagsmith/flagsmith/issues/6125 - Staff: customers may want to act when a flag becomes stale, for example notify Slack; no such event exists. Closed Nov 2026 in a clear-out of year-old internal issues.

### S1-06 - Audit log entries omit what changed and who changed it
- Problem: An engineer looking back at a change often finds an audit entry that only says a new version was published or a segment was updated. To see the actual difference they compare version snapshots by hand. Changes made with an API key, by a schedule or by a deleted user show no author, so scripted and automated changes are unattributed.
- Who: Engineers and team leads reviewing changes; customers on paid plans (audit log is plan-gated), relayed by Flagsmith support staff. | Frequency: per incident | Small-team relevance: low - audit history is effectively absent on Free and unlicensed self-hosted, so small teams have even less than this; …
- Today: Open the versions and compare them manually; use environment webhooks, which carry previous state, and build a private log; ask around.
- Rated moderate: Six issues, mostly customer reports relayed by staff, all open; low reaction counts.
- Flagsmith (partial): Audit log exists on paid plans; organisation-level audit log and scope filter shipped in v2.291 to v2.293 (Nov 2026). Feature version history has a diff view. Segment rule diffs, per-change detail in v2 version entries and API-key attribution are open issues.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly's audit log shows a diff per entry and attributes API-token changes to the token; Unleash's event log stores a JSON diff and the token name.
- Agent (yes): The agent builds a readable change record from feature versions, segment versions and webhooks: for each change, the before/after diff, who or which key made it, and which users are affected. It runs on a schedule or on request with no approval needed, and can post the digest to chat. For its own writes it records the requesting person so automation is never anonymous.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2023-05] https://github.com/Flagsmith/flagsmith/issues/2188 - User: searching the audit log for a flag name does not return that flag's change request events. Open since May 2023, 1 comment.
  - [second-hand; Flagsmith; 2026-02] https://github.com/Flagsmith/flagsmith/issues/6726 - Customer needs to find when a build number was added to a segment rule and by whom; the log shows only a version number change. Open, 2 thumbs-up.
  - [second-hand; Flagsmith; 2026-05] https://github.com/Flagsmith/flagsmith/issues/7526 - Staff: in v2-versioning environments the whole audit text is a fixed 'new version published' message, with no states, flips or value diffs, and five integrations consume that row. Open.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8261 - A SaaS customer asked why some entries list no user. Causes: changes via a Master API key (Terraform, CI scripts, direct API calls), system events and deleted users; the API never returns the key. Open, 1 comment with a community fix offered in Nov 2026.
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/issues/8930 - On SaaS, audit entries for identity overrides come back with change type UNKNOWN and no change details. Open, 1 comment.
  - [second-hand; Flagsmith; 2022-01] https://github.com/Flagsmith/flagsmith/issues/687 - Request to show before and after state in Slack, Datadog, Dynatrace and New Relic messages. Open since Jan 2022, 2 thumbs-up, 3 comments; a user asked for an ETA in 2023 and was told there was none.

### S3-31 - Flag changes are hard to read and their history is thin
- Problem: Someone sees a 'flag updated' message or audit entry and cannot tell what changed without knowing the flag schema: a rollout moving from 20% to 50% arrives as two JSON-path lines, a reorder of rules shows no detail, an audit event says only that data was updated. File-based tools keep no history at all beyond Git.
- Who: Engineers and PMs following a change channel; operators building an audit page. Team size not stated. | Frequency: continuous | Small-team relevance: medium - a small team reads changes in one chat channel; history depth matters less
- Today: Reading JSON diffs; checking Git history; asking the person who made the change.
- Rated moderate: Two first-hand GO Feature Flag threads and related asks on GrowthBook and flagd; matches a known Flagsmith pain (research/01 Part B item 3).
- Flagsmith (partial): Audit-log API exists but history is effectively paid-only, and showing before/after in integrations has been an open request since 2022 (#687) (research/01).
- Competitors: GO Feature Flag now writes change notifications as sentences (Oct 2026). GrowthBook has revision diffs and audit logs. LaunchDarkly was outside this slice.
- Agent (yes): The agent turns each change (webhook or audit entry plus a before/after read) into one sentence saying what changed, for whom and by whom, and keeps its own change log where the plan has no audit history. Fully autonomous and read-only.
- Evidence (5 entries):
  - [first-hand; GO Feature Flag; 2026-10] https://github.com/thomaspoignant/go-feature-flag/issues/6301 - Contributor-filed: chat notifications list JSON paths, so a 20% to 50% bump arrives as two entries and a rule reorder shows no details; asks for readable sentences. Closed (shipped) within eight days.
  - [first-hand; GO Feature Flag; 2026-10] https://github.com/thomaspoignant/go-feature-flag/issues/6308 - Open, user-filed: needs a persistent history of every flag change, including who made it, for a history page in their front end. 1 comment (bot).
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6421 - Open bug, staff-filed: the feature.update audit entry shows only 'dataUpdated' instead of the changed fields, which makes the audit log hard to understand. 1 thumbs-up.
  - [second-hand; OpenFeature; 2024-08] https://github.com/open-feature/flagd/issues/1388 - Open, maintainer-filed: no way to trace a flag change from flagd through to consumers; asks for a trace ID on change events. 3 thumbs-up, 2 comments.
  - [second-hand; GrowthBook; 2024-09] https://github.com/growthbook/growthbook/issues/3026 - Open: user modification audit logs. 3 thumbs-up, 2 comments (title and counts only).

### S3-08 - Experiment and flag notifications cannot be tuned or acknowledged
- Problem: A team pipes flag and experiment events into chat. Messages arrive for every flag and every change, in verbose form, and known-benign health warnings come back every day because they cannot be acknowledged. People either triage the same alerts repeatedly or stop reading the channel.
- Who: Product and engineering teams using Slack or Teams notifications; one FeatBit team, GrowthBook customers via staff. Team size not stated. | Frequency: continuous | Small-team relevance: medium - a small team with one shared channel feels noise quickly; not stated in the sources
- Today: Template hacks to drop unwanted webhooks, manual daily triage, muting the channel.
- Rated moderate: Four threads across two vendors, one direct user with a concrete workaround; the rest staff-relayed.
- Flagsmith (unknown): The four experimentation docs pages opened this round (index, create, run, analyse) mention no experiment notifications at all. Flag-change webhooks and a Slack integration exist; how far they can be filtered was not checked.
- Competitors: GrowthBook's Slack app (beta, v5.1) has project and experiment filters and event cards; its experiment.warning webhook covers srm, multiple-exposures, no-data and (since July 2026) underpowered. FeatBit added webhook scoping.
- Agent (yes): The agent sits between Flagsmith and the channel: it reads state on a schedule or from webhooks, drops repeats and acknowledged items, groups the rest into one short message, and only pings a person when action is needed. Acknowledging or muting an alert is the human step.
- Evidence (4 entries):
  - [first-hand; FeatBit; 2024-11] https://github.com/featbit/featbit/issues/678 - User-filed: webhooks fire for all flags, so to notify a Teams channel about one flag they wrote a Handlebars conditional that emits an empty body for the rest. Closed after a fix they contributed. 6 comments.
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6282 - Open; filed by GrowthBook support staff relaying a customer: the product team passes every unhealthy alert to developers each day and wants to acknowledge and silence a known one, rather than deleting warehouse rows or adding fake data. 0 comments.
  - [second-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook/issues/5829 - Open; filed by GrowthBook support staff relaying a customer: Slack messages are too verbose for environments with dozens of production flag changes a day; asks for one-line templates. 2 comments.
  - [second-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/issues/6575 - Open, staff-filed: the no-data warning fires before data could exist and is usually a false alarm.

### S8-16 - No flag notifications for Microsoft Teams, Google Chat or Discord
- Problem: A team whose chat is not Slack has no built-in way to hear about flag changes. Flagsmith's webhook sends a fixed JSON shape, so they must write and host an endpoint just to reshape it into a chat message.
- Who: Teams on Google Chat, Microsoft Teams or Discord; size not stated. | Frequency: one-off | Small-team relevance: medium - startups on Google Workspace or Discord exist but Slack dominates
- Today: Build and host a relay endpoint; use the n8n node; go without.
- Rated moderate: One first-hand Flagsmith discussion with 5 upvotes; the Teams request was closed as not planned.
- Flagsmith (missing): Slack only. An n8n community node can trigger on flag changes and could forward them.
- Competitors: LaunchDarkly, Unleash, Statsig and GO Feature Flag support Teams; Statsig, GrowthBook and GO Feature Flag support Discord; LaunchDarkly supports Mattermost.
- Agent (maybe): A relay that takes the Flagsmith webhook and renders it through a template to any chat webhook. This is a formatter; an agent adds little beyond writing the template.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2025-01] https://github.com/Flagsmith/flagsmith/discussions/5032 - 5 upvotes: wants flag-change notifications in Google Chat; today they must build and host a REST endpoint for Flagsmith's specific JSON schema, and asks for a webhook with a payload template.
  - [second-hand; Flagsmith; 2023-01] https://github.com/Flagsmith/flagsmith/issues/1866 - Closed as not planned, 1 comment, filed by Flagsmith staff: an integration for Microsoft Teams like the Slack one.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6832 - 1 upvote, opened by GrowthBook staff asking whether Teams, Mattermost, deeper Slack or Jira deserve first-party support; one user answers Jira.
  - [second-hand; Statsig; unknown] https://docs.statsig.com/integrations/introduction - Statsig lists Discord, Microsoft Teams and Slack among change notification targets.
  - [second-hand; GO Feature Flag; unknown] https://gofeatureflag.org/llms.txt - GO Feature Flag has notifiers for Slack, Discord, Microsoft Teams and webhook.

### S3-49 - Teams not on Slack get no first-class notifications
- Problem: A team that works in Microsoft Teams or Mattermost wants the same flag and experiment notifications Slack users get. They build it from generic webhooks and templates.
- Who: Teams on Microsoft Teams or Mattermost, often enterprise. Team size not stated. | Frequency: one-off | Small-team relevance: low - the askers skew enterprise
- Today: Generic webhooks with hand-written payload templates.
- Rated moderate: Recurs across two vendors; recorded once as the brief allows for integration checkboxes.
- Flagsmith (unknown): Not checked which chat tools Flagsmith integrates with beyond Slack.
- Competitors: GO Feature Flag has Slack, Discord and Microsoft Teams notifiers. GrowthBook has Slack and Discord webhook formats and a Slack app.
- Agent (no): An integration, not an agent task.
- Evidence (3 entries):
  - [first-hand; GrowthBook; 2025-07] https://github.com/growthbook/growthbook/issues/4267 - Open, 5 comments: MS Teams notifications like those for Slack and Discord; a user says it matters for enterprise clients; maintainer says it should be easy. A second issue (#2003) asks the same.
  - [first-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6832 - Staff thread on which integrations deserve first-party support (Teams, Mattermost, Jira and others); one user replies asking for Jira. 1 upvote, 2 comments.
  - [first-hand; FeatBit; 2024-11] https://github.com/featbit/featbit/issues/678 - A FeatBit team sends flag notifications to a Teams channel through a webhook with a hand-written Adaptive Card template. 6 comments.

### S8-25 - Integrations and webhooks fail silently
- Problem: A team configures Slack, Datadog or a webhook once and assumes it works. When a token expires or the receiver changes, nothing says so; they find out when an expected message is missing during an incident.
- Who: Whoever set up the integration; a GrowthBook user syncing flags to an edge store. | Frequency: unknown | Small-team relevance: medium - small teams set integrations up once and never look again
- Today: Ask vendor support; notice by absence.
- Rated moderate: One staff-acknowledged gap at Flagsmith and two first-hand reports elsewhere.
- Flagsmith (missing): No health status per integration. A webhook test endpoint exists in the API.
- Competitors: None found.
- Agent (yes): A scheduled check makes a harmless change in a scratch environment, or calls the webhook test endpoint, and confirms each configured destination received it, then reports only failures. It runs unattended and writes only to the scratch environment.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2024-12] https://github.com/growthbook/growthbook/issues/3388 - Open, 1 comment: their SDK webhook that updates Cloudflare KV started failing and they only found out later; wants an alert on failure.
  - [first-hand; Flipt; 2025-08] https://github.com/orgs/flipt-io/discussions/4556 - 1 upvote: asks whether any metric is exposed when syncing flags from a Git backend fails; it seems not.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/257 - Open, title only: flag link creation does not retry on HTTP 429.
  - [second-hand; Flagsmith; 2024-07] https://github.com/Flagsmith/flagsmith/issues/4324 - Open, 3 comments, by Flagsmith staff: SaaS customers find it hard to tell whether a configured integration works; the alternative listed is pinging support.

## C6. The reason for a change is not recorded where teammates look

The audit trail shows that something changed, not why, and an agent's rationale lives in a chat transcript nobody else sees. Asking 'what changed and who changed it' has no direct answer.

### S5-15 - The reason for a flag change never reaches the audit trail
- Problem: When someone asks why a flag changed, the audit entry shows a diff at best: the reason lives in a PR, ticket or chat thread that the flag tool never sees. Audit logs are per flag or organisation-wide, hard to filter or export, and deletions carry no note.
- Who: Engineers and team leads answering 'who changed this and why'; team size not stated | Frequency: weekly | Small-team relevance: medium - small teams feel it when a customer or teammate asks who turned something on; the compliance version is enterp…
- Today: Mandatory free-text notes on save; reading git history next to the audit log; exporting the log through the API.
- Rated moderate: One detailed first-hand issue and a 17-vote board item; three vendors shipped audit improvements this year. Adds to the Flagsmith pain 'hard to see what actually changed' in research/01.
- Flagsmith (partial): Audit log endpoints exist but there is no MCP tool, diff views are incomplete, and history is effectively unavailable on Free (research/01 and the brief).
- Competitors: ConfigCat: mandatory notes, delete notes, diff view in audit entries. Reflag: targeting timeline. LaunchDarkly: comments on save and an audit-log MCP tool.
- Agent (yes): An agent attaches the PR, ticket and requester to every change it makes (description, tags, linked resource) and writes a weekly 'what changed in production and why' digest by joining Flagsmith's audit log with git and tracker history. It is read-only and needs no approval; on Free it would have to keep its own change log.
- Evidence (7 entries):
  - [first-hand; LaunchDarkly; 2026-08] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/544 - Team moving to flags-as-code writes the reason for every change in a reviewed PR, but the audit log only records a hard-coded comment; open.
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Project-Level Audit Log' 17 votes (fourth highest on the board), 'Exportable Audit Logs' 5, 'Feature Versioning' 4, 'Audit Log Filtering & Search Improvem…
  - [first-hand; LaunchDarkly; 2026-04] https://github.com/launchdarkly/mcp-server/issues/67 - Asks for an MCP tool that returns the audit log of a particular flag; open; a commenter notes it shipped a month later.
  - [second-hand; ConfigCat; 2026-06] https://github.com/configcat/docs/blob/master/website/docs/news.mdx - ConfigCat added a note field when deleting a flag (Jun 2026) so the audit log records why, and side-by-side diffs in audit entries (May 2026).
  - [second-hand; Reflag; 2026-04] https://reflag.com/changelog - Reflag added a 'Changes' view to the targeting timeline because complicated rule versions were hard to compare.
  - [second-hand; DevCycle; 2025-07] https://devcycle.productlane.com/changelog - DevCycle's July 2025 round-up included clearer audit diffs.

### S7-30 - Agent-made changes leave no rationale where teammates look
- Problem: When an agent changes a flag or experiment, the reason stays in a chat transcript. Teammates opening the flag later see a change with no note, and the audit trail shows the human's name, not that an agent acted. Some agent edits also erase notes that people had written.
- Who: An enterprise GrowthBook customer; PostHog MCP users | Frequency: per flag | Small-team relevance: medium - matters as soon as more than one person touches flags
- Today: Paste the reasoning into the description or a chat channel by hand.
- Rated moderate: A request repeated three times at GrowthBook, relayed from a customer, plus related fixes at PostHog.
- Flagsmith (unknown): The MCP server identifies itself to the API as a client. Not checked: whether the audit log shows that, or whether a comment or note can be attached to a flag change through the API.
- Competitors: LaunchDarkly per-agent tokens in change history; PostHog now lets agents write variant notes.
- Agent (yes): Each write carries a short reason and a link to the request, stored on the flag or change request, and the tool keeps a journal of what the agent did and who approved it.
- Evidence (6 entries):
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6478 - Request, on behalf of an enterprise customer, to post experiment comments through the API and MCP. Open, 3 comments.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6822 - GrowthBook notes that comments through REST or MCP have been asked for three times. 1 upvote, 1 comment.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/138733 - An agent edit cannot name a release condition and erases the names already there. Open.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog/issues/116080 - Agents could read but not write variant notes and screenshots on experiments. Closed as shipped, 2 comments.
  - [second-hand; LaunchDarkly; 2026-11] https://launchdarkly.com/docs/home/getting-started/mcp-hosted - LaunchDarkly advises a separate API token per agent so change history shows which agent made each change.
  - [second-hand; Unleash; 2026-05] https://github.com/orgs/Unleash/discussions/12140 - A third-party developer asks whether verifiable receipts for MCP tool calls would be useful for flag changes; Unleash replies that audit logs and change requests cover it. 1 upvote, 2 comments.

### S7-10 - An agent cannot answer what changed and who changed it
- Problem: During a cleanup or an incident, someone needs to know who last touched a flag, in which environment, and what else changed around that time. Where the audit log is not exposed to the agent, they script the API by hand. Ownerless flags stall cleanups because nobody knows whom to ask.
- Who: An engineer running a large flag cleanup at a LaunchDarkly customer; a user who needs to filter flags by owning team | Frequency: per incident | Small-team relevance: medium - Flagsmith's audit history is empty on Free, so the gap is larger there
- Today: Bash and curl against the audit API wrapped as a private tool; reading the dashboard audit page.
- Rated moderate: Two first-hand requests; most competitors already expose the audit log to agents.
- Flagsmith (missing): Audit endpoints exist in the REST API but not as MCP tools or CLI commands; history needs a paid plan (from the brief; not re-checked).
- Competitors: LaunchDarkly, PostHog, Statsig, Unleash, DevCycle, ConfigCat and FeatBit all expose audit or activity tools.
- Agent (yes): A read-only digest: what changed in production since a given time, who did it, and which flags have no reachable owner. On Free the tool would have to keep its own change journal.
- Evidence (5 entries):
  - [first-hand; LaunchDarkly; 2026-04] https://github.com/launchdarkly/mcp-server/issues/67 - Asks for an audit-log tool so an agent can find the last person who modified a flag when its maintainer has left. Open, 1 comment noting a tool shipped in v0.6.2.
  - [first-hand; LaunchDarkly; 2026-05] https://github.com/launchdarkly/ai-tooling/issues/58 - The owning team is dropped from flag responses, so flags cannot be filtered by team through the MCP. Open.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - No audit-log tool among the 54.
  - [second-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-mcp - `audit` returns what changed, who changed it and when, for up to 31 days.
  - [second-hand; LaunchDarkly; 2026-11] https://mcp.launchdarkly.com/mcp - `search-change-history` queries the audit log and `get-changes` returns a timeline of deploys, flag changes and alerts around a failure.

## C7. Team conventions for new flags are not enforced at creation

Naming rules, required tags, an owner, a type and an expiry date depend on memory. Flags created by an agent skip them, so a human finishes the job in the dashboard.

### S1-27 - Team conventions for new flags are not enforced at creation
- Problem: Teams want every new flag to follow rules: an owner or owning group, a tag, a naming pattern, server-side-only by default, required metadata. Flagsmith enforces some of these and not others, so people have to remember. A missed server-side-only toggle silently exposes a flag to client SDKs, and segments can be created with duplicate names.
- Who: Engineering leads and platform owners; customers relayed by Flagsmith support and solutions staff, plus two direct requests. | Frequency: per flag | Small-team relevance: low - small teams rarely formalise conventions, though the server-side-only exposure risk applies to anyone
- Today: Write conventions in a wiki and review new flags by eye; fix them afterwards; enforce through Terraform modules.
- Rated moderate: Six issues across three years; three first-hand; the staff-written ones describe larger organisations.
- Flagsmith (partial): Feature name regex and case rules, required metadata fields and owners exist. No project default for server-side-only, no segment name rule, no required tag or owner at creation, no uniqueness check on segment names.
- Competitors: General knowledge, not verified in this pass: Unleash has per-project feature naming patterns (Enterprise); LaunchDarkly has flag templates and required-field settings.
- Agent (yes): The agent holds the team's flag policy as a short file and applies it whenever it creates a flag, and audits existing flags against it on a schedule: name pattern, owner, tag, description, server-side-only, expiry. It fixes safe fields on its own and lists the rest for the owner.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/8155 - User asks for regex enforcement of segment names, as already exists for feature names, to keep naming consistent across teams. Open, 0 comments.
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/214 - User wants owners enforced or defaulted when creating flags through Terraform; finding a user's id means switching the dashboard to JSON mode. Closed Apr 2026, 2 comments, tied to a project setting.
  - [first-hand; Flagsmith; 2025-05] https://github.com/Flagsmith/flagsmith/issues/5489 - User: duplicate segment names are allowed, which makes it easy to link the wrong segment. Open, 2 comments.
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7810 - Staff: server-side-only is a per-flag setting that defaults to off; teams must remember it for every new flag, and a miss silently exposes the flag to client SDKs. Asks for a project default. Open.
  - [second-hand; Flagsmith; 2024-07] https://github.com/Flagsmith/flagsmith/issues/4343 - Staff: make assigned group a mandatory field at flag creation, described as critical for larger organisations. Closed Nov 2026 as stale, 2 comments.
  - [second-hand; Flagsmith; 2024-07] https://github.com/Flagsmith/flagsmith/issues/4431 - Staff: project setting to require at least one tag on a new flag. Closed Nov 2026 as stale.

### S2-19 - Required flag metadata (owner, team tag, grouping) is not enforced
- Problem: An organisation wants every flag to carry an owner or team tag and a lifecycle label so it can filter, assign cleanup and audit. The tool makes these optional, so flags arrive without them, changes made through Git appear anonymous, and nobody can group release flags apart from permanent ones.
- Who: Engineering organisations with a tagging or ownership policy; size not stated | Frequency: per flag | Small-team relevance: medium - becomes relevant once more than one team creates flags
- Today: A script that checks tags after the fact; conventions in a wiki; prefixes in flag names.
- Rated moderate: Five first-hand reports, modest reaction counts.
- Flagsmith (partial): Tags, owners and group owners exist and a project-level Feature Name RegEx enforces naming (docs/best-practices/naming-conventions.md, read through gh). Whether a tag or owner can be made mandatory was not checked.
- Competitors: Unleash has naming patterns (Enterprise), flag types with expected lifetimes, tag colours and a creator filter; a per-project default tag was discussed but not built. Flipt has flag metadata; tagging is still open.
- Agent (yes): Lint every flag for owner, team tag, description and type; propose fixes (owner from the creator in the audit log or CODEOWNERS for the referencing files) as one batch for a human to approve.
- Evidence (5 entries):
  - [first-hand; Unleash; 2025-09] https://github.com/orgs/Unleash/discussions/10697 - Asks whether a tag such as 'team' can be made required; maintainer says no and suggests a script.
  - [first-hand; Unleash; 2026-07] https://github.com/Unleash/unleash-mcp/issues/68 - Organisation requires ownership tags on every flag for governance.
  - [first-hand; Flipt; 2024-12] https://github.com/flipt-io/flipt/issues/3739 - Open since 2024-12, 4 thumbs-up. Cannot tell release, permanent and experimental flags apart in the list; wants tags for lifecycle stage.
  - [first-hand; Flipt; 2025-12] https://github.com/flipt-io/flipt/issues/5152 - Open, 1 thumbs-up, 5 comments. Changes made in the dashboard appear in Git as anonymous commits, which hurts blame and audit.
  - [first-hand; Unleash; 2024-05] https://github.com/orgs/Unleash/discussions/7077 - Cleanup blocked because flags could not be listed by creator.

### S5-25 - Every new flag needs the same conventions applied by hand
- Problem: Creating a flag properly means choosing a key format, a type, default values per environment, tags, an owner and the standard targeting for each stage, every time. People skip steps or do them differently, automation picks unsafe defaults, and the inconsistent flags that result are harder to clean up later.
- Who: Engineers creating flags and leads who want consistency; team size not stated | Frequency: per flag | Small-team relevance: medium - small teams have fewer flags but also nobody enforcing conventions
- Today: Wiki checklists; cloning an existing flag; internal agent skills that enforce the rule setup; fixing the flag after creation.
- Rated moderate: A 10-vote board item now planned, two first-hand MCP issues, and three vendors shipping templates or stages.
- Flagsmith (unknown): A naming-conventions best-practice page exists in the docs sitemap (not read); enforcement, templates and per-environment defaults were not checked.
- Competitors: LaunchDarkly: flag templates and environment release plans. Reflag: release stages. ConfigCat: predefined variations and clone. DevCycle: customizable defaults planned.
- Agent (yes): From a ticket or PR an agent drafts the flag using the team's conventions (key pattern, type, tags, owner, per-environment defaults, a removal note) and shows the plan; after approval it creates the flag through the Flagsmith MCP server or CLI. This is the 'feature request to flagged rollout' starter idea; the evidence says the useful part is the conventions.
- Evidence (7 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Customizable Feature Defaults' 10 votes (planned Q1 2026), 'Configurable Key Format' 3, 'Simple Feature Type (ON/OFF)' 2, 'Ability to Assign Feature "Owne…
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/91 - Team encourages people to create change requests through MCP and an internal skill because it forces more standardised rule setup; open, 1 thumbs-up.
  - [first-hand; LaunchDarkly; 2026-04] https://github.com/launchdarkly/mcp-server/issues/70 - Creating a multivariate flag through MCP leaves the off variation to an implicit default (the last variation), which the reporter calls unsafe; open, 1 thumbs-up.
  - [first-hand; DevCycle; 2026-06] https://github.com/DevCycleHQ/cli/issues/576 - Headless feature creation always scaffolds a boolean with default variations regardless of the arguments passed; open.
  - [second-hand; LaunchDarkly; 2026-11] https://launchdarkly.com/docs/home/changelog - LaunchDarkly added environment release plans so engineers select a saved plan instead of configuring each release setting (Nov 2026).
  - [second-hand; Reflag; unknown] https://github.com/reflagcom/docs/blob/main/product-handbook/concepts/release-stage.md - Reflag's release stages store app-wide targeting rules per environment that can be applied to a new feature in one step.

### S8-23 - New flags get no creation-time defaults or policy check
- Problem: Teams have conventions for new flags - an owner, tags, a description, a naming pattern, default overrides for certain segments - and apply them by hand each time. Nothing checks a new flag against the convention or fills in the defaults, so flags without owners or descriptions pile up.
- Who: Engineering leads and platform-minded engineers; one reporter creates flags through Terraform. | Frequency: per flag | Small-team relevance: medium - conventions appear once a team passes a handful of engineers
- Today: A checklist; review; fixing flags after the fact.
- Rated moderate: Two Flagsmith-side reports and one elsewhere; two vendors ship hooks for it.
- Flagsmith (partial): A project-level name regex exists (seen in issue titles), and required metadata is being explored for the CLI. No creation-time defaults or policy hook.
- Competitors: Statsig validates changes through pre-commit webhooks; LaunchDarkly has flag templates and custom approvals.
- Agent (yes): On each new flag the agent checks a policy file in the repo (naming, owner, tags, description, default overrides). It applies the safe defaults itself, such as tags, and proposes the rest in chat for the creator to accept. It never renames or deletes.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/214 - Closed, 2 comments: wants owners enforced or defaulted on features; user ids are hard to find.
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7849 - Customers want default segment overrides applied automatically to every newly created flag and cannot detect creation.
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6369 - Open, 2 thumbs-up, title only, author not checked: make the feature flag description field required.
  - [second-hand; Statsig; unknown] https://docs.statsig.com/llms.txt - Statsig documents pre-commit webhooks that validate gate and resource edits with an external service before they take effect.
  - [second-hand; LaunchDarkly; unknown] https://launchdarkly.com/docs/llms.txt - LaunchDarkly's index lists flag templates and a custom approvals integration built on an intermediary app.

### S7-12 - Agent-created flags skip team conventions and safe defaults
- Problem: A flag made by an agent tends to miss what the team expects: naming pattern, tags, owner, required metadata, a check for an existing flag with the same purpose, and a safe off value. Where metadata is mandatory the create call simply fails.
- Who: Flagsmith CLI maintainers; LaunchDarkly, GrowthBook and Unleash MCP users | Frequency: per flag | Small-team relevance: medium - conventions are light in small teams, but duplicates and unsafe defaults still hurt
- Today: Fix the flag in the dashboard afterwards; encode conventions in private agent instructions.
- Rated moderate: One first-hand user issue with a reaction and two Flagsmith-internal signals; several vendors ship a convention-aware create.
- Flagsmith (missing): `create_feature` creates a flag with default settings. No duplicate check, convention inference or metadata support in the CLI create command.
- Competitors: LaunchDarkly and GrowthBook create skills; Unleash `featureops` enforces naming; Reflag and DevCycle generate rule or prompt files.
- Agent (yes): Learn conventions from the project's existing flags, search for near-duplicates, fill required metadata, and propose the flag. The person confirms name and defaults before creation.
- Evidence (6 entries):
  - [first-hand; Flagsmith; unknown] https://github.com/Flagsmith/flagsmith/blob/main/frontend/.claude/context/feature-flags/mcp-workflows.md - Flagsmith's internal agent rules include never creating duplicate flags.
  - [first-hand; LaunchDarkly; 2026-04] https://github.com/launchdarkly/mcp-server/issues/70 - The create tool cannot set the off variation, and the default is unsafe where variation order has meaning. Open, 1 reaction.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith-cli/issues/93 - In a project with required metadata, `flagsmith feature create` always fails because the command cannot send metadata. Open, 0 comments.
  - [second-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/ai-tooling/blob/HEAD/skills.json - `launchdarkly-flag-create` explores existing flags and code so new flags fit the codebase.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills - `flag-create` runs a collision check and ships the flag disabled everywhere.
  - [second-hand; Reflag; 2025-10] https://reflag.com/blog/coding-agent-feature-flags - `reflag rules` writes rule files that teach agents the team's flag conventions.

### S2-14 - Agent tooling cannot express the team's whole flag convention
- Problem: A team automates flag work through the vendor's MCP server, but its convention needs things the tools do not cover: a version-gating constraint on the production rollout, a mandatory ownership tag, a segment. The agent does most of the job and a human finishes it in the UI, which breaks the automation.
- Who: Engineering teams using coding agents with the vendor MCP server; an organisation that requires tags on every flag | Frequency: per flag | Small-team relevance: high - the hackathon's target users are exactly teams wiring agents to a flag tool
- Today: Finish the rollout or add the tag by hand in the UI; call the admin API directly.
- Rated moderate: Three recent first-hand reports from people actually driving flags with agents.
- Flagsmith (partial): Flagsmith's MCP server (about 54 tools) cannot manage tags, identities, webhooks or the audit log, create or clone environments, or approve change requests (research/01); the CLI's generic 'api <path>' command can fill gaps.
- Competitors: Unleash rebuilt its MCP server around outcome tools (release, kill_switch, experiment, configure, audit) and added tags and constraints by version 0.6.0; it also ships a Claude Code plugin with a 'featureops' skill meant to be forked per team.
- Agent (yes): A skill that reads the team's convention from a repo file (required tags, owner, naming, version gate, default rollout) and applies all of it when creating or releasing a flag, using MCP tools where they exist and the CLI 'api' command elsewhere. It shows the full plan and waits for approval before production writes.
- Evidence (3 entries):
  - [first-hand; Unleash; 2026-07] https://github.com/Unleash/unleash-mcp/issues/69 - Team's production convention is a 100% rollout gated by a client-version constraint; the MCP tool has no constraints parameter, so rollout is finished manually. A commenter also asks for segments. Closed 2026-10.
  - [first-hand; Unleash; 2026-07] https://github.com/Unleash/unleash-mcp/issues/68 - Organisation requires tags on every flag; the MCP could not set or read tags, so they switch to the UI for that step. Fixed in 0.6.0.
  - [first-hand; Unleash; 2026-06] https://github.com/Unleash/unleash/issues/12272 - 4 comments. Docs and release notes said the remote MCP server was available to open source; it is Enterprise only, and OSS users must run the local server with a personal token.

### S4-45 - Naming, tagging and ownership conventions rely on memory
- Problem: Tags are how teams sort flags and experiments into temporary versus permanent, by team, or by area, but nothing makes people add them, variant names differ from one experiment to the next, and it becomes hard to tell which parts of the product are flagged for whom.
- Who: Teams as they grow past a handful of flags; customers via support; a user migrating from LaunchDarkly | Frequency: per flag | Small-team relevance: low - conventions matter little below a few dozen flags
- Today: A written convention in a wiki; periodic manual tidy-up.
- Rated weak: Scattered low-vote requests over four years pointing at the same lack of enforced conventions.
- Flagsmith (unknown): Flagsmith has tags, owners and lifecycle stages; whether any can be made mandatory was not checked.
- Competitors: PostHog: tags, evaluation contexts with required defaults, bulk tag update tools. LaunchDarkly: temporary/permanent flag type and required fields on higher plans.
- Agent (yes): A lint step: when a flag is created by anyone, the agent checks the key against the naming convention, fills in tags and owner from the PR or requester, and flags gaps in a weekly report. It fixes metadata alone and asks before renaming anything.
- Evidence (5 entries):
  - [first-hand; PostHog; 2022-12] https://github.com/PostHog/posthog/issues/13146 - A user migrating from LaunchDarkly misses marking flags temporary or permanent to make cleanup manageable; answered with free-form tags; 1 thumbs-up, closed 2023-01.
  - [second-hand; PostHog; 2026-08] https://github.com/PostHog/posthog/issues/90549 - Request for an option to require tags on new flags and to set default tags, because unset tags make sorting annoying; closed 2026-09.
  - [second-hand; PostHog; 2025-11] https://github.com/PostHog/posthog/issues/42094 - It is easy to skip naming variants at creation, and renaming one later means deleting the experiment and its flag; asks for default variant names; 1 thumbs-up; open.
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/67206 - Experiment tags with auto-tagging 'so process doesn't depend on discipline'; open.
  - [second-hand; PostHog; 2024-07] https://github.com/PostHog/posthog/issues/23535 - PostHog's own staff find it increasingly hard to know which product features are flagged for internal users only; closed 2025-06, will not build.

### S3-02 - Experiment design standards are enforced by memory, not by the tool
- Problem: An organisation agrees rules for experiments - one goal metric, a fixed statistics engine, a naming pattern for keys and metrics - but any user can override them when creating or editing an experiment. Templates pre-fill settings without locking them. Someone has to review experiments by eye to catch deviations.
- Who: Experimentation leads at enterprise GrowthBook customers (staff-relayed). Team size not stated. | Frequency: per experiment | Small-team relevance: low - rule enforcement across many experimenters is an enterprise concern; a small team may still want a lint step
- Today: Templates that pre-fill but do not lock; regex validation on keys (shipped); manual review.
- Rated moderate: Five recent issues, all staff-relayed or staff-filed and mostly from enterprise customers; no thumbs-up above 1.
- Flagsmith (unknown): The create-an-experiment docs page (checked) shows name, hypothesis, flag, rollout, split and one primary metric; no org-level rules or templates are mentioned. Not checked further.
- Competitors: GrowthBook: experiment templates, key regex validation, custom hooks (soft warnings and hard blockers in v2), an AI hypothesis check in some creation flows.
- Agent (yes): A lint step: the agent checks a proposed or existing Flagsmith experiment against a team rules file in the repo (naming, one primary metric, guardrail present, hypothesis format) and reports violations before launch. It reports on its own; a person decides whether to waive a rule.
- Evidence (5 entries):
  - [second-hand; GrowthBook; 2026-10] https://github.com/growthbook/growthbook/issues/7317 - Open; filed by GrowthBook support staff relaying a customer (enterprise): wants an org-level maximum of one goal metric, validated in UI and API. 1 thumbs-up, 0 comments.
  - [second-hand; GrowthBook; 2026-10] https://github.com/growthbook/growthbook/issues/7316 - Open; filed by GrowthBook support staff relaying a customer (enterprise): users override the org default statistics engine; wants admins to lock chosen experiment settings. 2 comments.
  - [second-hand; GrowthBook; 2025-10] https://github.com/growthbook/growthbook/issues/4765 - Open; filed by GrowthBook support staff relaying a customer: enforce a metric naming convention. 3 comments.
  - [second-hand; GrowthBook; 2026-06] https://github.com/growthbook/growthbook/issues/6248 - Staff-filed: enforce experiment key format by regex, as already possible for feature keys. Closed September 2026 (shipped). 2 comments.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7556 - Open, staff-filed: the AI 'Check hypothesis' button is missing when creating an experiment from a template or from a flag, so PMs get no feedback until the experiment exists. 0 comments.

## C8. Keys and tokens used by automation are broad and long-lived

Automation needs an organisation-admin key because nothing narrower exists on the plans small teams use. Keys are long-lived and poorly tracked.

### S1-29 - Keys used by automation are broad, long-lived and poorly tracked
- Problem: A team giving a script, CI job or agent access to Flagsmith has to hand it an organisation-level key with wide powers and no expiry. Changes made with that key show no author in the audit log, key creation and deletion are not logged, a deactivated or expired server-side key keeps working, and client keys cannot be rotated.
- Who: Platform and security-minded engineers wiring Flagsmith into CI, Terraform or agents. | Frequency: continuous | Small-team relevance: high - on Free the only key is a full admin key, and a small team is the likeliest to paste it into an agent
- Today: Store the long-lived key as a CI secret and rotate it by hand; use a personal token; accept the risk.
- Rated moderate: One first-hand request and five staff issues, all open; consistent with the known fact that a Free-plan API key is full organisation admin.
- Flagsmith (partial): OIDC trust relationships for workload identity shipped in mid-2026 (issue #8040 closed; cited in the Terraform request). OAuth is used by the MCP server and CLI. Scoped tokens are a spike; API keys on Free are organisation admin.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly access tokens take custom roles; Unleash has project- and environment-scoped tokens and service accounts.
- Agent (maybe): An agent cannot narrow the key, but its wrapper can: an allow-list of projects, environments and operations enforced before any call, a dry-run mode, and its own log of who asked for each change. The guard is automatic; anything outside the allow-list stops for a human.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/254 - User: the Terraform provider only takes a long-lived master API key, so CI workloads must store and rotate it; asks for the OIDC token exchange the management API now documents. Open.
  - [second-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7035 - Staff spike: a scope layer for OAuth tokens mapped to existing permissions (for example flag read), with unmapped permissions denied by default. Open.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8261 - Changes made with a Master API key have no author in the audit log response. Open.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8304 - Staff: deactivated or expired server-side environment keys still authenticate on Core SDK endpoints until the row is deleted. Open, 1 comment.
  - [second-hand; Flagsmith; 2025-06] https://github.com/Flagsmith/flagsmith/issues/5653 - Support: creation and deletion of server-side environment keys does not appear in the audit log. Labelled support-priority, open.
  - [second-hand; Flagsmith; 2023-01] https://github.com/Flagsmith/flagsmith/issues/1829 - No way to rotate or revoke a client-side environment key. Open since Jan 2023, 3 comments.

### S2-33 - API tokens are broader than the job needs
- Problem: A team wants a token that can only read, or only touch one namespace, project or environment, for a front-end app, a team's service or an automation. The available tokens grant full API access, so a leaked front-end token could modify flags and one team can reach another's flags.
- Who: Developers and platform engineers on shared deployments; one managing 'a very big group of teams' | Frequency: continuous | Small-team relevance: high - an agent on Flagsmith's Free plan holds an organisation-admin key, so this applies directly to hackathon entries
- Today: Put the API behind a proxy service; write authorisation policies by hand; exclude evaluation from authentication entirely.
- Rated strong: Seven first-hand threads; a recurring theme in the Flipt tracker in particular.
- Flagsmith (partial): On Flagsmith Free and unlicensed self-hosted the API key is full organisation admin; RBAC-scoped keys need a paid plan (brief and research/01).
- Competitors: Flipt uses policy-based authorisation and added opt-in authorisation on evaluation APIs in 2.14; Unleash scopes API tokens by project and environment and has service accounts and personal tokens.
- Agent (maybe): The agent's own access is the relevant case: a thin proxy holds the admin key and enforces an allow-list of operations, projects and environments for the agent, logging every call. Changing the allow-list is a human action.
- Evidence (7 entries):
  - [first-hand; Flipt; 2025-06] https://github.com/orgs/flipt-io/discussions/4337 - Reposted from the vendor forum: static tokens give full API access; asks for a read-only token for JavaScript clients.
  - [first-hand; Flipt; 2024-05] https://github.com/orgs/flipt-io/discussions/3099 - Concerned a malicious end user could modify flags with the front-end token; plans to wrap the API behind a service.
  - [first-hand; Flipt; 2026-10] https://github.com/flipt-io/flipt/issues/6656 - 4 comments. Version 2 lost namespace-scoped tokens for evaluation; maintainer notes more people are asking for authorisation on evaluation endpoints.
  - [first-hand; Flipt; 2023-10] https://github.com/flipt-io/flipt/issues/2287 - 7 comments. Tokens issued for one team's namespace could access other namespaces.
  - [first-hand; Flipt; 2025-06] https://github.com/orgs/flipt-io/discussions/4335 - Reposted from the vendor forum: wants roles per team restricted to that team's flags.
  - [first-hand; Unleash; 2022-10] https://github.com/Unleash/unleash/issues/2189 - 4 comments. Administrator for many teams wants to create client keys by API to manage their lifecycle with IaC.

### S8-33 - Flag tooling needs broad, long-lived admin credentials
- Problem: Each plugin - code-reference scanner, Terraform provider, editor extension, cleanup-issue creator, chat bot - wants an API key, and the available keys are broad. On Flagsmith's Free plan the only key is a full organisation admin. Teams end up with powerful static secrets in CI and on laptops.
- Who: Engineers setting up CI and tooling; security-minded leads. | Frequency: one-off | Small-team relevance: high - on the Free plan every tool holds a full admin key
- Today: Store the admin key as a CI secret; avoid the integration.
- Rated moderate: Several small first-hand signals across vendors and a Flagsmith staff issue; no single loud complaint.
- Flagsmith (partial): OIDC trust for CI and scoped keys exist on paid plans; the Free-plan key is full organisation admin.
- Competitors: Not compared in detail.
- Agent (maybe): A small broker holds the admin key and exposes a short list of narrow actions (read flags, upload references, propose a change) to CI jobs and agents, with writes held for approval. It makes the Free plan's single key safer to use; it is infrastructure rather than an agent.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/254 - Open: asks the provider to support OIDC workload identity, which the Management API now documents, instead of a static key.
  - [first-hand; LaunchDarkly; 2022-03] https://github.com/launchdarkly/ld-find-code-refs/issues/231 - Open, 2 thumbs-up: wants to run the scanner locally with no access token.
  - [first-hand; Statsig; 2025-07] https://github.com/statsig-io/terraform-provider-statsig/issues/9 - Open, 2 thumbs-up, 1 comment: a shared module forces every consumer to supply a valid API key even when flags are unused.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/8071 - Open, 1 thumbs-up, by Flagsmith staff, title only this round: creating cleanup issues should not require a GitHub credential (an earlier round recorded it as an organisation-wide write token).
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/third-party-integrations/project-management/gitlab - The GitLab integration needs an access token with the full `api` scope and a reminder to rotate it.
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly/ld-vscode - README: the extension needs a personal access token with Writer permissions; service tokens are not supported.

### S5-35 - Fine-grained permissions for people, keys and agents
- Problem: Teams want finer control over who, or which API key or agent, can change which flags in which environment. It is among the most-voted requests on DevCycle's board and a steady stream of Statsig releases.
- Who: Team leads and admins; team size not stated | Frequency: one-off | Small-team relevance: low - mostly an enterprise need, though the full-admin API key on Flagsmith Free matters for agent safety
- Today: Separate projects; trust and convention; a limited-permission user for the agent.
- Rated moderate: Recorded once because it is the third most-voted item on the one public board in this slice; otherwise an enterprise checkbox.
- Flagsmith (partial): RBAC and role-scoped API keys are Scale-Up and above; a Free-plan API key is full organisation admin (research/01).
- Competitors: Statsig: entity-level permissions and MCP roles. LaunchDarkly: custom roles and role scopes. ConfigCat: permission groups.
- Agent (no): Not something an agent solves. It is a constraint on Track 02 designs: on Free the agent's key can do anything, so the tool itself must enforce what the agent may do without asking.
- Evidence (4 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Custom Roles and Permissions' 18 votes (third highest on the board), backlog.
  - [first-hand; Statsig; 2023-10] https://github.com/statsig-io/statsig-feedback/issues/40 - 'Role Based Access Control on Individual Created Feature Gates Or Rules'; 2 comments (seen in issue list only; body not read).
  - [second-hand; Statsig; 2026-09] https://www.statsig.com/updates - Statsig shipped entity-level permissions and self-serve RBAC for MCP (Sep 2026), entity-level create permissions (Oct 2026) and a config delete permission (Jul 2026).
  - [second-hand; Tggl; unknown] https://tggl.io/solutions/for-operations-and-customer-success - Tggl lists custom roles so each person gets only the permissions their role needs.

### S1-28 - Permissions must be rebuilt by hand for each new environment
- Problem: An administrator who creates a new project or environment has to reapply the same roles and permissions manually, and roles cannot be managed through Terraform. Permissions are also coarse in places: QA staff who need to read a segment's rules cannot without the right to edit them.
- Who: Administrators on paid plans with role-based access control; one customer with a QA team (luk355). | Frequency: one-off | Small-team relevance: low - role-based access control is a paid feature and small teams usually give everyone admin
- Today: Click through the permission screens for each new environment; grant broader rights than intended.
- Rated weak: One staff epic and two customer reports; this is an enterprise-tier concern recorded once because permissions recur across the slice.
- Flagsmith (partial): Roles, groups and tag-based permissions exist on paid plans. No permission templates, no cloning of permissions to a new environment, no roles in the Terraform provider (request #5099 is closed as not planned; seen by title only).
- Competitors: not checked
- Agent (no): 
- Evidence (3 entries):
  - [first-hand; Flagsmith; 2023-08] https://github.com/Flagsmith/flagsmith/issues/2653 - Customer: only a few people may manage segments, but QA still need to read segment rules to know which traits to set; no read-only view exists. Open since Aug 2023, 3 comments.
  - [first-hand; Flagsmith; 2022-06] https://github.com/Flagsmith/flagsmith/issues/1204 - Customer must heavily restrict who can update flag state in production because some changes bypass change requests. Open, 5 comments.
  - [second-hand; Flagsmith; 2025-07] https://github.com/Flagsmith/flagsmith/issues/5838 - Staff epic: add roles and permissions to the Terraform provider and allow permission templates so new projects and environments inherit defined roles. Open, 1 comment with mock-ups.

### S7-35 - Connecting an agent means pasting long-lived keys or re-authenticating
- Problem: Developers do not want to put a static API key in an MCP config file that lives in a repository, and those who use browser sign-in find the session expires mid-task or the client fails to register.
- Who: Developers setting up vendor MCP servers in IDEs | Frequency: one-off | Small-team relevance: low - a setup annoyance, now largely solved on Flagsmith
- Today: Environment variables; re-authenticate and restart the session.
- Rated strong: Repeated across three vendors with reactions; Flagsmith already supports OAuth.
- Flagsmith (exists): OAuth for interactive clients and an organisation API key for headless use. Early registration and token bugs were closed in mid-2026.
- Competitors: Most hosted servers now use OAuth; ConfigCat, Flipt and FeatBit still take static credentials.
- Agent (no): 
- Evidence (4 entries):
  - [first-hand; LaunchDarkly; 2025-09] https://github.com/launchdarkly/mcp-server/issues/29 - Asks for OAuth because a key cannot be pushed to source control. Closed, 3 reactions, 4 comments.
  - [first-hand, UNVERIFIED; PostHog; 2025-06] https://github.com/PostHog/mcp/issues/39 - Title asks for MCP auth to avoid tokens in config; seen in the issue list with 5 reactions and 2 comments, body not opened.
  - [second-hand; PostHog; 2026-04] https://github.com/PostHog/posthog/issues/56757 - The MCP session token expires after a day and breaks multi-day work. Open, 1 comment.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/8113 - Claude Desktop could not register with Flagsmith's sign-in service. Closed.

## C9. Asking about or approving a flag change means leaving chat

Chat integrations only notify. Reading a flag's state, flipping it, or approving a pending change means opening the dashboard.

### S8-17 - Approving a flag change means leaving chat for the dashboard
- Problem: A reviewer hears about a pending change request by email, opens the dashboard, reads the diff and approves there. On Flagsmith's Free plan and open-source build there are no change requests at all, so a team that wants a second pair of eyes has no mechanism.
- Who: Reviewers and release owners; on small teams, whoever is second engineer that day. | Frequency: per release | Small-team relevance: high - the Free plan has no approval step, and the hackathon brief asks for a human approval
- Today: Email notification then dashboard; on Free, ask in chat and trust.
- Rated moderate: Docs on three vendors and one first-hand request; no Flagsmith user asking was found.
- Flagsmith (missing): Email only, on paid plans. The API has endpoints to create, list, approve and commit change requests.
- Competitors: LaunchDarkly approves in Slack and Teams, and in ServiceNow; Unleash posts change requests to Slack.
- Agent (yes): A chat bot posts the proposed change as a diff with Approve and Reject. On paid plans it calls the change-request approve and commit endpoints as the approver; on Free it holds the pending change itself and applies it through the CLI after approval. It records who approved and never applies a change its requester approved.
- Evidence (4 entries):
  - [first-hand; LaunchDarkly; 2025-07] https://github.com/launchdarkly/ldcli/issues/581 - Closed, 2 comments: no approval flows in the CLI; their approvals connect to ServiceNow and they want the same from scripts.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/administration-and-security/governance-and-compliance/change-requests - Change requests are Scale-Up and Enterprise only, and Flagsmith sends email notifications at assignment and approval; no chat channel is mentioned.
  - [second-hand; LaunchDarkly; unknown] https://launchdarkly.com/docs/integrations/slack/approvals - LaunchDarkly reviewers get the request in Slack and can approve and apply, approve only, decline or comment, with replies threaded.
  - [second-hand; Unleash; unknown] https://docs.getunleash.io/llms.txt - Unleash's Slack app posts change requests to channels.

### S8-18 - Flags cannot be read or flipped from chat
- Problem: During an incident or a support conversation someone asks in chat whether a flag is on for a customer, or needs it off now. Answering means finding a person with dashboard access. Flagsmith's Slack integration only announces changes.
- Who: On-call engineers, support and product people; not stated. | Frequency: per incident | Small-team relevance: medium - handy, but a five-person team can ask across the desk
- Today: Ask an engineer; open the dashboard.
- Rated weak: Vendor documentation only; no first-hand request found in this slice.
- Flagsmith (missing): Notification only.
- Competitors: LaunchDarkly's Slack app toggles targeting; GrowthBook's beta Slack app answers questions.
- Agent (yes): A chat command answers 'is X on for customer Y' with `flagsmith evaluate --identity` and the reason, and takes 'turn X off in production' by posting a confirmation that names the environment and requires a click from someone with the right role before the CLI runs. Reads are automatic; writes always confirm.
- Evidence (3 entries):
  - [second-hand; LaunchDarkly; unknown] https://launchdarkly.com/docs/llms.txt - LaunchDarkly's Slack app docs include pages for viewing, monitoring and controlling flags and for toggling flag targeting on and off.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/7085 - 3 upvotes, by GrowthBook staff: the Slack app (beta) subscribes channels to events and answers questions when mentioned, authenticating as the user.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/third-party-integrations/project-management/slack - Flagsmith's Slack integration sends a message when a flag is created, updated or deleted; no commands.

### S7-33 - Asking about or approving a flag change means leaving chat
- Problem: People who are not in the flag dashboard every day want to ask a question or approve a change where they already work. Without an assistant in chat or in the product they wait for an engineer or learn the dashboard.
- Who: Non-engineering teams at a LaunchDarkly customer; Flagsmith's own product lead proposed an in-app chatbot | Frequency: weekly | Small-team relevance: medium - small teams live in chat, but have fewer non-engineers needing access
- Today: Ask an engineer in chat; open the dashboard.
- Rated moderate: One first-hand statement of the need and Flagsmith's own parked attempt; the rest is vendor material.
- Flagsmith (missing): No in-product assistant and no chat agent. Not checked this session: what the existing Slack integration does beyond notifications.
- Competitors: LaunchDarkly Vega, PostHog AI, GrowthBook assistant and Slack app, Statsig Statbot, Reflag Linear and Slack agents.
- Agent (yes): A chat agent that answers read questions freely and turns write requests into an approval message that a named person accepts in the thread.
- Evidence (4 entries):
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/93 - The dashboard overwhelms teams who need it for one narrow purpose, and people now expect to ask an AI agent. Open.
  - [second-hand; Flagsmith; 2026-01] https://github.com/Flagsmith/flagsmith/issues/6572 - Flagsmith prototyped an in-app chatbot on its MCP as an embedded widget, then parked it. Closed, 1 reaction, 2 comments.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/7092 - GrowthBook's Slack app (beta) lets people tag the assistant and approve actions.
  - [second-hand; PostHog; 2026-11] https://posthog.com/docs/posthog-ai - PostHog AI answers in the app and, in beta, in Slack threads.

