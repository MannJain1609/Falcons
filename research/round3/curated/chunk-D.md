# Chunk D: Targeting, customers, support, verifying what is live

Each problem statement below merges several collected statements (the members). Up to six evidence entries are shown per member, first-hand and verified ones first; the full entries are in the slice files `../S*.json` under the member ID.

## D1. Finding out why a user gets a flag value, or what a customer has switched on

Support, success and engineering staff are asked 'why does this customer see this?' Answering takes many clicks, an engineer, or a guess; there is no one place that lists everything a customer or tenant has and the reason for each.

### S1-03 - Finding why a user gets a flag value takes many clicks
- Problem: When a user reports the wrong behaviour, an engineer has to open each segment override on the flag one at a time, compare its conditions with the user's traits, and check identity overrides, to learn which rule decided the value. Until November 2026 the API did not say which layer decided; it still does not say which condition matched or failed.
- Who: Developers and support or QA staff debugging targeting; one fintech team running A/B tests on segments (deepforest). Company size not stated. | Frequency: weekly | Small-team relevance: medium - every team debugs targeting, but small teams have few overrides per flag
- Today: Click through every override in the dashboard; call the admin API and read the JSON; maintainers suggested building a small private CLI on the API.
- Rated moderate: Two first-hand accounts from what looks like one company plus a long-open staff issue; the basic reason code shipped days ago, so the remaining gap is the condition-level explanation.
- Flagsmith (partial): Since v2.294.0 SDK responses carry a reason with three values, and the CLI issue 'Add reason, variant to flagsmith eval output' (flagsmith-cli #73) is closed as completed. Nothing reports which segment condition matched, which trait was missing, or why a user is not in a segment. No identity debugger.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly returns evaluation reasons with the rule id and has a live events debugger; Unleash has a Playground that shows which strategy and constraint decided.
- Agent (yes): Given an identity and a flag, the agent fetches the identity's traits, the flag's overrides in priority order and each segment's rules, replays the evaluation and writes a plain explanation: which rule won, which conditions failed, and what single trait change would flip it. Read-only, so it runs without approval; any fix it suggests (an override, a rule edit) goes to a human.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7074 - User says developers must open each segment override one by one and that debugging why a given user id gets a value is slow; asks for a single JSON view. Maintainer suggests building a CLI on the API. Open, 2 comments.
  - [first-hand; Flagsmith; 2025-03] https://github.com/Flagsmith/flagsmith/issues/5181 - User running A/B tests asks how to tell why an identity landed in group A, B or neither; maintainer agrees it would be useful but could not commit. Open, 5 comments; scoped as epic #8232 in Aug 2026.
  - [second-hand; Flagsmith; 2024-02] https://github.com/Flagsmith/flagsmith/issues/3459 - Staff-opened request for a live identity debugger because it is hard to see why identity data or SDK set-ups misbehave. Open since Feb 2024, 14 comments, several unfinished community attempts, new volunteer in Nov 2026.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8232 - Epic to expose evaluation reasons (environment default, segment override, identity override); closed as completed 24 Nov 2026.
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/releases/tag/v2.294.0 - Release v2.294.0 (20 Nov 2026) lists 'Surface engine reasons in flag responses'.

### S1-36 - Seeing and managing everything a customer or tenant has switched on
- Problem: B2B teams model each customer organisation as a segment or an identity and want to answer 'what does this customer get?' and change it in one place. The most upvoted discussion in Flagsmith's forum asks to manage flags from the segment's side rather than opening each flag. Users who belong to several organisations add a further complication the data model does not handle.
- Who: B2B SaaS teams where features are enabled per customer organisation; one team segments by client factory (Jaribeau). | Frequency: weekly | Small-team relevance: high - per-customer feature enablement is everyday work at B2B startups, often done by support or sales rather than eng…
- Today: Open each flag and look for the customer's override; use the segment's associated-features tab added in 2022; keep a spreadsheet of who has what; set session traits before fetching flags.
- Rated moderate: The most-upvoted discussion in the forum (14) and a 5-upvote staff proposal both concern per-organisation flags; the first was partly answered in 2022.
- Flagsmith (partial): The segment page lists and edits associated feature overrides (since 2022); the feature page lists identity overrides; Compare Identities exists. No single report of a tenant's effective flags across environments, and no multi-organisation context for one user.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly's context page shows the expected variation of every flag for that context; Reflag (formerly Bucket) and Tggl are built around per-company feature access.
- Agent (yes): Asked 'what does Acme have?', the agent lists every flag whose value for that tenant differs from the default, per environment, with the rule responsible. Asked 'give Acme the new export', it drafts the override. Reports are automatic; any change waits for approval, which suits requests coming from support or sales.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2022-07] https://github.com/Flagsmith/flagsmith/discussions/1340 - User whose customers are separate organisations modelled as segments wants to see and edit flags from the segment view. 14 upvotes, the most of any discussion in the repository; answered with inline editing of segment overrides in Aug 2022.
  - [first-hand; Flagsmith; 2022-07] https://github.com/Flagsmith/flagsmith/issues/1303 - B2B customer: hard to keep track of which per-user overrides exist for a feature; they target by client factory and then by specific users within it. Closed Mar 2023 for Core, 4 comments.
  - [second-hand; Flagsmith; 2023-01] https://github.com/Flagsmith/flagsmith/discussions/1839 - Staff proposal for identity contexts, with switching organisation in a multi-tenant app as the first use case. 5 upvotes, 7 comments, including users describing people who belong to several organisations; not built.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8289 - Staff note that identities are often not users but services, tenants, regions or cells, so an identity override can affect many people. Open.

### S2-13 - Checking whether a flag is on for one specific user
- Problem: After changing targeting, a developer, a support person or a coding agent wants to confirm what a named user actually gets. Reading the rule is not the same as evaluating it, especially with several rules; agents either leave the vendor's MCP server to call another API or infer the answer.
- Who: Developers testing agent workflows; a team wanting a support agent to check flags by client ID | Frequency: per flag | Small-team relevance: high - developers and support share this question and small teams have no internal tool for it
- Today: Call the playground or front-end API by hand; read the rule and reason about it; log in as the user.
- Rated moderate: Recent and specific, with a second user naming the support use case; few voices so far.
- Flagsmith (partial): 'flagsmith evaluate --identity' returns the resolved flags but not the reason, and the MCP server cannot read identities or overrides (research/01). An identity debugger request has been open since 2024.
- Competitors: Unleash has a Playground and, since late 2026, an MCP 'evaluate' tool returning enabled, disabled or unknown for a context. Flipt has an evaluate CLI command and a UI console.
- Agent (yes): Given a user and a flag, evaluate through the CLI, then walk identity overrides, segment overrides and environment default to name the rule that decided it. Read-only and autonomous; if the answer is wrong, propose the override and wait for approval.
- Evidence (4 entries):
  - [first-hand; Unleash; 2026-09] https://github.com/Unleash/unleash-mcp/issues/85 - 4 comments, 3 eyes reactions. In a test with three coding agents, one used the playground API, one the front-end API and one inferred the result from the rule; a second user wants a support agent to check a flag for a client ID. Closed 2026-10 by a new tool.
  - [first-hand; Unleash; 2026-09] https://github.com/Unleash/unleash/issues/12680 - Same request cross-posted to the main repo; maintainer agrees it makes sense.
  - [second-hand; Flipt; 2023-10] https://github.com/flipt-io/flipt/issues/2254 - Maintainer request for an evaluate CLI subcommand to check configuration and connectivity; 1 thumbs-up, 2 hearts, shipped.
  - [second-hand; Unleash; unknown] https://docs.getunleash.io/integrate/mcp - Docs list 'checking why a user does or doesn't get a flag' among MCP capabilities.

### S4-11 - Working out why a user got a particular flag value
- Problem: The most common forum question is some form of 'my flag returns false, undefined or the wrong variant for this user'. The causes are spread across release conditions, missing person properties, identity timing, local versus remote evaluation and ad blockers, and the person asking has to test each by hand.
- Who: Developers integrating flags, many on first setup; forum posters, sizes not stated | Frequency: weekly | Small-team relevance: high - this is a first-week problem for every team adopting flags, with nobody internal to ask
- Today: Trial and error; add console logging; ask in the forum or support; add yourself as a release condition to test.
- Rated moderate: Many forum threads recur on this, but I could read only their titles; the GitHub evidence is vendor-authored.
- Flagsmith (missing): No endpoint explains why an identity gets a value; API and CLI return resolved flags only (research/01).
- Competitors: PostHog: evaluation-reasons and test-evaluation endpoints and MCP tools, and a debugging skill. LaunchDarkly has an evaluation explanation in its SDKs.
- Agent (yes): This is the organisers' 'explain which flags a user sees' starter idea, so expect many entries. The agent reads the identity's traits, the flag's segment overrides and identity overrides, replays the rules, and names the rule that decided the value; read-only, no approval needed.
- Evidence (7 entries):
  - [first-hand, UNVERIFIED; PostHog; 2024-10] https://posthog.com/questions/feature-flag-coming-as-undefined-in-some-cases - Forum thread, 7 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2025-02] https://posthog.com/questions/feature-flag-enabled-always-return-false - Forum thread, 3 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2025-04] https://posthog.com/questions/is-feature-enabled-returns-inconsistent-values-across-environments - Forum thread, 3 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; unknown] https://posthog.com/questions/some-users-are-getting-the-wrong-value-for-a-feature-flag - Forum thread on some users getting the wrong flag value; the answer points at ad blockers and suggests server-side evaluation. (Seen only as a web-search result summary; page not opened.)
  - [second-hand; PostHog; 2026-01] https://github.com/PostHog/posthog/issues/46166 - PostHog spec for a built-in 'what if' flag simulator, arguing it must sit next to real evaluation logic and person data; a community member built an outside prototype; closed 2026-06; a test-evaluation endpoint and MCP tool now exist.
  - [second-hand; PostHog; 2025-05] https://github.com/PostHog/posthog/issues/32341 - A support-relayed 'bug' that turned out to be a misunderstanding of how condition sets match (a 0% set does not match); 6 comments, closed 2026-11 as working as designed.

### S5-20 - Support staff cannot see which flags a customer has, or why
- Problem: Support and customer-success staff need to know which features a given customer or user has on, and why, but the flag dashboard is built for engineers. They ask a developer or get lost in targeting rules, and truncated segment member lists mean membership cannot be confirmed.
- Who: Customer-success and support staff, and the engineers they interrupt; one LaunchDarkly customer is rolling the dashboard out to non-engineering teams | Frequency: weekly | Small-team relevance: high - at a startup the support team is often a founder or a first CS hire with no dashboard training
- Today: Ask an engineer; read targeting rules by hand; internal admin pages; the vendor's per-user page where one exists.
- Rated moderate: One clear first-hand request and three vendors shipping per-user views. Matches an organizer starter idea; the new point is that the asker is often not an engineer.
- Flagsmith (partial): CLI `flagsmith evaluate --identity` shows the flags an identity resolves (CLI page checked); the MCP server cannot read identities or overrides (research/01); the segments FAQ says a segment's identities can be listed in the UI.
- Competitors: Reflag user and company pages; DevCycle evaluation reasons and lookup; ConfigCat 'Test with User'; LaunchDarkly evaluate-for-context API.
- Agent (yes): A chat bot takes 'what does acme@example.com see?', evaluates the identity through the Flagsmith CLI or API, and explains each value by naming the segment override, identity override or default behind it. It is read-only, so no approval; a follow-up such as 'turn it on for them' goes to approval.
- Evidence (7 entries):
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/93 - Says the dashboard is overwhelming for teams with one narrow need; customer-success wants to see which flags a customer has turned on; open.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/97 - Segment target lists are cut after ten values, so a client cannot verify whether a target is a member; open.
  - [first-hand; Statsig; 2022-09] https://github.com/statsig-io/statsig-feedback/issues/31 - Asks for an SDK method that lists every experiment and group a user is in, without a server call; closed.
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Organization Wide Evaluation Lookup' 1 vote, backlog.
  - [second-hand; Reflag; 2026-03] https://reflag.com/changelog - Reflag added a per-user page showing enabled flags and first and last exposure, to help with support requests and debugging.
  - [second-hand; DevCycle; 2025-08] https://devcycle.productlane.com/changelog - DevCycle added evaluation reasons to every variable evaluation, to show why a user got a value.

### S6-09 - Support cannot explain why a customer sees a feature or not
- Problem: When a customer reports a missing or unexpected feature, the answer is spread across the flag tool, the permission system and the plan logic. Support or an engineer checks each one by hand, and bugs that only affect a targeted subset are hard to reproduce.
- Who: Support staff and the engineers they escalate to, at B2B SaaS companies | Frequency: weekly | Small-team relevance: medium - at a small company the engineer is also support, so each case interrupts development
- Today: Look the user up in each system in turn; impersonate the user; ask an engineer to read the targeting rules.
- Rated moderate: The sharpest statement comes from a vendor founder; three first-hand accounts confirm the three-system setup but do not describe the support cost.
- Flagsmith (partial): `flagsmith evaluate --identity` returns what an identity gets but not which segment or override decided it; an Identity Debugger request has been open since 2024 (research/01).
- Competitors: DevCycle announced 'User Debug Tools' in its Q3 2025 update (title seen, not opened). Others not checked.
- Agent (yes): A bot answers 'why does user X see or not see feature Y' by reading the flag state, the identity's traits and overrides and the segment rules, then naming the rule that decided it. It is read-only; any fix it suggests goes through a human. This is one of the organisers' starter ideas.
- Evidence (5 entries):
  - [first-hand; LaunchDarkly; 2023-02] https://news.ycombinator.com/item?id=34706596 - Uses LaunchDarkly for rollouts, an ACL layer for team permissions and custom code for plan features; sees heavy overlap and wants one system. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-04] https://news.ycombinator.com/item?id=35520219 - Company uses one hasFlag call for entitlements and experiments, with roles also granting flags. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-04] https://news.ycombinator.com/item?id=35516752 - Company uses flags for customer licences and a separate authorisation layer for users. (HN Algolia API, read twice.)
  - [first-hand; none; 2026-06] https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m - Engineering manager: a production bug was slow to diagnose because the old flag config had targeted only a subset of users, so it could not be reproduced until that group was identified. No company tool named; the post promotes the author's own product.
  - [second-hand; Prefab; 2023-04] https://news.ycombinator.com/item?id=35520539 - Founder of a flag and config vendor: support staff spend too long checking three systems to see why a person cannot see something; a check should return the reason as well as the answer. (HN Algolia API, read twice.)

### S7-08 - Support and success staff cannot ask which flags a customer has
- Problem: People outside engineering need to know which flags a given customer has on, and why, to answer tickets. The dashboard overwhelms them, so they ask an engineer or an AI agent. Agents without an evaluation tool walk every flag one by one, which takes minutes, or infer the answer from the rules.
- Who: Customer-success and support teams at a LaunchDarkly customer onboarding staff slowly; an Unleash user building a support agent | Frequency: continuous | Small-team relevance: high - in a small company support asks engineers directly
- Today: Ask an engineer; build an internal tool on the API; let the agent read every flag in turn.
- Rated strong: Two first-hand requests from different vendors' users, one with three reactions; this is also one of the organisers' starter ideas.
- Flagsmith (partial): The CLI's `evaluate --identity` prints each flag with a reason (environment default, segment override, identity override) and variant. Nothing in the MCP, and nothing a non-developer would use.
- Competitors: PostHog, Unleash, Flipt, FeatBit and OpenFeature expose evaluation as an MCP tool; PostHog and Unleash also return the reason.
- Agent (yes): A read-only chat bot that takes a customer identifier, runs the evaluation with reasons, and answers in plain language with the rule that matched. No approval needed because it never writes.
- Evidence (5 entries):
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/93 - Customer-success teams want to see which flags a customer has on; a test with the current MCP took minutes running through every flag. Open, 0 comments.
  - [first-hand; Unleash; 2026-09] https://github.com/Unleash/unleash-mcp/issues/85 - Request to check whether a flag is on for a specific user; a commenter wants it so a support agent can check a flag for a client ID. Closed as shipped, 3 reactions, 4 comments.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith-cli/issues/73 - Flagsmith added reason and variant to `flagsmith eval` output. Closed.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - The MCP tool list has no identity or evaluation tool.
  - [second-hand; PostHog; 2026-11] https://posthog.com/docs/feature-flags/surfaces/mcp - `feature-flags-evaluation-reasons-retrieve` shows how flags evaluate for a user and why.

### S3-35 - Nobody can explain why a user was or was not enrolled
- Problem: A developer or support person needs to explain a specific user's experience: were they in the test, which variant, and if not, why. The SDK returns the default value without saying whether targeting failed or the user fell outside the traffic share, and 'ready' does not mean experiment assignment has happened.
- Who: Developers building debug panels and evaluation logs; analysts answering questions about individual users. Team size not stated. | Frequency: per incident | Small-team relevance: medium - support questions about one user arrive at any size; not stated
- Today: Reproduce locally with the user's attributes; read the rules by hand; query exposure tables.
- Rated moderate: Three first-hand GrowthBook threads; vendors (including Flagsmith) have been adding 'reason' output, which confirms the need.
- Flagsmith (partial): flagsmith evaluate --identity returns the resolved flags, and a closed CLI issue suggests reason and variant were added in August 2026 (title only, not verified in docs). Experiment enrolment reasons were not checked.
- Competitors: GrowthBook: DevTools, feature simulator, exposure debugger, 'Feature Diagnostics'. GO Feature Flag: goff-cli evaluate. OpenFeature: evaluation details carry a reason.
- Agent (yes): Given an identity, the agent evaluates their flags, reads the segments and overrides, and answers in a sentence which rule matched or why none did, including experiment rollout share. Read-only and autonomous; this is one of the organisers' starter ideas, so expect competition.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/discussions/6737 - User proposal with a draft PR: evaluation collapses 'targeting missed' and 'outside coverage' into the default value, so logs and debug panels cannot explain non-enrolment. 1 upvote, 2 comments.
  - [first-hand; GrowthBook; 2023-08] https://github.com/growthbook/growthbook/issues/1570 - Open, user-filed: wants to query a user and see which experiments they are in. 1 comment; an audit note says an exposure debugger was added later.
  - [first-hand; GrowthBook; 2023-09] https://github.com/growthbook/growthbook/issues/1646 - Open, user-filed: the SDK 'ready' flag does not cover experiment assignment, so events were sent without experiment details. 1 thumbs-up, 1 comment.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith-cli/issues/73 - Closed Flagsmith CLI issue titled 'Add reason, variant to flagsmith eval output' (title and state only).
  - [second-hand; GO Feature Flag; 2024-10] https://github.com/thomaspoignant/go-feature-flag/issues/2560 - Maintainer-filed and shipped: a CLI evaluate command to see which variant a given context gets from a flag file. 7 comments.

## D2. Per-customer enablement and beta lists are maintained by hand

Turning a feature on for one customer or a beta group means pinging an engineer, who edits a targeting list. Lists are copied from trackers or spreadsheets, changing one entry by API is awkward, and nobody reviews who is on them.

### S6-08 - Per-customer enablement and beta lists are handled by pinging engineers
- Problem: In a B2B product, sales, support and customer success need a feature switched on for one account: a demo, a contract term, an early-access customer, a large client who must not see a change yet. They ask an engineer, who edits a targeting rule or an override by hand, and nobody tracks who was given what or when it should end.
- Who: Engineers, sales and support staff at B2B SaaS companies; several speakers describe clients paying tens of thousands of dollars a month | Frequency: weekly | Small-team relevance: high - an early B2B startup with 20 to 200 customers lives on per-account exceptions
- Today: An engineer edits segment lists or overrides on request; some teams build an internal admin panel, an opt-in page backed by a script, or keep a list of opt-in customers in the flag itself.
- Rated strong: Five first-hand accounts from B2B teams between 2020 and 2025 plus two general statements and a vendor case study, consistent with research/08 section A; none is about Flagsmith specifically.
- Flagsmith (partial): Identity overrides and segments exist in the dashboard, API and CLI. The MCP server cannot read or write identities or identity overrides (research/01). Role-based access is a paid feature. No expiry on overrides was found (not checked in depth).
- Competitors: Reflag (formerly Bucket) ships 'company toggles' aimed at B2B (changelog title seen, not opened); Tggl positions itself for non-technical users.
- Agent (yes): A chat bot handles 'enable X for Acme until 30 June': it resolves the account to identities or a segment, shows what they get today, asks an approver, applies the override with a recorded reason, and comes back at the end date to propose removing it.
- Evidence (9 entries):
  - [first-hand; none; 2025-08] https://news.ycombinator.com/item?id=44811396 - Some flags must be enabled for specific customers on demand, by contract type or NDA, and non-engineering departments need to change them over time. (HN Algolia API, read twice.)
  - [first-hand; none; 2020-10] https://news.ycombinator.com/item?id=24929580 - Rolls features out client by client because one client's test can conflict with another's (Bullet Train thread). (HN Algolia API, read twice.)
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40814716 - Opt-in beta features are often not temporary, and large customers hold back UI changes until their staff are trained. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-02] https://news.ycombinator.com/item?id=34838741 - Former company shipped daily but flagged anything large clients might see; a layout tweak caused support trouble with clients paying tens of thousands a month. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-09] https://news.ycombinator.com/item?id=37619735 - Built a per-customer config system with admin panels so support can see and change a customer's settings; flags live in a namespace of it. (HN Algolia API, read twice.)
  - [second-hand; none; 2018-03] https://news.ycombinator.com/item?id=16539270 - Commenter on a flag startup's Launch HN (69 points, 49 comments) explains that sales can use flags to switch on unreleased features for a prospect during a call or mark a customer as enterprise; reads as a general description, not clearly their own team. (HN …

### S5-23 - Beta and early-access lists are copied from trackers by hand
- Problem: Running a beta or early-access programme means tracking which customers asked for a feature (in Jira, Linear or a CRM), enabling it for them, letting users opt in or out, and telling them it is on. The list of who should have access lives in the tracker or a spreadsheet and is pasted into targeting rules by hand.
- Who: PMs, customer-success staff and engineers at B2B SaaS companies; team size not stated | Frequency: per release | Small-team relevance: high - design-partner and beta programmes are how early-stage B2B companies ship
- Today: Paste IDs into targeting rules; CSV uploads; an opt-in settings page backed by a custom table; Jira or Linear links kept up by hand, or with curl calls in CI.
- Rated moderate: A 12-vote board item and one first-hand issue; two startup-focused vendors built features for it.
- Flagsmith (partial): Jira, GitHub and GitLab integration pages and a CSV cohort-import page exist in the docs sitemap (pages not read); no end-user opt-in feature was found.
- Competitors: Reflag: end-user opt-in hooks and a Linear agent. DevCycle: Jira integration. ConfigCat: Jira, Trello and monday.com apps.
- Agent (yes): An agent reads the tracker for customers attached to a feature request, proposes the Flagsmith segment or identity changes that give them access, applies them after approval, and comments back on each ticket. It can also remove beta access once the flag is on for everyone.
- Evidence (5 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Updating DVC Targeting from JIRA' 12 votes (joint sixth), 'CSV Audience Imports' 8, 'Linear Integration' 5 (planned), 'Embed JIRA Epic into Associated Fea…
  - [first-hand; LaunchDarkly; 2024-06] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/121 - Wants the Jira custom field for feature flags updated automatically from PRs; says it can be done today by adding curl calls; open since Jun 2024.
  - [second-hand; Reflag; 2026-09] https://reflag.com/changelog - Reflag shipped end-user opt-in so users or whole companies can opt into beta features from inside the product.
  - [second-hand; Reflag; unknown] https://github.com/reflagcom/docs/blob/main/integrations/linear.md - Reflag's Linear integration lets someone mention the agent on an issue to create a flag or release to the customers that requested it.
  - [second-hand; Tggl; unknown] https://tggl.io/solutions/for-developers - Tggl describes adding user IDs to a hard-coded list as needing a full pull request and deployment.

### S2-17 - Changing one value in a targeting list by API is awkward
- Problem: An engineer who needs to add or remove one ID in an allow-list constraint or segment has to fetch the whole strategy, find the array index and send a JSON patch, or resend the full object; the docs say partial updates work but the server rejects them. In the UI values are added one at a time, and the same value used in several places must be changed in each.
- Who: Developers and support engineers maintaining allow-lists; size not stated | Frequency: weekly | Small-team relevance: high - beta lists and customer allow-lists are maintained by hand at small companies
- Today: Copy the request from the UI's side panel; write a script that reads, edits and PUTs the full object; edit by hand.
- Rated moderate: Four first-hand accounts of the same chore from different angles.
- Flagsmith (unknown): Not checked whether Flagsmith segment updates require the full rules payload or how list values are edited in bulk.
- Competitors: Flipt 2.10 added a bulk edit mode for constraint values; Unleash offers reusable segments so a list lives in one place.
- Agent (yes): From a chat request such as 'add account 4821 to the beta segment in staging', the agent reads the current rule, shows the before and after, waits for approval, writes, then verifies by evaluating that account.
- Evidence (4 entries):
  - [first-hand; Unleash; 2025-09] https://github.com/orgs/Unleash/discussions/10707 - Removing one value from a constraint means getting the list, finding the index and sending a remove patch; author asks for something simpler and is told to PUT the full desired state.
  - [first-hand; Unleash; 2024-08] https://github.com/Unleash/unleash/issues/7987 - Open since 2024-08, 3 comments. Author migrating data needs to update segments by API; docs say unspecified fields are untouched but the endpoint requires the full body.
  - [first-hand; Flipt; 2026-06] https://github.com/orgs/flipt-io/discussions/5961 - Team makes heavy use of is-one-of lists and wants to load values from a file instead of adding one by one; answered by a bulk edit mode in 2.10.
  - [first-hand; Unleash; 2024-07] https://github.com/Unleash/unleash/issues/7537 - Open. Wants variables defined once and referenced in many strategies and variant payloads, to change them without missing a spot.

### S4-43 - Beta programmes are enrolled one user at a time
- Problem: For an early-access or beta feature, someone on the team has to opt each user in, there is no button for it on the user's page, and a whole customer account cannot be enrolled at once, so people in the same company see different things.
- Who: Product and customer-success people running betas; a forum poster; an outside commenter wanting workspace-level enrolment | Frequency: weekly | Small-team relevance: high - design-partner betas run by hand are how early B2B startups release
- Today: Call the API or SDK for each user; add users to a cohort or a release condition by hand.
- Rated weak: Two low-vote issues, one with a first-hand comment.
- Flagsmith (unknown): Not checked. Flagsmith has no early-access product that I know of; enrolment would be done with identity overrides or a segment.
- Competitors: PostHog: early access feature management with self-service opt-in. LaunchDarkly and others: segments with manual lists.
- Agent (yes): From a chat message such as 'add Acme to the reporting beta', the agent resolves the account's identities, adds them to the beta segment or sets overrides, confirms what they now see, and keeps a dated list of who is enrolled and why. A human approves production enrolments in bulk.
- Evidence (2 entries):
  - [first-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/101861 - 'Allow early access features to use groups': per-user opt-in leads to inconsistent experience; an outside user wants an owner or admin to enrol a whole workspace; 1 thumbs-up; open.
  - [second-hand; PostHog; 2025-09] https://github.com/PostHog/posthog/issues/38280 - 'Opt in user manually through the UI' for early access features, raised from a forum question; 1 thumbs-up; open.

### S1-19 - No way to list segment members or review hand-picked users
- Problem: A team that adds beta testers by setting a trait wants to review and prune that list as people come and go. The segment page shows only a random sample of identities, most of whom are not in the segment. Teams that test in production by overriding flags for their own accounts keep browser bookmarks to find those users again.
- Who: Small product teams running beta programmes and testing in production with their own user accounts (hsmork and one other). | Frequency: weekly | Small-team relevance: high - beta-tester lists and testing with your own account are small-team habits
- Today: Search identities one at a time; keep a separate list of beta testers; bookmark individual user pages in the browser.
- Rated moderate: A clear first-hand account from a small-team workflow, corroborated by a second user and by Flagsmith building the feature.
- Flagsmith (partial): Segment membership inspection is being built (epics #7405 and #7469, 2026) and member export (#7417) is open. Not verified in the docs whether counts or lists are generally available. Identity aliases exist for search.
- Competitors: General knowledge, not verified in this pass: PostHog cohorts list their members; LaunchDarkly's contexts list can be filtered by attribute.
- Agent (yes): The agent periodically lists identities carrying the beta trait or holding identity overrides, cross-checks them against a source of truth such as the user database or staff directory, and proposes removals for people who have left. The review is automatic; removals are approved in a batch.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2025-01] https://github.com/Flagsmith/flagsmith/discussions/5068 - User wants to clean up a beta-testers segment periodically; the users tab shows a random sample where over 99% are not members. 2 upvotes; a second user has the same question and found only help-centre articles.
  - [first-hand; Flagsmith; 2023-02] https://github.com/Flagsmith/flagsmith/issues/1950 - Same user earlier: they test in production by toggling flags for their own users and want a favourites list instead of browser bookmarks. Open since Feb 2023, 3 comments; partly eased by identity aliases in 2025.
  - [second-hand; Flagsmith; 2026-05] https://github.com/Flagsmith/flagsmith/issues/7417 - Staff plan for an async export of every identity matching a segment. Open.
  - [second-hand; Flagsmith; 2026-05] https://github.com/Flagsmith/flagsmith/issues/7405 - Epic to count, list, sample and stream identities matching a segment; superseded by a later beta epic (#7469) with a different storage design.

## D3. Account- and plan-level entitlements built on flags drift from billing

B2B teams use flags to gate features by customer account or plan. Targeting a whole account is awkward, and what the flags grant drifts from what the customer pays for.

### S5-22 - Targeting a whole customer account or plan is awkward
- Problem: B2B products release to customer accounts, not individual users: 'turn it on for Acme', 'only the Business plan gets export'. Most flag tools model a single user, so teams copy the company and plan onto every user as attributes, keep plan segments in step with billing by hand, and operations or customer-success staff wait on a developer to enable a feature for one customer.
- Who: B2B SaaS teams; a small team (Thrive) lists targeting 'by Workspace and by person' as a selection criterion, so that one company can get a feature first | Frequency: weekly | Small-team relevance: high - B2B startups are exactly who Reflag and Tggl aim this at
- Today: Company ID and plan stored as user traits; one segment per plan or per customer list; hard-coded plan checks; a separate billing or entitlement service.
- Rated moderate: One first-hand statement from a small team; the rest is positioning by the two vendors that target B2B startups, and board votes.
- Flagsmith (partial): Identities, traits and segments can express company or plan targeting, but there is no first-class company entity, and the segments FAQ gives no guidance on account-level targeting or entitlements (page checked).
- Competitors: Reflag: company is a first-class object with company-level segments and exposure counts. LaunchDarkly: multi-kind contexts. Statsig: custom ID types.
- Agent (yes): Given 'enable bulk export for Acme', an agent finds the account's identities or the trait that marks them, proposes the smallest change (add to a segment, or a segment override), shows who is affected, and applies it after approval. A scheduled variant compares plan segments with the billing system and reports differences.
- Evidence (6 entries):
  - [first-hand; none; 2026-09] https://github.com/Thrive-feedback/Thrive-monorepo-2/issues/108 - A small team choosing a flag tool requires targeting by workspace as well as by person, so a feature can go to one company first; open.
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'CSV Audience Imports' 8 votes, 'Org-Level Reusable Audiences' 4, 'Contexts' 3; all in backlog.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/93 - Customer-success wants to see which flags a customer has on; open.
  - [second-hand; Reflag; unknown] https://github.com/reflagcom/docs/blob/main/product-handbook/feature-entitlements/README.md - Reflag's docs say most flagging services focus on end users rather than company accounts, and describe gating by subscription plan with company attributes and company-level segments.
  - [second-hand; Reflag; unknown] https://reflag.com/ - Reflag's home page presents company-level targeting (a company ID set alongside the user ID) together with launch monitoring of exposure and adoption.
  - [second-hand; Tggl; unknown] https://tggl.io/solutions/for-operations-and-customer-success - Tggl says operations staff otherwise wait on developers for plan updates or enabling beta features for a customer.

### S2-18 - Per-customer flag values and plan entitlements are bolted on
- Problem: A B2B team wants the same flags for every customer with different values per customer, plan limits and opt-ins, and wants customer-facing staff or the customers themselves to change them. They end up with one segment per customer or a separate service, and customer identifiers leak into client-side payloads.
- Who: B2B and white-label product teams; one creates a segment per customer keyed by UUID | Frequency: weekly | Small-team relevance: high - plan gating and per-customer switches are core work at an early B2B startup
- Today: One segment per customer; custom context fields plus constraints; a separate entitlement service.
- Rated moderate: Five first-hand accounts, each a slightly different shape of the same need.
- Flagsmith (exists): Flagsmith has identity overrides and trait-based segments, which fit this; syncing from billing and self-service editing were not checked.
- Competitors: Flipt excluded segment names from client snapshots in response; Unleash suggests custom context fields with constraints.
- Agent (yes): Sync plan and entitlement data from the billing system or CRM into Flagsmith traits, segments or identity overrides, show the diff, and apply after approval; answer 'what does customer X have and why'.
- Evidence (5 entries):
  - [first-hand; Flipt; 2023-07] https://github.com/orgs/flipt-io/discussions/1885 - White-label platform wants the same flags and segments for all customers with different values per customer.
  - [first-hand; Flipt; 2026-06] https://github.com/flipt-io/flipt/issues/5989 - 3 thumbs-up. Team creates one segment per customer; segment names and descriptions were visible in the client-side snapshot, so they asked for private metadata.
  - [first-hand; Flipt; 2025-04] https://github.com/flipt-io/flipt/issues/3828 - Comment on the v2 announcement: wants per-user or per-entity settings combined with default flag logic to offer self-service toggles without a separate service.
  - [first-hand; Unleash; 2023-03] https://github.com/orgs/Unleash/discussions/3253 - Evaluator asks whether a flag tool can enforce usage limits and quotas per customer.
  - [first-hand; Unleash; 2023-03] https://github.com/orgs/Unleash/discussions/3224 - 5 comments. Company using flags widely wants per-client configuration values such as timeouts; reports problems once usage got complex.

### S6-10 - Plan entitlements built on flags drift from billing
- Problem: Small SaaS teams gate paid features with flags or a hand-kept table of paying users. Booleans work, but usage limits, seats, grandfathered plans and one-off deals do not fit, and nothing keeps the flag state in step with what the billing system says the customer bought.
- Who: Engineers at early-stage SaaS companies; one is a small team selling a VS Code extension, one describes a product with more than 50 billing plans | Frequency: continuous | Small-team relevance: high - early SaaS teams change pricing often and have no entitlement system
- Today: A SQL table of paying users checked by email, tags on users merged with plan tags, flag values used as limits, custom code per plan, and manual fixes when billing and access disagree.
- Rated moderate: Seven first-hand accounts that small teams do this; only two describe real pain from it. Research/08 section A has the incident-grade accounts, all from larger companies.
- Flagsmith (partial): A plan can be sent as a trait and gated with a segment, and identity overrides cover one-off deals. No billing integration was looked for; not checked.
- Competitors: Separate entitlement products exist (Planship, Autumn, Kinde, Tier, Enrolla all appeared as Show HNs); Reflag targets B2B feature access.
- Agent (maybe): An agent reads subscriptions from Stripe and identities' plan traits and overrides from Flagsmith, reports customers whose access does not match what they pay for, and proposes the trait or override changes. A human approves each batch; it never changes billing.
- Evidence (8 entries):
  - [first-hand; none; 2022-11] https://news.ycombinator.com/item?id=33431455 - Small team gates a paid VS Code extension by checking the user's email against a SQL table of paying users; changing the price means editing an env var on Vercel, and per-seat plans would need a refactor. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-04] https://news.ycombinator.com/item?id=35520219 - One hasFlag API covers entitlements, but usage tiers such as 100 free messages or 5MB against 50MB uploads do not fit it. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-02] https://news.ycombinator.com/item?id=39512800 - Flags with attached values end up as API plan limits and one-off customer requests; 'tempting' though probably not the best fit. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-02] https://news.ycombinator.com/item?id=34662956 - A past project had more than 50 billing plans plus custom plans for key customers; moving to a separate entitlements system was painful. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-12] https://news.ycombinator.com/item?id=42464522 - Frequent early pricing changes leave grandfathered entitlements spread across pricing pages, LaunchDarkly-style flags and the authorisation system. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-02] https://news.ycombinator.com/item?id=34706405 - Runs homegrown per-user and per-team tags merged with plan tags and sees no reason to pay a vendor or share user data for it. (HN Algolia API, read twice.)

### S4-25 - B2B targeting needs users and accounts in one flag
- Problem: A B2B team wants to release to a list of customer accounts plus a few named users, or to half of enterprise accounts but only their admins. A flag targets either users or one group type, never both, so they split one feature across several flags or copy account data onto every user.
- Who: A B2B SaaS engineer (issue author) and at least six further customer reports via support tickets and a customer call | Frequency: per flag | Small-team relevance: high - most seed-to-Series-B SaaS companies are B2B and release account by account
- Today: Two flags for one feature combined in code; duplicate account properties onto each user; maintain lists by hand.
- Rated strong: A first-hand B2B author, 6 thumbs-up, and at least six further customer reports attached over a year.
- Flagsmith (unknown): Not checked. Flagsmith models identities with traits and segments; whether an account-level entity or mixed targeting is supported was not reviewed.
- Competitors: PostHog: group-targeted flags (one group type per flag) with mixed targeting in progress. LaunchDarkly: contexts with multiple kinds.
- Agent (maybe): An agent could take 'release to accounts A, B and these three users' in plain words and maintain the segment or overrides that express it, showing the resolved list for approval; it does not remove a data-model limit.
- Evidence (6 entries):
  - [first-hand; PostHog; 2025-06] https://github.com/PostHog/posthog/issues/33206 - 'Target users & groups in same feature flag' by a B2B user: users and merchants cannot be targeted together; 6 thumbs-up, 9 comments, most of them further support tickets and a customer call (2025-07 to 2026-02); closed 2026-04 into a tracking issue.
  - [first-hand, UNVERIFIED; PostHog; 2025-02] https://posthog.com/questions/feature-flag-release-condition-against-user-or-group - Forum thread; 7 replies, resolved. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2025-02] https://posthog.com/questions/best-way-to-release-flags-based-on-tenant - Forum thread 'Best way to release flags based on tenant'; 1 reply, resolved. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2024-11] https://posthog.com/questions/how-to-create-a-feature-flag-for-users-in-a-certain-organization - Forum thread; 3 replies, resolved. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2026-01] https://github.com/PostHog/posthog/issues/46288 - Tracking issue listing the wanted combinations (all users in company X plus specific users; 50% of enterprise companies but only pro-tier users); two more tickets added 2026-02 and 2026-03; open.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/128807 - A flag dependency cannot be used in a group-targeted condition; open.

## D4. Targeting by behaviour or by data held in another system

A team wants to target users by what they did or by data in a CRM or warehouse. The workaround is exporting a list and re-uploading it.

### S4-26 - Targeting by behaviour or by data held in another system
- Problem: Teams want a flag for 'people who started checkout in the last 14 days', 'accounts on the Pro plan in Stripe' or 'new versus repeat visitors'. Flags can only read properties already on the person, so the workaround is to export a list to CSV and upload it as a static cohort, which is stale the moment it is uploaded.
- Who: Product and growth people targeting interviews, prompts and personalisation; PostHog's own staff hit it; called one of the most-requested flag features | Frequency: weekly | Small-team relevance: high - small teams use flags for beta invites, interview recruiting and plan gating, all of which depend on outside data
- Today: Export a dynamic list to CSV and re-upload as a static cohort; write the behaviour onto a person property from the backend; rebuild lists by hand.
- Rated strong: The most-commented open flag issue (35 comments, 23 thumbs-up, open over three years) and the vendor's top quarterly objective.
- Flagsmith (unknown): Not checked this round. Flagsmith segments are built on identity traits as far as I know, so behaviour or billing data has to be written to traits by the customer's own code.
- Competitors: PostHog: real-time behavioural cohorts in beta; warehouse properties for targeting. Statsig and LaunchDarkly offer synced segments from warehouses or CDPs (not re-checked).
- Agent (yes): On a schedule the agent runs a saved query against the warehouse, analytics tool or Stripe, diffs the result against the current segment or identity traits in Flagsmith, and applies the adds and removes. Small diffs apply alone; a change above a set size or one that removes access waits for approval.
- Evidence (5 entries):
  - [first-hand, UNVERIFIED; PostHog; 2026-03] https://posthog.com/questions/feature-flags-for-plans-entitlements - Forum question 'Feature Flags for plans/entitlements'; 0 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2025-01] https://posthog.com/questions/content-personalization-based-on-new-repeat-user - Forum thread; 4 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2023-03] https://github.com/PostHog/posthog/issues/14796 - 'Feature flags based on events (or behavioral cohorts)': 23 thumbs-up, 35 comments, open since 2023-03; describes the CSV export and re-upload workaround; users still commenting in 2026-06.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog.com/blob/master/contents/teams/feature-flags/objectives.mdx - Q4 2026 objective: targeting a flag at people 'based on what they did is one of our most-requested features'; real-time cohorts are in early beta. Also lists targeting by Stripe plan tier through warehouse data as under-documented.
  - [second-hand; PostHog; 2025-12] https://github.com/PostHog/posthog/issues/44014 - 'Make data warehouse properties available for cohorts and feature flag targeting'; open, empty body.

## D5. Nobody checks that a targeting change reaches the intended users

Segment rules are fiddly to write. A rule can be contradictory, unreachable or broader than intended, and nothing shows which flags a segment edit will affect or which users a change will actually reach before it is live.

### S7-09 - Nobody checks that a targeting change reaches the intended users
- Problem: After an agent or a person edits a rule so that some users get a feature and others do not, the only check is reading the rule back. With several overlapping rules that is not the same as evaluating each user, and truncated segment lists make membership impossible to confirm.
- Who: A developer who tested three coding agents against an Unleash instance with their own evaluation harness | Frequency: per flag | Small-team relevance: high - cheap to do and catches mistakes before customers see them
- Today: Evaluate users by hand through the SDK or a playground; trust the rule text.
- Rated moderate: One detailed first-hand report with reactions and one related bug report; no vendor ships the check as a step.
- Flagsmith (partial): Possible by hand with `flagsmith evaluate --identity`; no workflow ties it to a change. Not checked: whether evaluation can run against an unpublished version.
- Competitors: PostHog and Unleash expose per-user evaluation tools; none found that runs expected-in and expected-out users as a gate on the change.
- Agent (yes): For every targeting edit the agent asks for, or derives, a few identities that should and should not match, evaluates them after the change in a lower environment, and blocks promotion on a mismatch. The person approves the list and the promotion.
- Evidence (4 entries):
  - [first-hand; Unleash; 2026-09] https://github.com/Unleash/unleash-mcp/issues/85 - Task: enable a flag for two internal testers but not an external user, then verify. Two agents left the MCP to evaluate; one inferred the answer from the rule without evaluating. 3 reactions, 4 comments.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/97 - Segment targets are truncated after ten values with no lookup, so a client cannot verify membership. Open.
  - [second-hand; PostHog; 2026-11] https://posthog.com/docs/feature-flags/surfaces/mcp - `feature-flags-test-evaluation-create` tests one flag for a specific user with the condition analysis.
  - [second-hand; DevCycle; 2026-11] https://docs.devcycle.com/cli-mcp/mcp-reference - Self-targeting override tools let a developer force a variation for themselves to test.

### S4-12 - Release conditions that do something other than intended
- Problem: People set variant splits and rollout percentages thinking they are the same thing, put a broad condition above a narrow one so the narrow one never runs, or leave a filter blank and release to everyone. The edit screen looks plausible and nothing warns them before saving.
- Who: Engineers and product managers editing flags; relayed by PostHog staff from users | Frequency: per flag | Small-team relevance: high - small teams have no reviewer for flag edits, so a misread condition goes straight to production
- Today: Read the docs on evaluation order; test with one's own account; find out from the data afterwards.
- Rated moderate: Recurs from 2021 to 2026 in vendor-authored issues and forum threads; no single high-vote issue.
- Flagsmith (unknown): Not checked whether Flagsmith warns on shadowed segment overrides or shows an affected-identity estimate before saving.
- Competitors: PostHog: blast-radius estimate and test evaluation; LaunchDarkly shows expected targeting impact on higher plans (not re-checked).
- Agent (yes): Before a change is applied the agent lints the proposed rules (unreachable overrides, percentages that do not sum, empty conditions that match everyone), estimates who is affected, and shows the result as a diff; a human approves the change.
- Evidence (7 entries):
  - [first-hand, UNVERIFIED; PostHog; 2024-12] https://posthog.com/questions/when-and-how-is-the-value-of-feature-flag-variant-decided - Forum thread asking when and how a variant value is decided; 7 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; unknown] https://posthog.com/questions/shouldn-t-a-feature-flag-for-a-b-testing-be-rolled-out-to-50-of-total-audience - Forum poster believed an A/B flag should be rolled out to 50% of users; concluded an experiment with control and test handles the split. (Seen only as a web-search result summary; page not opened.)
  - [second-hand; PostHog; 2026-02] https://github.com/PostHog/posthog/issues/47702 - PostHog staff: the multivariate UI confuses variant splits with release-condition rollout; a user's two 50% conditions resolved to 100% with the second ignored; 1 thumbs-up, open.
  - [second-hand; PostHog; 2022-10] https://github.com/PostHog/posthog/issues/12410 - 'Prevent accidental rollout': a blank cohort or blank email defaulted to 100% rollout; proposes showing how many users match and asking for confirmation; closed 2023-01.
  - [second-hand; PostHog; 2025-10] https://github.com/PostHog/posthog/issues/39528 - A scheduled change could set a release condition above 100%; closed 2025-10.
  - [second-hand; PostHog; 2021-09] https://github.com/PostHog/posthog/issues/6043 - A PostHog employee could not explain why a 4-variant flag returned so many empty values; 18 comments.

### S3-21 - Contradictory or unreachable targeting rules are hard to spot by eye
- Problem: As rules accumulate on a flag, one rule can shadow or contradict another (a rule for one country sitting under a rule that already includes it). With several attributes involved, reviewing the order by hand is unreliable.
- Who: Engineers and PMs managing flags with many rules; one large enterprise customer via staff. | Frequency: per flag | Small-team relevance: low - a small team's flags rarely carry enough rules; unknown
- Today: Manual review; a simulator, which has gaps.
- Rated weak: One staff-relayed request and two related bugs; no direct user voice.
- Flagsmith (unknown): Not checked whether Flagsmith warns about shadowed segment overrides.
- Competitors: GrowthBook now warns about rule conflicts (a bug about a false positive was fixed in 2026) and has a simulator.
- Agent (yes): A read-only reviewer: the agent loads a flag's segment overrides in priority order for an environment, reports overrides that can never match or that contradict an earlier one, and suggests a reorder. Changes go through a person.
- Evidence (3 entries):
  - [second-hand; GrowthBook; 2025-09] https://github.com/growthbook/growthbook/issues/4501 - Open; filed by GrowthBook support staff relaying a customer (large enterprise): the platform allows overlapping rules, which is hard to review manually once several attributes are used. 0 comments.
  - [second-hand; GrowthBook; 2025-09] https://github.com/growthbook/growthbook/issues/4508 - Open bug, maintainer-filed: the feature simulator does not take prerequisites (and so holdouts) into account. 1 thumbs-up.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/issues/7109 - Closed bug: a false-positive rule-conflict warning, which shows conflict detection now exists and can be wrong. 3 comments (title and counts only).

### S2-08 - No view of which flags a segment change will affect
- Problem: Someone about to edit or delete a segment cannot see which flags and rules use it. With a non-trivial number of flags and segments they check flags one by one, leave unused segments lying around, or change a segment's constraints without knowing how many flags that touches.
- Who: Developers and operators maintaining shared segments; size not stated | Frequency: weekly | Small-team relevance: medium - shared segments such as 'beta customers' are common at small B2B teams
- Today: Open each flag and read its rules; delete and see what breaks.
- Rated moderate: Three requests from different users over three years in one vendor; not checked in Unleash.
- Flagsmith (partial): The features list API accepts a segment filter (research/01), so the data is reachable; whether the dashboard shows usage on the segment page was not checked.
- Competitors: Flipt v2 blocks deleting a segment that is in use and closed the usage-listing request as completed in 2026-07. Unleash not checked.
- Agent (yes): Before a segment edit is approved, list every flag, environment and override that references the segment and estimate how many identities move in or out. The report is autonomous; the edit itself waits for approval.
- Evidence (3 entries):
  - [first-hand; Flipt; 2025-04] https://github.com/flipt-io/flipt/issues/4037 - 2 comments; closed as completed 2026-07. Hard to see which flags use a segment, which segments are unused, and what a constraint change would affect.
  - [first-hand; Flipt; 2026-06] https://github.com/flipt-io/flipt/issues/6115 - A segment cannot be deleted while flags reference it, and checking many flags one by one is time-consuming; asks for a segment-to-flag mapping.
  - [first-hand; Flipt; 2023-11] https://github.com/flipt-io/flipt/issues/2403 - 2 thumbs-up. The delete dialog gave no indication that the segment was in use; closed 2024-10.

### S1-33 - Writing segment rules by hand is fiddly and error-prone
- Problem: Someone defining who should see a feature has to translate intent into Flagsmith's rule builder. Dates must be converted to epoch numbers because there are no date operators, the control for OR is easy to miss so people build AND by accident, and there is no preview of which users the rule will match before saving.
- Who: Developers and product managers building segments; one fintech team that modified the .NET engine itself (tomerplus500); customer feedback relayed by support. | Frequency: per flag | Small-team relevance: medium - small teams where a product manager edits targeting without an engineer checking
- Today: Send dates as integer timestamps and compare numerically; test the segment with a known user after saving; ask an engineer to build it.
- Rated moderate: One heavily-commented first-hand thread plus three staff reports of related failure modes.
- Flagsmith (partial): Segment rule builder with AND/OR groups, regex, semver, modulo, percentage split, IN and context values. No date operators; no match preview; segment membership inspection is in beta development.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly has before and after date operators and Unleash has date constraints.
- Agent (yes): The agent turns a sentence ('users who registered after 12 April on Android 3.2 or later') into segment rules, converts dates to the numeric form Flagsmith needs, and tests the result against a handful of known identities before proposing it. Drafting and testing are automatic; a human approves creating or changing the segment.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2024-05] https://github.com/Flagsmith/flagsmith/issues/3971 - Request for before, on and after date operators that non-technical users can configure. Open since May 2024, 17 comments, second most-commented open issue in the repository; one user says he added date support to the engine himself but the dashboard cannot ex…
  - [second-hand; Flagsmith; 2025-11] https://github.com/Flagsmith/flagsmith/issues/6313 - Support, from customer feedback: the option to add an OR condition is much less obvious than AND, so users may default to AND without meaning to. Open.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8238 - Segment edits have no diff or change preview before saving. Open.
  - [second-hand; Flagsmith; 2026-04] https://github.com/Flagsmith/flagsmith/issues/7254 - Staff bug: a segment created through the API with several top-level rules showed only the first in the dashboard, and the rest were invisible while still being evaluated. Closed as fixed.

### S5-21 - Cannot ask which flags use a segment, attribute, team or repo
- Problem: Engineers need answers the flag list cannot give: which flags target this segment or attribute, which flags does this team own, which repos use this flag, which flags have a rule naming this customer. Search and filters work on flag names, so they open flags one by one or export everything.
- Who: Engineers and leads managing a growing flag list; team size not stated | Frequency: weekly | Small-team relevance: medium - grows with flag count; a 30-flag project rarely needs it
- Today: Open flags one at a time; export through the API and grep; rely on naming conventions and tags.
- Rated weak: Mostly board votes whose descriptions could not be read, plus two short issue comments.
- Flagsmith (unknown): Not checked whether Flagsmith can search flags by segment or rule content.
- Competitors: DevCycle has filtering planned; LaunchDarkly exposes code references per flag; none found with a rule-content search.
- Agent (yes): An agent answers free-form questions by pulling features, segments and feature states through the Flagsmith CLI or API (`--json`) and joining them, for example 'which flags have an override for the enterprise segment in production?'. Read-only; no approval.
- Evidence (5 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Filtering UX (Features & Variables)' 13 votes (planned), 'Reverse Lookup Feature Flags for Specific Targeting Rule Definition' 3, 'Favourite / Pinned Feat…
  - [first-hand; LaunchDarkly; 2026-05] https://github.com/launchdarkly/ai-tooling/issues/58 - Cannot filter flags by owning team through MCP because the team field is not returned; open.
  - [first-hand; LaunchDarkly; 2026-07] https://github.com/launchdarkly/mcp-server/issues/80 - A commenter says their team wants to know which repos a flag is used in 'for various reasons'; open.
  - [first-hand; ConfigCat; 2025-11] https://github.com/configcat/vscode-extension-configcat/issues/42 - 'Search for flag in the list'; 1 thumbs-up, 4 comments (seen in issue list only; body not read).
  - [second-hand; DevCycle; 2025-05] https://devcycle.productlane.com/changelog - DevCycle added sorting features by creation date because finding old flags was hard.

### S1-17 - A segment override cannot be switched off without deleting it
- Problem: When a team needs to pause one targeting rule on a flag, for example to halt an experiment arm or a regional exception, the only option is to delete the segment override. Weeks later someone rebuilds it from memory. A related request, a per-flag kill switch that ignores all overrides without deleting them, has been open since 2022.
- Who: Developers running layered targeting (client type, internal users, region); one fintech team (deepforest). | Frequency: per experiment | Small-team relevance: medium - any team with more than one override on a flag will want this eventually
- Today: Delete the override and recreate it later; add an always-false condition to the segment; take a screenshot before deleting.
- Rated weak: One first-hand request and one old staff proposal with 2 thumbs-up.
- Flagsmith (missing): Overrides can be reordered, edited or deleted, not disabled. Both issues are open and off the roadmap.
- Competitors: General knowledge, not verified in this pass: Unleash lets you disable a single activation strategy without deleting it.
- Agent (yes): The agent implements pause and resume itself: it saves the override's full definition (segment, value, weights, priority), deletes it, and later restores it exactly, checking that the surrounding priorities have not shifted. Saving is automatic; both the pause and the resume are approved by a human.
- Evidence (2 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7073 - User: pausing a rule means deleting the override and rebuilding complex logic weeks or months later, which is tedious and error-prone. Maintainer agrees it would be useful but it is not on the roadmap; suggests a workaround condition. Open, 1 comment.
  - [second-hand; Flagsmith; 2022-01] https://github.com/Flagsmith/flagsmith/issues/651 - Staff proposal for a kill switch that bypasses all overrides on a flag in an environment without deleting them. Open since Jan 2022, 2 thumbs-up, 2 comments; a commenter links it to canary releases.

### S2-09 - Cannot exclude a segment from a rollout
- Problem: A team wants to roll a feature out to everyone except a known group, or to turn a flag back off for one segment. The tools can include a segment but not exclude one, and the inverse group is thousands of accounts and changes daily, so it cannot be written as a segment.
- Who: Developers at B2B products targeting by organisation or account ID; size not stated | Frequency: per flag | Small-team relevance: high - 'everyone except these accounts' is a day-one need for a B2B startup
- Today: Type the same ID list twice, once as IN and once as NOT IN on another rule; maintain an inverse segment by hand.
- Rated moderate: Open at both vendors for one and a half to two and a half years, with two first-hand users on Unleash.
- Flagsmith (unknown): Not checked. Flagsmith segments have negative operators and ALL/ANY/NONE rule groups, and segment overrides are ordered by priority, which may cover this.
- Competitors: None found in this slice: the request is still open at both Unleash and Flipt.
- Agent (maybe): An agent can keep a duplicated exclusion list in step across rules, or express the exclusion through override ordering and explain the result; the real fix is in the evaluation engine.
- Evidence (3 entries):
  - [first-hand; Unleash; 2025-04] https://github.com/Unleash/unleash/issues/9735 - Open since 2025-04, 1 thumbs-up, 4 comments. Author cannot apply NOT to a segment in a rollout; the inverse would be several thousand organisations. A second user asked again in 2026-07.
  - [first-hand; Unleash; 2026-04] https://github.com/Unleash/unleash/issues/11862 - Feature enabled for a group but disabled for some users in it: the same user list must be entered again as NOT IN on another strategy.
  - [second-hand; Flipt; 2024-03] https://github.com/flipt-io/flipt/issues/2886 - Open since 2024-03, 3 thumbs-up. Maintainer-written request for a negative match on a segment.

## D6. Seeing a variant as yourself without changing it for everyone

A developer, QA engineer or product manager who wants to see one variant in a shared environment has to edit the real targeting. There is no in-app toolbar, shareable preview link or override that reaches server-side code.

### S4-13 - Seeing a variant as yourself without editing production targeting
- Problem: To check each variant, the documented method is to add a release condition for your own email and set it to 100%, which means editing the live flag. People want to pin a value for one account, a stakeholder or a VIP customer from a person page or an API call, and there is no way to preview a holdout at all.
- Who: Developers, plus PMs, designers and executives who need to see options before a decision; one outside requester | Frequency: per release | Small-team relevance: high - at a small company the people who need to see variant B are the founder and the designer, not only the engineer
- Today: Add your email as a condition on the production flag; use the browser toolbar override (client-side only); create throwaway test accounts until one lands in the group you need.
- Rated moderate: One first-hand request without votes, vendor issues, a documented workaround that edits the live flag, and the busiest forum thread in the listing.
- Flagsmith (partial): Identity overrides exist in the API and CLI but are not exposed by the MCP server (research/01).
- Competitors: PostHog: toolbar and SDK overrides (client-side), release-condition overrides. LaunchDarkly: individual targeting.
- Agent (yes): From a chat request such as 'show me variant B on staging', the agent creates an identity override for the requester, confirms the resolved value, and removes the override after a set time. It can act alone in non-production; a human approves overrides in production; it keeps a list so none are left behind.
- Evidence (6 entries):
  - [first-hand; PostHog; 2024-06] https://github.com/PostHog/posthog/issues/22971 - An outside user asks to set flag values for an individual user from the person page and API, for self-testing, letting stakeholders compare options, and pinning stable values for VIP accounts; open.
  - [first-hand, UNVERIFIED; PostHog; 2024-12] https://posthog.com/questions/how-to-add-device-id-for-test-users - Forum thread on adding a device id for test users; 11 replies, resolved (most replies of any flag thread in the listing). (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2024-12] https://posthog.com/questions/how-to-override-feature-flags-after-enrollment - Forum thread; 3 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2026-01] https://github.com/PostHog/posthog/issues/45283 - No way to test the holdout experience; overrides do not apply because the holdout check runs first; the workaround is creating test accounts until one lands in the holdout; open.
  - [second-hand; PostHog; 2026-01] https://github.com/PostHog/posthog/issues/44545 - Request to exclude internal/test users from holdout groups, from a support ticket; open.
  - [second-hand; PostHog; 2026] https://github.com/PostHog/posthog.com/blob/master/contents/docs/experiments/testing-and-launching.mdx - PostHog docs: the recommended way to test an experiment is to add a condition for your own email to the experiment's flag; warns that a bug found after launch costs days because results can no longer be trusted.

### S5-03 - Seeing a variation yourself in a shared environment means editing targeting
- Problem: A developer or QA tester wants to see a specific variation for themselves in a shared environment without flipping the flag for everyone. They add their own ID to a targeting rule by hand, or build an in-house override panel; the override is then forgotten and nobody can list who has overridden what.
- Who: Developers and QA on teams that share staging or production; one reporter describes 'a larger team', others not stated | Frequency: per flag | Small-team relevance: high - small teams share one staging environment and have no internal admin tooling
- Today: Add your own user ID to a targeting rule in the dashboard; in-app admin override panels or home-made 'devtools'; a vendor environment per developer; URL parameters; the vendor's toolbar where one exists.
- Rated moderate: Four first-hand issues with low reaction counts, but every vendor in the slice shipped an override feature, three of them in the last 12 months.
- Flagsmith (partial): Identity overrides exist in the dashboard, API and CLI (research/01), but the MCP server cannot read or write them, and no toolbar, self-targeting shortcut, expiry or 'who has overrides' view is documented (JS SDK page checked: no local override mechanism).
- Competitors: DevCycle Self-Targeting; LaunchDarkly developer toolbar and dev-server overrides; Statsig user overrides with audit; Reflag toolbar; Vercel Flags Explorer.
- Agent (yes): Given 'show me variant B of checkout in staging for two hours', an agent resolves the requester's identity, sets an identity override through the Flagsmith API or CLI, records it, and removes it on expiry; it can also list lingering overrides and offer to clear them. Non-production overrides are applied without asking; production overrides wait for approval.
- Evidence (10 entries):
  - [first-hand; LaunchDarkly; 2024-02] https://github.com/launchdarkly/ld-vscode/issues/117 - On a larger team the reporter can rarely change the global flag state while developing and wants one-click 'target only me'; says toggles with no confirmation feel risky; 4 comments.
  - [first-hand; Statsig; 2021-06] https://github.com/statsig-io/statsig-feedback/issues/6 - Wants to set a gate value for the current user from their own web app, as previous employers' internal admin tools allowed; 12 comments.
  - [first-hand; Statsig; 2022-09] https://github.com/statsig-io/statsig-feedback/issues/30 - Asks for APIs to list, patch and delete gate overrides so they can offer self-serve client debugging; 3 comments.
  - [first-hand; Statsig; 2023-08] https://github.com/statsig-io/node-js-server-sdk/issues/33 - Reporter is building in-house 'statsig devtools' for Next.js server components; overrides do not persist across navigation; 4 comments.
  - [first-hand; LaunchDarkly; 2025-04] https://github.com/launchdarkly/ldcli/issues/521 - Wants to change the evaluation context while the dev server runs, without a restart; 4 comments.
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Multiple IDs for Self-Targeting' 2 votes, 'Audience Based Self-Targeting' 2, 'Chrome Extension Debugger' 2, 'Vercel Toolbar Provider' 1.

### S6-16 - Overriding a flag for yourself without changing it for everyone
- Problem: A developer or tester needs a flag on for their own session to build, test or demo. The choices are to change the shared environment, add themselves to a targeting rule, or edit local config that then differs from what ships. Each leaves state behind that someone has to undo.
- Who: Developers and testers; one speaker moved a team from LaunchDarkly to GrowthBook, one is a contractor at a startup | Frequency: per flag | Small-team relevance: medium - a small team shares one staging environment, so one person's toggle affects everyone
- Today: A browser extension where the vendor has one, a personal environment or project, a temporary targeting rule, or local environment variables.
- Rated moderate: Three first-hand accounts and vendors shipping toolbars for this, but no account of real damage from a forgotten override.
- Flagsmith (partial): Identity overrides exist in the dashboard, API and CLI. A browser toolbar or expiring override was not found; not checked in depth.
- Competitors: GrowthBook has a Chrome DevTools extension; Reflag's 2025 changelog lists a toolbar (title seen, not opened).
- Agent (maybe): A CLI or chat command gives a developer a flag for their own identity in one environment for a set time, then removes the override and confirms it is gone. It refuses production unless a second person approves.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2023-02] https://news.ycombinator.com/item?id=34707581 - After moving to GrowthBook, the Chrome dev-tools plugin that simulates flags without changing real ones made the tool easier to work with. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-03] https://news.ycombinator.com/item?id=35328608 - Wants the ability to set a flag's default in code for non-production environments so unset flags behave predictably. (HN Algolia API, read twice.)
  - [first-hand; DevCycle; 2023-02] https://roman.pt/posts/feature-flags-at-building-radar/ - Developers toggle a flag on and off while building a feature, and flags end up on in development and staging but off in production.
  - [second-hand; LaunchDarkly; 2022-11] https://statsig.com/blog/why-motion-engineering-head-replaced-launchdarkly-with-statsig - Vendor-hosted summary: adding flags to test environments was part of the overhead that fell on the few people with seats.
  - [second-hand; none; 2025-11] https://dev.to/arunlakshman/feature-flag-overrides-the-feature-nobody-builds-until-they-need-it-4c9h - A developer in a 10% rollout keeps getting the flag off while testing; argues for per-user and temporary overrides with an expiry. Illustrative scenarios.
  - [second-hand; LaunchDarkly; 2016-04] https://news.ycombinator.com/item?id=11484511 - LaunchDarkly employee describes a separate environment per developer and a config-file fallback for offline work. (HN Algolia API, single pass.)

### S8-08 - No in-app toolbar to override flags locally
- Problem: A developer or tester who wants to see the app with a flag on has to change the flag in a shared Flagsmith environment, which changes it for everyone, or hard-code a value. There is no overlay in the running app to list the flags in play and override one for their own session.
- Who: Front-end developers and QA on teams that share a development or staging environment. | Frequency: continuous | Small-team relevance: high - small teams usually share one dev or staging environment
- Today: Flip the shared flag and flip it back; add an identity override in the dashboard; temporary code changes; the Vercel toolbar if the app uses the Flags SDK.
- Rated strong: Five vendors ship one, Flagsmith's own (staff-filed) request has been open for over two years, and two first-hand reports plus several usage issues on competitor trackers show the need.
- Flagsmith (missing): No toolbar or browser extension. Open request in the JS client repo. Apps built on Vercel's Flags SDK can use Vercel's toolbar through the Flagsmith adapter.
- Competitors: LaunchDarkly, Unleash, GrowthBook, PostHog and Reflag ship toolbars or extensions with local overrides; GrowthBook's also explains why a value was assigned.
- Agent (yes): A toolbar package for the Flagsmith JS SDK: lists evaluated flags, overrides them in local storage, and shows why the user got a value (default, segment, identity override). An optional 'make this stick' writes an identity override through the API after confirmation. This is a tool rather than an agent; nothing in it runs unattended.
- Evidence (11 entries):
  - [first-hand; GrowthBook; 2024-04] https://github.com/growthbook/growthbook/issues/2386 - Closed, 3 thumbs-up: their developers use the DevTools extension day to day for overrides, and want the same for teammates who cannot hold an API token.
  - [first-hand; LaunchDarkly; 2024-02] https://github.com/launchdarkly/ld-vscode/issues/117 - Closed, 4 comments: on a larger team the developer can rarely flip the shared flag state while developing and wants an override for themselves only.
  - [first-hand; GrowthBook; 2022-11] https://github.com/growthbook/devtools/issues/5 - Closed, 3 thumbs-up, 3 comments, filed by GrowthBook staff: debugging tools for React Native; a user comments it would be very helpful and wants a sheet on device shake for staff.
  - [first-hand; PostHog; 2025-02] https://github.com/PostHog/posthog/issues/28409 - Closed, 5 thumbs-up, 5 comments, title only: an error when using the feature toggle from the toolbar - people use it enough to report breakage.
  - [second-hand; Flagsmith; 2024-06] https://github.com/Flagsmith/flagsmith-js-client/issues/233 - Open since June 2024, 1 thumbs-up, 1 comment, filed by a Flagsmith engineer: proposes a `flagsmith/toolbar` overlay to see and flip flags for the current instance; a contributor asked to take it.
  - [second-hand; Unleash; unknown] https://github.com/Unleash/toolbar - README: client-side toolbar to force flags on or off, override variants and context, with persistence and Next.js SSR support.

### S8-09 - Non-engineers cannot preview a flag variant through a link
- Problem: A product manager, designer or support person who needs to look at a feature behind a flag cannot use a developer extension or an API token. They ask an engineer to turn the flag on for them, or wait. A URL that forces a flag value for that page load is the form they ask for.
- Who: Non-technical teammates of a development team; one team reports this as their most common use case. | Frequency: weekly | Small-team relevance: high - in a small team the PM and designer test features themselves
- Today: Ask an engineer for an identity or segment override; share screenshots.
- Rated moderate: One clear first-hand request with 3 thumbs-up, and two vendors with an implementation; nothing found for Flagsmith.
- Flagsmith (missing): Nothing found. Identity overrides exist but need dashboard access and a known identity.
- Competitors: LaunchDarkly Labs publishes a URL-override example; PostHog suggests a URL-parameter release condition.
- Agent (yes): A small SDK wrapper reads signed override parameters from the URL and applies them for the session; a chat command or CLI generates the link ('give me a link with new_checkout on in staging'). Links for production are signed and expire; generating one for production asks for approval.
- Evidence (3 entries):
  - [first-hand; GrowthBook; 2024-04] https://github.com/growthbook/growthbook/issues/2386 - Closed, 3 thumbs-up: developers use the extension, but it needs an API token so it does not suit non-technical team members; asks for flag values via URL query parameters.
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly-labs/example-launchdarkly-toolbar-url-overrides - LaunchDarkly Labs example: flag overrides sync to URL parameters so a link carries a specific flag configuration; not officially supported.
  - [second-hand; PostHog; unknown] https://posthog.com/docs/feature-flags/testing - PostHog documents adding a release condition on a URL parameter such as utm_source as a way to test a flag.

### S8-32 - Local overrides do not reach server-side, edge or mobile code
- Problem: A developer overrides a flag in a browser toolbar and the front end changes, but the API, the edge worker or the mobile app still evaluates the real value. The page ends up half in one variant, and mobile developers have no override tool at all.
- Who: Full-stack and mobile developers; not stated. | Frequency: continuous | Small-team relevance: medium - matters once flags are read on both client and server
- Today: Override per identity on the server; restart local services with different settings.
- Rated moderate: Four first-hand or staff-relayed issues across two vendors showing where browser-only tools stop.
- Flagsmith (missing): No override tooling on any tier.
- Competitors: LaunchDarkly's CLI dev server serves overrides to any SDK pointed at it; Unleash's toolbar has cookie-based Next.js SSR sync.
- Agent (maybe): An override set that travels: stored as an identity override in a personal scratch environment, or sent as a signed header that a server middleware honours in non-production. This is SDK and tooling work more than an agent task.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2022-11] https://github.com/growthbook/devtools/issues/5 - Closed, 3 thumbs-up, 3 comments, filed by GrowthBook staff: debugging tools wanted in React Native; a user asks for an on-device sheet; vendor will not build one for now.
  - [first-hand; LaunchDarkly; 2024-09] https://github.com/launchdarkly/ldcli/issues/422 - Closed, 5 comments: a Node server-side client could not connect to the local dev server.
  - [first-hand; LaunchDarkly; 2025-04] https://github.com/launchdarkly/ldcli/issues/521 - Closed, 4 comments: wants to change the evaluation context while the dev server runs, without restarting it.
  - [second-hand; PostHog; unknown] https://posthog.com/docs/feature-flags/testing - PostHog notes that toolbar overrides affect only your browser, not backend evaluation.
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6493 - Open, 1 thumbs-up, 2 comments, by GrowthBook staff: DevTools do not work with evaluations in Cloudflare Workers or the edge SDK.

## D7. The dashboard says one thing and users get another; kill switches are never exercised

A flag is flipped and the application does not react, or local and remote evaluation disagree, while health checks stay green. A kill switch that has never been tested may be slow or broken when it is needed.

### S2-36 - The displayed flag state does not match what users get
- Problem: The flag list shows a state that differs from real behaviour: a boolean flag marked disabled still serves a rollout to some users, or every boolean shows as enabled. With near-identical URLs per environment people change production thinking it is staging, or enable a feature for everyone by choosing 'any' instead of 'all'.
- Who: Developers and operators using the dashboard; a team with dev, uat and prod | Frequency: per flag | Small-team relevance: high - small teams give dashboard access widely and have no second pair of eyes
- Today: Open each flag to read its rules; rely on care; colour-code browser tabs.
- Rated moderate: Five reports, all from Flipt; the underlying risk is general but was not looked for in Unleash.
- Flagsmith (unknown): Not checked how Flagsmith's list summarises flags with segment overrides or percentage rollouts.
- Competitors: Flipt added a configurable top-bar label and colour per deployment and a rollout indicator in the flag list.
- Agent (yes): Before any write, the agent states in one sentence what the change does, in which environment, and roughly what share of users or which segments it reaches, and repeats the check after the write. The human approves the sentence, not the API call.
- Evidence (5 entries):
  - [first-hand; Flipt; 2024-04] https://github.com/flipt-io/flipt/issues/2981 - 1 thumbs-up, 4 comments. A disabled boolean flag may still opt users in through a rollout; wants any indication that it is not as disabled as it looks.
  - [first-hand; Flipt; 2024-11] https://github.com/flipt-io/flipt/issues/3618 - 8 comments. Boolean flags always show as enabled in the list, which users and a maintainer call confusing.
  - [first-hand; Flipt; 2024-05] https://github.com/flipt-io/flipt/issues/3080 - 3 thumbs-up. Author, not affected personally, notes that with one deployment per environment and similar URLs people could mix them up; asks for a production warning label. Shipped.
  - [first-hand; Flipt; 2025-05] https://github.com/orgs/flipt-io/discussions/4141 - User comment: expressing environments through segments risks enabling a feature in prod by forgetting a condition or picking 'any' instead of 'all'.
  - [first-hand; Flipt; 2026-08] https://github.com/flipt-io/flipt/issues/6405 - Deleting a variant warns it cannot be undone, yet cancelling the edit restores it.

### S2-35 - A flag was changed and the application did not react
- Problem: A developer flips a flag or edits a segment and the application keeps the old behaviour. The cause may be the application's own cache, the SDK's polling interval, a client snapshot that has not refreshed, or the wrong environment; nothing says which, so they restart things until it works.
- Who: Developers integrating SDKs; one with a Redis cache in front of flagged code | Frequency: per flag | Small-team relevance: high - a first-week problem for any team adopting flags
- Today: Lower the polling interval; restart the service; remove and re-add the segment; build cache invalidation from webhooks.
- Rated moderate: Five first-hand reports, mostly one vendor.
- Flagsmith (unknown): Not checked. Flagsmith has webhooks and real-time flag updates; no diagnostic for this situation was found.
- Competitors: Flipt v2 added a streaming API and incoming webhooks from the Git host for instant sync; Unleash has streaming to Edge in beta (v8).
- Agent (maybe): A troubleshooting skill compares the server-side value for an identity with what the application reports, then checks environment key, SDK mode, polling interval and known caches in the repo, and names the stale layer. Read-only.
- Evidence (5 entries):
  - [first-hand; Flipt; 2023-11] https://github.com/flipt-io/flipt/issues/2327 - Open since 2023-11, 1 thumbs-up, 6 comments. A flag switch did nothing because the application's own Redis cache served the old response; wants an event on flag change.
  - [first-hand; Flipt; 2024-09] https://github.com/flipt-io/flipt/issues/3458 - 4 thumbs-up, 7 comments. Wants clients notified on change instead of lowering the refresh interval and loading the server.
  - [first-hand; Flipt; 2025-06] https://github.com/orgs/flipt-io/discussions/4323 - 6 comments, reposted from the vendor forum. Changes to a segment took effect only after removing and re-adding it to the flag; explained as snapshot refresh in the client SDK.
  - [first-hand; Flipt; 2025-11] https://github.com/flipt-io/flipt-client-sdks/issues/1420 - 11 comments. Could not find how application code is told that configuration changed, despite real-time updates being advertised.
  - [first-hand; Unleash; 2025-07] https://github.com/Unleash/unleash/issues/10358 - Value changed in the admin UI was not reflected in a Rails app; closed after going stale.

### S4-10 - A flag flipped in the dashboard does not reach running clients
- Problem: When a release goes wrong and someone turns the flag off, open browser tabs and running apps keep the old value until they reload or the next poll. Shorter polling raises the billed request count, so teams cannot use a flag as an instant kill switch.
- Who: Product teams using flags as a kill switch; one team building its own webhook-based infrastructure | Frequency: per incident | Small-team relevance: medium - matters to any team using a flag as a kill switch, regardless of size
- Today: Ask users to refresh; shorten polling intervals; build own push channel from webhooks.
- Rated strong: 19 thumbs-up with several first-hand comments over 18 months, and it is on the vendor's quarterly plan.
- Flagsmith (unknown): Not checked this round. Flagsmith is believed to offer real-time flag updates on higher plans; confirm in docs before relying on it.
- Competitors: LaunchDarkly streams updates by default; PostHog has it on the roadmap pending pricing.
- Agent (no): This is SDK and infrastructure work, not something an agent with API access can fix.
- Evidence (4 entries):
  - [first-hand; PostHog; 2025-02] https://github.com/PostHog/posthog/issues/28517 - 'Real-time feature flags': 19 thumbs-up, 16 comments, open since 2025-02. Users say they expected the callback to fire on a dashboard change and want to hide a broken feature in real time, and worry that polling raises request counts and cost.
  - [first-hand, UNVERIFIED; PostHog; 2025-09] https://posthog.com/questions/feature-flag-reload-is-not-working-in-react-native - Forum thread on flag reload not working in React Native; 5 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2024-10] https://posthog.com/questions/i-os-feature-flags-don-t-work-immediately - Forum thread 'iOS: feature flags don't work immediately'; 6 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog.com/blob/master/contents/teams/feature-flags/objectives.mdx - Q4 2026 objective 'Real-time flag definitions': customers want an alternative to polling; pricing must be worked out before the feature ships.

### S3-32 - Flag delivery fails quietly: stale flags served while health checks pass
- Problem: The path that carries flag updates to applications breaks - a sync source times out, streaming stops, a webhook to an edge store fails, a delete misses a region - and the service keeps reporting healthy and serving old values. Teams notice when a flag change has no effect.
- Who: Backend and platform engineers running flag infrastructure or SDKs in production. Team size not stated; several individual reporters. | Frequency: per incident | Small-team relevance: medium - any team can hit it; self-hosters and edge deployments more often
- Today: Restart the app or daemon; call refresh by hand; add a custom alert.
- Rated strong: Six first-hand reports across three tools, one with 5 thumbs-up and multiple confirmations.
- Flagsmith (unknown): Not checked for Flagsmith in this pass.
- Competitors: GO Feature Flag documents startup behaviour when the retriever is down; FeatBit has an operational-visibility roadmap item (OpenTelemetry). No one in this slice ships an end-to-end delivery check.
- Agent (maybe): A canary: the tool flips a dedicated heartbeat flag on a schedule and checks, through each SDK path or environment, that the new value arrives within a time limit, alerting when it does not. It needs write access to one harmless flag; no approval per run.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2025-05] https://github.com/growthbook/growthbook/issues/4031 - Open, 5 thumbs-up, 7 comments: flag updates were not reflected in a running Node app unless it was restarted or refresh was called; several other users report the same; the maintainer could not reproduce.
  - [first-hand; OpenFeature; 2025-03] https://github.com/open-feature/flagd/issues/1614 - Open, user-filed: with an HTTP sync target timing out, flagd refused evaluations but its health endpoint still returned OK; a 2026-09 commenter sees lost S3 sync with old flags still served. 2 comments.
  - [first-hand; GrowthBook; 2024-12] https://github.com/growthbook/growthbook/issues/3388 - Open, user-filed: their SDK-connection webhook that updates Cloudflare KV started failing and nothing alerted them. 1 comment.
  - [first-hand; GrowthBook; 2024-11] https://github.com/growthbook/growthbook/issues/3350 - Open, 4 comments: SDKs should log non-200 responses, null config and flag-key-not-found; customers followed up in 2025 and October 2026 asking for progress.
  - [first-hand; GrowthBook; 2024-11] https://github.com/growthbook/growthbook/issues/3257 - Open, user-filed: wants SDK usage per hour or day to see whether the SDK is 'being distributed as expected'. 1 comment.
  - [first-hand; FeatBit; 2026-11] https://github.com/featbit/featbit/issues/1080 - Open bug, contributor-filed: a flag or segment delete that misses one datacenter's cache is never repaired. 0 comments.

### S1-32 - Local and remote evaluation can disagree for the same user
- Problem: A team that evaluates flags both through the API and in-process with local evaluation can get different answers for the same user. Percentage-split segments bucket differently between the two, and on large environments local evaluation can silently drop identity overrides. The team has no tool to detect that the two paths disagree.
- Who: Backend teams using local evaluation in server SDKs or the Edge Proxy alongside client SDKs; reported mainly by Flagsmith engineers, with user reports in SDK repositories. | Frequency: continuous | Small-team relevance: low - local evaluation is mostly adopted for scale or latency reasons
- Today: Use one evaluation mode everywhere; avoid percentage splits where both modes are in play; none if unnoticed.
- Rated weak: One long-running, well-documented staff issue; the other two were seen at title level only.
- Flagsmith (partial): Known and tracked (#2186 and a follow-up, #6317); Core API evaluation was moved onto the shared flag engine in v2.278.0, which may narrow the gap. Not verified whether the split inconsistency is resolved.
- Competitors: not checked
- Agent (maybe): A consistency check: the agent evaluates a sample of identities through the remote API and through a local engine loaded with the same environment document, and reports any flag where they differ. Read-only and automatic.
- Evidence (3 entries):
  - [first-hand, UNVERIFIED; Flagsmith; 2026-05] https://github.com/Flagsmith/flagsmith-nodejs-client/issues/267 - Outside user's open issue titled as duplicate identity override entries silently dropping feature overrides in local evaluation; 5 comments. Title seen in the issue list only.
  - [second-hand; Flagsmith; 2023-05] https://github.com/Flagsmith/flagsmith/issues/2186 - Staff: identities are bucketed differently for percentage-split segments between the Core API and local evaluation. Open since May 2023 (reopened), 1 thumbs-up, 16 comments, fixes attempted across six SDKs and later undone.
  - [second-hand, UNVERIFIED; Flagsmith; 2026-04] https://github.com/Flagsmith/edge-proxy/issues/187 - Open issue titled as local evaluation silently dropping identity overrides on large environments; the same title is open in the Ruby and PHP SDK repositories. Title seen in the issue list only.

### S4-22 - Local and remote evaluation disagree for the same user
- Problem: The same flag can evaluate one way in the SDK's local evaluation and another way on the server or in analytics: cohorts, missing properties, case and number handling all differ. Users see results that look wrong and stop trusting the flag, and they cannot tell which side is right.
- Who: Backend engineers using local evaluation; forum posters; acknowledged by the vendor as a trust problem | Frequency: continuous | Small-team relevance: medium - hits teams once they move flag checks server-side for speed or cost
- Today: Disable local evaluation for affected flags; avoid cohorts and some operators; fall back to network calls.
- Rated moderate: The vendor names it as a quarterly objective and there are at least five forum threads, though I read those by title only.
- Flagsmith (partial): Flagsmith has an open bug with 16 comments where percentage-split segments evaluate differently between the Core API and local evaluation (#2186, per research/01).
- Competitors: PostHog is writing SDK specs for all operators and aligning local with remote evaluation.
- Agent (maybe): A test harness could evaluate a sample of identities both remotely (API) and locally (SDK in local mode) for every flag and report disagreements with the rule responsible; autonomous and read-only, but it is a testing tool more than an agent.
- Evidence (6 entries):
  - [first-hand, UNVERIFIED; PostHog; 2024-08] https://posthog.com/questions/disable-local-evaluation-for-specific-flags - Forum thread; 6 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2024-12] https://posthog.com/questions/local-evaluate-not-working-as-intended - Forum thread; 4 replies, resolved. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2024-09] https://posthog.com/questions/local-evaluation-returning-incorrect-values - Forum thread; 2 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog.com/blob/master/contents/teams/feature-flags/objectives.mdx - Q4 2026 objective: some operators behave differently when evaluated locally, remotely or in analytics; 'This confuses customers, produces results that look wrong, and reduces trust'.
  - [second-hand; PostHog; 2026-08] https://github.com/PostHog/posthog/issues/88947 - Local evaluation cannot distinguish a missing property from a property known to be absent; 5 comments, reopened 2026-11 because SDKs still need updating.
  - [second-hand; PostHog; 2024-05] https://github.com/PostHog/posthog/issues/22110 - A customer who always evaluates locally for speed has to follow three restrictions by hand and asked for flags that break local evaluation to be blocked; 1 thumbs-up, 3 comments; closed 2026-11 as will-not-fix after a UI warning shipped.

### S6-18 - A kill switch nobody has checked actually works
- Problem: Small teams keep one or two kill switches for payments or a third-party dependency and use them perhaps twice in two years. Whether a flip reaches every running instance, and how fast, is assumed. Flags read once at start-up, values tied to a rebuild, and caches all break that assumption, and it surfaces during the incident.
- Who: Solo founders and platform leads at startups | Frequency: per incident | Small-team relevance: high - the kill switch is the main reason small teams say they use flags at all
- Today: Trust it; after an incident, move emergency flags to a store that updates without a deploy, or add a hand-built probe.
- Rated moderate: The one incident with numbers comes from a post with an undisclosed vendor link; the other three first-hand accounts show how rarely the switch is exercised. Research/08 section F has three large-company accounts.
- Flagsmith (unknown): Not checked: how quickly a Flagsmith change reaches SDKs under polling, local evaluation or real-time updates on each plan.
- Competitors: none found.
- Agent (yes): A scheduled drill: the agent flips a dedicated probe flag, polls each service's health endpoint until every instance reports the new value, and records the time taken and any instance that never changed. Drills in production need a human's approval each time; real kill switches are never touched.
- Evidence (4 entries):
  - [first-hand; none; 2026-08] https://dev.to/thomasmoore157/feature-flags-for-a-startup-saas-choosing-a-nodejs-and-react-setup-eao - Platform lead at a startup: a billing kill switch was flipped but the flag was read once at boot, so it did nothing for 3 hours 40 minutes and 41 accounts were invoiced twice. He now wants 99% of flips seen within 60 seconds and built a probe. The post promot…
  - [first-hand; none; unknown] https://dev.to/raxxostudios/feature-flags-without-a-vendor-the-minimal-setup-i-ship-3md2 - Solo founder: env-var flags need a rebuild of two to five minutes, too slow for an emergency; he has used his kill switch exactly twice in production. Post dated Jul 9, year not shown.
  - [first-hand; none; 2026-05] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer: a Stripe kill switch fired twice in two years, each time saving an evening of support.
  - [first-hand; DevCycle; 2023-02] https://roman.pt/posts/feature-flags-at-building-radar/ - A vendor update flipped every flag to false; the team's first guess was that a person had done it.

