# Chunk F: Experimentation

Each problem statement below merges several collected statements (the members). Up to six evidence entries are shown per member, first-hand and verified ones first; the full entries are in the slice files `../S*.json` under the member ID.

## F1. Nothing checks an experiment's setup before it launches

An experiment can start with a wrong event name, events that never reach the warehouse, a variant that is not served, or an identity that changes at login. Checking each variant by hand is slow and usually skipped, so the problem is found days later.

### S3-01 - Nothing blocks an experiment from launching before it is ready
- Problem: A team lead wants every experiment to have a hypothesis, a description and a completed pre-launch checklist before it goes live. The checklist is advisory: people click 'Start Anyway', or start an experiment by accident because the start toggle is on by default. There is no hard gate and no reviewer step on starting an experiment.
- Who: Experimentation platform owners and analysts. Sources: an enterprise cloud customer, the Wikimedia Foundation experiment platform team, other staff-relayed customers. Team size not stated. | Frequency: per experiment | Small-team relevance: medium - the askers are enterprise platform teams; a small team has the same accidental-start risk but less process to …
- Today: An org-wide checklist that can be bypassed; custom hooks on self-hosted GrowthBook; reminding people.
- Rated moderate: Six threads including a 15-thumbs-up issue, but most are relayed by vendor staff from enterprise customers; one direct user voice (Wikimedia).
- Flagsmith (missing): Checked this round (docs, create-an-experiment): clicking Create Experiment starts it immediately; no draft state, checklist or approval step is mentioned. Change requests are paid-only and not documented for experiments (research/01).
- Competitors: GrowthBook has a customisable pre-launch checklist (project-scoped since Sept 2025), custom hooks that can hard-block on self-hosted, an experiment-launch agent skill that pauses for QA and enforces the checklist, and experiment approval on its roadmap. FeatBit 6.0 lists 'experiment planning and run management'.
- Agent (yes): The agent builds the experiment config, runs its own checklist (hypothesis present, metric exists, variants keyed, warehouse connected, owner named) and posts the filled checklist for a person to approve; only then does it call create/start. Because Flagsmith's UI starts immediately, the gate has to live in the tool.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook/issues/5898 - Open request to disable the Start button until every checklist item is done, because the checklist is 'not a strict restriction'; a Wikimedia Foundation experiment-platform engineer adds support in a comment. 0 thumbs-up, 2 comments.
  - [second-hand; GrowthBook; 2026-10] https://github.com/growthbook/growthbook/issues/7315 - Open; filed by GrowthBook support staff relaying a customer (enterprise, cloud): hypothesis and description can be put on the checklist but users bypass it with 'Start Anyway'. 1 thumbs-up, 0 comments.
  - [second-hand; GrowthBook; 2024-07] https://github.com/growthbook/growthbook/issues/2771 - Open; filed by GrowthBook support staff relaying a customer: analysts accidentally start experiments because the 'start experiment' toggle is on by default when saving a rule. 1 comment.
  - [second-hand; GrowthBook; 2025-05] https://github.com/growthbook/growthbook/issues/4119 - 15 thumbs-up, the joint most-upvoted non-SDK issue I saw in the GrowthBook org: scope the pre-launch checklist per project. Closed September 2025 as shipped.
  - [second-hand; GrowthBook; 2025-02] https://github.com/growthbook/growthbook/issues/3704 - Open, staff-filed: the checklist only applies to new experiments, not to experiment revisions or flag changes. 0 comments.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6811 - Staff discussion on whether starting an experiment should use the flag approval flow; closed with a note that the related tickets are now on the roadmap. 1 upvote, 2 comments.

### S7-23 - Experiment setup is not checked before launch
- Problem: An experiment can be started with a metric that cannot be measured, a flag that is off, or events that never arrive. The problem shows up days later as empty or skewed results.
- Who: Teams setting up experiments; evidenced in this slice only through vendor features | Frequency: per experiment | Small-team relevance: medium - first experiments are where setup mistakes cluster
- Today: Click through each variant by hand and wait for data; usually skipped.
- Rated weak: Vendor material only in this slice. It does correct the earlier note that no vendor has any pre-launch check: GrowthBook and PostHog have config-level ones.
- Flagsmith (missing): The official prompt offers optional test traffic after starting. No check runs before start.
- Competitors: GrowthBook pre-launch checklist in its launch workflow; PostHog configuration audit skill. Neither sends test users through the app.
- Agent (yes): Run config checks, then drive scripted users through each variant in a non-production environment and compare events sent with events recorded. A person approves the real start.
- Evidence (4 entries):
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills - `experiment-launch` handles approval and pre-launch checklist failure paths when starting an experiment.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/auditing-experiments-flags/SKILL.md - A skill that audits experiments and flags for configuration issues and reports findings by severity, for example a linked flag that is inactive.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/7092 - GrowthBook's roadmap for 5.2 lists experiment design checks, guided launches and proactive health monitoring. 2 upvotes, 0 comments.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent - Flagsmith's own troubleshooting list: no exposures because a variation has no key, the user was not identified first, or events were not flushed; conversions lost to a mismatched event name.

### S5-11 - Checking each experiment variant before launch is manual
- Problem: Before launching an experiment someone needs to see each variant on a real account and confirm exposures are recorded, without those test sessions counting in the results. Forcing a variant can require knowing its parameter values rather than its name, and checking exposures is a separate manual look-up.
- Who: Engineers and PMs running experiments; team size not stated | Frequency: per experiment | Small-team relevance: medium - matters as soon as a team runs its first few experiments
- Today: Console overrides for an employee segment; local override adapters with hand-copied parameter values; a run in a lower environment; checking the exposure stream by eye.
- Rated weak: One first-hand issue; the rest is vendor documentation and changelogs. Adds to already-evidenced item 6.
- Flagsmith (partial): Identity overrides can force a variant (research/01), and Flagsmith excludes users seen in two variants (shortlist). Whether overridden identities are excluded from experiment results was not checked.
- Competitors: Statsig: overrides excluded from analysis, lower-environment results, daily checks through the API. LaunchDarkly: exposure validation.
- Agent (yes): For a draft Flagsmith experiment, an agent sets identity overrides for named testers per variant in a staging environment, walks or asks them through the flow, confirms exposures and metric events arrive, then removes the overrides. Starting the real experiment remains a human approval.
- Evidence (5 entries):
  - [first-hand; Statsig; 2024-12] https://github.com/statsig-io/js-client-monorepo/issues/16 - Cannot force an experiment group by name in the local override adapter, so the client must know the group's values; vendor declined on principle; 2 comments.
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Source Unit / Integration / E2E Testing for diff Variations' 4 votes, backlog.
  - [second-hand; Statsig; unknown] https://docs.statsig.com/guides/testing - Statsig's testing guide tells users to QA with overrides on employee segments or lower environments, and says overrides are excluded from experiment analysis.
  - [second-hand; LaunchDarkly; 2026-07] https://launchdarkly.com/docs/home/changelog/archive.md - LaunchDarkly added 'Experiment exposure validation', which checks which contexts were included in an experiment (Jul 2026).
  - [second-hand; Statsig; 2026-08] https://www.statsig.com/updates - Statsig shipped 'Results in Lower Environment' (Nov 2025), 'Experiment Daily Checks in API' (Aug 2026) and an assistant that diagnoses stalled experiments (Nov 2026).

### S3-52 - No cheap end-to-end proof of the pipeline before real traffic
- Problem: Before trusting a test, a team wants to see that assignment, exposure logging and metric calculation agree, using an A/A test or internal test users. The tool treats that as an ordinary experiment, per-environment test rules are awkward to create, and the dedicated support was declined.
- Who: Engineers and analysts launching experiments; the A/A request comes from a user who filed several other experiment-reporting requests. Team size not stated. | Frequency: per experiment | Small-team relevance: medium - small teams skip this step; the vendor's 'low interest' note supports earlier findings that they shrug
- Today: Run an A/A test by hand as a normal experiment; target internal users in production; skip it.
- Rated moderate: Adds to already-known problem 6; notable counter-signal that GrowthBook declined a first-class A/A type citing low community interest.
- Flagsmith (missing): No pre-launch check; creating an experiment starts it. The official agent prompt can optionally simulate traffic (research/01, research/ideas/1).
- Competitors: GrowthBook: QA pause in its launch skill, DevTools, per-environment rules. None automates an end-to-end dry run.
- Agent (yes): The pre-flight in the shortlist: mirror the experiment in a scratch environment, drive scripted users, compare events sent with events recorded, and report mismatches. Autonomous in the scratch environment; starting the real experiment needs approval.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2022-10] https://github.com/growthbook/growthbook/issues/608 - User-filed: A/A tests can be run but need their own handling (marking, conclusions, filters). Closed September 2026 into a discussion. 2 comments.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6809 - Staff discussion on a first-class A/A experiment type, classified 'won't work on' for now for lack of interest. 1 upvote, 2 comments.
  - [second-hand; GrowthBook; 2026-01] https://github.com/growthbook/growthbook-mcp/issues/29 - Someone automating setup wants production rules limited to test users so test engineering can validate before real exposure (posted by a staff account in the user's words). 1 thumbs-up.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills/tree/HEAD/skills/experiments/references - GrowthBook's experiment-launch skill has an explicit 'Pause for QA before /start' step.

### S1-24 - Experiment events can be dropped silently before reaching the warehouse
- Problem: Events that an experiment depends on can vanish without an error the developer sees: one malformed event causes every event in the same batch to be rejected and eventually dropped, short-lived scripts exit before the SDK flushes, and on self-hosted each environment must be connected to a warehouse separately so one can be missed.
- Who: Developers instrumenting experiments, especially from scripts, jobs or serverless functions; raised by Flagsmith engineers. | Frequency: per experiment | Small-team relevance: medium - small teams run experiments from simple scripts and serverless functions, where the flush problem bites
- Today: Check the warehouse's event names and the 'last received' timestamp by hand; set the buffer size to one in short-lived jobs.
- Rated weak: Three recent issues, none from a customer describing lost data; they add concrete mechanisms to the already-known instrumentation theme.
- Flagsmith (partial): The dashboard shows when a warehouse last received an event (v2.290.0) and lists distinct event names; SDKs were specified to retry delivery and flush on close (sdk-spec #23, closed Nov 2026). No per-event delivery report for the developer.
- Competitors: not checked
- Agent (yes): Before launch the agent sends a known number of test exposures and conversions per environment, then reads the warehouse event list and counts to confirm they arrived, and names the likely cause when they did not. This runs unattended in a non-production environment; a human approves starting the real experiment.
- Evidence (3 entries):
  - [second-hand; Flagsmith; 2026-09] https://github.com/Flagsmith/warehouse-delivery/issues/7 - Staff: one bad row makes the warehouse reject the whole batch for that environment; all its events retry together, fail together and are dropped after the retry limit, valid ones included. Open.
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/issues/9045 - Outside report (from an automated code review run): the dashboard's Python snippet advises a buffer size of one for short-lived jobs but omits the import needed to follow the advice. Open, 1 comment.
  - [second-hand; Flagsmith; 2026-10] https://github.com/Flagsmith/flagsmith/issues/8853 - Staff: on self-hosted there is no way to set one warehouse for every environment; each is connected individually. Open.

### S5-10 - Events and exposures vanish in serverless and short-lived runtimes
- Problem: An engineer wires up event or exposure logging, runs it, and nothing shows up, because the script, Lambda or edge function exits before the SDK flushes, or React StrictMode drops the queue. In serverless the opposite also happens: an unbounded flush request hangs the invocation. Either way the experiment's data is silently incomplete.
- Who: Engineers instrumenting experiments, especially on serverless or edge; one reporter runs two Node services on AWS Lambda; others not stated | Frequency: per experiment | Small-team relevance: high - serverless and edge are common at startups, and there is no data team to notice missing exposures
- Today: Add explicit flush or shutdown calls after finding the FAQ; custom timeouts; move logging to another runtime.
- Rated moderate: Clear first-hand reports, mostly from Statsig's trackers. Adds to already-evidenced item 6 (broken experiment instrumentation) with a specific cause.
- Flagsmith (partial): The shortlist records that Flagsmith's SDK drops events silently when they are not flushed or are mis-named, and that no pre-launch check exists. Not re-checked this round.
- Competitors: Statsig documents flush and shutdown in an FAQ and exposed experiment daily checks in its Console API (Aug 2026); LaunchDarkly added experiment exposure validation (Jul 2026).
- Agent (yes): Before an experiment starts, an agent scans the handlers that call trackEvent for a missing flush or await in serverless and edge code, then sends a scripted event and checks that it arrives in the warehouse event list. It reports on its own; starting the experiment waits for approval.
- Evidence (6 entries):
  - [first-hand; Statsig; 2024-03] https://github.com/statsig-io/statsig-feedback/issues/44 - Reporter got stuck in onboarding because test events never appeared until a shutdown call was added, which the page did not mention; 4 thumbs-up, open since Mar 2024.
  - [first-hand; Statsig; 2026-09] https://github.com/statsig-io/statsig-server-core/issues/66 - No timeout on the event-logging request; over 24 hours of production traffic on AWS Lambda (30 s function timeout) they recorded event-logging calls longer than 10 seconds; open.
  - [first-hand; Statsig; 2024-08] https://github.com/statsig-io/js-client-monorepo/issues/11 - Under React StrictMode (default in recent Next.js) the log queue is never flushed and events are lost; 10 comments.
  - [first-hand; Reflag; 2025-04] https://github.com/reflagcom/javascript/issues/395 - A failed bulk event request threw and brought down the reporter's server application; 1 thumbs-up, 4 comments.
  - [first-hand; Statsig; 2023-11] https://github.com/statsig-io/node-js-server-sdk/issues/37 - 'Impossible to use cloudflare worker nodejs-compatibility mode due to transitive imports'; 4 thumbs-up, 4 comments, open (seen in issue list only; body not read).
  - [second-hand; Statsig; unknown] https://docs.statsig.com/faq - Statsig's FAQ has an entry on exposures and custom events not showing up; the answer is that short-lived runtimes exit before events are sent.

### S6-14 - Experiment events: defined too late, and lost to ad blockers
- Problem: The hard part of a first experiment is the measurement, not the split. Teams start with assignment code and only later work out which events and which users count, then find that client-side events are dropped by ad blockers or that the metric lives in a system the experiment tool cannot read.
- Who: Developers building or adopting an A/B setup at small companies; two speakers built in-house tools | Frequency: per experiment | Small-team relevance: medium - relevant once a small team runs its first experiment; many never do
- Today: Send events through the team's own domain or backend, keep metrics in their own warehouse, and write analysis queries by hand.
- Rated moderate: Three first-hand accounts and one piece of advice; it adds the ad-blocker and where-does-the-metric-live angles to the already-evidenced instrumentation pain.
- Flagsmith (unknown): Events go from Flagsmith SDKs to a managed or customer-owned warehouse (Experimentation docs). Ad-blocker or proxy guidance was not checked.
- Competitors: GrowthBook reads metrics from the team's existing warehouse; PostHog documents a reverse proxy (not opened).
- Agent (maybe): Extends the shortlisted pre-flight idea: the agent compares exposure and conversion counts recorded by Flagsmith with a server-side source of truth (orders or sign-ups table) and reports the share of events being lost and where. Read-only; a human decides on fixes.
- Evidence (6 entries):
  - [first-hand; none; 2024-11] https://news.ycombinator.com/item?id=42268488 - Helped build an experimentation platform: log the user-to-variant mapping; integrating a third-party tool took about as much effort as building in-house. (HN Algolia API, read twice.)
  - [first-hand; none; 2021-08] https://news.ycombinator.com/item?id=28096175 - Maintainer of a small A/B tool: ad blockers 'frequently and trivially' block Mixpanel, GA and Amplitude, so they send events through their own AWS URL for better data. (HN Algolia API, read twice.)
  - [first-hand; none; 2022-03] https://news.ycombinator.com/item?id=30519191 - Self-hosts GrowthBook over views on existing click-stream data to avoid spreading data across third parties. (HN Algolia API, read twice.)
  - [first-hand; none; 2022-03] https://news.ycombinator.com/item?id=30518099 - Flag-only tools force teams to build their own logging and analysis. (HN Algolia API, read twice.)
  - [second-hand; none; 2024-11] https://news.ycombinator.com/item?id=42265157 - Advice to someone building an A/B tool: the split is easy; start from the data you intend to act on and define measurement and event logging first, and only test users the feature actually touches. (HN Algolia API, read twice.)
  - [second-hand, UNVERIFIED; PostHog; 2023-12] https://news.ycombinator.com/item?id=38559953 - Story titled 'How to Bypass Ad-Blockers for Posthog Using Next.js' (3 points, 3 comments). Seen in a listing only; not opened.

### S3-11 - Experiment shows as running but the flag does not serve it
- Problem: An experiment is marked as running, yet some or all users never receive the variants: the flag's project is not attached to the SDK connection, variants added after linking never reached the flag rule, or linked draft changes were discarded. The UI gives no sign, and the first clue is thin or lopsided data.
- Who: Engineers and analysts setting up flag-backed experiments; staff-relayed GrowthBook customers. Team size not stated. | Frequency: per experiment | Small-team relevance: medium - not stated; a small team without QA would notice late
- Today: Manual QA in each environment; checking the SDK payload by hand; vendor support.
- Rated moderate: Five threads describe distinct ways the served config drifts from the experiment, but four are vendor-filed.
- Flagsmith (unknown): Flagsmith ties one experiment to one multivariate flag and locks the flag while it runs, which closes some of these paths. Whether anything checks SDK-side delivery was not checked. An open Flagsmith issue (#8766, title only) says edits to multivariate features in live experiments are not fully restricted.
- Competitors: GrowthBook: DevTools browser extension, feature simulator, 'Feature Diagnostics' (v4.3) to inspect real flag usage from the warehouse; its launch skill pauses for QA. None verifies delivery automatically.
- Agent (yes): Before start the agent evaluates the flag for a batch of synthetic identities in the target environment (CLI evaluate or an SDK) and checks every variant comes back in about the configured share. It runs on its own in a non-production or test-user scope; a person approves the launch on the evidence.
- Evidence (5 entries):
  - [second-hand; GrowthBook; 2025-02] https://github.com/growthbook/growthbook/issues/3616 - Open, support-staff-filed after a troubleshooting case: an experiment sat in a project not linked to the SDK connection, so it was never delivered; asks GrowthBook to detect experiments filtered out of the SDK payload. 5 comments.
  - [second-hand; GrowthBook; 2025-11] https://github.com/growthbook/growthbook/issues/4856 - Open bug; filed by GrowthBook support staff relaying a customer: two variants added after the flag was linked were never added to the rule although the UI showed them. 2 thumbs-up, 0 comments.
  - [second-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/issues/6542 - Open bug, staff-filed: when linking many flags to one experiment, draft revisions were discarded from the 9th flag on (the experiment had 16). 2 comments.
  - [second-hand; GrowthBook; 2025-02] https://github.com/growthbook/growthbook/issues/3613 - Open; filed by GrowthBook support staff relaying a customer: linking an existing flag to an experiment forces the rule into all environments, to be undone afterwards. 5 comments.
  - [second-hand; GrowthBook; 2026-01] https://github.com/growthbook/growthbook-mcp/issues/29 - Open, posted by a GrowthBook staff account in a user's words: someone automating experiment setup through the MCP server needs one experiment rule per environment so test engineers can validate in production behind a test-user condition. 1 thumbs-up.

### S4-24 - A user's variant flips at login and spoils the experiment
- Problem: A visitor is bucketed by an anonymous id, then logs in or switches device and is bucketed again by a different id, so they can see one variant before login and another after. The setting that prevents it is off by default, does not cover server-assigned ids, and nothing tells the team it is happening until the experiment shows many users in multiple variants.
- Who: Teams experimenting on signup and onboarding flows; a customer case relayed by PostHog's customer success | Frequency: per experiment | Small-team relevance: high - signup and onboarding tests are the first experiments a startup runs
- Today: Tick 'persist flag across authentication steps' per flag; bootstrap ids from the server; exclude users with multiple variants from analysis.
- Rated moderate: Recurring from 2022 to 2026 across five issues, with one late first-hand comment; votes are low.
- Flagsmith (partial): Flagsmith excludes identities seen in two variants and reports the count; it gives no cause (shortlist). Its docs list 'not identified before the flag request' as a common failure (research/01).
- Competitors: PostHog: per-flag continuity option, device bucketing, a 'multiple variants' bucket in exposures, and an agent skill that diagnoses identity faults.
- Agent (yes): Part of the pre-flight in shortlist idea 1: the agent drives a scripted anonymous-then-login journey in a scratch environment and checks the same variant is served on both sides; during the run it watches the excluded-identities share and reports when it grows. Autonomous checks; a human decides whether to pause.
- Evidence (6 entries):
  - [first-hand; PostHog; 2022-04] https://github.com/PostHog/posthog/issues/9547 - 'Feature Flags aren't consistent when distinctIDs can change': 4 thumbs-up, 11 comments; closed 2022-07, yet a user wrote in 2026-03 that it took a while to realise the fix is not enabled by default.
  - [first-hand, UNVERIFIED; PostHog; 2025-07] https://posthog.com/questions/identified-feature-flags - Forum thread 'Identified Feature Flags'; 4 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2026-07] https://github.com/PostHog/posthog/issues/74257 - No way to monitor that a person's variant stays stable from anonymous to identified within one signup journey; from a customer-success case, with one more support ticket added 2026-09; open.
  - [second-hand; PostHog; 2025-09] https://github.com/PostHog/posthog/issues/38320 - Persistence only works when identify is called in the web SDK; it fails when the backend creates the id and aliases it; 4 comments, closed with a docs suggestion.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/104070 - Server-assigned identity relies on browser storage and breaks silently where storage is discarded, for example an in-app browser on iOS; open.
  - [second-hand; PostHog; 2026-05] https://github.com/PostHog/posthog/issues/59710 - Request for a warning when many users have multiple variant exposures; the count exists but sits in a hidden tab; open.

### S1-25 - Server-side A/B tests cannot see experiment tags or served variants
- Problem: A team that evaluates flags on its servers and sends exposure data to its own analytics needs to know which flags are tests and which variant each user got. The SDK returns neither tags nor, until recently, any reason, so teams keep a user login for the admin API alongside the SDK key just to fetch tags, and analytics integrations can report the wrong variant value.
- Who: Backend teams running A/B tests with local evaluation and their own analytics (Heap, BigQuery, Mixpanel); one fintech team (deepforest, tomerplus500); a customer relayed by staff. | Frequency: per experiment | Small-team relevance: medium - teams with their own analytics stack and no experimentation platform, which describes many startups
- Today: Call the admin API with a user login to map flags to tags and filter in application code; hard-code the list of experiment flags.
- Rated moderate: Two first-hand issues (one company), a second customer relayed by staff, and two corroborating staff issues; relates to the integration route to A/B testing, which Flagsmith says remains supported.
- Flagsmith (partial): The new Experimentation product records exposures itself through SDK event methods. For the bring-your-own-analytics route, tags and experiment metadata are not in SDK responses; reasons were added in v2.294.0.
- Competitors: General knowledge, not verified in this pass: GrowthBook and Statsig SDKs fire an exposure callback with experiment and variation ids; LaunchDarkly exposes this through evaluation hooks and data export.
- Agent (maybe): An agent with repo access could generate and maintain the mapping the SDK does not supply: a checked-in list of experiment flags and variant keys, regenerated from Flagsmith whenever experiments change, with a PR for a human to merge. It cannot fix the SDK payload itself.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2025-03] https://github.com/Flagsmith/flagsmith/issues/5241 - User evaluates all flags server-side and needs tags with each flag to decide which evaluations to send to analytics; today that needs an admin login next to the SDK key, which he calls awkward. Open, 6 comments; told in Aug 2025 it is not on the short-term ro…
  - [first-hand; Flagsmith; 2025-03] https://github.com/Flagsmith/flagsmith/issues/5181 - Same company: custom logic sends results to BigQuery only for flags tagged as A/B, but the SDK does not return tags. Open, 5 comments.
  - [second-hand; Flagsmith; 2024-04] https://github.com/Flagsmith/flagsmith/issues/3706 - Staff relaying a different customer who maps features to tags through the Core API and filters flags themselves. Closed Nov 2026 in a clear-out of old internal issues.
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7701 - Staff bug on SaaS: the Mixpanel integration reports an enabled flag whose variant value is false, zero or empty as true. Open, 3 comments; kept in-house because it affects existing customers.
  - [second-hand; Flagsmith; 2022-10] https://github.com/Flagsmith/flagsmith/issues/1564 - Staff: with local evaluation there is no report of which variants were served. Open four years, closed Nov 2026 as stale.

## F2. No way to tell beforehand whether traffic supports a test, or how long it must run

A team with modest traffic cannot tell whether an A/B test can reach a conclusion, how many users it needs, or when it is fair to stop. Duration is a guess.

### S3-03 - Working out how long an experiment must run is guesswork
- Problem: Before launch, a PM or analyst needs to know how many users and how many days a test needs to detect a given effect on a given metric. The available calculators are coarse (round to whole weeks, assume flat traffic) or missing, so people export SQL and compute it themselves, or skip the step and stop when the numbers look good.
- Who: Analysts and PMs; one requester says their traffic depends heavily on day of week. Team size not stated. | Frequency: per experiment | Small-team relevance: high - low-traffic teams are the ones for whom duration planning decides whether a test is worth running; no team size …
- Today: External calculators, hand-written SQL plus spreadsheets or Python, or no planning at all.
- Rated moderate: Two user voices plus two maintainer admissions that the shipped calculator is inaccurate; low reaction counts.
- Flagsmith (missing): No sample size or power calculator, planned duration or minimum run time in the docs (experimentation index and create-an-experiment pages checked this round; research/ideas/1 says the same).
- Competitors: GrowthBook has a power calculator (including a warehouse-query-based one) and a target-MDE 'readiness' concept in its Experiment Decision Framework.
- Agent (yes): Given a flag, metric and minimum effect, the agent estimates baseline rate and weekly traffic (from Flagsmith exposure counts, evaluation data or the team's own warehouse), computes the required sample and a duration in whole weeks, and writes the plan into the experiment record. A person approves the plan; the agent later holds the close-out to it.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2024-04] https://github.com/growthbook/growthbook/issues/2439 - Open, user-filed: asks for a minimum elapsed time before results show because their traffic is day-of-week dependent and nothing should be analysed before a full week. 1 thumbs-up, 3 comments; maintainer agrees.
  - [first-hand; GrowthBook; 2024-10] https://github.com/growthbook/growthbook/issues/3136 - Open; filed by GrowthBook support staff relaying a customer: wants fact-metric SQL exported because the real question is how long to run to detect X% on metric Y; a user commented in Nov 2025 that they have the same inconvenience. 2 thumbs-up, 1 comment.
  - [first-hand; GrowthBook; 2021-12] https://github.com/growthbook/growthbook/issues/184 - Original power-calculator request; a user commented in May 2024 that their users want better power calculations inside the tool. Closed September 2024 when power shipped in alpha. 2 comments.
  - [second-hand; GrowthBook; 2025-09] https://github.com/growthbook/growthbook/issues/4552 - Open, maintainer-filed: the power calculator is 'too coarse' and tells you to run a full week even when a seventh of the traffic would do. 1 comment.
  - [second-hand; GrowthBook; 2025-02] https://github.com/growthbook/growthbook/issues/3713 - Open, maintainer-filed: the calculator assumes a fixed flow of units although traffic is front-loaded in week one. 1 thumbs-up.

### S6-12 - Cannot tell beforehand whether traffic supports an A/B test
- Problem: A small team sets up an A/B test without knowing whether its traffic can ever show a difference. Detecting a realistic lift needs thousands to tens of thousands of visitors per variant, which at startup traffic means months. They find out after weeks of waiting, or act on noise.
- Who: Founders, product managers and developers at early-stage or low-traffic products, with no analyst | Frequency: per experiment | Small-team relevance: high - this is the first wall a pre-Series-B team hits with any experimentation product, and the hackathon's demo traff…
- Today: An online sample-size calculator if they know to look for one; otherwise run it and watch, test only big changes, or skip A/B tests for user interviews and session recordings.
- Rated moderate: The arithmetic is well documented and two first-hand speakers say they cannot or do not test at their size; most other sources are advice. Research/08 found small teams often shrug at experiment rigour, which fits: they skip tests rather than suffer…
- Flagsmith (missing): No pre-launch duration or sample-size estimate found in the Experimentation docs. Results are held until each variant has 50 identities and 5 conversions (brief), which is a floor, not a feasibility check.
- Competitors: PostHog says a running-time calculator is built into its experiments (vendor newsletter). GrowthBook and Statsig power calculators were not checked.
- Agent (yes): Before creating an experiment, the agent reads recent traffic and the baseline conversion from the warehouse or analytics, works out how long each plausible effect size would take to detect, and says plainly 'this needs about seven months; test a bolder change or a nearer metric'. The human decides whether to launch.
- Evidence (9 entries):
  - [first-hand; none; 2023-05] https://news.ycombinator.com/item?id=36130049 - On a simple A/B tool's Show HN (21 points, 18 comments): likes it but cannot use it because the project does not have enough data. (HN Algolia API, read twice.)
  - [first-hand; none; 2026-05] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer with a few thousand MAU: experiments are rarely worth it below roughly 10,000 monthly active users because results are mostly noise.
  - [first-hand; none; 2023-05] https://news.ycombinator.com/item?id=36131075 - Most A/B testing tools are too expensive for indie projects. (HN Algolia API, read twice.)
  - [second-hand; none; 2016-05] https://tomtunguz.com/ab-testing-saas/ - Venture investor's arithmetic for early SaaS: detecting a 20% change on a 3% conversion rate needs about 12,000 visitors per variation, which takes months or quarters; recommends qualitative research instead. A general calculation, not observed companies.
  - [second-hand; none; 2018-03] https://dev.to/manifold/-ab-testing-with-limited-data-at-astartup-1i7b - Startup blog: at a 5% baseline, detecting a lift to 5.5% needs roughly 30,000 visitors per variation and a lift to 6% roughly 12,000; advises fixing sample size up front and testing only bold changes. Illustrative numbers, not the company's own tests.
  - [second-hand; PostHog; 2023-08] https://posthog.com/newsletter/what-we've-learned-about-ab-testing - Vendor newsletter for startups: do not test when traffic is insufficient, 'especially relevant' to early-stage products; cites a YC startup running 10+ tests a week with 80% failing.

### S4-36 - Is a test feasible, and when is it fair to stop
- Problem: Before launch, people cannot tell whether their traffic is enough to detect the change they care about or how long the test must run; the built-in calculator has few inputs and has shown zero days. During the run they look daily and stop at the first good number, and the tool can mark a result significant while its interval still includes zero.
- Who: Product engineers at startups with modest traffic; a survey respondent; an outside bug reporter | Frequency: per experiment | Small-team relevance: high - low traffic is the defining constraint for startups running tests
- Today: Rule of thumb of one week to one month; an outside sample-size calculator; stop when the dashboard turns green.
- Rated moderate: One first-hand statistics bug, a survey quote and vendor guidance aimed at startups; overlaps the already-evidenced close-out theme.
- Flagsmith (missing): No sample-size calculator, minimum run time or stopping rule; the docs say results are safe to check at any time (research/ideas/1).
- Competitors: PostHog: running-time calculator and an MCP tool for it, frequentist and Bayesian engines, sequential testing requested. GrowthBook: decision framework with minimum run time on paid plans (earlier rounds).
- Agent (yes): At setup the agent reads the baseline rate and traffic from the warehouse, states how many days the test needs for the smallest lift worth detecting, and says so plainly when the answer is 'months'. At close-out it refuses to recommend a winner before the planned sample. Calculations run alone; the human sets the target lift and approves completion.
- Evidence (5 entries):
  - [first-hand; PostHog; 2026-07] https://github.com/PostHog/posthog/issues/72503 - An outside reporter: the Bayesian engine flags a variant significant while its 95% credible interval contains zero, and the chart colours it as a winner; open.
  - [second-hand; PostHog; 2024-08] https://github.com/PostHog/posthog/issues/24371 - A user would rate the product 10 if statistical pre-calculations were included; the existing calculator needs more parameters; a ticket added 2026-04; open.
  - [second-hand; PostHog; 2026-04] https://github.com/PostHog/posthog/issues/55439 - 'Sequential testing': customers want to look early and decide without inflating false positives; open.
  - [second-hand; PostHog; 2024-12] https://github.com/PostHog/posthog/issues/26815 - The sample-size dialog showed a recommended 0 persons and 0 days on a draft experiment; fixed.
  - [second-hand; PostHog; 2023-08] https://posthog.com/newsletter/what-we%27ve-learned-about-ab-testing - PostHog's guidance for startups: early-stage products may lack the traffic to reach significance, most tests fail (a YC startup running 10+ tests a week saw 80% fail), and stopping at the first promising result is the common error.

### S7-22 - No planned sample size or stopping rule for an experiment
- Problem: Experiments are started without an estimate of how long they need, and stopped at a fixed date or when someone feels ready. Someone has to check by hand whether enough data has arrived and chase the stop.
- Who: Teams running experiments on GrowthBook, per a GrowthBook staff issue | Frequency: per experiment | Small-team relevance: medium - low traffic makes the estimate more important and more discouraging
- Today: Check results daily; stop on a calendar date.
- Rated weak: A vendor-staff issue and vendor features; earlier rounds hold first-hand accounts of peeking and early stopping.
- Flagsmith (missing): Results are held until each variant has minimum data (from the brief); no planned duration or readiness-based stop.
- Competitors: PostHog estimate tools; GrowthBook design workflow; GrowthBook readiness-based stopping is requested, not shipped.
- Agent (yes): At setup the agent estimates the needed sample from recent traffic and records it. On a schedule it compares progress with the plan and proposes a stop; a person approves completion.
- Evidence (3 entries):
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7656 - GrowthBook staff: scheduled stops ignore readiness, so teams check sample sufficiency by hand and chase stops; asks for stop-when-ready up to a maximum runtime. Open, 0 comments.
  - [second-hand; PostHog; 2026-11] https://posthog.com/docs/experiments/surfaces/mcp - PostHog's MCP can estimate sample size and running time before an experiment exists.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills - `experiment-design` covers sample size as part of a launchable spec.

## F3. Nobody watches a running experiment

Once launched, an experiment is left alone. One collecting no data, sending traffic to a clear loser, or ready to stop is noticed only when someone remembers to look.

### S4-33 - Nobody watches a running experiment
- Problem: Once an experiment is live nothing monitors it. A variant can be harming a primary or guardrail metric and no one knows until someone opens the page; to stop it a person must be paged, possibly overnight, to pause it by hand. At the other end, experiments run on long past their useful life because nobody is prompted to end them.
- Who: Teams shipping many experiments with a lean on-call rotation, including ones using AI-generated experiment code (relayed by PostHog staff from customer research) | Frequency: per experiment | Small-team relevance: high - a small team has nobody whose job is to look at running tests
- Today: Open each experiment daily; build a separate alert on the metric; rely on someone remembering.
- Rated moderate: Four vendor-filed issues in 2026 that cite customer research, plus a shipped scout; no user votes. Extends the already-evidenced experiment theme with the monitoring and overrun angle.
- Flagsmith (partial): Flagsmith shows guardrail directions and a sample-ratio warning on the results page but sends no alert, computes results only on request, and exposes pause only through the REST API, not MCP (shortlist).
- Competitors: PostHog: an experiments scout and planned metric alerts that can pause. Statsig and GrowthBook have guardrail alerts and safe rollouts (earlier rounds).
- Agent (yes): Shortlist idea 1, steps 4 and 5: on a schedule the agent refreshes results, checks health and guardrails, and posts only when something needs a decision, proposing a pause for approval. Add an overrun check: a running experiment past its planned duration or sample gets a 'decide or extend' prompt.
- Evidence (5 entries):
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/101995 - Customer research asked directly for a way to shut an experiment down when a metric moves too much; nothing watches a running experiment's metrics today; open.
  - [second-hand; PostHog; 2026-04] https://github.com/PostHog/posthog/issues/55438 - 'Circuit breakers': no way to halt an experiment automatically when a business-critical metric degrades; a human has to be paged, potentially overnight; described as a dealbreaker for teams with lean on-call or agentic workflows; open.
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/67202 - Experiment metrics compute direction and significance 'but nothing watches them'; asks for guardrail alerts and detection of changes in metrics outside the experiment; open.
  - [second-hand; PostHog; 2026] https://github.com/PostHog/posthog.com/blob/master/contents/docs/self-driving/scout-examples.mdx - PostHog's experiments scout looks for validity threats such as sample ratio mismatch and 'zombie experiments running past their useful life'.
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/67206 - 'Orgs grow fast and fall behind on experiment hygiene; large numbers of experiments go unorganized'; open.

### S3-06 - An experiment that collects no data goes unnoticed, or alarms falsely
- Problem: An engineer launches a test and the results stay empty: the tracking call never reaches the warehouse, a query silently returns zero rows, or a data source times out. Nobody is told for days. When a 'no data' alert does exist it fires on the first refresh, before data could have arrived, so people learn to ignore it.
- Who: Engineers and analysts running tests; includes a first-time evaluator. Team size not stated. | Frequency: per experiment | Small-team relevance: high - the first-time evaluator in #2168 is the small-team case; adds new evidence to already-known problem 6
- Today: Opening the results page by hand; reading generated SQL; asking support.
- Rated strong: Two direct user reports, three staff-relayed requests and the vendor's own troubleshooting page describe the same failure.
- Flagsmith (partial): The Exposures panel shows enrolment over time, but nothing alerts; the SDK drops bad events silently and the managed warehouse can sit pending for hours (research/01, research/ideas/1). No notifications are mentioned on the run or analyse pages (checked), and results are computed only on a manual refresh.
- Competitors: GrowthBook: Health tab, an experiment.warning webhook/Slack event with a no-data type (2026), an experiment-analyze agent skill that runs six data-quality checks first.
- Agent (yes): After launch the agent polls exposures and results on its own, distinguishes 'too early' from 'nothing is arriving', and when nothing arrives works through the known causes (events enabled, identity set, event name present in the warehouse event list, flush). It reports the likely cause; a person approves any pause.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6476 - Open, user-filed: BigQuery jobs for single-region datasets return 0 rows with status succeeded, so experiments 'silently show no data' although exposures exist. 0 thumbs-up, 0 comments.
  - [first-hand; GrowthBook; 2024-02] https://github.com/growthbook/growthbook/issues/2168 - User evaluating GrowthBook created a flag and started an experiment, saw no metric results, and did not know whether a data source was required. Closed after 2 days, 0 comments.
  - [second-hand; GrowthBook; 2024-11] https://github.com/growthbook/growthbook/issues/3353 - Open; filed by GrowthBook support staff relaying a customer: wants a Slack notice when an experiment has run for 24 hours with no data. A 2026-09 triage note says a no-data warning event has since been added.
  - [second-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/issues/6575 - Open, staff-filed: the no-data Slack warning fires on the first scheduled update after start and is 'usually a false alarm'; asks for a grace period. 0 comments.
  - [second-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook/issues/5924 - Open; filed by GrowthBook support staff relaying a customer: a customer hit Trino timeouts on experiment queries and was not alerted. 0 comments.
  - [second-hand; GrowthBook; unknown] https://docs.growthbook.io/kb/experiments/troubleshooting-experiments - GrowthBook's troubleshooting page lists four causes of no or little traffic (tracking callback, missing hash attribute, segment or activation filters, assignment query), each checked by hand.

### S3-04 - Stopping at the right moment needs someone to keep checking
- Problem: Once a test is live, someone has to keep opening the results to see whether it has enough data, then remember to stop it. A fixed scheduled end date stops it regardless of whether the sample is sufficient, and no schedule at all means tests run on forgotten.
- Who: Experiment owners; sources are staff-relayed GrowthBook customers and GrowthBook's own data scientists. Team size not stated. | Frequency: per experiment | Small-team relevance: high - a small team has nobody whose job is to watch running tests; not stated in the sources
- Today: Calendar reminders, daily manual checks, a fixed end date.
- Rated moderate: Three recent issues, all vendor-filed on behalf of customers; no direct user post found.
- Flagsmith (missing): No stopping rule, schedule or auto-stop; guidance is to keep collecting while inconclusive (research/ideas/1). Checked this round: results only update when someone clicks Refresh (at most once every 5 minutes), and ending is a manual End Experiment button (analyse-an-experiment page).
- Competitors: GrowthBook has a schedule API for experiment start and end, an Experiment Decision Framework with ship/rollback recommendations and scheduled auto-ship; readiness-based stopping is requested, not shipped.
- Agent (yes): On a schedule the agent refreshes results and evaluates the stop rule agreed at launch (minimum days, planned sample, guardrails healthy). It does this on its own and stays silent until the rule is met or the maximum runtime passes, then proposes completion; a person approves the irreversible complete call.
- Evidence (3 entries):
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7656 - Open, filed by GrowthBook support staff relaying a customer: scheduled actions run at a fixed time without waiting for readiness, so teams 'manually check sample sufficiency and chase experiment stops'; asks for stop-when-ready with a maximum runtime. 0 comme…
  - [second-hand; GrowthBook; 2025-09] https://github.com/growthbook/growthbook/issues/4542 - Open: schedule an end date; follow-up asks for 'stop after X days' and 'stop after X sample size' at creation; a maintainer notes the optional-stopping risk and says power and runtime should be coupled. 1 thumbs-up, 4 comments.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7655 - Open, staff-filed: the decision framework and scheduled auto-ship skip experiments that have only guardrail metrics. 0 comments.

### S4-31 - Traffic keeps going to a losing variant until someone acts
- Problem: In a fixed-split test half the users keep getting the worse variant for the whole run. Users ask for the split to shift toward the better variant as evidence accumulates, and say the lack of it is a gap against costlier tools.
- Who: Growth and product teams; an outside commenter comparing vendors | Frequency: per experiment | Small-team relevance: medium - attractive to low-traffic teams, although bandits need traffic too
- Today: Check results and change the split by hand; end the test early.
- Rated moderate: One issue, but it is the top-voted experiments request and has been open two years.
- Flagsmith (unknown): Not checked whether Flagsmith Experimentation offers bandits; none mentioned in research/ideas/1.
- Competitors: Statsig, Optimizely and GrowthBook offer bandits (not re-checked in this slice). PostHog: none.
- Agent (maybe): An agent could read results on a schedule and propose a new variant weighting with its reasoning, applying it after approval. Changing weights mid-run invalidates a fixed-horizon test, so this needs a proper bandit method behind it to be honest.
- Evidence (1 entries):
  - [first-hand; PostHog; 2024-10] https://github.com/PostHog/posthog/issues/25727 - 'Multi-armed bandit experiments': 29 thumbs-up (the most-upvoted experiments issue), 9 comments, open since 2024-10; a commenter calls it a big gap against alternatives; a support ticket was added 2026-09.

### S7-26 - Nobody watches running experiments or notices abandoned ones
- Problem: Once an experiment is running, validity problems such as a skewed split, an exposure stall or a mid-run flag edit go unseen until someone opens the results. Experiments also keep running long after they have an answer, and ended ones leave flags serving several variants.
- Who: Teams running several experiments; evidenced in this slice through vendor features | Frequency: continuous | Small-team relevance: low - small teams run few experiments at once
- Today: Open each experiment and look; nothing.
- Rated weak: One shipped vendor agent and one roadmap item; earlier rounds hold first-hand accounts of unnoticed skew.
- Flagsmith (missing): Results are computed only when requested (from earlier notes), so nothing runs in the background.
- Competitors: PostHog Signals scout for experiments; GrowthBook plans it.
- Agent (yes): A scheduled job refreshes each running experiment, compares the split and event flow with the configuration, and messages the owner on a contradiction. It proposes a pause; a person decides.
- Evidence (2 entries):
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/signals-scout-experiments/SKILL.md - A background scout that watches running experiments for sample ratio mismatch, contamination, exposure stalls, mid-run flag edits and lifecycle drift, and files reports.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/7092 - GrowthBook lists proactive health monitoring and smarter notifications as planned work.

## F4. Diagnosing an uneven split or polluted exposure count is detective work

When the tool warns that the traffic split is off or users were exposed to several variants, finding the cause means slicing data by hand.

### S3-07 - Diagnosing a split or multiple-exposure warning is manual detective work
- Problem: The tool warns that traffic is not splitting as configured or that users appear in several variants, and offers a list of possible causes. The engineer then has to compare assignment and tracking code paths, identifiers, cookies and redirects by hand, often by running the generated SQL in the warehouse.
- Who: Engineers and analysts; several community threads are from teams running their first test. Team size not stated. | Frequency: per experiment | Small-team relevance: medium - thread titles suggest first-time experimenters hit this, but those threads are unverified; adds new evidence t…
- Today: Reading vendor troubleshooting docs, asking in the community Slack, building a controlled reproduction.
- Rated moderate: One verified hands-on investigation and the vendor's own checklist; the many first-hand community threads could not be opened.
- Flagsmith (partial): Flagsmith shows an SRM warning and excludes users seen in two variants, and lists four generic causes; no root-cause help and no breakdown by browser, country or device (research/ideas/1).
- Competitors: GrowthBook: Health tab with traffic and activation breakdowns, exposure debugger, DevTools extension, a data-quality step in its agent skill. No vendor in this slice automates the diagnosis.
- Agent (yes): When the warning fires the agent gathers what it can on its own (configured split against observed, exposure curve, recent config changes, where in the code the flag is read and the event is sent) and ranks the usual causes with evidence for each. A person confirms the cause and approves a pause or restart.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6386 - A contributor built a controlled reproduction to learn why a redirect experiment tripped the SRM check (observed about 10.9/46.7/42.4 against a 10/45/45 design, with roughly 36% more units than Mixpanel counted). Closed after a week, 0 comments.
  - [first-hand; GrowthBook; 2023-04] https://github.com/growthbook/growthbook/issues/1205 - User-filed request for a pre-exposure check to tell real effects from biased populations; closed 'Done' in September 2026. 2 comments.
  - [first-hand, UNVERIFIED; GrowthBook; unknown] https://linen.growthbook.io/t/26727346/we-re-at-a-loss-facing-multiple-exposure-warning-no-srm-acro - Community Slack archive thread whose title says the team is 'at a loss' over a multiple-exposure warning. Seen in search results only; the site returned 403/429.
  - [first-hand, UNVERIFIED; GrowthBook; unknown] https://linen.growthbook.io/t/16149773/i-am-running-my-first-test-in-production-and-am-starting-to- - Community Slack archive thread from someone running their first production test, returned by a search for SRM and multiple-exposure problems. Seen in search results only.
  - [first-hand, UNVERIFIED; GrowthBook; unknown] https://linen.growthbook.io/t/16065095/hi-i-have-a-sample-ratio-mismatch-i-m-having-trouble-making- - Community Slack archive thread from a user having trouble making sense of a sample ratio mismatch. Seen in search results only.
  - [second-hand; GrowthBook; unknown] https://docs.growthbook.io/kb/experiments/troubleshooting-experiments - Vendor troubleshooting page lists five causes of SRM and two of multiple exposures, with manual steps that include running the generated SQL in your warehouse.

### S4-34 - Finding the cause of an uneven or polluted exposure count
- Problem: When the split looks wrong or a bias warning appears, the product does not say why. Typical causes are a rollout percentage changed mid-run, one SDK or platform not sending exposures, users counted who never reached the changed screen, and disabled-flag or pre-load values counted as a variant. Each has to be found with hand-written queries.
- Who: Engineers and analysts running experiments; support-relayed customer cases; forum posters | Frequency: per experiment | Small-team relevance: high - a small team has no analyst to write the diagnostic queries
- Today: Write SQL against the exposure events; switch exposure criteria and see if the warning goes away; open a support ticket.
- Rated moderate: Three vendor issues tied to tickets plus the vendor's own summary of its support load; already an evidenced theme, this adds named causes.
- Flagsmith (partial): Flagsmith warns on sample ratio mismatch but leaves the cause to the user; there is no raw event read and no breakdown by dimension (shortlist, ideas/1).
- Competitors: PostHog: a troubleshooting checklist, 'diagnosing-experiment-health' and 'debugging-experiments' agent skills, and a scout. Statsig and Eppo have health checks.
- Agent (yes): Shortlist idea 1. New detail from this slice for the check list: detect a split change during the run and re-compute the expected ratio per phase; compare exposure counts per SDK or platform; flag exposure recorded before the user reaches the changed surface. All autonomous and read-only.
- Evidence (6 entries):
  - [first-hand, UNVERIFIED; PostHog; 2025-08] https://posthog.com/questions/problems-with-feature-flag-exposing-users-who-don-t-encounter-a-b-test-experience - Forum thread about users being exposed who never encounter the tested experience; 5 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; unknown] https://posthog.com/questions/issue-with-a-b-testing-1 - A forum thread among the A/B testing results reports everyone seeing variant A despite a 50/50 split; which thread it belongs to is uncertain. (Seen only as a web-search result summary; page not opened.)
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/92754 - No way to diagnose why two exposure criteria disagree; exposures cannot be broken down by source, so a skew from one SDK looks the same as an even one; a support ticket attached; open.
  - [second-hand; PostHog; 2025-12] https://github.com/PostHog/posthog/issues/43804 - Starting at 100% control to verify a deploy and then moving to 50/50 produces a false sample-ratio warning and a false multiple-exposure warning, because all history is compared with the current split; open.
  - [second-hand; PostHog; 2025-07] https://github.com/PostHog/posthog/issues/35750 - Insights built from experiments include false flag values from disabled flags, pre-load states and non-matching users; open.
  - [second-hand; PostHog; 2026] https://github.com/PostHog/posthog/blob/master/products/experiments/skills/debugging-experiments/SKILL.md - PostHog's support skill states that most experiment-results tickets are configuration or exposure-collection problems, not statistics bugs.

### S7-25 - Diagnosing a broken experiment is manual detective work
- Problem: When exposures are zero, uneven or do not match the team's own queries, the cause is usually in configuration or event collection, not statistics. Finding which takes someone who knows the SDK, the identity model and the flag's history.
- Who: Customers filing experiment support tickets with PostHog | Frequency: per experiment | Small-team relevance: high - small teams have no analyst to debug a split
- Today: Read a troubleshooting page; open a support ticket.
- Rated moderate: PostHog wrote its skill as a playbook for recurring support tickets, which implies volume; no first-hand ticket seen. Adds to a problem earlier rounds already listed.
- Flagsmith (partial): Dashboard sample-ratio warning and a troubleshooting list. No tool that names the cause.
- Competitors: PostHog diagnostic skills; GrowthBook's analyze workflow checks sample ratio.
- Agent (yes): Read the experiment, exposures and flag history, test each known cause against the data, and report the most likely one with the fix. Read-only until a fix is proposed.
- Evidence (3 entries):
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/debugging-experiments/SKILL.md - PostHog's support skill states that most experiment-results tickets are config or exposure-collection problems, not statistics bugs, and lists the common complaints.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/diagnosing-experiment-health/SKILL.md - A diagnostic skill covering zero exposures, sample ratio mismatch, users in several variants, identity faults and mid-run edits.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent - Flagsmith documents three causes of missing exposures and two of missing conversions as a list for the user to work through.

## F5. Changing or restarting a running experiment loses data or biases it

Editing variants, weights or targeting mid-run can quietly invalidate results, and there is no record of what changed. Starting again cleanly after a broken setup, or re-running a past experiment, means rebuilding it by hand.

### S1-23 - Changing a flag mid-experiment can quietly invalidate the results
- Problem: While an experiment is running, someone can still add a variant or change the allocation weights through the API, and other overrides on the same flag may sit ahead of or behind the experiment's own in priority. Any of these skews who sees which variant, and nothing on the results page records that the set-up changed part-way through.
- Who: Teams running experiments on multivariate flags that are also edited for other reasons; raised by Flagsmith engineers and one outside commenter. | Frequency: per experiment | Small-team relevance: medium - a small team is more likely to edit the same flag for an unrelated reason during a test, and less likely to ha…
- Today: Agree informally not to touch the flag; restart the experiment after a change; none if nobody notices.
- Rated moderate: Four staff-written issues from the months since launch; no customer has complained yet because the product is in beta.
- Flagsmith (partial): The dashboard blocks variant edits on flags in a running experiment (since Jun 2026) and one experiment per flag is enforced. The API does not enforce it, weights are not locked, and results carry no record of mid-run configuration changes.
- Competitors: General knowledge, not verified in this pass: GrowthBook makes mid-experiment changes explicit by starting a new phase and warning about re-randomisation; Statsig locks the core set-up once an experiment starts.
- Agent (yes): The agent snapshots the flag's configuration when an experiment starts and, while it runs, compares every new version of the flag and its overrides with the snapshot. It flags any change that alters assignment and attaches the note to the readout, on its own; a human decides whether to pause, restart or accept.
- Evidence (4 entries):
  - [second-hand; Flagsmith; 2026-10] https://github.com/Flagsmith/flagsmith/issues/8766 - Staff: only the dashboard blocks option edits; the API still accepts new variants on a flag in a live experiment. An outside commenter adds that weight changes mid-run confound the comparison and should be locked too. Open, 1 comment.
  - [second-hand; Flagsmith; 2026-10] https://github.com/Flagsmith/flagsmith/issues/8656 - Staff comment: overrides managed by experimentation and gradual rollouts are added at the end of the priority chain, which might bias A/B tests; default priorities are undecided. Open, 2 comments.
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7913 - Staff bug: editing variant weights under v2 versioning re-bucketed every identity because the hash salt changed. Closed as fixed Jul 2026.
  - [second-hand; Flagsmith; 2026-09] https://github.com/Flagsmith/flagsmith/issues/8597 - The API accepts a variant split on an identity override although an identity is only ever served one variant. Open.

### S3-12 - Changing a running experiment means losing data or biasing it
- Problem: Mid-test, a team wants to drop a losing arm, move a little traffic, or add a new variant. The tool either forces a new phase that re-randomises everyone, or makes the change possible only through an advanced path with bias warnings. People are unsure which route is safe and often duplicate the whole experiment instead.
- Who: Experiment owners, including a self-described beginner and teams running long multi-arm tests. Team size not stated. | Frequency: per experiment | Small-team relevance: medium - the beginner in #711 is a small-team profile; the multi-arm cases are larger programmes
- Today: Start a new phase and discard earlier data; duplicate the experiment; ask maintainers.
- Rated strong: Three direct users over four years ask the same question, and the vendor has it on the roadmap.
- Flagsmith (partial): The flag is locked while an experiment runs; only the rollout percentage can be edited, with a warning that it 'can affect the statistical validity' (run-an-experiment page, checked). One active experiment per flag; changing variants mid-run is not described.
- Competitors: GrowthBook: phases with optional re-randomisation, a 'Make Changes' flow with warnings, sticky bucketing. No vendor in this slice offers a guided safe path.
- Agent (maybe): The agent explains what each option does to the data and scripts the safe one: complete the current experiment with a recorded reason, create a follow-up with the new variants and the same metric, and start it. It prepares everything on its own; a person approves both the completion and the new start.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/issues/6730 - User-filed: moving 1% of traffic between two variants reshuffles users in all variants, 'causing difficult in analytics'. Closed; maintainer says keeping the phase is deliberately hard because it biases results. 3 comments.
  - [first-hand; GrowthBook; 2026-02] https://github.com/growthbook/growthbook/issues/5257 - Open, user-filed: wants to add, remove or modify variants at a new phase without duplicating, because duplication loses flag links and needs manual re-linking. 2 comments.
  - [first-hand; GrowthBook; 2022-11] https://github.com/growthbook/growthbook/issues/711 - User new to A/B testing asks the recommended way to test a second variant after the first lost: new flag, new phase or edit in place. Closed with two maintainer answers.
  - [second-hand; GrowthBook; 2025-12] https://github.com/growthbook/growthbook/issues/4918 - Open; filed by GrowthBook support staff relaying a customer: a 4-arm test at 8% traffic where the owner wants to kill two arms without re-randomising. 4 comments; a maintainer says it is on the roadmap.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6821 - Staff 'Ideas' thread lists changing variations on a long-running experiment without re-randomisation among the candidate next changes. 2 upvotes, 3 comments.

### S4-35 - Starting an experiment again cleanly after a broken setup
- Problem: When an experiment was launched with a bug, wrong exposure or wrong metric, the team wants a clean rerun. Resetting only moves the start date: users keep their old variant and old exposure events still count toward the flag's numbers. A truly fresh run needs a new flag key, which means a code change and a deploy, plus a hand-built cohort to exclude people already exposed.
- Who: Teams whose first launch of a test was wrong; relayed by PostHog staff from support cases | Frequency: per experiment | Small-team relevance: high - small teams skip pre-launch checks, so a bad first launch is common
- Today: Reset the analysis window; duplicate the experiment with a new flag key and redeploy; export exposed users to a static cohort and exclude it; filter by timestamp in queries.
- Rated moderate: Four vendor-filed issues from support cases describing the same manual sequence; no votes.
- Flagsmith (unknown): Not checked. In Flagsmith a completed experiment is terminal and results only count events after start (shortlist), so a rerun presumably means a new experiment; whether the same flag can be reused cleanly was not tested.
- Competitors: PostHog: reset, duplicate, and pause/resume; fresh randomisation on the same flag is only a request. GrowthBook has experiment phases with re-randomisation (not re-checked).
- Agent (yes): The agent archives the bad run with a note, creates the replacement experiment, works out whether a new flag key or salt is needed for fresh assignment, drafts any code change as a PR, and excludes previously exposed identities. A human approves the restart.
- Evidence (4 entries):
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/106343 - 'Rerun an experiment with fresh randomization on the same flag': lists why reset, duplicate and cohort exclusion each fall short; open.
  - [second-hand; PostHog; 2026-08] https://github.com/PostHog/posthog/issues/82134 - No way to reset a flag's exposure after a broken setup is fixed; exposure numbers are computed over all history; open.
  - [second-hand; PostHog; 2025-11] https://github.com/PostHog/posthog/issues/42004 - Users cannot find the reset option where they look for it; open.
  - [second-hand; PostHog; 2025-03] https://github.com/PostHog/posthog/issues/29667 - A user re-ran an experiment and the new results overwrote the old; asks for results by date range as a form of versioning; open.

### S3-13 - Re-running or cloning an experiment means rebuilding it by hand
- Problem: A team wants to run a follow-up test with the same flag, targeting and metrics. Duplicating copies only part of the setup, so linked flags, targeting conditions and template settings are re-entered manually each time.
- Who: Experiment owners running iterative tests. Team size not stated. | Frequency: per experiment | Small-team relevance: high - iterating on one flag with follow-up tests is how small teams experiment; not stated in the sources
- Today: Duplicate, then re-link flags and re-enter targeting by hand; keep a checklist of what gets lost.
- Rated moderate: One clear first-hand complaint with 3 thumbs-up, echoed by a second user; the rest are template requests.
- Flagsmith (missing): No duplicate, clone or template is mentioned on the create-an-experiment page (checked this round).
- Competitors: GrowthBook has experiment templates and a partial duplicate. Its launch agent skill can pick a template.
- Agent (yes): Given a finished experiment, the agent reads its configuration through the API and prepares the follow-up: new variant on the flag, same metric and split, new hypothesis drafted from the last result. It prepares on its own; a person approves before anything is created or started.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2024-07] https://github.com/growthbook/growthbook/issues/2715 - Open, user-filed: duplicating an experiment drops flags and attribute targeting; the user calls redoing it by hand very time-consuming. 3 thumbs-up, 5 comments; a 2025 comment says targeting now copies but flags still do not.
  - [first-hand; GrowthBook; 2026-02] https://github.com/growthbook/growthbook/issues/5257 - User notes duplication does not link the experiment to its flags and needs manual re-linking. 2 comments.
  - [second-hand; GrowthBook; 2025-04] https://github.com/growthbook/growthbook/issues/3916 - Open; filed by GrowthBook support staff relaying a customer: templates only work in the 'create new' flow, not when importing an experiment. 2 thumbs-up, 1 comment.
  - [second-hand; GrowthBook; 2024-11] https://github.com/growthbook/growthbook/issues/3259 - Request to make the experiment template editable; closed. 2 thumbs-up, 1 comment (title and counts only).

### S4-40 - No record of what changed during an experiment
- Problem: Over a long experiment people edit metrics, exposure rules and splits. Later nobody can say what changed, when, who did it or how the results looked beforehand; edits were attributed to the experiment's creator, a rerun overwrites earlier results, and an experiment with results can be deleted in one click.
- Who: A paying customer (relayed by a customer success manager); teams running long experiments | Frequency: per experiment | Small-team relevance: medium - with two people nobody forgets who changed what, with eight they do
- Today: Screenshot results before each change; keep notes and annotations by hand.
- Rated moderate: Four issues across three years, one from a named paying-customer request; no votes.
- Flagsmith (unknown): Not checked whether experiment edits appear in Flagsmith's audit log; audit history is effectively unavailable on Free (brief).
- Competitors: PostHog: an experiment activity log and MCP tool, and a timeseries results tool; the snapshot timeline is a request. Eppo and Statsig keep experiment change logs (not re-checked).
- Agent (yes): The agent snapshots each running experiment's configuration and results on a schedule into the repo or a notes store, diffs consecutive snapshots, and writes a dated timeline. Fully autonomous and read-only; it gives Free-plan teams the history the product does not keep.
- Evidence (4 entries):
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/136708 - Request from a paying customer for a per-experiment timeline of changes with user, time, optional reason and a snapshot of the metrics; today's workaround is manual notes and screenshots; open.
  - [second-hand; PostHog; 2023-11] https://github.com/PostHog/posthog/issues/18499 - Wants activity history for experiments and for it to be harder to delete an experiment with results; open since 2023-11.
  - [second-hand; PostHog; 2025-09] https://github.com/PostHog/posthog/issues/38100 - Bug from a user report: every experiment history entry is attributed to the user who created the experiment; closed.
  - [second-hand; PostHog; 2025-03] https://github.com/PostHog/posthog/issues/29667 - Re-running overwrote previous results; asks for results by date range; open.

## F6. Turning results into a decision and a record is manual

A results page has to be read by someone without statistics training, turned into ship, iterate or stop, and written up. Significance is misread or called early, the decision record is skipped, and ending the experiment has side effects on live users that are not obvious.

### S6-13 - Turning a results page into a decision without an analyst
- Problem: On a team with no statistician, whoever ran the test reads the results page. They call small gaps 'directional' wins, stop at the first significant reading, or keep slicing until something wins. Tools hide the statistics, so the mistakes are invisible.
- Who: Engineers and product managers who run experiments without a data scientist; one speaker built and maintains a small open-source A/B tool | Frequency: per experiment | Small-team relevance: medium - small teams have no analyst, but many avoid formal tests altogether
- Today: Trust the tool's winner label, use an outside calculator, or adopt strict house rules such as a fixed sample size and no early stop.
- Rated moderate: Four first-hand accounts, but only one is clearly from a small team; this overlaps the already-evidenced close-out gap and research/08 pain 1.
- Flagsmith (partial): Flagsmith shows Winning and Losing labels at 95% and 5% and a rollout banner, but no written readout and no stopping rule (research/00).
- Competitors: Statsig and GrowthBook generate result summaries (research/04; not re-checked here).
- Agent (yes): Covered by the shortlisted close-out idea: the agent writes a plain-language readout with one of a few fixed verdicts, including 'tie', and states the tie-breaker. It never recomputes the statistics, and a human approves completing the experiment.
- Evidence (5 entries):
  - [first-hand; none; 2024-08] https://news.ycombinator.com/item?id=41213036 - Has repeatedly seen non-significant gaps called 'directional' winners and tests shipped at the first significant reading; wants ties acknowledged and settled by stated tie-breakers (Ask HN, 207 points, 55 comments). (HN Algolia API, read twice.)
  - [first-hand; none; 2024-08] https://news.ycombinator.com/item?id=41211123 - Many people get the statistics wrong; small samples cannot be rescued afterwards, so the commenter prefers strict rules against over-reading. (HN Algolia API, read twice.)
  - [first-hand; none; 2021-08] https://news.ycombinator.com/item?id=28092184 - Maintainer of a small open-source A/B tool: the statistical analysis was always the hardest part, so the team pays for a separate analysis toolkit. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-08] https://news.ycombinator.com/item?id=41209103 - Built a user-splitting tool at a large gaming company and a year later found business staff brute-forcing configurations to get the result they wanted. (HN Algolia API, read twice.)
  - [second-hand; none; 2018-03] https://dev.to/manifold/-ab-testing-with-limited-data-at-astartup-1i7b - Startup blog: testing tools hide much of the statistics, which leads to mistakes such as stopping when a 'chance to beat' figure looks good.

### S3-05 - Early or misread significance pushes people to call tests too soon
- Problem: Stakeholders see green and red highlights, 'significant' emails or a winner label a couple of days into a test and want to ship. The team had agreed a runtime to cover weekly cycles, but the tool keeps announcing interim results, and readers over-weight a p-value threshold.
- Who: Analysts and experimentation leads dealing with PMs and executives. Team size not stated. | Frequency: per experiment | Small-team relevance: medium - founders and PMs at small companies peek too, but earlier rounds found small teams often shrug at rigour
- Today: Telling people not to look for the first N days; turning alerts off globally; explaining results one by one.
- Rated moderate: Two direct user requests and two staff-relayed ones, consistent with each other; small reaction counts.
- Flagsmith (partial): Flagsmith withholds results until 50 identities and 5 conversions per variant, then shows Winning/Losing labels and a rollout banner at 95% at any time; the docs say peeking is safe; there is no minimum runtime (research/ideas/1).
- Competitors: GrowthBook: sequential testing, minimum-data thresholds, an AI results summary that can flag premature stopping. Delaying alerts until the planned end date is requested, not shipped.
- Agent (yes): The agent is the reporting layer: it posts status in plain language ('day 3 of 14, too early to read') and withholds a verdict until the planned runtime and sample are reached. It reports on its own; the decision to stop early stays with a person.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2025-10] https://github.com/growthbook/growthbook/issues/4654 - Open, user-filed: their users 'commonly over-index' on p <= 0.05, so they want to switch off green/red colour-coding org-wide. 3 thumbs-up, 0 comments.
  - [first-hand; GrowthBook; 2024-04] https://github.com/growthbook/growthbook/issues/2439 - User wants results hidden until a minimum elapsed time has passed. 1 thumbs-up, 3 comments.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7620 - Open; filed by GrowthBook support staff relaying a customer: repeated significance emails while a test is still running confuse stakeholders even when a planned end date is set; asks to delay them until that date. 1 thumbs-up, 0 comments.
  - [second-hand; GrowthBook; 2025-11] https://github.com/growthbook/growthbook/issues/4786 - Open; filed by GrowthBook support staff relaying a customer: alerts fire for experiments two days old with a few thousand users; the team previously never looked at data in the first five days. 0 comments.

### S3-15 - The decision record at close-out is optional, scattered or skipped
- Problem: When an experiment is stopped, the reason and the learning are meant to be written down. The reason field is optional and hard to find later, custom fields are not shown in the stop flow so they are forgotten, the available outcome labels do not fit ('needs analysis', 'neutral'), and scheduled stops write a canned note. Months later nobody can say why a test ended the way it did.
- Who: PMs, analysts and experimentation leads. Sources include two direct users and several staff-relayed enterprise requests. | Frequency: per experiment | Small-team relevance: medium - a small team loses the knowledge when the one person who ran the test moves on; not stated in the sources
- Today: A separate doc or wiki page; custom hooks on self-hosted GrowthBook to force a reason; asking whoever ran the test.
- Rated strong: Six threads over two years, two from direct users, all about the same step.
- Flagsmith (missing): A hypothesis field exists at creation (create-an-experiment page, checked). No readout, notes or reason at completion is documented: the analyse page (checked) describes only an End Experiment button, after which results are frozen and the flag unlocks (see also research/ideas/1).
- Competitors: GrowthBook: stop dialog with conclusion and analysis text, AI results summary, custom fields, 'Saved Learnings' (v5.1). FeatBit 6.0 lists 'recording experiment decisions and learnings'.
- Agent (yes): At close-out the agent drafts the record on its own from the hypothesis, the plan and the final results: what was tested, what happened, what was decided and why, with the numbers frozen. A person edits and signs it before the agent calls complete, and the record is stored somewhere durable (PR, issue or doc).
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2026-10] https://github.com/growthbook/growthbook/issues/7503 - Open, user-filed: custom fields are not shown when stopping an experiment, which 'often leads to forgotten and missing information'. 1 comment.
  - [first-hand; GrowthBook; 2024-12] https://github.com/growthbook/growthbook/issues/3382 - Open, user-filed: analysts need a day after stopping to form a recommendation and do not know which conclusion to pick; asks for an 'In Evaluation' option. 1 thumbs-up, 4 comments.
  - [second-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/issues/6529 - Open, staff-filed: org setting to make the stop reason required, for documentation and governance; today only possible through a custom hook on self-hosted. 3 comments.
  - [second-hand; GrowthBook; 2025-02] https://github.com/growthbook/growthbook/issues/3690 - Open, support-staff-filed: the stop reason is only visible under Edit Phases, so it is effectively never seen. 0 comments.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7557 - Open, staff-filed: experiments stopped on schedule get a fixed note; a PM must open the stop dialog by hand to get the AI results summary. 0 comments.
  - [second-hand; GrowthBook; 2025-07] https://github.com/growthbook/growthbook/issues/4265 - Open; filed by GrowthBook support staff relaying a customer (large enterprise): 'Inconclusive' is confusing for well-powered tests with balanced results; asks for a 'Neutral' status. 5 comments.

### S7-28 - Experiment readouts are written by hand
- Problem: When an experiment ends, someone has to turn the results page into a short account of what was tested, what happened and what to do. If the experiment stops by schedule nobody writes it at all.
- Who: Product managers using GrowthBook, per a GrowthBook staff issue | Frequency: per experiment | Small-team relevance: medium - fewer experiments, but nobody whose job is the write-up
- Today: Write it in a document or chat message; leave a fixed auto-generated note.
- Rated weak: Three vendors ship it; no first-hand user request in this slice.
- Flagsmith (missing): Winning and losing labels and a rollout recommendation banner (from earlier notes). No written summary.
- Competitors: GrowthBook, Statsig and PostHog generate a summary in the product.
- Agent (yes): At close-out the agent drafts a readout from the results, with health caveats and the decision options. A person edits it and approves the completion.
- Evidence (4 entries):
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7557 - GrowthBook staff: the AI summary only runs from the stop dialog, so after a scheduled stop a PM must open the experiment to get one. Open, 0 comments.
  - [second-hand; GrowthBook; 2026-11] https://docs.growthbook.io/integrations/ai - GrowthBook generates a results summary when an experiment is stopped (OpenAI; Enterprise on self-hosted).
  - [second-hand; Statsig; 2026-01] https://statsig.com/blog/statsig-ai-features - Statsig's AI experiment summaries cover purpose, a ship recommendation and key metric observations, exportable as PDF.
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/67207 - PostHog staff note that PostHog AI summarises a single experiment well. Open.

### S4-05 - Ending an experiment has unclear side effects on live users
- Problem: Stopping an experiment does not stop the flag: users keep getting variants until someone also disables or rewrites the flag. Shipping the winner adds a catch-all 100% condition that silently overrides existing targeting (for example 'new users only'), so a test scoped to a segment becomes a release to everyone.
- Who: Product engineers and marketers ending experiments; not stated | Frequency: per experiment | Small-team relevance: high - the person ending a test at a small company is often not the engineer who wired the flag
- Today: Remember to edit the flag by hand after ending; read the lifecycle docs.
- Rated moderate: Four issues spanning 2022 to 2026 and two support tickets, but all filed by vendor staff with no reactions.
- Flagsmith (partial): `complete` takes a rollout decision (control, variant or disable) and is irreversible; there is no approval step on it and it is not an MCP tool (shortlist).
- Competitors: PostHog: two explicit release modes on ship, and a confirmation requirement written into the MCP tool description.
- Agent (yes): Before completing, the agent states in plain words what each audience will be served afterwards (segment overrides, identity overrides, environment default) and what changes for users outside the test; a human approves the exact outcome, then the agent calls complete and re-reads the flag to confirm.
- Evidence (5 entries):
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog/issues/51111 - PostHog staff document that 'ship winning variant' adds a catch-all condition that overrides scoped audiences, variant overrides and partial rollouts; open.
  - [second-hand; PostHog; 2024-12] https://github.com/PostHog/posthog/issues/26910 - Stopping a no-code experiment does not stop the changes being applied because the flag stays on; raised from a support ticket, a second ticket added 2025-04; open.
  - [second-hand; PostHog; 2022-09] https://github.com/PostHog/posthog/issues/11641 - 'It's unclear a feature flag is still enabled when disabling an experiment'; closed 2022-10.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/106345 - The end-experiment dialog offers two release modes (experiment population or all users) and always starts on the first; teams want to set their own default; open.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/blob/master/products/experiments/mcp/tools.yaml - The MCP tool 'experiment-ship-variant' is marked destructive, says it permanently rewrites the flag and cannot be undone through the API, and requires explicit user confirmation of which release mode is wanted.

## F7. Experiment results and lessons do not reach people outside the tool

Stakeholders see results only when someone reports them by hand. There is no overview of what ran, what won and what was learned, and automation cannot write findings back onto the experiment.

### S3-16 - People outside the tool only see results when someone hand-reports them
- Problem: Executives and colleagues without an account want to know how tests are going. Someone screenshots the results page into a weekly update, or the information simply does not travel.
- Who: Analysts and PMs reporting to executives; one commenter cites their CEO. Team size not stated. | Frequency: weekly | Small-team relevance: high - the CEO-wants-a-summary case is typical of a small company
- Today: Screenshots, manual weekly summaries, a shared screen in the office.
- Rated moderate: Two first-hand voices four and two years old, and the vendor still lists digests as unshipped.
- Flagsmith (missing): None of the four experimentation docs pages opened this round (index, create, run, analyse) mentions a digest, sharing with non-users or notifications. Not checked in the product itself.
- Competitors: GrowthBook: Slack app (beta) with experiment event cards and an @GrowthBook assistant; digests planned; public shareable reports.
- Agent (yes): A scheduled agent reads all running and recently finished experiments and posts one short digest to chat or email. Fully autonomous and read-only; no approval needed except for who receives it.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2022-04] https://github.com/growthbook/growthbook/issues/307 - Open since April 2022, 5 comments: one user says reviewers without accounts need a daily or weekly report; another says their CEO lacks time to browse the platform but wants to stay in touch. A maintainer said in 2026-09 that summaries are coming in the Slack…
  - [first-hand; GrowthBook; 2024-03] https://github.com/growthbook/growthbook/issues/2302 - Open, user-filed: wants an overview of selected or running experiments to show on a monitor near the coffee machine. 1 comment.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/7085 - Slack app beta announcement lists daily/weekly/monthly digests as not yet in the beta. 3 upvotes, 0 comments.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6822 - Staff thread on when GrowthBook should notify people lists a results digest as an open option. 1 upvote.

### S4-41 - Experiment results are hard to share and to add up
- Problem: The result lives on a page that people outside the tool cannot open. Teams want a plain summary they can paste or embed, a view of what a win is worth across all users and not only those exposed, and a way to look across past experiments for patterns. The built-in AI summary sometimes fails to produce anything.
- Who: Product managers reporting to founders and stakeholders; customers building on top of the tool | Frequency: per experiment | Small-team relevance: high - at a small company the readout goes to a founder who never opens the experiment tool
- Today: Screenshot the results page; write the summary by hand; export to a dashboard that loses the statistics.
- Rated moderate: Four issues and a quarterly objective; one carries votes; already evidenced as the missing close-out step.
- Flagsmith (missing): Flagsmith produces labels and a rollout banner but no written readout (shortlist).
- Competitors: PostHog: an AI summary button and planned proactive summaries; a 'conclusion' field on experiments. Statsig and Eppo: shareable reports.
- Agent (yes): Shortlist idea 1's close-out brief. Added from this slice: include the trigger rate and the projected effect across all users, and keep each brief in the repo so later ones can refer to earlier results. The agent writes it alone; a human approves the decision it recommends.
- Evidence (5 entries):
  - [second-hand; PostHog; 2025-07] https://github.com/PostHog/posthog/issues/35468 - Users want to show experiment results to people without access; embedding dashboards loses the statistical analysis; 2 thumbs-up, from a support ticket; open.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/132207 - Results cover only users who reached the exposure point; teams cannot see what a winner would do to the company-level metric; asks for trigger rate and projected impact; open.
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/67207 - Power users want synthesis across experiments (recurring wins and losses in an area); open.
  - [second-hand; PostHog; 2026-02] https://github.com/PostHog/posthog/issues/46757 - The AI summary returns a 'technical issue' message instead of results on some experiments; open.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog.com/blob/master/contents/teams/experiments/objectives.mdx - Q4 2026 objective 'Results reading': summarise results during recomputation and show the summary proactively.

### S8-30 - Experiment status and results do not reach chat or tickets
- Problem: While an experiment runs, the people who care about it have to open the experimentation page to see whether it is healthy or finished. Other vendors push experiment events to Slack or show results on the ticket; Flagsmith's new Experimentation has no notification found.
- Who: Product managers and engineers running experiments; not stated. | Frequency: per experiment | Small-team relevance: medium - small teams run few experiments, so a ping when one needs attention replaces a habit they do not have
- Today: Check the dashboard daily.
- Rated weak: Vendor features and vendor-led questions only; no user complaint found in this slice.
- Flagsmith (missing): No experiment notification found in the integrations docs. Not checked exhaustively against the Experimentation UI.
- Competitors: Statsig shows A/B results on Jira issues; GrowthBook's Slack app subscribes to experiment events.
- Agent (yes): A scheduled job refreshes results through the API and posts a short digest to chat: running time, split health, Flagsmith's own win probability, and whether the minimum-data floors are met. When Flagsmith shows its rollout recommendation, the bot asks the owner whether to complete; completing stays a human decision.
- Evidence (4 entries):
  - [second-hand; Statsig; unknown] https://docs.statsig.com/integrations/introduction - Statsig's Jira integration tracks gate rollout status and A/B test results from Jira issues.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/7085 - GrowthBook's Slack app (beta) lets a channel subscribe to experiment and feature-flag events.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6822 - 1 upvote, opened by GrowthBook staff: asks users whether they want a daily or weekly digest of experiment results, among other options.
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6437 - Open, 3 comments, by GrowthBook staff: experiment webhook payloads lack the decision criteria when the organisation default is used.

### S3-18 - No overview of what experiments ran, won and taught
- Problem: A product lead wants to see how many tests finished, which ones won, by how much, and what the team learned. The list view shows status only, so they export the list and build the overview elsewhere, and past learnings are not reused when planning new tests.
- Who: Heads of product or growth, analysts. Team size not stated. | Frequency: weekly | Small-team relevance: medium - matters once a team has run a dozen tests; not stated in the sources
- Today: Export to CSV or pull from the API and analyse in a spreadsheet or BI tool; a wiki of past tests.
- Rated moderate: Four direct user requests over several years, some since shipped by the vendor.
- Flagsmith (unknown): An experiments list endpoint exists per environment (research/01). No programme view, archive of past experiments or learnings feature is mentioned on the four docs pages opened (including analyse); not checked in the UI.
- Competitors: GrowthBook: experiment timeline, metric-level experiment lists, scaled impact, Saved Learnings with an agent (v5.1), dashboards. FeatBit 6.0: recorded decisions and learnings.
- Agent (yes): The agent keeps a learnings log: after each completion it adds one entry (hypothesis, outcome, effect size, decision) and can answer 'what have we tried on checkout?'. It writes on its own; people correct entries.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2022-10] https://github.com/growthbook/growthbook/issues/607 - Open, user-filed: the management dashboard is so basic they leave the tool to count experiments; wants finished experiments, time filters and project filters. 3 comments.
  - [first-hand; GrowthBook; 2023-03] https://github.com/growthbook/growthbook/issues/1109 - User-filed: export the experiment list (name, project, owner, dates, conclusion) to CSV for analytics. Closed with REST API workarounds.
  - [first-hand; GrowthBook; 2023-04] https://github.com/growthbook/growthbook/issues/1132 - User-filed: a timeline of experiments with hypothesis and decision visible. Closed June 2025 after a timeline view shipped. 1 thumbs-up.
  - [first-hand; GrowthBook; 2023-07] https://github.com/growthbook/growthbook/issues/1485 - User-filed: show a key metric's result in the experiment list so analysts need not click into each one. Closed 2024. 1 thumbs-up, 3 comments.
  - [second-hand; GrowthBook; 2024-08] https://github.com/growthbook/growthbook/issues/2850 - Open; filed by GrowthBook support staff relaying a customer: 'keeping track of experiments that has won' is a challenge; wants to sort by biggest win for idea inspiration. 1 comment.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/releases/tag/v5.1.0 - v5.1 shipped 'Saved Learnings', including an agent that scans past tests to draft them.

### S7-29 - Lessons from past experiments are not captured or searchable
- Problem: Each experiment is designed as if it were the first. Teams cannot ask what has been tried in an area, whether a similar test already ran, or what keeps winning across tests.
- Who: Power users running programmes of experiments on PostHog, per a PostHog staff issue | Frequency: per experiment | Small-team relevance: low - needs a history of experiments to pay off
- Today: Search old documents and chat; ask whoever has been there longest.
- Rated weak: Vendor material and a vendor-staff issue; no first-hand request in this slice.
- Flagsmith (missing): Experiments can be listed and searched by name through MCP. No learnings record.
- Competitors: GrowthBook learnings and similar-experiment detection; Statsig experiment search.
- Agent (yes): After each completion the agent writes a structured learning to a store and checks it before the next design. The person confirms what is recorded.
- Evidence (4 entries):
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/67207 - PostHog staff: power users want synthesis across experiments, such as recurring patterns and what is working in an area. Open, 0 comments.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills - `learnings` records and searches conclusions across experiments; `experiment-brainstorm` proposes ideas from past stopped tests.
  - [second-hand; GrowthBook; 2026-11] https://docs.growthbook.io/integrations/ai - Similar-experiment detection uses embeddings when a new experiment is created.
  - [second-hand; Statsig; 2026-01] https://statsig.com/blog/statsig-ai-features - Natural-language search over the experiment repository, in beta.

### S3-19 - Automation cannot write its findings back onto the experiment
- Problem: A team runs extra analysis in its own pipeline or with an agent and wants the output to appear on the experiment where colleagues look. Comments can only be added through the UI, so the output lives in a separate place.
- Who: Data engineers and teams building workflows around webhooks or agents. One direct user, one enterprise customer via staff. | Frequency: per experiment | Small-team relevance: low - it needs a team that already automates analysis; unknown for small teams
- Today: Paste by hand; link to an external doc.
- Rated moderate: Three separate requests acknowledged by the vendor, one from a direct user; no reactions.
- Flagsmith (unknown): Not checked. No comment or note endpoint for experiments appears in the endpoint list in research/01; a hypothesis field exists.
- Competitors: None shipped in this slice at the time of the issues; GrowthBook has a community PR in progress.
- Agent (yes): This is a design constraint for any Flagsmith agent: decide where its briefs live. With no comment field, the agent can attach a linked GitHub issue or PR to the flag, or keep a record file in the repo, so its output is findable from the flag.
- Evidence (3 entries):
  - [first-hand; GrowthBook; 2025-10] https://github.com/growthbook/growthbook/issues/4687 - Open, user-filed: runs extra processing from a webhook and wants to post graphics into the experiment's comment section through the back end. 2 comments.
  - [second-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6478 - Open; filed by GrowthBook support staff relaying a customer (enterprise): no way to post or manage experiment comments through API or MCP. 3 comments; a community PR was opened for the API half.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6822 - Staff thread notes that comments via REST or MCP have been 'asked three times' (#3799, #4687, #6478).

## F8. Slicing, exporting and re-analysing experiment results

Breaking results down by segment, getting raw data out for independent analysis, or measuring impact after the test has ended means rebuilding the analysis elsewhere.

### S4-37 - Slicing experiment results by segment means rebuilding them elsewhere
- Problem: After a result comes in, the next question is whether it holds for mobile, for paid traffic or for new users. The results page shows one number per variant, so people rebuild the metric in a general analytics view, re-entering the flag filter, dates and metric by hand, and lose the significance figures on the way.
- Who: Product managers and growth leads, including team members unfamiliar with the tool; at least eight support tickets | Frequency: per experiment | Small-team relevance: medium - the question comes up at any size; small samples make the answer unreliable
- Today: Create one metric per segment; rebuild the analysis as a separate insight or SQL query.
- Rated strong: Three open issues with 30 comments between them; the comments I sampled were further customer tickets, plus first-hand comments from outside users.
- Flagsmith (missing): No breakdown by browser, country or device; the results query reads only identifier, event, value, timestamp, environment and feature (research/ideas/1).
- Competitors: PostHog: metric breakdowns shipped with limits. Statsig, Eppo and GrowthBook: dimension breakdowns.
- Agent (yes): With read access to the same warehouse the agent re-computes the experiment's metric per segment from raw events, reports it next to Flagsmith's overall result, and marks every slice as exploratory with its sample size. Read-only and autonomous.
- Evidence (4 entries):
  - [first-hand; PostHog; 2025-10] https://github.com/PostHog/posthog/issues/40180 - Removing the 'Explore as Insight' button made further breakdowns 'a pain', especially for teammates unfamiliar with the tool; 3 thumbs-up, 9 comments including two tickets and two outside users asking for breakdowns and filters; open.
  - [first-hand, UNVERIFIED; PostHog; unknown] https://posthog.com/questions/breakdown-results-by-device-type - Forum question on splitting experiment results by device type; the reply points to a breakdown control on the metric. (Seen only as a web-search result summary; page not opened.)
  - [second-hand; PostHog; 2025-05] https://github.com/PostHog/posthog/issues/32169 - 'Breakdowns in experiment metrics': users create a separate metric per cohort today; 10 comments, mostly further tickets through 2026-01; open.
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog/issues/50821 - Breakdowns read properties from the exposure event, which often lacks them, making breakdowns useless for some experiments; 11 comments of further tickets through 2026-11; open.

### S3-46 - Reading results needs ad hoc cuts the UI does not offer
- Problem: An analyst wants to answer a follow-up question: pool two treatment arms against control, see the effect by country over time, check the variance behind a number. The results page does not offer it, so they recode data in a custom SQL source or recompute in Python.
- Who: Analysts and data scientists. Team size not stated. | Frequency: per experiment | Small-team relevance: low - follow-up analysis needs an analyst; small teams rarely go this deep
- Today: Custom data-source SQL that recodes variants; CSV export plus Python; asking the vendor.
- Rated moderate: Several specific asks, one first-hand with a concrete workaround; low reaction counts.
- Flagsmith (missing): The analyse page (checked) breaks results down by variation only and discusses one metric; the results query reads six fields and no raw-event read exists on the managed warehouse (research/ideas/1).
- Competitors: GrowthBook: dimensions, metric slices, result drilldowns, custom reports, SQL explorer, notebook export.
- Agent (maybe): With a bring-your-own warehouse the agent can run the follow-up query itself and explain it; on Flagsmith's managed warehouse it cannot, because raw events are not readable.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2025-04] https://github.com/growthbook/growthbook/issues/3902 - Open, user-filed: wants standard deviation per variation and type-2 error on the experiment page; shares the Python they use instead. 4 comments.
  - [second-hand; GrowthBook; 2025-09] https://github.com/growthbook/growthbook/issues/4622 - Open; filed by GrowthBook support staff relaying a customer: wants to combine treatment arms against control; the workaround, a custom data source that recodes variations, is called 'very hacky'. 2 comments.
  - [second-hand; GrowthBook; 2026-04] https://github.com/growthbook/growthbook/issues/5638 - Open, staff-filed for a named customer: no time series broken down by a dimension such as browser or country. 0 comments.
  - [second-hand; GrowthBook; 2026-02] https://github.com/growthbook/growthbook/issues/5287 - Request to expose the dimension parameter on the snapshot API; closed. 1 thumbs-up, 1 comment (title and counts only).

### S3-17 - Getting experiment results out for independent analysis is awkward
- Problem: Data teams want experiment results and metadata in their own warehouse, notebooks or BI tool, to combine with other data or to check the maths. Write-back is missing, some results are not exposed through the API, and exported notebooks break.
- Who: Data scientists and analysts. Sources include several users and an enterprise customer. | Frequency: per experiment | Small-team relevance: low - needs a data team; small teams rarely have a second analysis stack
- Today: Polling the REST API with scripts, CSV export, re-deriving results from raw data.
- Rated moderate: A five-year-old open request with repeated +1 comments and several related asks; reaction counts are small.
- Flagsmith (partial): A results endpoint returns JSON, but its payload is undocumented and the spec declares the wrong schema (research/00, research/ideas/1). No export, notebook or write-back is mentioned on the analyse page (checked).
- Competitors: GrowthBook: REST API for results and snapshots, Jupyter notebook export, CSV; write-back still open.
- Agent (maybe): A scheduled job that pulls each experiment's results through the API and appends them to a sheet or warehouse table in a stable shape. Little judgement is involved, so this is a script more than an agent.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2021-08] https://github.com/growthbook/growthbook/issues/70 - Open since 2021, 5 comments: write experiments and results back to a SQL data source; users added +1 comments in 2023, 2024 and 2025.
  - [first-hand; GrowthBook; 2024-10] https://github.com/growthbook/growthbook/issues/3089 - Open: expose impact analysis results through the API; a user explains they want the scaled impact of a sales metric for their own reporting. 2 thumbs-up, 2 comments.
  - [first-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7642 - Open bug, user-filed: notebooks downloaded from GrowthBook fail against the stats package on PyPI because the package version was never bumped. 0 comments.
  - [second-hand; GrowthBook; 2026-03] https://github.com/growthbook/growthbook/issues/5544 - Open, staff-filed for a named enterprise customer: teams need results and metadata outside the tool; write back to Snowflake. 2 comments.
  - [second-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook/issues/5812 - Open; filed by GrowthBook support staff relaying a customer (enterprise): export an experiment's audit history for meta-analysis of usage. 2 thumbs-up.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6831 - Staff thread asking whether to invest in results write-back or more connectors. 2 upvotes, 1 comment.

### S4-44 - Measuring what a change did after the test has ended
- Problem: Ending an experiment stops metric collection, so pricing or subscription tests cannot be judged on 90-day revenue or retention without leaving them running and exposing new users for months. Teams also want a long-lived holdout to measure the combined effect of everything shipped, with internal users kept out.
- Who: Teams running pricing and subscription experiments; customers via support | Frequency: per experiment | Small-team relevance: medium - pricing tests are high-stakes for startups but infrequent
- Today: Keep the experiment running for months; export the exposed users and analyse by hand.
- Rated weak: Three vendor-filed issues without votes; the need is specific to revenue experiments.
- Flagsmith (unknown): Not checked. In Flagsmith a completed experiment is terminal and results are computed on request (shortlist); whether metrics can be followed after completion was not tested.
- Competitors: PostHog: freeze exposure and holdouts. Statsig and Eppo: holdouts and long-term metric tracking.
- Agent (maybe): The agent could snapshot the exposed identities per variant at completion and, on later dates, re-compute the long-term metric for those cohorts from the warehouse and append it to the readout. Autonomous and read-only, but depends on raw event access that Flagsmith's API does not give.
- Evidence (4 entries):
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog/issues/51109 - 'Stop new enrollment while continuing to track metrics', for pricing and subscription experiments measured on 90-day revenue or retention; open (an MCP tool for freezing exposure now exists).
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/67203 - 'Tagged holdout groups'; open.
  - [second-hand; PostHog; 2026-01] https://github.com/PostHog/posthog/issues/44545 - Internal and test users should be excluded from holdouts; from a support ticket; open.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/blob/master/products/experiments/mcp/tools.yaml - PostHog MCP has 'experiment-freeze-exposure': stop enrolling new users while enrolled users keep their variant and metrics keep flowing, by snapshotting exposed users into a static cohort.

### S3-23 - Finished experiments' results can vanish when data ages out
- Problem: An organisation with a data retention limit finds that refreshing a finished experiment after the underlying rows have been deleted replaces the stored results with nothing. The results of old tests are only as durable as the raw data.
- Who: The Wikimedia experiment platform team (90-day retention); one customer via staff. | Frequency: per experiment | Small-team relevance: low - the one voice is a large organisation; unknown for small teams
- Today: Avoid clicking update on old experiments; screenshot results.
- Rated weak: A single thread, though with a named first-hand organisation.
- Flagsmith (exists): Checked this round: the analyse page says that on End Experiment 'Results are frozen as final and the flag is unlocked'. While running, results are computed on request.
- Competitors: GrowthBook has an org setting that freezes results for stopped experiments (referenced in its agent skill).
- Agent (yes): Covered by the close-out record: the agent stores the final numbers in the decision record at completion, so they survive later data deletion.
- Evidence (1 entries):
  - [first-hand; GrowthBook; 2025-03] https://github.com/growthbook/growthbook/issues/3752 - Open, 4 comments: asks to disable 'Update' on stopped experiments; a Wikimedia analyst says it is 'super important' because of a 90-day retention policy; maintainers suggest locking results a week or two after stop.

### S2-12 - No record of which user received which variant
- Problem: A developer assumes the flag tool stores which user got which variant and looks for it in the database or admin panel. Flags-first tools evaluate locally and store nothing per user, so answering 'who saw variant B' means wiring impression events into your own analytics first.
- Who: Developers new to the tool, often setting up a first A/B test; size not stated | Frequency: per experiment | Small-team relevance: medium - first experiments at small teams run into it
- Today: Log the variant in application code; enable impression events and forward them to an analytics tool.
- Rated moderate: Four first-hand questions showing the same wrong expectation.
- Flagsmith (partial): Flagsmith stores identities and traits and its Experimentation feature records exposures in a warehouse; the API exposes distinct event names but no raw exposure rows (research/00).
- Competitors: Unleash offers impression-data events that the application forwards elsewhere; Flipt analytics count evaluations, not per-entity assignments.
- Agent (maybe): A bot can answer what a given user would get now by evaluating; the historical question needs warehouse access, which an agent could query if granted. Read-only, so no approval step.
- Evidence (4 entries):
  - [first-hand; Unleash; 2024-05] https://github.com/orgs/Unleash/discussions/7204 - Author created a flag with four variants and looked for the per-user assignment in the database; maintainer explains nothing is stored and points to impression data.
  - [first-hand; Flipt; 2021-12] https://github.com/orgs/flipt-io/discussions/609 - 2 upvotes. Author could not find where the variant an entity received is stored; maintainer confirms it is not.
  - [first-hand; Unleash; 2024-01] https://github.com/orgs/Unleash/discussions/5975 - Mobile developer asks where user IDs sent to the SDK can be seen in the admin panel; they never reach the server.
  - [first-hand; Flipt; 2025-01] https://github.com/flipt-io/flipt/issues/3828 - Comment on the v2 announcement (20 comments): wants a callback on every client-side evaluation to write to their own analytics backend.

## F9. Experiment metrics break silently, are rebuilt each time, or cannot be expressed

Metric definitions break when underlying data changes, the same metrics are re-created for every experiment, and some metrics a team cares about cannot be defined.

### S3-09 - Metric definitions break silently when warehouse columns are wrong or change
- Problem: An analyst defines a metric on a warehouse table and the sample rows look right, but the analysis returns nothing because a column has the wrong type, or it worked until someone renamed a column upstream. The generated SQL is long, the error is generic, and the fault is hard to trace back to the definition.
- Who: Analysts and data engineers; sources are GrowthBook support staff describing frequent customer cases, plus one direct user. Team size not stated. | Frequency: per experiment | Small-team relevance: medium - any team with a self-managed warehouse can hit it; severity grows with the number of metrics
- Today: Reading generated SQL, running it by hand in the warehouse, asking vendor support.
- Rated moderate: Support staff say it is frequent and file repeated issues; only one direct user report.
- Flagsmith (partial): Flagsmith metrics are defined on event names, not SQL, so this exact failure is rarer; the analogue is an event name or identifier that does not match, which fails silently (research/01 Part B item 6). Schema checks on a bring-your-own warehouse were not checked.
- Competitors: GrowthBook v5.2 redesigned metric creation to 'preview and verify the result before you save'; type checks and rename detection are open requests.
- Agent (yes): Before launch and on a schedule the agent checks each metric an experiment uses against what the warehouse actually holds (event name present, recent rows, identifier joins to exposures) and reports the specific mismatch. It runs on its own; fixing a metric definition is proposed for approval.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2025-06] https://github.com/growthbook/growthbook/issues/4225 - Open, user-filed: an activation metric's user filter was ignored, which the user says 'has broken all analysis'. 6 comments.
  - [second-hand; GrowthBook; 2026-06] https://github.com/growthbook/growthbook/issues/6096 - Open, support-staff-filed: 'We frequently see' required columns such as timestamp given the wrong type, which makes all related queries fail and is hard to trace. 1 comment.
  - [second-hand; GrowthBook; 2025-09] https://github.com/growthbook/growthbook/issues/4566 - Open; filed by GrowthBook support staff relaying a customer (large enterprise): fact table sample data looked correct but metrics returned no data because a non-timestamp column was used as the timestamp. 0 comments.
  - [second-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/issues/6604 - Open, staff-filed: renamed columns in the underlying table are not detected; metrics and filters must be fixed by hand through the API. 0 comments.
  - [second-hand; GrowthBook; 2023-04] https://github.com/growthbook/growthbook/issues/1198 - Open, maintainer-filed: SQL failures surface as a generic 'operation failed' message instead of the engine's error. 1 comment.

### S4-38 - The metric a team cares about cannot be expressed
- Problem: Experiments support a short list of metric shapes. Teams wanting median or percentile values, session duration, weekly active users, time between two events, or 'lower is better' cannot define them, so the metric that matters is tracked outside the experiment without statistics.
- Who: Product and data people; several support tickets; an outside commenter | Frequency: per experiment | Small-team relevance: medium - startups often have one unusual north-star metric
- Today: Pick a proxy metric; compute the real one by hand in SQL.
- Rated moderate: Three open issues with tickets attached across three years; low votes.
- Flagsmith (partial): Flagsmith metrics carry an expected direction including 'decrease' and 'not increase' (research/ideas/1); which aggregations are supported was not checked.
- Competitors: PostHog: funnel, mean, ratio and retention metrics, SQL-defined warehouse metrics planned. GrowthBook and Eppo: SQL-defined metrics.
- Agent (maybe): An agent with warehouse access could compute a custom metric per variant on a schedule and attach it to the experiment's notes, but statistics computed outside the vendor's engine are easy to get wrong and judges may distrust them.
- Evidence (3 entries):
  - [first-hand; PostHog; 2024-04] https://github.com/PostHog/posthog/issues/21331 - Session duration as an experiment goal, from a forum question; 4 thumbs-up; an outside user asks for any workaround; open.
  - [second-hand; PostHog; 2025-07] https://github.com/PostHog/posthog/issues/34992 - 'Experiment metrics need more aggregation types' after the new engine dropped options; 6 comments adding tickets for median and for weekly/monthly active users, through 2026-08; open.
  - [second-hand; PostHog; 2023-11] https://github.com/PostHog/posthog/issues/18430 - A user wants the variant with fewer pageviews to count as the winner; only increases are treated as wins; a ticket added 2025-05; open.

### S4-39 - The same metrics and exposure rules are rebuilt for every experiment
- Problem: Each new experiment needs the same goal metrics, guardrails and exposure definition entered again, and metric definitions live only in the tool, with no review step or history. Data teams want them in files in git next to their other definitions.
- Who: Teams running repeated experiments; data teams with a warehouse; customers via support | Frequency: per experiment | Small-team relevance: medium - saves minutes per test for a small team; the review step matters more as the team grows
- Today: Duplicate an old experiment and edit it; copy definitions by hand.
- Rated moderate: Four issues from support cases; small vote counts.
- Flagsmith (partial): Flagsmith metrics are separate objects under an experiment-metrics endpoint, so they can be reused (research/01); definitions-as-code not checked.
- Competitors: PostHog: shared metrics, duplicate, and a setup-context MCP tool that reads team defaults. GrowthBook: metrics defined in SQL or YAML.
- Agent (yes): Keep a small YAML file of standard metrics and guardrails in the repo; the agent creates or updates the Flagsmith metrics from it on merge and attaches the standard set to each new experiment, reporting any difference between the file and the live definitions. The PR review is the approval.
- Evidence (4 entries):
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/135433 - 'Metric definitions as code': teams keep data definitions in git and want experiment metrics there for review, history and one trusted definition; open.
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog/issues/52046 - 'Shared exposures', so the same custom exposure is not set up repeatedly; from a support ticket; open.
  - [second-hand; PostHog; 2026-01] https://github.com/PostHog/posthog/issues/45990 - No way to give a shared metric a per-experiment filter such as the page under test; 1 thumbs-up; an outside user comments that they need it; open.
  - [second-hand; PostHog; 2024-02] https://github.com/PostHog/posthog/issues/20500 - 'Allow duplicating experiments': setting up similar experiments again and again is a faff; 1 thumbs-up, from a ticket; shipped 2025-05.

### S3-45 - Metric catalogues sprawl: one-offs, duplicates and no naming rules
- Problem: Each experiment tends to add a metric or two. Over time the list fills with one-off and near-duplicate metrics, there is no review before a metric is treated as official, and housekeeping (archive, group, tag) is done one row at a time.
- Who: Analytics leads; one staff-relayed customer has about 2,000 metrics of which 300 are official. A user says one-off metrics are archived by hand after each test. | Frequency: weekly | Small-team relevance: low - a small team has few metrics; the one-off-metric cleanup is the part that applies
- Today: Manual archiving after each experiment; conventions; API scripts.
- Rated moderate: Several vendor-filed issues and one first-hand comment; the scale cited is enterprise.
- Flagsmith (unknown): Flagsmith metrics are new (beta); list, create and update exist in the MCP tools (research/01). Governance features were not checked.
- Competitors: GrowthBook: official metrics, metric groups, tags, project scoping; approval and bulk actions requested.
- Agent (maybe): When setting up an experiment the agent searches existing metrics first and reuses a matching one instead of creating a duplicate, and at close-out lists metrics used by no other experiment for archiving. A person approves archiving.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2022-09] https://github.com/growthbook/growthbook/issues/585 - Open, maintainer-filed: one-off metrics add noise to the list; a user replies they track many feature-level metrics and end up archiving them after each experiment. 2 comments.
  - [second-hand; GrowthBook; 2025-10] https://github.com/growthbook/growthbook/issues/4764 - Open; filed by GrowthBook support staff relaying a customer: about 2,000 metrics, 300 official, and no native way to review a definition before promoting it. 3 comments.
  - [second-hand; GrowthBook; 2025-08] https://github.com/growthbook/growthbook/issues/4495 - Open, maintainer-filed: bulk actions on the metric list (group, archive, tag, make official). 2 comments.
  - [second-hand; GrowthBook; 2025-10] https://github.com/growthbook/growthbook/issues/4765 - Open, staff-relayed: enforce a metric naming convention. 3 comments.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6833 - Staff thread on how official metrics should be governed. 1 upvote, 1 comment.

## F10. Concurrent experiments share users and nobody can see it

Two experiments running at once may interfere, and nothing shows the overlap.

### S3-20 - Parallel experiments may interfere, and nobody checks
- Problem: A team runs several tests at once in different parts of the product. Exclusion groups exist but are awkward to plan (drafts invisible, slots not released), and where tests are allowed to overlap nothing tells the team whether they are affecting the same metrics.
- Who: Teams running many concurrent tests; staff-relayed customer plus two direct bug reporters. Team size not stated. | Frequency: per experiment | Small-team relevance: low - needs several concurrent tests; though low-traffic teams are the ones who must overlap tests
- Today: A shared calendar or spreadsheet of running tests; manual namespace bookkeeping; hoping interactions are small.
- Rated moderate: One staff-relayed request for detection plus bookkeeping bugs; no strong direct demand.
- Flagsmith (missing): The docs say only that a flag can be in one active experiment at a time (create-an-experiment page, checked); no exclusion groups or interaction check across flags.
- Competitors: GrowthBook: namespaces for mutual exclusion. FeatBit 6.0: 'experiment layers'. No vendor in this slice detects interactions.
- Agent (maybe): Before a launch the agent lists experiments already running in the environment and flags shared metrics or overlapping audiences. A statistical interaction check needs raw exposures, which Flagsmith's API does not return, so the autonomous part is the overlap warning.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2023-10] https://github.com/growthbook/growthbook/issues/1799 - Open bug, user-filed: a namespace slot was not released when its experiment stopped. 2 comments.
  - [second-hand; GrowthBook; 2025-03] https://github.com/growthbook/growthbook/issues/3817 - Open; filed by GrowthBook support staff relaying a customer: they frequently run parallel tests in different product areas and want automatic alerts when tests interact. 2 comments, one a Nov 2026 user suggesting a cross-tab check.
  - [second-hand; GrowthBook; 2025-07] https://github.com/growthbook/growthbook/issues/4246 - Open, maintainer-filed: namespaces do not show draft experiments, so planned allocation is invisible. 1 comment.
  - [second-hand; GrowthBook; 2021-08] https://github.com/growthbook/growthbook/issues/54 - Original request for mutually exclusive experiments, shipped as namespaces in 2021. 2 thumbs-up.

### S4-32 - Concurrent experiments share users and nobody can see it
- Problem: Teams running several experiments on the same page or flow cannot keep their audiences apart. A user lands in two tests, the results mix, and there is no view of which experiments a person was in. The only built-in tool is a holdout, which removes a share of users from everything.
- Who: Teams running several tests at once; three or more customers via support and a customer call | Frequency: per experiment | Small-team relevance: low - matters once several experiments overlap, which is rare before a team has a growth function
- Today: Set a user property from the backend and target on it; export exposed users to a static cohort and exclude it; run tests one after another.
- Rated moderate: Five issues over three years with customer tickets attached; low vote counts.
- Flagsmith (unknown): Not checked whether Flagsmith supports exclusion groups; a Flagsmith blog discusses mutual exclusion as a practice.
- Competitors: Statsig layers, GrowthBook namespaces, Optimizely exclusion groups. PostHog: holdouts only; layers requested.
- Agent (yes): At pre-flight the agent lists running experiments, compares their targeting and the code paths their flags gate, and warns when a new experiment overlaps a running one, proposing a split of the audience; a human decides. It is a natural extra check for shortlist idea 1.
- Evidence (5 entries):
  - [second-hand; PostHog; 2023-12] https://github.com/PostHog/posthog/issues/19127 - 'Exclusive/non-exclusive A/B tests', quoting a user who wants control over it from the UI; 3 thumbs-up, tickets added 2025-07 and 2026-04; open since 2023-12.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/106344 - 'Mutually exclusive experiment layers': teams cannot keep traffic separate and cannot trust either result; 2 thumbs-up, 4 comments with a customer call, a ticket and a user 'looking forward to this'; open.
  - [second-hand; PostHog; 2025-06] https://github.com/PostHog/posthog/issues/33614 - Request to target holdouts by previous experiments, for exclusivity and follow-up tests; two tickets; open.
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/67208 - No way to see every experiment and variant a person was exposed to, or reason about interaction; open.
  - [second-hand; PostHog; 2025-09] https://github.com/PostHog/posthog/issues/38549 - Request for consistent global buckets across all experiments and flags; open.

## F11. A first experiment stalls on wiring and on the flag-versus-experiment model

A team trying its first A/B test gets stuck connecting data, assigning users and understanding how a flag relates to an experiment.

### S3-10 - A first experiment stalls on warehouse and assignment wiring
- Problem: A team that wants to run its first A/B test has to connect a data source, understand that an assignment query was auto-generated and may need editing, and match the randomisation attribute to an identifier in the data. Until that is right, results are empty and errors are unclear. Teams that only want flags are pushed into the same setup.
- Who: New adopters, including flag-only teams and evaluators. Team size not stated; the vendor describes it as the main onboarding friction. | Frequency: one-off | Small-team relevance: high - first-experiment setup is exactly the small-team moment
- Today: Reading docs, trial and error, vendor support, or using a vendor-managed warehouse.
- Rated strong: The vendor states it outright in release notes, and two direct users plus two staff issues describe the same wall.
- Flagsmith (partial): Flagsmith's managed warehouse removes the SQL wiring and an official coding-agent prompt walks through setup, but the warehouse can stay pending for hours after the first event and self-hosted SDKs send events to Cloud by default (research/01).
- Competitors: GrowthBook: managed warehouse, redesigned data-source flow (v5.2), a gb-setup agent skill. FeatBit 6.0 rebuilt experimentation with one fewer service to run.
- Agent (yes): A setup agent that verifies each link as it goes (warehouse connected, test event visible, identity matches) instead of only issuing the create calls. This overlaps Flagsmith's own agent prompt and the organisers' starter idea, so the new part would be verification, not creation.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2024-02] https://github.com/growthbook/growthbook/issues/2168 - First-time user ran an experiment with no data source connected and could not tell whether one was required.
  - [first-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook-mcp/issues/58 - Open, user-filed: the MCP create_feature_flag tool fails with a 'no data source or assignment query' error in an org that uses GrowthBook only for flags. 1 thumbs-up, 0 comments.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/releases/tag/v5.2.0 - Release notes say connecting a warehouse and configuring queries 'has always been a huge point of friction' in onboarding, and that the flow was redesigned from scratch.
  - [second-hand; GrowthBook; 2023-05] https://github.com/growthbook/growthbook/issues/1288 - Open, staff-filed: after adding a data source 'many users are unaware' the assignment query is editable and may need editing to match their data. 4 comments.
  - [second-hand; GrowthBook; 2023-12] https://github.com/growthbook/growthbook/issues/1943 - Maintainer-filed: an experiment created from a flag rule has no assignment query selected, which shows up as unclear errors every time. 3 comments; a 2026-09 note says it was later built.

### S4-42 - First-time users trip over the flag versus experiment model
- Problem: A newcomer has a boolean flag and wants an A/B test, or thinks rolling a flag to 50% is the test. Experiments need a multivariate flag with named variants, an existing flag cannot simply be turned into an experiment, and the difference between the two concepts is not obvious until the data is wrong.
- Who: First-time experiment users; teams that created the flag first; customers via support | Frequency: one-off | Small-team relevance: high - a startup's first experiment is set up by someone who has never done one
- Today: Recreate the flag as multivariate with control and test; change code to read a variant instead of a boolean; ask in the forum.
- Rated moderate: One request with tickets, a first-hand comment and the vendor's own admission; modest volume.
- Flagsmith (partial): Flagsmith experiments also need a multivariate flag whose variations have keys; an unkeyed variation records no exposures. Its official coding-agent prompt handles new setup (shortlist, research/01).
- Competitors: PostHog: creation wizard, 'creating-experiments' skill, boolean-flag experiments planned.
- Agent (yes): Given an existing boolean flag and its code references, the agent converts it: adds keyed variations, rewrites the call sites to read the variant as a PR, creates the metric and experiment, and runs the pre-flight. A human approves the PR and the start. Flagsmith's own prompt covers greenfield setup, so the conversion of an existing flag is the open part.
- Evidence (4 entries):
  - [first-hand; PostHog; 2023-07] https://github.com/PostHog/posthog/issues/16497 - An outside commenter (2024-08): the team sometimes creates the flag first and wants to create an experiment from an existing flag.
  - [first-hand, UNVERIFIED; PostHog; unknown] https://posthog.com/questions/shouldn-t-a-feature-flag-for-a-b-testing-be-rolled-out-to-50-of-total-audience - Forum poster assumed an A/B test is a flag rolled out to 50%. (Seen only as a web-search result summary; page not opened.)
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/63344 - 'Allow boolean flags to be used in experiments': people are confused about needing a multivariate flag, especially first-time users; 1 thumbs-up, 4 comments with two tickets; open.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog.com/blob/master/contents/teams/experiments/objectives.mdx - Q4 2026: 'Experiments can be complex to configure' for an audience ranging from humans to agents; an objective to make a first experiment easy with an AI-driven wizard.

### S2-31 - A/B testing on a flags-first tool means building the analysis yourself
- Problem: Users ask whether the tool does A/B testing and are told variants can split traffic but results are theirs to compute. They then need to capture exposures, join them to outcomes elsewhere and decide when to stop, with no help from the flag tool.
- Who: Developers and product engineers evaluating the tool for experiments; size not stated | Frequency: per experiment | Small-team relevance: medium - small teams run few experiments but have no analyst to build the pipeline
- Today: Variant flags plus an external analytics or statistics tool; custom event pipelines.
- Rated moderate: Three first-hand questions and a vendor statement of the limit.
- Flagsmith (exists): Flagsmith Experimentation (beta) computes results with its own statistics engine on multivariate flags.
- Competitors: Unleash exposes impression data and an MCP 'experiment' tool that only sets the split; Flipt has nothing beyond variants.
- Agent (yes): This is where Flagsmith is ahead of both: an agent can set up the experiment and also read results, which neither competitor's tooling does. Starting and completing an experiment stay human decisions.
- Evidence (4 entries):
  - [first-hand; Flipt; 2023-04] https://github.com/orgs/flipt-io/discussions/1533 - Asks whether A/B testing is planned; maintainer says variants and distributions can be used to build it.
  - [first-hand; Flipt; 2025-01] https://github.com/flipt-io/flipt/issues/3828 - Comment asking for evaluation callbacks to feed their own analytics backend.
  - [first-hand; Unleash; 2024-05] https://github.com/orgs/Unleash/discussions/7204 - First experiment attempt: author expected variant assignments to be stored and was pointed to impression data.
  - [second-hand; Unleash; unknown] https://docs.getunleash.io/integrate/mcp - Docs: the MCP server sets up experiments but does not analyse results or end them.

## F12. Agents cannot run the experiment lifecycle, and report stale numbers

An agent can create an experiment but cannot start, pause, complete or refresh it, and when it reads results it may return figures that are out of date or truncated without saying so.

### S7-24 - Experiment lifecycle is out of reach of the Flagsmith MCP
- Problem: An agent connected to Flagsmith's MCP can create an experiment and read results, but cannot start, pause, complete it or refresh its results. Users fall back to the UI or raw API calls mid-workflow.
- Who: Developers automating experiment setup with agents; a GrowthBook MCP user describes the same break | Frequency: per experiment | Small-team relevance: medium - affects anyone using the track's headline workflow
- Today: Use `flagsmith api` with hand-built paths, or the dashboard.
- Rated moderate: Stated in Flagsmith's own docs; one user comment and one vendor-staff issue show the same break elsewhere.
- Flagsmith (partial): REST endpoints exist for start, pause, complete, rollout and refresh (from earlier notes). None is an MCP tool or a CLI command.
- Competitors: PostHog, LaunchDarkly and GrowthBook cover launch, pause, stop and ship from the agent.
- Agent (yes): Wrap the lifecycle endpoints as tools with guards: start and complete need a person's approval, completion re-reads state first, pause can be proposed by the agent.
- Evidence (4 entries):
  - [first-hand; PostHog; 2025-08] https://github.com/PostHog/mcp/issues/84 - Request to create and update experiments and read results through the MCP; a commenter wants prompt-to-split-test. Open, 1 reaction, 2 comments.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent - Flagsmith's own prompt uses the CLI and `flagsmith api` and says the MCP server cannot start experiments.
  - [second-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook-mcp/issues/56 - Missing targeting at experiment creation forces a fall back to the UI or API and breaks the workflow. Open, 0 comments.
  - [second-hand; LaunchDarkly; 2026-11] https://mcp.launchdarkly.com/mcp - `start-experiment-iteration` and `stop-experiment-iteration` (with a winning treatment) are MCP tools.

### S3-25 - Agents cannot finish experiment setup end to end through MCP
- Problem: Someone automating experiment setup with a coding agent gets most of the way, then has to fall back to the UI: the MCP tools cannot set targeting, create rules per environment, work in a flag-only org, or return the metric definitions the agent needs. Install instructions also drift from the client they describe.
- Who: Developers using Cursor or Claude Code with a vendor MCP server. Team size not stated. | Frequency: per experiment | Small-team relevance: high - agent-driven setup is how a small team without an experimentation specialist would start
- Today: Finish in the UI or call the REST API directly.
- Rated moderate: Six small issues from several users within a year, each about a different missing step.
- Flagsmith (partial): Flagsmith's MCP server can create and read experiments and metrics but cannot start, pause, complete, change rollout or refresh results; those need the REST API or the CLI's generic api command (research/01).
- Competitors: GrowthBook MCP 2.0 (four tools plus about 30 skills, hosted with OAuth), Agent API keys with human-in-the-loop (v5.2). FeatBit 6.0: MCP for experiments. OpenFeature has an MCP server.
- Agent (yes): The tool closes the gap by combining MCP with the CLI's api command for the missing lifecycle calls, and wraps each state-changing call in an approval.
- Evidence (6 entries):
  - [first-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook-mcp/issues/58 - Open, user-filed: create_feature_flag fails in an org with no data source. 1 thumbs-up.
  - [first-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook-mcp/issues/75 - Open, user-filed: get_metrics returns only name and link, not the fact table or SQL needed for analysis. 1 thumbs-up.
  - [first-hand; GrowthBook; 2026-07] https://github.com/growthbook/growthbook/issues/6287 - Open, user-filed: the documented MCP install commands for Claude Code did not work; staff reproduced it. 2 comments.
  - [second-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook-mcp/issues/56 - Open, staff-filed: targeting cannot be configured when creating an experiment through MCP, which 'requires users to fall back to the UI or API'. 0 comments.
  - [second-hand; GrowthBook; 2026-01] https://github.com/growthbook/growthbook-mcp/issues/29 - Open, posted by a GrowthBook staff account in a user's words: someone automating experiment setup with agents cannot create one experiment rule per environment. 1 thumbs-up.
  - [second-hand; GrowthBook; 2026-06] https://github.com/growthbook/growthbook/issues/6196 - Open; filed by GrowthBook support staff relaying a customer (enterprise): holdouts can only be managed in the UI, not the API. 0 comments.

### S4-18 - Experiment results reach an agent too large or out of date
- Problem: The results tool returns tens of thousands of characters of per-user session rows, so the response is cut off before the win probability and intervals appear. For months a 'refresh' flag returned cached results, and the built-in AI summary failed outright on a four-variant experiment with 31,000 exposures.
- Who: Developers and analysts reading experiment results through an MCP client or the in-app assistant | Frequency: per experiment | Small-team relevance: medium - affects anyone reading results through an agent
- Today: Open the dashboard instead; write a query by hand.
- Rated moderate: Three reports in 2026, one first-hand, each a different way the agent fails to read results.
- Flagsmith (partial): Flagsmith's results payload is undocumented and the spec declares the wrong schema; results are computed only on request and refresh is limited to once per 5 minutes (shortlist). Payload size not checked.
- Competitors: PostHog added a dedicated 'experiment-stats' tool and timeseries results tool beside the raw one.
- Agent (yes): The agent calls refresh, waits out the limit, reads the raw results and reduces them to a fixed small structure (per-variant counts, lift, interval, chance to win, health flags) before any model sees them; fully autonomous and read-only.
- Evidence (3 entries):
  - [first-hand; PostHog; 2026-02] https://github.com/PostHog/posthog/issues/48960 - An outside user: the results tool returns 80K+ characters because of per-user session arrays, making it unusable for LLM clients; one metric's control data alone is about 75K characters; open.
  - [second-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/63635 - MCP 'refresh: true' did not recalculate results; from a support ticket; fixed 2026-10 and closed 2026-11.
  - [second-hand; PostHog; 2026-02] https://github.com/PostHog/posthog/issues/46757 - The AI summary repeatedly reports a 'technical issue' instead of results; reproduced on a customer experiment with 4 variants and 31K+ exposures; open.

### S7-27 - Agents report stale or wrong experiment numbers without warning
- Problem: A person asks an agent for an experiment's results and gets figures from a cache, or computed with a default that does not match the project. Nothing in the answer says so, and the numbers look fine.
- Who: A PostHog customer reporting through support; a PostHog plugin user analysing paid traffic | Frequency: per experiment | Small-team relevance: medium - a wrong readout costs the same at any size
- Today: Cross-check against the dashboard or SQL.
- Rated moderate: Two first-hand reports on PostHog; the Flagsmith exposure is inferred from its docs, not observed.
- Flagsmith (unknown): Results are computed on request and refresh is rate-limited (from earlier notes). Not checked: whether the payload carries a computed-at time an agent could show.
- Competitors: None found that returns data freshness alongside results to an agent.
- Agent (yes): Every readout states when results were computed, triggers a refresh when allowed, waits, and refuses to summarise null or out-of-date results.
- Evidence (4 entries):
  - [first-hand; PostHog; 2026-06] https://github.com/PostHog/posthog/issues/63635 - Asking the MCP to refresh experiment results returned the same cached data, because results cache for 24 hours. From a support ticket. Closed as fixed in Oct 2026, 1 reaction, 2 comments.
  - [first-hand; PostHog; 2026-08] https://github.com/PostHog/ai-plugin/issues/195 - A filter built from the tool's default values matched 10 sessions instead of 60,831, with no error. Closed.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - `get_experiment_exposures` and `get_experiment_results` return null until values are computed; no refresh tool is listed.
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7679 - The published OpenAPI schema disagrees with live responses, so the MCP server runs with output validation off. Open, 2 reactions.

## F13. Choosing what to test and writing a testable hypothesis

Experiment ideas and their priority live outside the tool, and hypotheses are written loosely or not at all.

### S7-21 - Choosing what to test and writing a testable hypothesis
- Problem: A product manager or developer who wants to run an experiment often starts without a metric, a clear change or a hypothesis that can be judged. They get no feedback until the experiment exists, or never.
- Who: Product managers using GrowthBook, per a GrowthBook staff issue | Frequency: per experiment | Small-team relevance: medium - small teams have no experimentation specialist to ask
- Today: Write a free-text hypothesis; ask a colleague.
- Rated weak: Vendor material and a vendor-staff issue; no first-hand user request in this slice.
- Flagsmith (missing): Experiments carry a hypothesis text field; nothing checks it.
- Competitors: LaunchDarkly skills, GrowthBook in-app check and brainstorm workflow, Statsig advisor, FeatBit experimentation skill.
- Agent (yes): The agent reads the codebase and existing metrics, proposes two or three candidate tests with a change, a measure and a reason, and the person picks one.
- Evidence (4 entries):
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7556 - GrowthBook staff: the AI hypothesis check is missing from two creation flows, so PMs get no feedback until the experiment exists. Open, 0 comments.
  - [second-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/ai-tooling/blob/HEAD/skills.json - `launchdarkly-experiment-guide` takes someone from not knowing what to test to a ready experiment; `launchdarkly-experiment-hypothesis-builder` grades a hypothesis against a rubric.
  - [second-hand; Statsig; 2026-01] https://statsig.com/blog/statsig-ai-features - Statsig's hypothesis advisor gives feedback while the hypothesis is being written.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent - Flagsmith's prompt begins by asking the user what to test and what counts as success; it offers no help answering.

### S3-51 - Experiment ideas and their priority live outside the tool
- Problem: A growth team keeps test ideas, effort and impact scores in a spreadsheet or issue tracker, and the reason a test was run is not attached to its result, so the backlog and the outcomes are never compared.
- Who: Growth and product teams. Team size not stated. | Frequency: weekly | Small-team relevance: medium - unknown; a small team's backlog is usually an issue tracker
- Today: Spreadsheets, Jira, tags.
- Rated weak: Two low-traffic issues and a vendor skill by name only.
- Flagsmith (unknown): Not checked.
- Competitors: GrowthBook: custom fields, Saved Learnings, a brainstorm agent skill.
- Agent (maybe): The agent turns a backlog item into a draft hypothesis and experiment plan, and after completion writes the result back to the item. A person picks what to run.
- Evidence (3 entries):
  - [first-hand; GrowthBook; 2023-08] https://github.com/growthbook/growthbook/issues/1584 - Open, user-filed: tag experiments with predefined reasons for running them and where the idea came from. 1 comment; an audit note says custom fields now cover it.
  - [second-hand; GrowthBook; 2024-10] https://github.com/growthbook/growthbook/issues/3154 - Open; filed by GrowthBook support staff relaying a customer: a simple prioritisation tool for A/B tests with effort and impact scoring, linked to results afterwards. 1 comment; a 2026 audit note keeps it pending a product decision.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills/tree/HEAD/skills/experiments/references - GrowthBook's agent skills include an experiment-brainstorm reference file (file name seen in the repo tree; content not read).

## F14. Non-engineers cannot run page tests without an engineer

A marketer who wants to test a headline or page layout needs an engineer to build each variant.

### S4-30 - Marketers cannot run page tests without an engineer
- Problem: Marketing and design teams want to test copy, images or a whole landing page without asking engineering for code. The visual editor that exists applies changes to every page sharing a component, cannot be scoped to one URL, does not show what a variant changes outside the browser toolbar, and split-URL tests need a hand-written redirect.
- Who: Marketing and design staff at companies leaving Google Optimize; a customer of about $100k ARR expanding no-code tests; an outside user asking to do it by prompt | Frequency: per experiment | Small-team relevance: high - at a small company the marketer has no engineer on call for a headline test
- Today: Ask engineering to copy the page and write a redirect; edit selectors by hand; use a separate tool such as VWO or Convert.
- Rated strong: 27 thumbs-up on the original, a first-hand migration account, and a steady run of customer reports through 2026 on the shipped editor's limits.
- Flagsmith (unknown): Not checked; I know of no visual editor in Flagsmith. Experiments there are flag-based and need code.
- Competitors: PostHog: no-code web experiments through its toolbar. VWO, Convert and Optimizely: visual editors and split-URL tests.
- Agent (yes): From a prompt naming the page, the change and the goal, the agent creates the multivariate flag, metric and experiment in Flagsmith and opens a PR that implements the variant behind the flag, scoped to that route. A human reviews and merges the PR and approves the start. This is the track's headline example aimed at a non-engineer requester.
- Evidence (6 entries):
  - [first-hand; PostHog; 2023-07] https://github.com/PostHog/posthog/issues/16417 - 'No-code experiments / Visual editor': 27 thumbs-up, 12 comments; a commenter choosing between VWO and PostHog after the Google Optimize sunset says non-technical staff run copy and image tests themselves; shipped and closed 2025-06.
  - [first-hand; PostHog; 2025-08] https://github.com/PostHog/mcp/issues/84 - In the MCP repo an outside user asks to say 'create a split test between /pricing and /pricing-new and track the change in signup events'; 1 thumbs-up.
  - [second-hand; PostHog; 2025-02] https://github.com/PostHog/posthog/issues/28565 - A no-code change meant for one blog post shows on every post; 3 thumbs-up, 4 comments including a customer of about $100k ARR and two more tickets up to 2026-11; open.
  - [second-hand; PostHog; 2025-08] https://github.com/PostHog/posthog/issues/36408 - Split-URL experiments: marketing and design teams must ask engineering for a page copy and a redirect; 1 thumbs-up, further customers added 2026-01 and 2026-09; open.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog/issues/120827 - No-code changes appear on pages the user did not pick because the element selector is only unique on the page it was chosen on; open.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/136546 - Variant changes made in the toolbar are not visible in the app, so they cannot be shared with the team; open.

### S3-47 - Marketing-site tests need redirect and visual tooling the flag tool lacks
- Problem: A marketer wants to test a redesigned site or page set against the old one across hundreds of URLs and languages. URL redirect tests accept only fixed URLs, so the test cannot be set up without a developer or another product.
- Who: Marketers and growth teams running website tests. Team size not stated. | Frequency: per experiment | Small-team relevance: medium - marketing-site testing is common at startups; not stated
- Today: Another tool (one requester names Convert); custom redirect code.
- Rated moderate: One of the more upvoted open requests in the repo with two first-hand voices, but a single thread.
- Flagsmith (missing): No visual editor or URL redirect test appears in the capability inventory (research/01); docs were not re-checked for this.
- Competitors: GrowthBook: visual editor (with an AI mode) and URL redirect tests, without regex.
- Agent (no): This is a product capability, not an agent task.
- Evidence (2 entries):
  - [first-hand; GrowthBook; 2024-10] https://github.com/growthbook/growthbook/issues/3109 - Open, 5 thumbs-up, 3 comments: needs regex in redirect tests to compare a new website with the old across hundreds of pages and languages; says they may have to switch tools. A 2025 commenter calls it a core must-have.
  - [second-hand; GrowthBook; 2024-04] https://github.com/growthbook/growthbook/issues/2414 - Open bug with 7 comments: redirect URL feature works incorrectly (title and counts only).

