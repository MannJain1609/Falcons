# Chunk A: Flag lifecycle and code hygiene

Each problem statement below merges several collected statements (the members). Up to six evidence entries are shown per member, first-hand and verified ones first; the full entries are in the slice files `../S*.json` under the member ID.

## A1. Nobody is told when a flag is stale or ready to remove

A team finishes a rollout and the flag stays. The platform may mark it stale, but no owner is notified, no ticket is created, and building the list of cleanup candidates takes ad-hoc queries. Cleanup happens as an occasional manual sweep, or never.

### S2-06 - Nobody is told when a flag is ready to be removed
- Problem: Flags reach the point where they should be deleted, but the tool only shows that in a list someone has to open. Developers ask for a push signal (a chat message, a webhook event, a ticket assigned to an owner) so removal becomes tracked work instead of something remembered.
- Who: Developers and tech leads; team size not stated | Frequency: per flag | Small-team relevance: medium - earlier rounds found small teams shrug at stale-flag debt, but a notification or ticket costs them nothing to …
- Today: Open the stale list by hand; build a webhook-to-Jira automation; nothing.
- Rated strong: Top-voted idea in Flipt discussions and the top-voted user comment in Unleash's roadmap thread ask for the same thing; adds new evidence to the known stale-flag problem.
- Flagsmith (partial): Stale tag (paid), lifecycle stages, code references and a GitHub cleanup-issue endpoint exist (research/01). A notification when a flag becomes stale was not found; not checked in docs.
- Competitors: Unleash emits a potentially-stale event to webhooks and Slack, shows cleanup reminders (v7), and its GitHub integration opens a cleanup issue when a flag is marked completed. Flipt closed its Jira request as not planned.
- Agent (yes): Watch lifecycle stage, evaluation data and code references; when a flag qualifies, open a ticket in the team's tracker assigned to the flag owner with the outcome to keep and the file list. Opening the ticket is autonomous; archiving the flag and merging any removal PR need a human.
- Evidence (7 entries):
  - [first-hand; Unleash; 2023-01] https://github.com/orgs/Unleash/discussions/2878 - In the 'what to build in 2023' thread (5 upvotes, 8 comments) the most-upvoted user comment (6 upvotes) asks for Slack events when a flag is marked potentially stale.
  - [first-hand; Unleash; 2023-06] https://github.com/Unleash/unleash/issues/3898 - 1 thumbs-up, 4 comments. Stale webhooks fired only on user action; author wants an event when a flag becomes potentially stale so they know to remove it. Prioritised and closed 2023-08.
  - [first-hand; Flipt; 2024-05] https://github.com/orgs/flipt-io/discussions/3042 - 7 upvotes, the most on any Flipt idea. Asks for Jira tickets to be created and assigned automatically for flag cleanup to cut tech debt.
  - [first-hand; Flipt; 2024-09] https://github.com/flipt-io/flipt/issues/3498 - Jira integration request, 1 thumbs-up, 4 comments; closed as not planned 2025-09.
  - [first-hand; Unleash; 2018-02] https://github.com/Unleash/unleash/issues/306 - 3 thumbs-up. Wants an API list of toggles at 100% and unchanged for 30 days, to set up alerts internally.
  - [second-hand; Unleash; 2026-11] https://github.com/Unleash/unleash/issues/12762 - Vendor dogfooding: its GitHub integration opened this issue when a flag was marked completed, stating the outcome to keep and cleanup steps; a search showed 79 issues with this label in the repo.

### S2-07 - Building the list of cleanup candidates takes ad-hoc queries
- Problem: An engineer who sets out to clean up flags first has to assemble the candidate list: which flags are fully rolled out and unchanged, which are no longer evaluated in production, and who created each one. That data sits in different places (flag list, event log, metrics), and simple heuristics flag things that must stay.
- Who: Developers at teams with 'many' flags; exact size not stated | Frequency: weekly | Small-team relevance: medium - matters once a team has enough flags to lose track
- Today: Query the events API to find creators; read last-seen timestamps flag by flag; run third-party scanners.
- Rated moderate: Three first-hand accounts plus vendor acknowledgement; overlaps the known 'safe to remove' problem and adds the false-positive example.
- Flagsmith (partial): The features list can be filtered by owners, tags and lifecycle_stage, and code references and evaluation data exist (research/01); there is no single view that combines them into a removal verdict.
- Competitors: Unleash moves flags to Cleanup and Archived from production metrics, shows last-seen per environment and added a Created-by filter (8.2). Flipt added evaluation analytics backed by ClickHouse or Prometheus.
- Agent (yes): Combine the flag list, audit log, evaluation data and code references into one ranked list with the evidence for each flag and the reason some are excluded. Fully autonomous and read-only; a human picks which flags move to removal.
- Evidence (5 entries):
  - [first-hand; Unleash; 2024-05] https://github.com/orgs/Unleash/discussions/7077 - Team with many flags wants to clean up and query flags by creator; the feature API lacked the field, so the author fell back to searching events. A creator filter shipped in 8.2 (2026-09).
  - [first-hand; Unleash; 2026-04] https://github.com/Unleash/unleash/issues/11831 - A third-party scanner run on Unleash's own repo reported 4 'stale' flags from a single-file-reference heuristic; the reporter noted one carries a do-not-remove comment. Maintainers pointed to their lifecycle feature.
  - [first-hand; Unleash; 2023-03] https://github.com/orgs/Unleash/discussions/2878 - User comment (2 upvotes): product managers need last-seen per environment to know a flag was actually called in prod.
  - [first-hand; Unleash; 2024-03] https://github.com/Unleash/unleash-edge/issues/440 - 10 comments. Usage metrics lose the calling application's name when clients go through Edge, so per-app usage cannot be seen.
  - [second-hand; Flipt; 2023-12] https://github.com/flipt-io/flipt/issues/2500 - Maintainer epic, 1 thumbs-up: with distributed evaluation there is no good way to show how live a flag is or whether it is queried at all.

### S3-28 - Nothing forces a cleanup decision when a flag outlives its purpose
- Problem: Flags are meant to be short-lived, but nothing in the tool makes anyone decide. Stale status is shown only on a dashboard someone has to remember to open; a flag cannot be given its own expiry or be marked as intentionally permanent; and telemetry cannot show flags that exist but are never evaluated.
- Who: Developers and engineering managers responsible for flag hygiene. Team size not stated. | Frequency: per flag | Small-team relevance: medium - earlier rounds found small teams often shrug at flag debt; an expiry set at creation is the cheap version
- Today: Remembering to check; polling a stale-flags endpoint; conventions in flag names.
- Rated moderate: New first-hand evidence from two more tools for an already-known problem (stale flags); no high reaction counts beyond the known issue.
- Flagsmith (partial): Stale tag after N days without edits (paid plans), lifecycle stages and a permanent tag exist; no push notification and no per-flag expiry date (research/01).
- Competitors: GrowthBook: stale detection, a stale-features API endpoint and a cleanup agent skill. GO Feature Flag: TTL proposed. OpenFeature CLI: expiry field proposed.
- Agent (yes): At creation the agent asks for (or infers) an intended lifetime and stores it as a tag; on a schedule it lists flags past that date with their evaluation counts and code references and asks the owner to extend, make permanent or remove. It never removes anything on its own.
- Evidence (5 entries):
  - [first-hand; GO Feature Flag; 2026-10] https://github.com/thomaspoignant/go-feature-flag/issues/6291 - Open, user-filed with a working branch: give every flag a time to live after which evaluation fails with an explicit error, 'which forces a clean-up decision'. 1 comment (bot).
  - [first-hand; GrowthBook; 2024-08] https://github.com/growthbook/growthbook/issues/2917 - Open, user-filed: GrowthBook offers no stale alerting, no way to mark a flag permanent (a kill switch) and no per-flag stale date. 1 comment; a 2026 audit note says part is still missing.
  - [first-hand; GrowthBook; 2026-01] https://github.com/growthbook/growthbook-cli/issues/43 - A commenter notes archiving is one of the documented cleanup routes but archived flags still appear in generated types. Issue has 15 thumbs-up.
  - [first-hand; GrowthBook; 2024-01] https://github.com/growthbook/growthbook/issues/2051 - Open with 7 thumbs-up: push notification when a flag goes stale (already cited in round 1).
  - [second-hand; OpenFeature; 2026-06] https://github.com/open-feature/spec/issues/390 - Maintainer proposal: evaluation telemetry cannot show a flag that exists but is never evaluated; asks for a provider-neutral flag inventory. 10 comments, 0 thumbs-up; another maintainer questions the need.

### S4-02 - Nobody is told when a flag goes stale
- Problem: Flags that are fully rolled out or no longer evaluated get a Stale tag, but only someone who opens the flag list and filters for it ever sees it. Teams remove flags from code and forget the dashboard, or the reverse, and the list fills with dead flags. The definition of stale is also crude: a multivariate flag at 100% with overrides is classed stale when it is not.
- Who: Engineers; one commenter from a company asked when it would ship; team size not stated | Frequency: weekly | Small-team relevance: medium - earlier rounds found small teams shrug at flag debt; PostHog's angle that stale flags keep requests billable m…
- Today: Query the API for usage; build an insight on the flag-called event and alert when it drops to zero; periodic manual sweeps.
- Rated moderate: Several issues over three years but low reaction counts; mostly relayed by PostHog staff. This theme is already evidenced in earlier rounds; these are new sources.
- Flagsmith (partial): Stale tag exists on paid plans and is based on 'not edited', not 'not evaluated'; no notification (per research/01).
- Competitors: PostHog: stale filter in the list, a flag status API/MCP tool, PostHog AI can list stale flags, a 'cleaning-up-stale-feature-flags' agent skill that opens one draft PR per flag when given repo access, and a 'scout' that reports flag debt. No native stale notification.
- Agent (yes): On a schedule the agent lists flags, combines Flagsmith's stale tag with evaluation data and code references, and posts a short list of removal candidates to chat with the reason for each. It acts alone up to the report; a human approves any archive, delete or cleanup PR.
- Evidence (6 entries):
  - [first-hand, UNVERIFIED; PostHog; 2025-04] https://posthog.com/questions/monitoring-stale-feature-flags - Forum question titled 'Monitoring stale feature flags'; 0 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2025-05] https://github.com/PostHog/posthog/issues/32163 - Request (from a support ticket) to notify any destination when a flag becomes stale; 2 thumbs-up, 3 comments, open; an outside user comments in 2025-09 that they would love it.
  - [second-hand; PostHog; 2023-07] https://github.com/PostHog/posthog/issues/16497 - Request to detect unused flags and recommend archiving; 5 thumbs-up; PostHog notes users remove flags from code but not from the tool, and that its own project has many unused flags. Closed 2025-06 with 'No plans to do this'.
  - [second-hand; PostHog; 2025-06] https://github.com/PostHog/posthog/issues/34169 - PostHog staff note the stale definition is static and wrong for some cases (a multivariate flag at 100% with overrides is not stale); closed 2026-02.
  - [second-hand; PostHog; 2026-04] https://github.com/PostHog/posthog/issues/54781 - Author of an open-source stale-flag scanner ran it on PostHog's own repo and reported 54 of 71 flags stale in production code; open, 0 comments (tool promotion, but a concrete count).
  - [second-hand; PostHog; 2026] https://github.com/PostHog/posthog.com/blob/master/contents/docs/feature-flags/cleaning-up-stale-flags.mdx - PostHog's cleanup guide: stale = not evaluated for 30+ days, or at 100% for 30+ days with no filters; warns that disabling a flag still referenced in code turns the feature off for everyone, so code must be cleaned first.

### S8-19 - Nobody is told when a flag goes stale
- Problem: A flag that finished its rollout gets a Stale tag in the dashboard, and that is all. Nobody is pinged, no owner is asked, and no ticket appears, so the tag is seen only by someone who happens to open the list. Teams ask for a push to chat or to their tracker.
- Who: Developers and product managers responsible for cleanup; GrowthBook's request includes an enterprise customer. | Frequency: weekly | Small-team relevance: medium - small teams have fewer flags but also nobody whose job is to chase them
- Today: Remember to check the dashboard; query usage through the API; a calendar reminder.
- Rated strong: The same request on four vendors' trackers with 7, 7, 2 and 1 votes; new evidence for the notification half of known item 1.
- Flagsmith (partial): Stale tag and lifecycle stages on paid plans; an endpoint that creates a GitHub cleanup issue. No notification, digest or assignment.
- Competitors: Unleash prioritised a webhook event for potentially stale flags; Reflag's clean-up feature mentions notifications. No digest was found anywhere.
- Agent (yes): A weekly job lists stale and to-remove flags with owner, code-reference count and last evaluation, and messages each owner with three buttons: snooze, mark permanent, or create a cleanup ticket. The listing is automatic; nothing is tagged, archived or ticketed without the owner's click.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2024-01] https://github.com/growthbook/growthbook/issues/2051 - Open since January 2024, 7 thumbs-up, 4 comments: stale status helps only if you remember to look; asks for a Slack notification; a commenter wants to automate Jira cleanup tickets.
  - [first-hand; Unleash; 2023-06] https://github.com/Unleash/unleash/issues/3898 - Closed, 1 thumbs-up, 4 comments: wants a webhook event when a flag is potentially stale so they know to remove it; vendor prioritised it.
  - [first-hand; Flipt; 2024-05] https://github.com/orgs/flipt-io/discussions/3042 - 7 upvotes, 2 comments: proposes automatic Jira tickets on flag events to curb flag debt; a maintainer agrees.
  - [second-hand; PostHog; 2025-05] https://github.com/PostHog/posthog/issues/32163 - Open, 2 thumbs-up, 3 comments: notify when flags become stale, to webhooks or Slack; a user asks when it will launch.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/managing-flags/stale-flags - Flagsmith tags a feature Stale after no change in any environment for a set period (30 days by default); the page describes a tag, not a notification.

### S1-21 - Stale-flag signals are crude and cleanup still waits on a person
- Problem: Flagsmith marks a flag stale once any version is older than a set number of days, even if the flag is actively maintained, and never removes the tag. The code scanner misses flags read through wrapper functions and only works on GitHub. A cleanup issue created from the dashboard still needs someone to pick it up; one of Flagsmith's own has been open for nine months.
- Who: Engineering teams auditing old flags; one customer organisation (michaelorr), one Jira-using team (uri3000), Flagsmith's own engineers. | Frequency: per flag | Small-team relevance: low - earlier rounds found small teams mostly shrug at stale flags; the Jira ask (schedule cleanup when the ticket clos…
- Today: Tag long-lived flags Permanent or lengthen the stale period; filter flags by owner and review them by hand; create cleanup tickets manually.
- Rated moderate: Adds Flagsmith-specific detail to an already-known theme: two first-hand asks and four staff admissions of where the current mechanism falls short.
- Flagsmith (partial): Stale tag, lifecycle stages (issue #8693 'Feature Lifecycle needs releasing' closed as completed Oct 2026), code references by GitHub Action, and a create-cleanup-issue action exist. Staleness ignores activity and evaluation data; scanner misses indirect references; no GitLab; nothing opens the removal PR.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly code references and flag health, Unleash lifecycle stages and technical-debt view, DevCycle stale-flag detection; several third parties open removal PRs.
- Agent (yes): Already a crowded idea. The narrower gap here: schedule cleanup at the moment a flag's ticket closes, and judge staleness from evaluation data and wrapper-aware code search rather than version age. The agent gathers the evidence on its own; a human approves the PR and the flag deletion.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2025-09] https://github.com/Flagsmith/flagsmith-jira-integration/issues/37 - User wants a Jira automation that, when a ticket with an attached flag is marked Done, creates a cleanup ticket due in 30 days; the flag fields are not exposed to automations. Open, 0 comments.
  - [first-hand; Flagsmith; 2024-02] https://github.com/Flagsmith/flagsmith/issues/3454 - Customer organisation auditing and cleaning up flags long removed from the codebase could not list flags by creator. Labelled priority-customer; filter by owner shipped Apr 2024.
  - [second-hand; Flagsmith; 2026-10] https://github.com/Flagsmith/flagsmith/issues/8705 - Staff: a flag becomes stale when any version passes the age limit, regardless of recent edits, and the tag is never removed; workarounds are the Permanent tag or a longer period. Closed Nov 2026 as moved to the internal tracker.
  - [second-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/ci/issues/9 - Staff: the code reference scan is regex-based and misses flags referenced indirectly through helper functions. Open, 2 comments.
  - [second-hand; Flagsmith; 2026-02] https://github.com/Flagsmith/flagsmith/issues/6717 - Flagsmith's own generated cleanup issue for one of its flags, listing the code location; open since Feb 2026 with only bot comments. Five more issues with the same title were opened and closed the same month.
  - [second-hand; Flagsmith; 2026-04] https://github.com/Flagsmith/flagsmith/issues/7134 - Code references support GitHub only; GitLab backend support is an open issue.

### S6-24 - Flag cleanup is a manual sweep even at one-person scale
- Problem: Small teams and solo developers do feel flag debt: they keep sunset dates in comments, set a monthly reminder, or add a ticket per sprint, and still do the pruning by hand. On slightly larger teams product managers do not prioritise the cleanup tickets and QA pays in regression time.
- Who: Solo developers, a contractor at a startup, and developers on product teams | Frequency: weekly | Small-team relevance: medium - small teams feel it, but with 20 flags a monthly manual pass is tolerable
- Today: A recurring reminder or sprint ticket, a manual pass every few weeks, or handing the job to new hires.
- Rated strong: This is the already-evidenced cleanup pain; the new part is three first-hand accounts from solo developers and a startup, which research/08 lacked. It qualifies the earlier finding that small teams shrug at flag debt.
- Flagsmith (partial): Stale tag and lifecycle stages (paid), Code References and a GitHub cleanup-issue endpoint exist; the removal PR itself does not (brief and research/01).
- Competitors: DevCycle has a code-cleanup CLI that proposes syntax-tree diffs (vendor comment on HN); see research/07 for the wider field.
- Agent (yes): As in the shortlisted removal idea. The small-team variant: a monthly digest listing each flag's age, state per environment and the PR that would remove it, where the human ticks the ones to remove.
- Evidence (7 entries):
  - [first-hand; none; 2026-05] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer with about 20 flags keeps sunset dates in comments and a monthly review reminder.
  - [first-hand; none; unknown] https://dev.to/raxxostudios/feature-flags-without-a-vendor-the-minimal-setup-i-ship-3md2 - Solo founder: dead flags pile up and need a manual cleanup pass every few weeks. Post dated Jul 9, year not shown.
  - [first-hand; DevCycle; 2023-02] https://roman.pt/posts/feature-flags-at-building-radar/ - Startup team puts a ticket in every sprint to remove released flags and leftover code, at the same priority as other work.
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40815857 - Developers want cleanup but product does not prioritise the tickets, which adds QA regression work. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40818983 - Removing fully rolled-out flags was the commenter's first task at a job and is now their onboarding task for new hires. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40816372 - Engineers want to remove outdated flags but product does not prioritise it. (HN Algolia API, single pass.)

### S8-20 - Shipping a ticket does not create the flag-cleanup follow-up
- Problem: A feature ticket closes when the flag is rolled out, and the work of removing the flag has no ticket, owner or due date. Teams try to automate it in their tracker and find the flag link is not visible to automation rules, and that linking flags to tickets is manual in the first place.
- Who: Engineering managers and developers using Jira; team size not stated. | Frequency: per flag | Small-team relevance: medium - any team with a tracker; the cost is one forgotten flag at a time
- Today: Create the cleanup ticket by hand, or forget.
- Rated strong: Three first-hand requests for the same automation on three vendors, one of them on Flagsmith's Jira app.
- Flagsmith (partial): Jira app (SaaS only) links flags to issues and shows state; GitHub cleanup-issue endpoint; GitLab state sync to tags. No ticket automation, and Jira automation cannot read the fields.
- Competitors: None found that creates the cleanup ticket automatically; LaunchDarkly and Statsig show rollout status on the Jira issue.
- Agent (yes): The agent watches ticket transitions and flag links. When a linked ticket closes, or a flag sits at 100 percent for a set time, it drafts a cleanup ticket with the code references and a due date and assigns the flag owner. The team approves the policy once; each ticket can be dismissed.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2025-09] https://github.com/Flagsmith/flagsmith-jira-integration/issues/37 - Open, 0 comments: they want a Jira automation that, when a ticket with a flag moves to Done, creates a cleanup ticket due in 30 days; the Flagsmith fields are not readable by Jira automation.
  - [first-hand; Flipt; 2024-05] https://github.com/orgs/flipt-io/discussions/3042 - 7 upvotes: automatic Jira ticket creation tied to flag events, to keep the codebase clean.
  - [first-hand; GrowthBook; 2024-01] https://github.com/growthbook/growthbook/issues/2051 - A commenter on this 7-thumbs-up issue says they want to automate creating flag-cleanup tickets in Jira.
  - [first-hand; LaunchDarkly; 2024-06] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/121 - Open: wants flags found in a PR written to the Jira issue automatically, since the Jira app only links by hand.
  - [second-hand; Flagsmith; 2024-07] https://github.com/Flagsmith/flagsmith-jira-integration/issues/34 - Open, by Flagsmith staff: show the linked Jira issue inside Flagsmith, for governance.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/third-party-integrations/project-management/gitlab - The GitLab integration already updates a flag's tags when a linked issue or merge request is closed, merged or reopened.

## A2. Removing a finished flag from the code and the platform stops at a report

Even when a stale flag is identified, someone still has to remove the code path, open the pull request and retire the flag. Tools stop at a list or an issue.

### S7-15 - Stale-flag cleanup stops at a report
- Problem: Teams learn that a flag is stale only if someone remembers to look. Even when a tool reports it, the work is two separate hand-offs: a code change in the repository and a change in the flag platform. A report alone does not finish either.
- Who: Developers and product managers at GrowthBook customers, including an enterprise customer; PostHog's own flags team | Frequency: per flag | Small-team relevance: medium - earlier rounds found small teams often shrug at flag debt
- Today: Check the dashboard's stale label from memory; raise cleanup tickets by hand.
- Rated strong: One first-hand request with seven reactions and a named automation goal; three competitors ship the PR step. Adds to a problem earlier rounds already evidenced.
- Flagsmith (partial): Lifecycle counts, evaluation data and code references are MCP tools; the Stale tag is paid; an endpoint creates a GitHub cleanup issue. No notification, PR, schedule or archive step.
- Competitors: LaunchDarkly Vega and Release Autopilot, Statsig, Reflag open the PR; PostHog, GrowthBook, Unleash and DevCycle guide the agent through it.
- Agent (yes): A scheduled job finds candidates, opens one small PR per flag, and after merge and a quiet period proposes the archive. A person merges the PR and confirms the archive.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2024-01] https://github.com/growthbook/growthbook/issues/2051 - Asks for a notification when a feature goes stale, because the dashboard label depends on remembering to check; a commenter wants to automate cleanup tickets in Jira; an enterprise customer asked for a webhook in Nov 2026. Open, 7 reactions, 4 comments.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/101996 - PostHog staff: stale flag cleanup needs both a code change and a platform change, and a report alone does not complete it; proposes letting the agent open the PR. Open.
  - [second-hand; LaunchDarkly; 2026-11] https://launchdarkly.com/docs/home/flags/manage/flag-cleanup-vega - Vega opens a cleanup PR per repository, per flag or daily per project; GitHub only; a person merges.
  - [second-hand; Statsig; 2026-01] https://statsig.com/blog/statsig-ai-features - Statsig detects stale gates and generates a cleanup PR in one click through its GitHub integration.
  - [second-hand; Reflag; 2026-11] https://reflag.com/self-cleaning - Reflag sends Slack reminders for stale flags, opens AI-generated GitHub PRs on demand or automatically, and can archive flags afterwards.

### S5-31 - Finished flags stay in the platform and the code
- Problem: Flags that have done their job stay in the platform and in the code. Someone has to notice, confirm removal is safe, delete the code path and archive the flag.
- Who: Engineers who shipped the feature; includes an engineer at Product Hunt quoted on Reflag's site and a Terraform user with several hundred flags | Frequency: per flag | Small-team relevance: medium - earlier rounds found small teams often shrug; the board votes do not show who voted
- Today: Reminder emails and Slack messages; cleanup days; CLI-assisted edits; the vendor's AI cleanup PR where offered.
- Rated strong: Already-evidenced items 1 and 2. Recorded for new evidence: it is the top-voted request on DevCycle's board, and four vendors shipped AI cleanup in 12 months, so the space is crowded.
- Flagsmith (partial): Stale tag and lifecycle stages (paid), code references, and an endpoint that opens a GitHub cleanup issue; no removal PR (research/01).
- Competitors: Reflag, LaunchDarkly (Vega, Copilot agent) and Statsig generate cleanup PRs; DevCycle and ConfigCat stop at reminders, reports and CLI help.
- Agent (yes): Covered by the team's idea 3. The new angle from this slice is honesty about the evidence: check that code-reference and evaluation data are trustworthy (see S5-05, S5-33) before calling a flag safe.
- Evidence (9 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Stale Feature Reminders' 22 votes (highest on the board; completed Apr 2025), 'Customizable Feature Flag Lifecycle Rules' 8, 'Variable Delete' 8, 'Automat…
  - [first-hand; LaunchDarkly; 2026-08] https://github.com/launchdarkly/mcp-server/issues/85 - MCP clients could not find flags marked ready for code removal because the fields were not returned; closed.
  - [first-hand; LaunchDarkly; 2026-07] https://github.com/launchdarkly/mcp-server/issues/80 - User runs flag cleanup through MCP and needs to know whether a flag is still referenced in code before archiving; open.
  - [first-hand; LaunchDarkly; 2024-07] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/215 - A team managing several hundred flags in Terraform cannot mark flags deprecated there; 3 thumbs-up.
  - [second-hand; Reflag; unknown] https://reflag.com/ - Reflag's home page quotes an engineer at Product Hunt on automatic stale-flag cleanup: 'It's always such a chore.'
  - [second-hand; Reflag; unknown] https://github.com/reflagcom/docs/blob/main/product-handbook/feature-clean-up-and-archival-beta/README.md - Reflag requires three checks before archive (stale, removed from code in GitHub, no access checks for a while) and can open the cleanup PR and archive automatically.

## A3. Code-reference scans miss flags behind wrappers, constants and generated names

An engineer asks where a flag is used and gets an incomplete answer, because the scanner only matches literal keys in certain call patterns, is slow or noisy on large repositories, and works with GitHub only. A missed reference can produce a false 'safe to remove'.

### S5-05 - Code-reference scanners miss flags behind constants and wrappers
- Problem: The vendor's code-reference scanner searches for the literal flag key, so flags used through constants, wrapper functions, camelCased properties or generated key maps show zero references. Engineers then cannot trust 'no references' when deciding to archive a flag. On monorepos and large repos the scan is hard to scope, slow, or fails outright.
- Who: Engineers who run the scanner in CI or clean up flags; one is doing cleanup through an agent on LaunchDarkly's MCP server; team sizes not stated | Frequency: per flag | Small-team relevance: medium - wrappers and constants exist in any codebase, but it hurts when cleaning up many flags
- Today: Alias configuration with regexes or custom commands; code comments that contain the raw key; patching the scanner's source to run a local dry run; ignore files; grep by hand.
- Rated strong: Independent first-hand reports at three vendors from 2019 to 2026, including one where the blind spot produced a wrong 'safe to remove' verdict. Adds to already-evidenced item 2 (knowing whether a flag is safe to remove).
- Flagsmith (partial): Code References is filled by a GitHub Action that matches flag names (research/01); alias or wrapper resolution is not described there. Not re-checked on the docs this round.
- Competitors: LaunchDarkly, ConfigCat and DevCycle support alias or match patterns that the user must write; LaunchDarkly Vega and Reflag use an LLM or the TypeScript compiler for cleanup. None found that verifies the scanner's coverage.
- Agent (yes): An agent resolves the indirection a regex scanner cannot (constants, wrappers, generated maps), produces a per-flag list of real read sites with a confidence level, and uploads it through Flagsmith's code-references endpoint or attaches it to a removal check. It runs on its own; a human reviews low-confidence matches before any archive decision.
- Evidence (10 entries):
  - [first-hand; LaunchDarkly; 2020-02] https://github.com/launchdarkly/ld-find-code-refs/issues/104 - Most of the reporter's flag keys are held in constants, so exact-string search misses the real invocations; 1 thumbs-up, 5 comments.
  - [first-hand; LaunchDarkly; 2019-07] https://github.com/launchdarkly/ld-find-code-refs/issues/86 - The React SDK camelCases keys and the scanner cannot find them; a commenter works around it with code comments; 1 thumbs-up, 10 comments.
  - [first-hand; LaunchDarkly; 2026-07] https://github.com/launchdarkly/mcp-server/issues/80 - The removal-readiness tool reported zero code references for flags that are actively referenced, giving a false 'safe' verdict and risking premature removal; open, 1 thumbs-up, 2 comments.
  - [first-hand; LaunchDarkly; 2026-08] https://github.com/launchdarkly/ld-find-code-refs/issues/615 - Wants aliases read from a JSON file, because most alias use is looking a key up in a JSON object; open, 1 thumbs-up.
  - [first-hand; LaunchDarkly; 2022-03] https://github.com/launchdarkly/ld-find-code-refs/issues/231 - Wants a local dry run for chosen flag keys without an access token; a commenter patched the scanner source to get it; open since Mar 2022, 2 thumbs-up.
  - [first-hand; LaunchDarkly; 2024-04] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/117 - Asks for monorepo support in the pull-request action; another user wants the same; open since Apr 2024.

### S8-02 - Code-reference scans miss flags behind wrappers, constants and generated names
- Problem: A team relies on the code-references count to know where a flag is used, but the scanner only finds the literal flag key. Once the key sits in a constant, a helper function, a camelCased SDK accessor or a generated type, the real call sites are invisible and the count is wrong. People then trust a reference list that under-reports usage when deciding whether a flag is removable.
- Who: Engineers doing flag cleanup; team size not stated. | Frequency: per flag | Small-team relevance: medium - any team that wraps its flag client hits it, but the cost shows up at cleanup time
- Today: Maintain alias patterns by hand in a scanner config file; grep the codebase manually.
- Rated strong: Five first-hand issues across two vendors from 2019 to 2026, plus Flagsmith staff describing the same limit in their own scanner.
- Flagsmith (partial): The `Flagsmith/ci` Action scans for feature names by regex and uploads file and line. Indirect references are an open issue.
- Competitors: LaunchDarkly's scanner takes alias rules (naming conventions, file patterns, a custom command); DevCycle's CLI has match patterns and `dvc alias`. Both need hand-written config.
- Agent (yes): An agent with repo access builds the alias map itself: it finds wrappers, constants, enums and camelCased accessors that resolve to a flag key, then uploads the full reference list through the code-references API. Scanning is automatic; a person reviews the proposed alias map once and when it changes.
- Evidence (6 entries):
  - [first-hand; LaunchDarkly; 2020-02] https://github.com/launchdarkly/ld-find-code-refs/issues/104 - Closed, 1 thumbs-up, 5 comments: most of their flag keys are constants, so the scanner surfaces the definition and not the real invocations.
  - [first-hand; LaunchDarkly; 2019-07] https://github.com/launchdarkly/ld-find-code-refs/issues/86 - Closed, 1 thumbs-up, 10 comments: the React SDK camelCases hyphenated keys, so the scanner finds nothing.
  - [first-hand; LaunchDarkly; 2026-08] https://github.com/launchdarkly/ld-find-code-refs/issues/615 - Open, 1 thumbs-up: user mostly uses the alias command to look keys up in a JSON object and wants that built in.
  - [first-hand; LaunchDarkly; 2024-07] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/124 - Closed, 5 comments: aliases defined in coderefs.yaml were not picked up by the PR Action.
  - [first-hand; DevCycle; 2025-11] https://github.com/DevCycleHQ/cli/issues/538 - Closed, 5 comments: `dvc diff` does not match the upper-cased constants in the generated TypeScript file, so usages are missed.
  - [second-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/ci/issues/9 - Open, 2 comments, by Flagsmith staff: the scan is a regex and misses indirect references such as a wrapper function called from many places; ast-grep is suggested.

### S4-03 - The flag tool does not show where a flag is used
- Problem: An engineer looking at a flag cannot see which files and repositories still reference it, so deciding whether it is safe to remove means searching every repository by hand. The request has been on PostHog's public list since early 2023 and is still open.
- Who: Engineers; not stated | Frequency: per flag | Small-team relevance: medium - with one repo grep is enough; it bites once there are several services
- Today: grep across repositories; third-party scanners; the PostHog VS Code extension for inline status.
- Rated moderate: A long-open issue with a modest vote count; already evidenced in earlier rounds, so recorded briefly for the new source.
- Flagsmith (exists): Code References populated by a GitHub Action (GitHub only), per the brief.
- Competitors: LaunchDarkly, Flagsmith and Unleash have code references; PostHog relies on its agent skill, VS Code extension and scouts instead of a dashboard view.
- Agent (yes): An agent with repo access can produce the reference list on demand for any git host (not only GitHub) and attach it to the flag as a comment or description; read-only, no approval needed.
- Evidence (3 entries):
  - [second-hand; PostHog; 2023-01] https://github.com/PostHog/posthog/issues/13845 - 'Feature flag code references': 11 thumbs-up, open since 2023-01; a user asked in 2026-11 whether it had been looked at; a PostHog automation bot then marked research as done.
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog-vscode/issues/20 - PostHog's VS Code extension tracked 'Stale flags detector and cleanup' as an issue (closed 2026-03), showing the vendor moved this into the editor.
  - [second-hand; PostHog; 2026] https://github.com/PostHog/posthog.com/blob/master/contents/docs/self-driving/scout-examples.mdx - PostHog docs describe a scout that cross-references a fully rolled-out flag with the repo to find keys that still 'litter the codebase', and 'ghost flags' where code calls a flag that no longer exists.

### S8-04 - Flag scanners are slow or noisy on large repositories
- Problem: Teams that add a flag scanner to CI find it takes minutes per run, times out on big repositories, trips on generated files, cannot be scoped to one package of a monorepo, and comments on every PR even when nothing changed. Some consider removing it.
- Who: Engineers maintaining CI on larger repositories; one reporter has a repository over 1 GB. | Frequency: per release | Small-team relevance: low - the reports come from large repositories
- Today: Ignore files, raise timeouts, or drop the scanner from PR workflows.
- Rated moderate: Six first-hand issues, but low reaction counts and all on competitors' tools.
- Flagsmith (unknown): Not checked how the Flagsmith scanner behaves on large repositories. A closed Flagsmith issue is titled 'Code references are slow to query' (#5932, body not read).
- Competitors: Vendors answered case by case: ignore files, a configurable timeout, an only-comment-on-change option.
- Agent (maybe): A scanner that only looks at changed files on PRs and does a full scan on the default branch, respects ignore rules and package boundaries, and updates one comment in place. This is engineering, not judgement, so an agent adds little.
- Evidence (6 entries):
  - [first-hand; ConfigCat; 2025-07] https://github.com/configcat/cli/issues/39 - Closed, 8 comments: scan on a repository larger than 1 GB runs over 30 minutes and hits a hard-coded timeout even with an ignore file.
  - [first-hand; ConfigCat; 2025-02] https://github.com/configcat/cli/issues/35 - Closed, 10 comments: scan fails with too many open files; user asks to exclude file patterns.
  - [first-hand; LaunchDarkly; 2024-12] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/138 - Open, 5 thumbs-up: over a minute per PR run; a commenter may remove the Action.
  - [first-hand; LaunchDarkly; 2024-04] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/117 - Open, 1 heart, 1 comment: asks for monorepo support in the PR Action; another user is also interested.
  - [first-hand; LaunchDarkly; 2025-08] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/178 - Open, 1 comment: a bot-generated JSON file full of flag names must be excluded from the PR scan.
  - [first-hand; DevCycle; 2023-06] https://github.com/DevCycleHQ/feature-flag-pr-insights-action/issues/24 - Closed: bot comments on unchanged PRs add noise.

### S8-03 - Code references and PR tooling stop at GitHub
- Problem: A team whose code lives in GitLab, Bitbucket or Azure DevOps gets no code references in Flagsmith at all, because the only scanner is a GitHub Actions workflow. They cannot see where a flag is used from the dashboard, and the stale-flag and cleanup features that build on code references are empty for them.
- Who: Engineering teams not on GitHub; size not stated. | Frequency: continuous | Small-team relevance: unknown - depends on the team's VCS
- Today: None in the product; write a script that calls the code-references API from their own CI.
- Rated moderate: Flagsmith's own docs and staff issues confirm the gap; demand evidence from Flagsmith users was not found, and the PostHog request is about having code references at all.
- Flagsmith (partial): GitHub Actions only. The scan and upload scripts in `Flagsmith/ci` are Python and could run elsewhere, but nothing is packaged for other CI systems.
- Competitors: LaunchDarkly and ConfigCat ship one CLI scanner with wrappers for several CI systems; DevCycle covers GitHub and GitLab.
- Agent (yes): A CI-agnostic scanner: list features with `flagsmith feature list --json`, scan the checkout, and upload through `flagsmith api`. Ship templates for GitLab CI, Bitbucket Pipelines and Azure Pipelines. Read-only apart from the upload, so no approval step is needed.
- Evidence (6 entries):
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/managing-flags/code-references - Docs state Flagsmith currently only offers integrating with GitHub and that other VCS platforms are coming soon.
  - [second-hand; Flagsmith; 2026-04] https://github.com/Flagsmith/ci/issues/10 - Open, 0 comments, by Flagsmith staff: the upload script does not send a VCS provider and there is no GitLab CI template; the scanning logic itself is platform-agnostic.
  - [second-hand; Flagsmith; 2026-04] https://github.com/Flagsmith/flagsmith/issues/7315 - Open, by Flagsmith staff: adding another VCS such as Bitbucket means touching many unrelated files.
  - [second-hand; PostHog; 2023-01] https://github.com/PostHog/posthog/issues/13845 - Open since January 2023, 11 thumbs-up, 4 comments, filed by PostHog staff as a roadmap item: code references for flags; a user asks whether there is any other solution.
  - [second-hand; ConfigCat; unknown] https://configcat.com/docs/integrations/overview/ - ConfigCat lists repository scanners for GitHub Actions, CircleCI, Bitbucket Pipes and Bitrise, all built on one CLI.
  - [second-hand; LaunchDarkly; unknown] https://launchdarkly.com/docs/llms.txt - LaunchDarkly's docs index has separate code-reference pages for GitHub, GitLab, Bitbucket and CircleCI.

## A4. 'Safe to remove' is judged on empty or misleading data

Before deleting a flag an engineer needs to know nothing still depends on it. Usage data can be empty (analytics off), inflated (clients fetch every flag), or silent about dependents such as variants, segments and experiments, so a removal verdict can be wrong and the failure shows up late.

### S7-16 - Removal-readiness verdicts are wrong when the data behind them is empty
- Problem: A tool that says a flag is safe to remove is only as good as its inputs. If code references were never uploaded or evaluation data is not flowing, an empty result reads as safe. Agents and skills trust that output and pass the wrong answer on without a warning.
- Who: A developer using LaunchDarkly's removal-readiness tool in cleanup workflows; a PostHog plugin user | Frequency: per flag | Small-team relevance: high - small teams are the least likely to have code-reference scans and SDK analytics switched on
- Today: Grep the local checkout as a second opinion; manage a separate API token to call the underlying endpoint.
- Rated moderate: Three first-hand reports of silent wrong answers, one directly about removal readiness. New evidence for a problem earlier rounds already listed.
- Flagsmith (missing): No readiness tool. Code references exist only if the GitHub Action runs; evaluation data only if SDK analytics are on (from earlier notes).
- Competitors: LaunchDarkly `get-removal-readiness` returns safe, caution or blocked; none found that reports how complete its own inputs are.
- Agent (yes): Before judging a flag, check that each input is alive: date of the last code scan, whether evaluations are arriving at all. Report unknown instead of safe when an input is missing. A person decides on anything not clearly safe.
- Evidence (3 entries):
  - [first-hand; LaunchDarkly; 2026-07] https://github.com/launchdarkly/mcp-server/issues/80 - The readiness tool returned zero repositories and zero references for flags that are in use, giving a false safe verdict. Open, 1 reaction, 2 comments.
  - [first-hand; LaunchDarkly; 2026-08] https://github.com/launchdarkly/mcp-server/issues/85 - Flag tools omitted the fields that mark a flag ready for code removal, so clients could not find those flags reliably. Closed.
  - [first-hand; PostHog; 2026-08] https://github.com/PostHog/ai-plugin/issues/195 - Following the skill's guidance gave wrong numbers with no error in four cases, because the skill trusted tool output that depends on project settings. Closed.

### S5-33 - Client SDKs fetch every flag, hiding which ones are really used
- Problem: Client SDKs download and evaluate every flag in the environment at start-up, even when a screen uses a handful. With hundreds of flags this slows mobile start-up and bloats storage, and it makes every flag look recently evaluated, so usage data cannot show which flags are still in use. On mobile, old app versions keep reading flags the team would like to archive.
- Who: Mobile and web engineers at companies with hundreds of flags (one reports about 450 active flags with 90 used by the client) | Frequency: continuous | Small-team relevance: low - needs hundreds of flags
- Today: Archive aggressively; SDK options that limit which evaluations send events; split flags across projects.
- Rated weak: Two first-hand issues, both from one vendor and from accounts with hundreds of flags.
- Flagsmith (unknown): Not checked whether Flagsmith's evaluation analytics count only flags the code actually reads.
- Competitors: LaunchDarkly: an SDK option to send events only on variation calls; client-side availability toggles per flag.
- Agent (maybe): An agent could cross-check Flagsmith evaluation analytics against code references to separate 'fetched' from 'actually read', which makes stale-flag verdicts more reliable. Read-only.
- Evidence (2 entries):
  - [first-hand; LaunchDarkly; 2022-05] https://github.com/launchdarkly/android-client-sdk/issues/166 - About 450 active flags while the client uses about 90; all are evaluated and stored (about 150 KB); archiving is harder on mobile; open since May 2022, 3 thumbs-up.
  - [first-hand; LaunchDarkly; 2023-10] https://github.com/launchdarkly/js-client-sdk/issues/292 - With hundreds of flags and only a few used per page, they cannot tell when a particular flag was really requested; 2 thumbs-up, 4 comments.

### S8-28 - Deleting a flag or variant that something depends on fails late
- Problem: A change that removes a flag or variation passes review and planning, then fails at apply because another flag or rule depends on it, or succeeds and breaks the dashboard. Pipelines have no pre-check that says what still uses the thing being removed.
- Who: Engineers managing flags through Terraform or the API. | Frequency: per flag | Small-team relevance: low - needs flag dependencies or IaC to bite
- Today: Find out at apply time; look for dependants by hand.
- Rated moderate: Three first-hand issues on three vendors with few reactions; a pipeline-side view of known item 2.
- Flagsmith (unknown): Not checked whether Flagsmith blocks deleting a feature that has segment overrides, a running experiment or a release pipeline.
- Competitors: LaunchDarkly's API refuses the delete; no plan-time check was found.
- Agent (yes): A pre-change check for CI or a Terraform plan: for each feature being removed, query segment overrides, identity overrides, experiments, release pipelines, code references and recent evaluations, and block with a report. A person can override with a reason.
- Evidence (3 entries):
  - [first-hand; LaunchDarkly; 2025-12] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/372 - Closed, 2 thumbs-up, 3 comments: removing a flag that is a prerequisite of another passes plan and fails apply with a 409; asks for plan-time validation.
  - [first-hand; FeatBit; 2025-05] https://github.com/featbit/featbit/issues/752 - Open, 1 thumbs-up (in Chinese): the API allows deleting a variation that is still referenced, after which the UI cannot load the flag list.
  - [first-hand; ConfigCat; 2023-11] https://github.com/configcat/terraform-provider-configcat/issues/26 - Closed, 2 comments, title only: prevent deletion of a setting or config if it is not empty.

### S3-43 - Deleting a variation, data source or connection leaves broken references
- Problem: Someone removes an object that other things still point to - a variation used by a rule, a data source behind metrics, an SDK connection with webhooks. The delete succeeds and something else breaks or is orphaned.
- Who: Administrators and API users. Team size not stated. | Frequency: per flag | Small-team relevance: low - unknown
- Today: Check references by hand before deleting; repair afterwards.
- Rated weak: Three bug reports, two vendor-filed; no reactions beyond one thumbs-up.
- Flagsmith (unknown): Not checked which Flagsmith deletes are guarded. Flag deletion is irreversible (research/00).
- Competitors: None found.
- Agent (yes): An impact check before any delete the agent is asked to make: list everything that references the object (segments, overrides, experiments, code references, webhooks) and refuse or ask. This belongs inside the removal-impact idea already in the shortlist.
- Evidence (3 entries):
  - [first-hand; FeatBit; 2025-05] https://github.com/featbit/featbit/issues/752 - Open, user-filed (in Chinese): the API allows deleting a variation that is still referenced, after which the web UI cannot load the flag list. 1 thumbs-up, 0 comments. Already listed in round 1.
  - [second-hand; GrowthBook; 2024-10] https://github.com/growthbook/growthbook/issues/3073 - Open bug, staff-filed: deleting a data source leaves its fact tables and fact metrics pointing at an unknown source. 1 comment.
  - [second-hand; GrowthBook; 2024-12] https://github.com/growthbook/growthbook/issues/3471 - Open bug, staff-filed: deleting an SDK connection leaves its webhooks, which then count against the account's webhook limit. 3 comments.

## A5. In-code fallback values disagree with what the platform serves

Every flag read has a default in code. Those defaults drift from the dashboard value, and nobody finds out until the flag is deleted or the flag service is unreachable, when the fallback silently takes over.

### S6-17 - Code fallbacks disagree with the dashboard, found only when something breaks
- Problem: Every flag read has a fallback in code that applies when the flag is missing, deleted or the service is unreachable. Nobody reviews those fallbacks against what each environment actually serves. A deleted flag silently turns a feature on, a vendor fault turns every feature off, or a feature is 'done' but its committed default is off.
- Who: Developers at startups and solo founders; an engineering manager, a contractor at a startup and two solo developers describe incidents | Frequency: per incident | Small-team relevance: high - both incidents are from small teams, and weak monitoring meant a user found one of them
- Today: Convention (missing means off), reading the code by hand before deleting a flag, auto-creating missing flags with a default, and finding out from a user report.
- Rated strong: Two first-hand production incidents with a clear mechanism and three more first-hand accounts, all from small teams; this is new support for the fallback-aware removal check in research/00.
- Flagsmith (partial): SDKs take in-code defaults (`defaultFlags`), and the older CLI can write an environment's flags to a JSON file used as initial state. Nothing found that compares code fallbacks with each environment's values.
- Competitors: none found. Type-generating tools (Hypertune, Reflag) make a deleted flag a build error, which prevents one of the three cases.
- Agent (yes): The agent scans each flag read for its fallback, reads each environment's value from Flagsmith, and produces a table of what happens per flag if it is deleted or the service is down, marking the dangerous rows (fallback on while production is off; kill switch that fails open). It opens a PR to fix fallbacks; deleting a flag stays a human action.
- Evidence (7 entries):
  - [first-hand; none; 2026-06] https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m - Engineering manager: a teammate deleted a flag that had been off for over a year during a cleanup; the code's fallback was true, so the feature switched on, broke a more important feature in production, and a user reported it. The deleted flag left no change …
  - [first-hand; DevCycle; 2023-02] https://roman.pt/posts/feature-flags-at-building-radar/ - Contractor at Building Radar: the day after a release was announced, a vendor service update set all of the team's flags to false and the new features vanished; the team first suspected a colleague.
  - [first-hand; none; 2026-05] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer warns that returning false silently for a missing flag hides drift bugs.
  - [first-hand; none; unknown] https://dev.to/raxxostudios/feature-flags-without-a-vendor-the-minimal-setup-i-ship-3md2 - Solo founder lists as a known weakness that if the config store is unreachable every gated feature turns off. Post dated Jul 9, year not shown.
  - [first-hand; none; 2022-01] https://news.ycombinator.com/item?id=30115499 - Backend defines flags in code; a flag missing from the database is created automatically with its default. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-01] https://news.ycombinator.com/item?id=34267568 - Startup's config call inserts the code default into the store on first use, with per-tenant overrides in a UI. (HN Algolia API, single pass.)

### S5-07 - Hard-coded fallback values drift and take over silently in an outage
- Problem: Every flag read carries a hard-coded fallback, and nobody keeps those fallbacks in line with what the platform serves. When the vendor is slow or unreachable, or the SDK fails to initialise, users silently get the fallback: a fully released feature disappears or an old UI comes back. The app often cannot even tell that initialisation failed.
- Who: Engineers responsible for reliability; examples include a consumer wallet app (MetaMask mobile) and a small team choosing its first flag tool (Thrive); others not stated | Frequency: per incident | Small-team relevance: high - small teams rarely run a relay or proxy, so SDK defaults are their only safety net
- Today: Manual review of defaults; bootstrapping from a file at start-up; a relay or proxy with a persistent store; custom callbacks to detect initialisation timeouts; an unofficial LaunchDarkly Labs browser tool that compares fallbacks with environment defaults.
- Rated strong: First-hand reports at three vendors and from two unrelated product teams, one of them a production incident; vendors keep building mitigations.
- Flagsmith (partial): The defensive-coding page recommends defaults for all flags and describes cached and last-known flags; it mentions no tool that checks code defaults against dashboard values (page checked).
- Competitors: LaunchDarkly Labs flag health check (unofficial); Reflag flag fallback providers; LaunchDarkly relay proxy with a persistent store; Statsig data adapters. No vendor found that audits code fallbacks in CI.
- Agent (yes): An agent scans each read site for its fallback, compares it with the production value and rollout state in Flagsmith, and reports flags where an outage would change behaviour (for example fallback false on a flag that is on for everyone). It can open a PR that updates fallbacks or regenerates the defaults file, which a human approves. Nothing is written to Flagsmith.
- Evidence (10 entries):
  - [first-hand; LaunchDarkly; 2025-10] https://github.com/MetaMask/metamask-mobile/issues/21085 - Production buttons and tabs went missing; suspected cause was the LaunchDarkly dependency failing or slow, with defaults that were not safe; 10 comments.
  - [first-hand; LaunchDarkly; 2021-07] https://github.com/launchdarkly/java-core/issues/34 - If the SDK cannot reach LaunchDarkly at start-up every evaluation uses defaults, which the team calls undesirable; wants file bootstrap; 3 comments.
  - [first-hand; Statsig; 2021-06] https://github.com/statsig-io/statsig-feedback/issues/4 - Asks what happens when Statsig is down and says their services might not function on defaults alone; asks for a rule cache in their own cluster; 10 comments.
  - [first-hand; Statsig; 2023-04] https://github.com/statsig-io/node-js-server-sdk/issues/24 - After an initialisation timeout every flag returns false and the app has no signal that it failed; 1 thumbs-up, 2 comments.
  - [first-hand; DevCycle; 2024-08] https://github.com/DevCycleHQ/js-sdks/issues/913 - Client reports itself initialised even with an invalid key or an unreachable API; 9 comments.
  - [first-hand; LaunchDarkly; 2025-11] https://github.com/launchdarkly/ld-relay/issues/549 - Relay pods restarted during a LaunchDarkly outage come up unusable instead of failing; open, 2 thumbs-up.

### S7-17 - In-code fallback values drift from the platform default
- Problem: The default a developer hard-coded for when the flag service is unreachable can end up different from what the platform now serves. Nobody notices until an outage or a flag removal flips behaviour.
- Who: not stated | Frequency: per flag | Small-team relevance: unknown - no user voice found
- Today: None found; occasional manual review.
- Rated weak: One vendor skill; no first-hand request found in this slice.
- Flagsmith (missing): Nothing compares SDK default values in code with environment defaults.
- Competitors: LaunchDarkly's flag-drift skill only.
- Agent (yes): Scan read sites for fallback values, compare with each environment's value, and open a PR or a report. The person chooses which side is right.
- Evidence (1 entries):
  - [second-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/ai-tooling/blob/HEAD/skills.json - `launchdarkly-flag-drift` detects and reconciles a mismatch between a flag's in-code fallback and its default rule.

### S2-26 - Applications misbehave when the flag service is unreachable or not ready
- Problem: A team does not want the flag service on the critical path, yet a network error, an outage of the Git host or a client that has not finished initialising makes evaluations throw, return 'off', or clear the local cache. Fallback values are handled differently in each SDK and need code at every call site.
- Who: Back-end and mobile developers; one team measured 23 wrong evaluations in 332,833 requests | Frequency: continuous | Small-team relevance: medium - every team is exposed, though the fix is mostly in SDK usage
- Today: Wrap every evaluation in error handling; bootstrap files; wait for the ready event; accept the risk.
- Rated strong: Seven threads read across server and SDK repos of both vendors, several long.
- Flagsmith (exists): Flagsmith SDKs document default flag handlers, offline mode and local evaluation (doc paths seen through gh; pages not read in detail).
- Competitors: Flipt added a fallback error strategy and snapshotting; Unleash has bootstrap and a local backup file.
- Agent (maybe): A reviewer can scan flag call sites for missing defaults and for evaluations that may run before the client is ready, and comment on the pull request. It suggests; the developer changes the code.
- Evidence (7 entries):
  - [first-hand; Flipt; 2024-10] https://github.com/flipt-io/flipt-server-sdks/issues/307 - Open since 2024-10, 1 thumbs-up, 10 comments. Wants SDKs that require a fallback so latency or errors never fail a request; today it needs code around every call in some languages.
  - [first-hand; Flipt; 2025-01] https://github.com/flipt-io/flipt-client-sdks/issues/669 - 19 comments. After the server was disconnected, local evaluation worked only until the next poll, then the cache cleared and nothing was returned.
  - [first-hand; Flipt; 2026-01] https://github.com/flipt-io/flipt/issues/5306 - Open, 1 thumbs-up. Worried about reverting a flag while the Git host is down; asks for a way to disable Git sync.
  - [first-hand; Flipt; 2025-10] https://github.com/orgs/flipt-io/discussions/4907 - 3 upvotes. After a restart with Git unreachable the server fails to start even with local storage persisted.
  - [first-hand; Unleash; 2024-08] https://github.com/Unleash/unleash-js-sdk/issues/265 - Open since 2024-08, 4 comments. The browser SDK cannot return a stable default as the vendor's own best practices recommend.
  - [first-hand; Unleash; 2023-09] https://github.com/Unleash/unleash/issues/4728 - 6 comments. At 100% rollout, 23 of 332,833 requests still got the old behaviour; the maintainer attributes it to checks made before the SDK had its configuration.

## A6. Leftover segments, overrides, identities and experiment flags pile up after a rollout

After a rollout or experiment ends, the temporary pieces stay behind: segment overrides, hand-picked identities, the winning rollout rule, the experiment's flag. Nobody inventories or clears them.

### S1-20 - Leftover overrides, segments and identities pile up after a rollout
- Problem: After a rollout completes, the flag may be archived or removed but the targeting built for it stays behind: feature-specific segments with nothing attached, identity overrides, segment overrides in every environment, and identities that will never return. Each has to be found and deleted one at a time, and the leftovers enlarge the document every SDK downloads.
- Who: Teams doing frequent gradual rollouts; one SaaS user (abhisrao05), several self-hosted users. | Frequency: per flag | Small-team relevance: medium - shows up once a team does percentage rollouts routinely
- Today: Delete orphaned segments and overrides by hand after each rollout; delete identities one by one or with a private API script; leave them.
- Rated moderate: Two first-hand reports and two staff issues; this is a different kind of debris from stale flag code, and nobody else in earlier rounds recorded it.
- Flagsmith (missing): Archiving a flag leaves its overrides in place; feature-specific segments are not removed with their override; no bulk identity delete. All related issues are open or closed without a fix.
- Competitors: none found
- Agent (yes): The agent scans for segments with no overrides, overrides on archived or fully rolled-out flags, and identity overrides equal to the default, and presents one cleanup list with the reason for each item. The scan is automatic; deletion happens only for the items a human ticks.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2026-05] https://github.com/Flagsmith/flagsmith/issues/7468 - SaaS user: a feature-specific segment stays in the segment list after its override is removed, so every rollout leaves debris that must be cleaned manually. Maintainer: reasonable, not on the roadmap. Open, 3 comments.
  - [first-hand; Flagsmith; 2024-02] https://github.com/Flagsmith/flagsmith/issues/3502 - User: an identity override added by accident could not be removed from the UI. Closed Mar 2024 as fixed.
  - [second-hand; Flagsmith; 2023-04] https://github.com/Flagsmith/flagsmith/issues/2094 - No way to delete identities in bulk; alternatives are one by one or the API directly. Open since Apr 2023, 1 thumbs-up, 2 comments; a user asked for progress and was told it is not a priority.
  - [second-hand; Flagsmith; 2024-11] https://github.com/Flagsmith/flagsmith/issues/4837 - Staff proposal to offer deleting all segment and identity overrides when archiving a flag. Closed Nov 2026 in a clear-out of year-old internal issues.

### S3-14 - After a winner is declared, the rollout rule and flag linger
- Problem: When a test ends, the winning variant is served through a temporary rollout rule on the flag. The experiment moves to a 'stopped' list, the rule keeps serving everyone, and nobody is prompted to turn it into a permanent change and remove the flag from code. Finding these leftovers means searching or tagging by hand.
- Who: Engineers and PMs responsible for flag hygiene. Team size not stated; one commenter is an enterprise customer. | Frequency: per experiment | Small-team relevance: medium - earlier rounds found small teams shrug at flag debt; the per-experiment leftover is more concrete than debt in…
- Today: Manual tags, periodic sweeps of the stopped list, polling an API for stale flags and creating tickets.
- Rated moderate: Adds two new threads (#6236, #3069) to an already-known problem; the 7-thumbs-up issue was already in round 1.
- Flagsmith (partial): Completing an experiment sets the flag to control, a variant or disabled. Removing the flag from code afterwards is manual; a GitHub cleanup-issue endpoint and (paid) stale tag exist (research/01).
- Competitors: GrowthBook: stale detection has a rule for flags whose only live rule is a released variation of an experiment stopped over 30 days ago; a flag-cleanup agent skill exists. Neither removes code.
- Agent (yes): On completion the agent opens the follow-up on its own: an issue or draft PR that inlines the winning value at each code reference, and a reminder with a date. A person reviews and merges the PR; the agent never deletes the flag itself.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2026-06] https://github.com/growthbook/growthbook/issues/6236 - Open, user-filed: experiments stopped with a temporary rollout sit in the Stopped tab although they still send 100% of traffic to one variant; asks for a separate tab so teams can track what needs cleaning up. 0 comments.
  - [first-hand; GrowthBook; 2024-01] https://github.com/growthbook/growthbook/issues/2051 - Open, 7 thumbs-up, 4 comments: wants a stale notification because the dashboard must be checked from memory; a 2025 commenter wants to auto-create Jira cleanup tickets; a Nov 2026 staff note says an enterprise customer polls the API instead.
  - [second-hand; GrowthBook; 2024-10] https://github.com/growthbook/growthbook/issues/3069 - Open; filed by GrowthBook support staff relaying a customer: no 'has rollout' search field for experiments, so the workaround is tagging, described as error-prone. 1 comment.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills/tree/HEAD/skills/experiments/references - GrowthBook's experiment-stop agent skill carries a guardrail to always remind the user about the linked flag, because stopping does not remove the experiment rule.

### S4-04 - Flags from finished experiments linger and cannot be cleared
- Problem: After an experiment is stopped or archived, its flag stays in the flag list. For a long time it could not be deleted or archived without deleting the experiment and its results, so teams that run many tests end up with a list dominated by dead experiment flags, and the losing variant's code stays in the codebase.
- Who: Product engineers running experiments; an outside commenter with archived experiments they want to keep; team size not stated | Frequency: per experiment | Small-team relevance: high - a small product team that tests often accumulates one dead flag per test with nobody assigned to clean up
- Today: Ignore the flag; leave it disabled; delete the experiment and lose its data.
- Rated strong: Five issues over two years, 14 thumbs-up across the top two, with support tickets attached and an outside user describing the situation.
- Flagsmith (unknown): Not checked what Flagsmith does with the flag after `complete` beyond setting it to the chosen value; the shortlist notes there is no close-out step and no cleanup PR.
- Competitors: PostHog (2026): flag archive, and an end/ship option that opens a draft cleanup PR through its agent. GrowthBook and Statsig not checked in this slice.
- Agent (yes): When an experiment completes, the agent finds the flag's code references, drafts a PR that keeps the winning branch and deletes the rest, and proposes archiving the flag once the PR is deployed. It drafts alone; a human approves the PR and the archive. This is the organisers' stale-flag starter idea narrowed to the experiment close-out moment.
- Evidence (6 entries):
  - [first-hand; PostHog; 2023-07] https://github.com/PostHog/posthog/issues/16497 - Comment from an outside user (2024-08): has archived experiments whose data they want to keep but cannot archive the related flag; also wants to create an experiment from an existing flag.
  - [second-hand; PostHog; 2025-09] https://github.com/PostHog/posthog/issues/38891 - Request to hide flags tied to archived experiments, raised from a community forum question; 6 thumbs-up, open.
  - [second-hand; PostHog; 2025-03] https://github.com/PostHog/posthog/issues/30610 - 'Ability to archive a feature flag': 8 thumbs-up, 7 comments including two more support tickets; closed 2026-08 when flag archiving shipped.
  - [second-hand; PostHog; 2025-06] https://github.com/PostHog/posthog/issues/33069 - Bug: a flag for a soft-deleted experiment could not be deleted; 6 comments including a support ticket; fixed 2026-11.
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/62146 - Request to delete a flag linked to a stopped experiment without deleting the experiment; closed 2026-08 in favour of archiving.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/blob/master/products/experiments/mcp/tools.yaml - PostHog MCP has 'experiment-cleanup-task': ending or shipping an experiment with open_cleanup_pr=true starts a task that opens a draft pull request removing the experiment's flag code.

## A7. Flag keys and values are unchecked strings in code

Code refers to flags by bare string. A typo, a deleted or archived flag, or a wrong value type compiles and fails silently at runtime. Generated typed clients, where they exist, go stale.

### S1-38 - Code can request a flag that does not exist, unnoticed
- Problem: When application code requests a flag key that is misspelt, was deleted, or was never created in an environment, the SDK quietly returns the default. Flagsmith's analytics only count requests for flags that exist, so there is no record of the miss. The reverse is also invisible: flags that exist but that no code asks for.
- Who: Developers using server-side SDKs with default handlers; raised by an SDK contributor. | Frequency: per flag | Small-team relevance: high - typos and flags missing from one environment are classic small-team mistakes with no reviewer to catch them
- Today: Log inside the default-flag handler; search the codebase for flag keys by hand; find out when the feature does not appear.
- Rated weak: One verified first-hand request with a single comment; the rest is supporting context.
- Flagsmith (partial): Code references (GitHub Action) record where known flags appear in code, and SDK default handlers exist. Nothing reports keys used in code that are absent from a project or environment, and analytics ignore misses.
- Competitors: General knowledge, not verified in this pass: OpenFeature's CLI generates typed accessors from a flag manifest so unknown keys fail at compile time; LaunchDarkly's code references flag unknown keys only indirectly.
- Agent (yes): On each pull request the agent extracts the flag keys the code reads (following wrappers and constants), compares them with the flags in every environment, and comments on keys that do not exist or exist in only some environments. The check is automatic; creating a missing flag is offered and needs a click.
- Evidence (3 entries):
  - [first-hand; Flagsmith; 2023-05] https://github.com/Flagsmith/flagsmith/issues/2255 - SDK contributor: analytics only track successful requests for flag names present in the environment; he wants requests handled by the default handler and requests for missing flags tracked too. Founder agrees it would be useful. Open since May 2023, 1 comment.
  - [first-hand, UNVERIFIED; Flagsmith; 2023-10] https://github.com/Flagsmith/flagsmith-python-client/issues/65 - Closed Python SDK issue asking for a way to tell request errors from missing flags; 9 comments. Title seen in the issue list only.
  - [second-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/ci/issues/9 - The code reference scanner, which could supply the list of keys the code uses, is regex-based and misses indirect references. Open, 2 comments.

### S2-23 - Misspelled, unknown or archived flag keys fail silently
- Problem: Code that asks for a flag that does not exist, is misspelled or has been archived gets 'off' or a generic error, and nothing connects that back to the developer. A batch request fails entirely when one key is unknown. An archived name cannot be reused, so fixing a typo means archive, delete and recreate.
- Who: Developers integrating SDKs; teams scripting flag creation | Frequency: per flag | Small-team relevance: high - cheap to hit and hard to notice without tests on both paths
- Today: Notice in testing; grep for the key; check the list of flags requested by clients but not defined.
- Rated moderate: Four first-hand threads plus a vendor feature aimed at the same problem.
- Flagsmith (unknown): Code references show where known flags are used; a report of keys used in code but missing or archived in Flagsmith was not found. Not checked.
- Competitors: Unleash reports flags that SDKs evaluate but that are not defined; Flipt returns a not-found error and had a type generator that validated code against flags (archived).
- Agent (yes): In CI, extract flag keys from the diff, check each exists and is not archived in the target Flagsmith project, and comment on the pull request. Offer to create a missing flag, off by default, after the author approves.
- Evidence (5 entries):
  - [first-hand; Flipt; 2024-04] https://github.com/flipt-io/flipt/issues/2950 - Open since 2024-04, 3 comments. Debate over returning false for unknown flags; maintainer worries about masking misspellings; a user reports bulk evaluation returns 404 if one flag is unknown.
  - [first-hand; Unleash; 2022-07] https://github.com/Unleash/unleash/issues/1802 - 11 comments. Wants to delete archived toggles from the UI, partly to fix typos in names by archive, remove and recreate.
  - [first-hand; Unleash; 2022-07] https://github.com/Unleash/unleash/issues/1793 - An archived toggle's name cannot be reused, which breaks scripted re-creation.
  - [first-hand; Unleash; 2024-01] https://github.com/Unleash/unleash/issues/6040 - Enabling an archived toggle through the API returned 200 with no effect; fixed.
  - [second-hand; Unleash; unknown] https://docs.getunleash.io/concepts/feature-flags - Docs mention an unknown flag checker among flag features.

### S4-14 - Flag keys are bare strings; typos and deleted flags fail silently
- Problem: Code refers to flags by string key. A misspelt key, a key for a flag that was deleted or disabled, or a variant name that changed all return a default without any error, and nothing ties the keys in code to the flags that exist.
- Who: Developers; forum poster asking about type safety; PostHog's own engineers building editor tooling | Frequency: continuous | Small-team relevance: medium - cheap to hit and cheap to fix, at any team size
- Today: Hand-maintained constants file; editor extension for autocomplete; find out in production.
- Rated weak: No user-voted issue; evidence is vendor tooling work and one unanswered forum title.
- Flagsmith (unknown): Not checked whether Flagsmith offers typed flag definitions or a check for keys in code that do not exist in the project.
- Competitors: PostHog: VS Code extension with autocomplete and inline status; a scout for ghost flags. Some vendors (for example Reflag, Hypertune) generate typed flag clients (not checked in this slice).
- Agent (yes): The agent generates a typed constants or types file from the Flagsmith project and runs a CI check in both directions: keys used in code that do not exist in Flagsmith, and flags in Flagsmith with no reference in code. It opens a PR for the generated file; a human merges.
- Evidence (5 entries):
  - [first-hand, UNVERIFIED; PostHog; 2025-08] https://posthog.com/questions/feature-flags-type-safety - Forum question titled 'Feature flags type safety'; 0 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2025-12] https://posthog.com/questions/feature-flag-disabled-status-causes-the-flag-to-evaluate-as-not-found - Forum thread: a disabled flag evaluates as not found; 3 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog-vscode/issues/15 - PostHog's VS Code extension tracked showing inline flag status, such as rollout percentage, next to flag calls in code (closed 2026-03).
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog-vscode/issues/17 - Request for autocomplete of a flag's current values and their rollout percentages when comparing in code (closed 2026-03).
  - [second-hand; PostHog; 2026] https://github.com/PostHog/posthog.com/blob/master/contents/docs/self-driving/scout-examples.mdx - PostHog's flag scout looks for 'ghost flags where code still calls a flag that no longer exists' and evaluation cliffs.

### S5-06 - Code reads flags that do not exist yet or were archived
- Problem: Code regularly asks for a flag that is not on the platform: either the code shipped before anyone created the flag, or the flag was archived while code still reads it. The SDK treats both the same (default value and a generic error), so teams either drown in noise or miss real stale-flag bugs. Creating the platform flag to match the code is a separate manual step that automation handles badly.
- Who: Back-end and front-end engineers; team size not stated | Frequency: per flag | Small-team relevance: medium - any team shipping code before creating the flag meets it
- Today: Treat every unknown-flag log as an error, or every one as a warning; call the REST API from the evaluation path; create the flag in the dashboard by hand after merging code.
- Rated moderate: One detailed first-hand issue from this month plus board votes; the rest is indirect.
- Flagsmith (unknown): Not checked whether Flagsmith SDKs or analytics report evaluations of unknown flags. The CLI page documents no command that compares flags in code with flags in the project.
- Competitors: Vercel Flags registers code-declared flags on deploy; DevCycle's PR-insights action and CLI diff list flag changes per PR; LaunchDarkly has the request open.
- Agent (yes): On each PR an agent diffs the flag keys in code against the Flagsmith project. For new keys it drafts the flag (name, type, default, tags taken from the PR) and creates it after approval; for keys that are archived or missing it comments on the PR. The comparison runs by itself; creation waits for a click.
- Evidence (5 entries):
  - [first-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/js-core/issues/2188 - The SDK cannot tell 'flag not created yet' from 'flag archived but still evaluated'; the choices are noisy errors, hidden stale-flag bugs, or REST calls on the evaluation path; open, 1 comment.
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Automatic Detection of Variables' 4 votes, 'Code-First Variables' 3, 'Code-first Custom Properties' 1; all in backlog.
  - [first-hand; LaunchDarkly; 2020-11] https://github.com/launchdarkly/js-sdk-common/issues/32 - Says that when a flag is deleted it is easy to leave behind code that still references the key; 11 thumbs-up, 14 comments.
  - [first-hand; DevCycle; 2026-06] https://github.com/DevCycleHQ/cli/issues/576 - In headless mode `features create` ignores variable type and variation arguments, so non-boolean flags cannot be created from CI; open.
  - [second-hand; DevCycle; unknown] https://github.com/DevCycleHQ/feature-flag-pr-insights-action - DevCycle maintains a GitHub Action (19 stars) that comments on pull requests with the flags a change adds or removes (repo seen in org listing; README not read).

### S8-07 - Unknown or archived flag keys in code go uncaught
- Problem: A developer can merge code that reads a flag which was never created in Flagsmith, is misspelt, or was archived last week. The SDK returns the default and nothing fails until someone notices the feature never turns on. There is no check in CI or the editor that compares keys in code with the project.
- Who: Developers and reviewers; not stated. | Frequency: per release | Small-team relevance: medium - a one-file CI check, useful at any size
- Today: Manual review; discover it in staging.
- Rated weak: Only vendor tooling and one tangential request; no first-hand complaint about a missing-key incident was found in this slice.
- Flagsmith (partial): `flagsmith evaluate --test` can fail a job when named flags are disabled. Nothing compares keys in code against the project.
- Competitors: Statsig shows editor diagnostics; OpenFeature's Action compares a manifest with the remote; file-based tools (Flipt, GO Feature Flag) validate the flag file in CI.
- Agent (yes): A CI check extracts flag keys from the diff, compares them with `flagsmith feature list --include-archived`, and fails or comments on unknown and archived keys with the nearest match. It can offer to create the missing flag, which a person approves.
- Evidence (6 entries):
  - [first-hand; LaunchDarkly; 2022-03] https://github.com/launchdarkly/ld-find-code-refs/issues/231 - Open since 2022, 2 thumbs-up, 2 comments: user wants a local dry run without an access token, supplying flag keys themselves.
  - [second-hand; Statsig; unknown] https://github.com/statsig-io/statsig-code - Statsig's VS Code extension README lists diagnostics among its editor features (exact behaviour not verified).
  - [second-hand; OpenFeature; unknown] https://github.com/open-feature/action - README: a GitHub Action that compares the flag manifest in the repository with a remote source to keep them consistent.
  - [second-hand; GO Feature Flag; unknown] https://github.com/go-feature-flag/gofeatureflag-lint-action - README: a GitHub Action that lints the flag configuration file and fails with the error.
  - [second-hand; none; unknown] https://github.com/arnaud-zg/eslint-plugin-feature-flags - Third-party ESLint plugin for flag hygiene, 12 stars; no vendor-published ESLint plugin was found.
  - [second-hand; Flagsmith; unknown] https://github.com/Flagsmith/flagsmith-cli - CLI README: `flagsmith evaluate --test` fails when a named flag is disabled - a building block, but it checks named flags, not the keys found in code.

### S5-04 - Flag keys are untyped strings; typos and deleted flags compile
- Problem: Flag keys are plain strings, so a typo or a reference to a deleted flag compiles and silently returns the default. Teams hand-maintain an enum or interface of flag names that drifts from the platform. Where the vendor offers generated types, running the generator in CI or a monorepo is fiddly.
- Who: TypeScript developers; includes small product teams (a Reflag customer generating types in CI; an Nx monorepo with one React client and one Node server) | Frequency: per flag | Small-team relevance: high - TypeScript startups are the stated audience of Reflag and Tggl
- Today: Hand-written union types, interface merging or enums of flag names; wrapper functions; running the vendor's type generator by hand on a laptop.
- Rated strong: First-hand requests at four vendors over five years, and three startup-focused vendors made type generation a headline feature.
- Flagsmith (missing): JS SDK docs show manually declared generics (`type FlagOptions = 'font_size' | 'hero'`); the CLI page documents no type or constant generation command (both pages checked).
- Competitors: Reflag `reflag flags types`, DevCycle CLI type generation, Tggl type generator, Vercel Flags (flags declared in code). LaunchDarkly added typed variation methods only.
- Agent (yes): A tool reads flag definitions through the Flagsmith CLI or API and generates typed constants or a typed hook, runs in CI with FLAGSMITH_API_KEY or OIDC, and fails the build on references to unknown or archived flags. The agent part is reconciliation: for each mismatch it proposes either creating the flag in Flagsmith (needs approval) or removing the reference (a PR).
- Evidence (9 entries):
  - [first-hand; LaunchDarkly; 2020-11] https://github.com/launchdarkly/js-sdk-common/issues/32 - Team uses interface merging for autocompletion, but unknown keys still resolve to any, so deleting a flag easily leaves references behind; 11 thumbs-up, 14 comments.
  - [first-hand; Statsig; 2023-11] https://github.com/statsig-io/react-sdk/issues/14 - Wants the type checker to catch a mistyped gate ID; maintainer replies that many people maintain their own enums of gate names; open since Nov 2023.
  - [first-hand; LaunchDarkly; 2023-09] https://github.com/launchdarkly/js-core/issues/285 - Asks for a type-safe API for TypeScript consumers; 4 comments; vendor added typed variation methods.
  - [first-hand; Reflag; 2025-04] https://github.com/reflagcom/javascript/issues/402 - Type generation needed a browser login, so it could not run in CI or repo setup; asks for token auth; 3 comments; shipped later.
  - [first-hand; Reflag; 2025-08] https://github.com/reflagcom/javascript/issues/461 - Type generation fails when run through nx run-many in a two-package monorepo; open, 1 comment.
  - [first-hand; DevCycle; 2025-11] https://github.com/DevCycleHQ/cli/issues/538 - Generated TypeScript constants did not match what the CLI's diff looks for, because the team reads flags through wrapper functions shared across two monorepos; 5 comments.

### S8-06 - Flag keys are untyped strings with no generated client
- Problem: In a TypeScript codebase a Flagsmith flag is read by a string key. A typo, a renamed flag or a deleted flag compiles fine and silently returns the default. Flagsmith's SDK accepts hand-written generics for flag names, but nothing generates or refreshes them from the project, so the types drift from reality.
- Who: Front-end and full-stack developers using TypeScript; team size not stated. | Frequency: per flag | Small-team relevance: high - TypeScript-first startups; the two smallest-team vendors (Reflag, Tggl) lead with typed flags
- Today: Hand-maintain a union type or constants file of flag names; rely on code review.
- Rated moderate: Five vendors ship generators and users file bugs against them; the Flagsmith-side evidence is an old typings request and the absence of a generator.
- Flagsmith (partial): TypeScript generics on `flagsmith.init` and `useFlags`, written by hand. No codegen command in the CLI.
- Competitors: GrowthBook, DevCycle, Reflag, Tggl and the OpenFeature CLI generate types or typed accessors from the flag definitions.
- Agent (yes): A generator reads `flagsmith feature list --json` (names, value types, variant keys) and writes a typed module; a CI job re-runs it and opens a PR when the project's flags change. A flag deleted in Flagsmith then becomes a compile error at every dead call site. Generation is automatic; a person merges the PR.
- Evidence (8 entries):
  - [first-hand; GrowthBook; 2023-10] https://github.com/growthbook/growthbook/issues/1729 - Open, 1 comment: generated types do not work with `useFeatureValue` for JSON flags - evidence the generator is used and its output matters.
  - [first-hand; OpenFeature; 2025-09] https://github.com/open-feature/cli/issues/163 - Open, 1 thumbs-up, 3 comments: generated accessors hide the client, so users lose context setting and tracking.
  - [first-hand; Flagsmith; 2020-06] https://github.com/Flagsmith/flagsmith-js-client/issues/26 - Closed, 4 thumbs-up, 9 comments, title only: add type definitions for the client - the most-reacted issue in that repo.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/javascript - Flagsmith's JS docs show type safety through generics the developer writes by hand; no generator is mentioned.
  - [second-hand; GrowthBook; unknown] https://docs.growthbook.io/tools/cli - GrowthBook's CLI has `generate-types`, and the docs describe a scheduled GitHub workflow that opens a PR when flags or attributes change.
  - [second-hand; Reflag; unknown] https://github.com/reflagcom/javascript/tree/main/packages/cli - Reflag's CLI README: `reflag flags types` generates TypeScript types for flags in node, react and vue formats.

### S6-19 - Flag keys and value types are unchecked strings
- Problem: Flags are read by string key and cast to a type by hand. A typo, a flag deleted in the dashboard, or a value changed from boolean to string is not caught until runtime. Teams that want compile-time checks either maintain a list of keys by hand or build a generator.
- Who: TypeScript and typed-language developers at small product teams | Frequency: per flag | Small-team relevance: medium - mostly a convenience, but it also catches deleted flags, which does bite small teams (see S6-17)
- Today: Hand-kept union types or constants, a home-made generator from the API schema, or switching to a tool that generates types.
- Rated moderate: Two practitioner accounts and one user question, plus four vendors shipping generators; no account of an outage caused by a mistyped key.
- Flagsmith (partial): Hand-written generics only. The CLI docs page mentions no type generation.
- Competitors: Hypertune and Reflag generate types from the dashboard; Flipt and the OpenFeature CLI have generators; a community launchdarkly-typegen package exists (search results, not opened).
- Agent (maybe): More tool than agent: a command generates typed constants for a Flagsmith project's flags and value types, and a CI job opens a PR when the dashboard changes and fails on references to flags that no longer exist. A human merges.
- Evidence (6 entries):
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40822296 - Asks whether a new open-source flag tool generates type-safe code and says their team ended up using Hypertune for that. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-05] https://brandur.org/fragments/typed-feature-flags - Practitioner built his own pipeline: flag names are emitted as an OpenAPI enum and generated into TypeScript, so a reference to a flag that does not exist fails the type check.
  - [first-hand; none; 2026-08] https://www.kin.com/careers/tech-blog/from-yaml-to-flipper-the-evolution-of-feature-flag-tooling-at-kin/ - Startup engineer lists 'no type safety' and 'no validation' among the limits of env-var flags, and notes client-side flags passed through the page are coerced badly.
  - [second-hand; Hypertune; 2024-06] https://news.ycombinator.com/item?id=40822375 - Hypertune's founder: with generated types a deprecated flag fails the build, forcing every reference to be removed; otherwise leftovers are easy to miss. (HN Algolia API, read twice.)
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/clients/javascript - Flagsmith's JavaScript SDK types flag and trait names through generics that the developer writes by hand; the page mentions no generation.
  - [second-hand, UNVERIFIED; Flipt; 2023-10] https://blog.flipt.io/feature-flags-as-types - Flipt says a user proposed adding type safety to its TypeScript SDK, which led to a type generator. Search result only; not opened.

### S3-26 - Generated flag types go stale and keep archived flags in code
- Problem: A developer generates TypeScript types from the flag platform so flag names and value shapes are checked at compile time. The generator includes archived flags and flags from other projects, and does not always pick up schema changes, so the types neither reveal dead flags nor reject wrong ones. Cleanup by archiving does nothing visible in the codebase.
- Who: Front-end and full-stack developers using a CLI code generator. Team size not stated; several individual developers. | Frequency: per flag | Small-team relevance: high - type generation is a solo-developer habit and the complaints come from individual developers
- Today: Hand-maintained constants; post-processing the generated file; a fork of the CLI.
- Rated strong: A 15-thumbs-up issue open for more than two years with repeated user comments, plus matching demand in the OpenFeature CLI.
- Flagsmith (missing): The Flagsmith CLI v2 command list has no type-generation command (research/01 A2). A flagsmith-cli issue proposes publishing a JSON schema for flagsmith.json (#107, title only).
- Competitors: GrowthBook CLI: features generate-types. OpenFeature CLI: generate for Go, Node, React, Angular, NestJS, Java, C# and Python from a flag manifest, with pull, push and compare.
- Agent (yes): A generator fed by the Flagsmith API: typed accessors per project, with archived or stale flags marked deprecated so the compiler points at every dead reference. A CI job regenerates and opens a PR when flags change; a person merges. Mostly deterministic tooling, with an agent optional for fixing the call sites.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2024-03] https://github.com/growthbook/growthbook-cli/issues/43 - Open since March 2024 with 15 thumbs-up (joint highest non-SDK count I saw in the GrowthBook org), 3 comments: filter archived flags out of generated types, or mark them deprecated; a contributor's PR has waited months; a 2026 commenter notes archiving is the…
  - [first-hand; GrowthBook; 2024-12] https://github.com/growthbook/growthbook-cli/issues/45 - Open, 3 comments: the documented project filter for generate-types did not exist in the released CLI; a second user says it makes projects a pain because unrelated flag keys are accepted.
  - [first-hand; GrowthBook; 2023-10] https://github.com/growthbook/growthbook/issues/1729 - Open bug, user-filed: auto-generated types do not work with the React value hook for JSON flags. 1 comment.
  - [first-hand; OpenFeature; 2025-09] https://github.com/open-feature/cli/issues/164 - Open, 2 thumbs-up, 6 comments: generated accessor names do not follow language conventions; wants an override.
  - [second-hand; GrowthBook; 2024-12] https://github.com/growthbook/growthbook/issues/3443 - Open bug; filed by GrowthBook support staff relaying a customer: updating a flag's JSON schema is not reflected in generated types. 1 comment.
  - [second-hand; OpenFeature; 2024-10] https://github.com/open-feature/cli/issues/32 - Open tracking issue by a maintainer: hard-coded flag strings are tedious and error-prone; typed accessors generated from a manifest are the stated goal of the OpenFeature CLI.

## A8. No trustworthy register of flags: purpose, owner, type and expiry

Nobody can answer 'what flags do we have, why, and who owns each' without asking around. There is no in-repo or in-tool register that stays current.

### S6-22 - No single register of flags, their purpose and their owners
- Problem: Flag state ends up spread over a vendor dashboard, env vars, a database table, permission rules and plan code. No one page says which flags exist, what each is for, who owns it and when it should go. Teams that care add owner and expiry fields by hand; the rest rely on memory.
- Who: Engineers at startups and growing teams; one startup, one solo developer, and several commenters at larger companies | Frequency: continuous | Small-team relevance: medium - small teams have few flags, so memory works for longer; it bites when the first engineer leaves
- Today: A spreadsheet, comments with sunset dates next to each flag, a wrapper that logs which flags are read, required owner fields, or asking whoever has been there longest.
- Rated moderate: Good first-hand support for scattered flag state and missing ownership. Almost nothing on the specific themes probed: onboarding a new engineer to the flags, or one person holding all the knowledge. One commenter even uses flag removal as an onboard…
- Flagsmith (partial): Flags have descriptions, tags and owners, and Code References show where a flag is read (GitHub only). Lifecycle stages and the Stale tag are paid. Nothing covers flags held outside Flagsmith.
- Competitors: LaunchDarkly and Unleash have ownership and lifecycle views (research/02 and 03; not re-checked).
- Agent (yes): The agent builds a register: every flag in Flagsmith and every flag-like switch found in the repo, with the purpose inferred from the code and the PR that added it, a suggested owner from git history, and state per environment. A human confirms descriptions and owners before the agent writes them back to Flagsmith.
- Evidence (9 entries):
  - [first-hand; none; 2026-08] https://www.kin.com/careers/tech-blog/from-yaml-to-flipper-the-evolution-of-feature-flag-tooling-at-kin/ - Startup: flag usage across a gem and raw env lookups was inconsistent and hard to see, so they added tracking of reads; their new setup requires a description and an owning team per flag.
  - [first-hand; none; 2026-05] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer runs about 20 flags across his own table and a vendor, routed by name prefix, with sunset dates kept in code comments and a monthly review reminder.
  - [first-hand; none; 2023-02] https://news.ycombinator.com/item?id=34706596 - Flag-like decisions live in three places: LaunchDarkly, an ACL layer and custom plan code. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-10] https://news.ycombinator.com/item?id=41944171 - As flags grow, reporting ends up in a messy spreadsheet and it is hard to tell whether old code paths are still hit. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-03] https://news.ycombinator.com/item?id=35328608 - Recommends a required owner field and an expected retirement date on every flag to make audits possible. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40818983 - At a previous job with a very large codebase the commenter's first task was removing fully rolled-out flags; they now give that task to new hires as onboarding. (HN Algolia API, read twice.)

### S3-27 - No trustworthy in-repo manifest of flags with owner, type and expiry
- Problem: A developer wants one file in the repository that lists every flag with its type, default, owner, purpose and planned removal date, kept in step with the flag service and reviewed in pull requests. Today that is a hand-maintained side file, or nothing, and the service and the code drift apart.
- Who: Developers adopting OpenFeature tooling; one user describes maintaining a separate metadata file. Team size not stated. | Frequency: per flag | Small-team relevance: medium - a manifest in the repo suits a small team with no flag admin; not stated in the sources
- Today: A hand-kept metadata file beside the manifest; wiki pages; nothing.
- Rated moderate: Consistent direction across the OpenFeature CLI tracker with one clear user account; most items are maintainer-authored.
- Flagsmith (unknown): Not checked whether Flagsmith implements the OpenFeature Manifest Management API (openfeature pull/push). Flagsmith has a flagsmith.json project file, feature owners, tags and code references (research/01).
- Competitors: OpenFeature CLI: manifest add/delete, pull, push, compare, a PR-diff GitHub Action and typed code generation. GO Feature Flag supports the manifest API.
- Agent (yes): The tool generates and refreshes a manifest from the Flagsmith API (key, type, default, owner, tags, lifecycle stage), opens a PR when the service and the file differ, and flags entries past their expiry. It prepares the PR on its own; a person merges.
- Evidence (6 entries):
  - [first-hand; OpenFeature; 2025-07] https://github.com/open-feature/cli/issues/148 - User keeps the flag manifest plus a second file holding creation date, domain, owner, flag kind and lifetime per flag, and wants them merged 'to make my life easier'. Closed December 2025, 1 comment.
  - [second-hand; OpenFeature; 2025-11] https://github.com/open-feature/cli/issues/186 - Open, maintainer-filed: add an expiry field to the manifest, emit deprecation annotations in generated code, highlight expired flags in compare, and add a usage command that searches the codebase. 0 comments.
  - [second-hand; OpenFeature; 2025-08] https://github.com/open-feature/cli/issues/150 - Maintainer roadmap epic for a flag-driven development workflow (define in manifest, compare, sync with providers, promote across environments), aimed at 'eliminating runtime bugs from flag drift'. 2 thumbs-up; closed March 2026.
  - [second-hand; OpenFeature; 2025-09] https://github.com/open-feature/cli/issues/155 - Shipped October 2025: a GitHub Action that compares the branch's flag manifest with the upstream one and writes the diff to the PR check summary.
  - [second-hand; OpenFeature; 2023-10] https://github.com/open-feature/ofep/issues/90 - Community proposal for a multipurpose cross-provider CLI: export/import flags, search code for references, find stale flags, help provider migrations. 5 thumbs-up, 12 comments; closed February 2025. Author's affiliation not verified.
  - [second-hand; GO Feature Flag; 2026-02] https://github.com/thomaspoignant/go-feature-flag/issues/4784 - GO Feature Flag implemented the OpenFeature Manifest Management API so the OpenFeature CLI can pull and push against it. Closed May 2026.

### S3-48 - No clear owner to contact about a flag or experiment
- Problem: When something looks wrong with a flag or a test, the person looking needs to know whom to ask. The owner field names an individual who may have left, descriptions are optional, and API or agent responses return an ID instead of a name.
- Who: Engineers on call and PMs; staff-relayed GrowthBook customers. | Frequency: per incident | Small-team relevance: low - in a small team everyone knows who owns what
- Today: Ask in chat; read the audit log; custom fields.
- Rated weak: All staff-relayed or staff-filed; small counts.
- Flagsmith (partial): Features have owners (the API filters by owner) and a CLI spike on required metadata is open (flagsmith-cli #93, title only). Ownership on experiments was not checked.
- Competitors: GrowthBook: owners, custom fields, required custom fields; team ownership requested.
- Agent (maybe): The agent can fill the gap from Git: suggest an owner for an ownerless flag from who last touched its code references, and include the owner in every report it writes.
- Evidence (4 entries):
  - [second-hand; GrowthBook; 2024-08] https://github.com/growthbook/growthbook/issues/2853 - Open; filed by GrowthBook support staff relaying a customer: wants a team assigned to experiments and flags because owners leave and they need to know 'which team to page'. 2 comments.
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6369 - Open; filed by GrowthBook support staff relaying a customer: make the flag description required to enforce documentation. 2 thumbs-up, 0 comments.
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6435 - Open; filed by GrowthBook support staff relaying a customer: MCP responses return the experiment creator's user ID, not the name. 1 thumbs-up, 3 comments; a community PR was opened.
  - [second-hand; GrowthBook; 2024-12] https://github.com/growthbook/growthbook/issues/3393 - Staff-filed: experiment owners could not be changed; fixed in two days. 1 thumbs-up.

