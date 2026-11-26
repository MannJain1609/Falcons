# Chunk B: Environments, flags as code, validation

Each problem statement below merges several collected statements (the members). Up to six evidence entries are shown per member, first-hand and verified ones first; the full entries are in the slice files `../S*.json` under the member ID.

## B1. Copying a flag's full configuration between environments is manual

To promote a flag from staging to production an engineer retypes its value, state, variant weights and segment overrides by hand, one flag at a time. Some teams keep private scripts for it.

### S1-01 - Copying a flag's full configuration to another environment is manual
- Problem: A developer who has set up a flag in one environment (value, variants and several segment overrides) has to rebuild all of it by hand in the next environment. The Compare page shows the differences but cannot apply them, and the bulk export leaves out segment overrides. Users describe this as slow and as a source of production mistakes.
- Who: Developers and release owners; one B2B SaaS team (Jaribeau), one fintech team running Dev/QA/Prod (deepforest, tomerplus500), one multi-environment cross-team setup (chris-richmond). Company size not… | Frequency: per release | Small-team relevance: medium - voiced by teams with 3+ environments and segment-heavy flags; a two-environment startup with boolean flags fee…
- Today: Re-enter the overrides by hand across browser tabs; write a private script that copies flags carrying a 'promote' tag; run one Flagsmith host per environment and sync with Terraform; post-process CLI exports with Python or sed to make them diffable.
- Rated strong: Five separate first-hand accounts over five years, two of them describing a private workaround; overlaps the already-known drift theme but adds new voices and specifics.
- Flagsmith (partial): Compare Environments (redesigned Jul 2026, release v2.259.0) shows differences but has no apply action. Bulk import/export is per environment and excludes segment overrides. A project-scoped export/import epic (#7125) is open. The `__future__` flag endpoint can write default plus segment overrides in one call, but not while change requests are on.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly has compare-and-copy of flag settings between environments; Unleash can copy a strategy to another environment and clone environments (Enterprise).
- Agent (yes): Given a flag (or a tag) and a source and target environment, the agent reads both configurations, shows a field-level diff including segment overrides and variant weights, and proposes the exact writes. It computes the diff on its own; a human approves before anything is written to the target, and it writes through a change request where those are enabled.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2021-12] https://github.com/Flagsmith/flagsmith/issues/542 - Open since Dec 2021, 2 thumbs-up, 11 comments. A user says applying features across environments would cut manual time and user error in their deployment and launch workflow. In Nov 2026 a hackathon participant posted a mockup and demo here.
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7072 - User says developers are struggling to migrate flags with several segment overrides between environments and that one typo can break production; asks for per-flag export/import. Maintainer: makes sense, not on the short-term roadmap. Open, 1 comment.
  - [first-hand; Flagsmith; 2022-09] https://github.com/Flagsmith/flagsmith/issues/1472 - Open since Sep 2022, 2 thumbs-up, 4 comments. In Mar 2025 a user says he is about to write his own script to copy values for flags tagged 'promote' from one environment to another and wants a diff before applying.
  - [first-hand; Flagsmith; 2025-03] https://github.com/Flagsmith/flagsmith/issues/5231 - User describes creating the same segment rules three times, once per environment. Maintainer points to the Environment Name context value; a second user replies they moved to one host per environment synced by Terraform. Open, 2 comments.
  - [first-hand; Flagsmith; 2025-11] https://github.com/Flagsmith/flagsmith/issues/6303 - User wants CLI environment exports that diff cleanly between environments; today he post-processes the file with Python or sed because nested JSON values are escaped onto one line. Open, 1 comment.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/administration-and-security/data-management/bulk-import-and-export - Docs: bulk export works per environment and does not export segment overrides, feature-based segments, tags, schedules, custom fields or owners; exports expire after two weeks.

### S2-02 - Copying a flag, its rules and segments to another environment
- Problem: When a flag works in test, an engineer has to recreate it in the next environment or namespace: the flag, its rules or rollouts, and every segment those rules reference. People forget to copy a flag to one environment, or copy the flag without its segments, and the environments end up different by accident.
- Who: Developers on teams with dev, test/uat and prod environments; team size not stated | Frequency: per flag | Small-team relevance: high - any team with more than one environment does this for every flag
- Today: Re-create by hand in the UI; export and import; edit the files in Git.
- Rated strong: Several independent requests, one still open after three years; this adds new evidence to the already-known environment-drift problem.
- Flagsmith (partial): Compare Environments exists in the dashboard and environments can be cloned; 'apply features from one environment to another' (#542) has been open since 2021 and syncing segment overrides across environments (#1472) since 2022, per research/01.
- Competitors: Flipt v2 shipped copying a flag to another environment (#5382 closed 2026-07) and cross-environment segment copy (v2.12.0 release notes, 2026-09). Unleash copies a strategy to another environment and has an environment-clone feature (issue #2253, title only).
- Agent (yes): Given a flag and a target environment, the agent reads the source state including segment overrides, lists what is missing or different in the target, and prepares the change. It stops for approval before writing to the target, then verifies by evaluating a sample identity.
- Evidence (5 entries):
  - [first-hand; Flipt; 2023-11] https://github.com/flipt-io/flipt/issues/2404 - Open since 2023-11, 3 thumbs-up. Copying a rule between namespaces means re-creating all rules and copying linked segments manually.
  - [first-hand; Flipt; 2026-02] https://github.com/flipt-io/flipt/issues/5382 - 3 hearts, 2 comments; closed as completed 2026-07. Team with local, test and prod wants to send a flag that works in test to prod from the UI rather than through Git.
  - [first-hand; Flipt; 2025-05] https://github.com/orgs/flipt-io/discussions/4141 - User comment on the v2 feedback thread (thread has 4 upvotes): every flag must exist in dev, uat and prod; copying by hand is extra work and people forget an environment or enable prod by mistake.
  - [first-hand; Flipt; 2023-05] https://github.com/orgs/flipt-io/discussions/1606 - 2 upvotes. Request to move or copy flags between namespaces.
  - [second-hand; Flipt; 2024-02] https://github.com/flipt-io/flipt/issues/2780 - Maintainer proposal for a Copy Namespace API because copying between namespaces used as environments relies on export/import; open, 0 comments.

### S8-14 - Copying a flag with overrides across environments or instances is manual
- Problem: Moving one flag's full configuration - value, variants and several segment overrides - from development to production, to another project, or to a separate Flagsmith instance means recreating it click by click. A typo in a segment rule during the copy can break production targeting. This extends the already-known environment-drift problem to projects and separate instances.
- Who: Developers at teams with several environments or separate instances; one Unleash user runs four instances (QA, Stage, Prod, Demo). | Frequency: per release | Small-team relevance: medium - any team with dev, staging and production; cross-instance is rarer
- Today: Rebuild by hand across browser tabs; ad hoc API scripts; Terraform.
- Rated strong: New first-hand reports in 2026 on Flagsmith and Unleash, on top of high-reaction requests elsewhere; overlaps known item 3 but adds cross-project and cross-instance cases.
- Flagsmith (partial): Compare Environments in the dashboard, project import and export, and `environment clone` in the CLI. No per-flag copy with overrides; the 2021 request to apply features across environments is still open.
- Competitors: LaunchDarkly and FeatBit have compare-and-copy between environments; Unleash has export and import with a validation step.
- Agent (yes): The tool reads a flag and its overrides from the source, maps segments by name in the target (creating missing ones), and shows a diff. A person approves; the write goes through a change request where the target environment has them. Cross-instance is the same flow with two sets of credentials.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7072 - Open, 1 comment: developers struggle to move a flag with five segment overrides from Development to Production or to a local instance; staff reply it is not on the short-term roadmap.
  - [first-hand; Unleash; 2026-11] https://github.com/Unleash/unleash/issues/12765 - Open, 3 comments: wants drift visibility, a per-flag diff and a one-way apply between separate instances; they run four.
  - [first-hand; PostHog; 2022-12] https://github.com/PostHog/posthog/issues/13160 - Closed, 42 thumbs-up, 27 hearts: several commenters say they cannot move to PostHog flags until definitions sync between projects.
  - [second-hand; GrowthBook; 2022-07] https://github.com/growthbook/growthbook/issues/443 - Open since 2022, 6 thumbs-up: export and import features between instances with a confirmation diff.
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly-labs/sync-ld-flags - README: an unsupported script that syncs flag rollout rules between two environments, pointing users to the in-app compare and copy.
  - [second-hand; FeatBit; unknown] https://docs.featbit.co/llms.txt - FeatBit's docs index lists 'Compare and copy settings' and 'Copy flags' pages.

### S5-27 - Comparing and copying flag settings between environments
- Problem: Flag settings are configured per environment. Moving a tested configuration from staging to production, or checking that two environments or two projects match, is done by eye or with an unsupported script.
- Who: Engineers releasing through several environments; team size not stated | Frequency: per release | Small-team relevance: medium - any team with staging and production does this, but small teams have few flags to compare
- Today: Copy rules by hand with two tabs open; unsupported sync scripts; per-flag 'copy to' dialogs.
- Rated moderate: Already-evidenced item 3; recorded only because two vendors shipped compare or copy features in the last 18 months and a third has it planned. No new first-hand voice.
- Flagsmith (partial): The dashboard has Compare Environments (brief); applying one environment's settings to another has been an open request since 2021 (research/01).
- Competitors: ConfigCat: compare and copy across environments. LaunchDarkly: compare and copy per flag, plus Labs scripts. DevCycle: copy targeting rules.
- Agent (maybe): This is the dropped 'environment drift' idea: an agent could turn Flagsmith's comparison into a reviewed promotion plan and apply it after approval. Flagsmith already shows the comparison itself.
- Evidence (5 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Environment View of Features' 7 votes (planned).
  - [second-hand; ConfigCat; 2026-05] https://github.com/configcat/docs/blob/master/website/docs/news.mdx - ConfigCat added 'Compare between environments' as a new feature (May 2026) and config-wide copying of flag rules across environments (Jun 2025).
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly-labs/sync-ld-flags - LaunchDarkly Labs keeps an unsupported Node script (9 stars) that synchronises flag rollout rules between two environments.
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly-labs/ld-project-sync-check - LaunchDarkly Labs tool reports whether two projects are in sync field by field, with a drift-check view.
  - [second-hand; DevCycle; 2025-04] https://devcycle.productlane.com/changelog - DevCycle shipped copying targeting rules (Apr 2025; title only on the changelog index).

### S4-06 - Keeping flags in step across dev, staging and production projects
- Problem: Teams that keep one project per environment recreate each flag, cohort and payload by hand in every project. Copy tools drop dependencies and leave static cohorts empty, Terraform shows a permanent diff, and there is no repeatable, reviewable way to promote a flag from staging to production.
- Who: Engineers at small product companies; one commenter said this was the only thing stopping a move to PostHog flags; a Terraform user managing several projects | Frequency: per flag | Small-team relevance: high - the complainants are small teams with three projects and no platform engineer
- Today: Copy through the UI one flag at a time; script the API; Terraform; hope the projects match.
- Rated strong: 42 thumbs-up on the root issue plus first-hand Terraform reports in 2026; already evidenced for other vendors in earlier rounds, this adds PostHog's side.
- Flagsmith (partial): Flagsmith has first-class environments and a Compare Environments view; no promote/apply API (brief and research/01). Terraform provider not checked this round.
- Competitors: PostHog: per-flag copy to another project, a 'copying-flags-across-projects' agent skill, a Terraform provider (18 stars). LaunchDarkly and Flagsmith model environments natively.
- Agent (yes): Earlier rounds dropped drift detection because Flagsmith's dashboard compares environments. The remaining gap is promotion: an agent computes the per-flag diff, drafts the exact changes, and applies them to the target environment after approval, with segments and overrides carried along.
- Evidence (9 entries):
  - [first-hand; PostHog; 2022-12] https://github.com/PostHog/posthog/issues/13160 - 'Feature Flag Environments to make testing easier': 42 thumbs-up (second most-upvoted flag issue), 12 comments; closed 2023-11 with per-flag copy between projects rather than real environments. A user said it was the only missing feature for them to move; ano…
  - [first-hand; PostHog; 2026-07] https://github.com/PostHog/terraform-provider-posthog/issues/111 - Terraform provider user reports a perpetual diff on a flag's filters because JSON is compared as a raw string; fixed in a day.
  - [first-hand; PostHog; 2026-07] https://github.com/PostHog/terraform-provider-posthog/issues/118 - Terraform user wants to manage cohorts 'to ensure consistency across projects'; 2 thumbs-up; shipped 2026-08.
  - [first-hand, UNVERIFIED; PostHog; 2026-05] https://posthog.com/questions/terraform-support-for-flag-group-creation - Forum question about Terraform support for flag group creation; 0 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2025-10] https://posthog.com/questions/copying-flags-that-depend-on-other-flags-always-fails - Forum report that copying flags with dependencies always fails; 0 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2025-07] https://github.com/PostHog/posthog/issues/34877 - Request for infrastructure-as-code promotion of flags, surveys and cohorts between Dev/Staging/Prod projects, calling manual recreation error-prone; 2 thumbs-up, open.

### S7-20 - Promoting flag config between environments, projects or instances
- Problem: Moving a flag's setup from staging to production, to another project, or from self-hosted to cloud is done by re-entering it. References to segments, cohorts and environments do not carry across.
- Who: GrowthBook users moving between self-hosted and cloud | Frequency: per release | Small-team relevance: medium - earlier rounds found Flagsmith's dashboard already compares environments
- Today: Re-create flags by hand; write a script against both APIs.
- Rated moderate: A long-open issue with six reactions (filed by a GrowthBook maintainer, so not first-hand) and two vendors shipping agent tools. Adds to a problem earlier rounds already listed.
- Flagsmith (partial): Dashboard Compare Environments; CLI `environment clone`. No copy tool in the MCP and no per-flag promote.
- Competitors: PostHog copy tool and skill; LaunchDarkly `copy-flag-config`.
- Agent (yes): Diff two environments, propose the flags to promote with remapped segment references, and apply after approval, one flag at a time.
- Evidence (3 entries):
  - [second-hand; GrowthBook; 2022-07] https://github.com/growthbook/growthbook/issues/443 - Request to export and import feature definitions between instances, with namespaces, attributes and environments resolved. Open since 2022, 6 reactions, 2 comments.
  - [second-hand; PostHog; 2026-11] https://posthog.com/docs/feature-flags/surfaces/mcp - `feature-flags-copy-flags-create` copies a flag into other projects; a skill covers cohort remapping and safe defaults.
  - [second-hand; LaunchDarkly; 2026-11] https://mcp.launchdarkly.com/mcp - `copy-flag-config` copies targeting between environments.

## B2. Flag config drifts between separate projects or instances

Teams that run several projects or several flag-server instances recreate shared flags and segments in each by hand and compare them by eye before a release.

### S2-01 - Flag config drifts between separately deployed flag-server instances
- Problem: A team that runs one flag-server instance per stage (QA, staging, production, demo) to keep production isolated has every flag defined independently on each instance. Before a release an engineer must work out which flag configurations already match the target instance and which have drifted. The only path is to export a file, move it, import it and compare by eye; the import step validates the payload but cannot show what would change on the destination.
- Who: Self-hosting engineers. One reporter runs 4 instances with about 200 flags; another team ran 4 instances; company size not stated. | Frequency: per release | Small-team relevance: medium - arises when a small team self-hosts a separate instance per stage for isolation; SaaS users hit the in-project…
- Today: Export and import files and diff by hand; three browser tabs and copy-paste; one-off scripts against the admin API; import with drop=true to overwrite everything.
- Rated strong: Four independent first-hand reports over eight years with concrete workflows, including a detailed one opened this month; reaction counts are low, as they are across the Unleash tracker.
- Flagsmith (partial): Compare Environments works inside one project. Bulk import/export moves features between environments or instances but leaves out segments, segment overrides, tags and owners and shows no diff against the destination (docs/administration-and-security/data-management/bulk-import-and-export.md, read through gh). No cross-instance or cross-project compare found; cross-project compare is an open requ…
- Competitors: Unleash has environment import/export with a validate endpoint and per-flag export, and 'copy strategy to environment' inside one instance; maintainers steer multi-instance users towards Enterprise environments. No vendor in this slice shows drift between instances.
- Agent (yes): Read flags, segments and overrides from two Flagsmith instances or projects through the API, produce a per-flag diff, and separate intended differences (rollout percentage, test targeting) from drift. The reads and the report run on their own; every write to the target is approved per flag by a human.
- Evidence (4 entries):
  - [first-hand; Unleash; 2026-11] https://github.com/Unleash/unleash/issues/12765 - Open, 3 comments. Author runs four instances (QA, Stage, Prod, Demo), about 200 flags, and built a prototype for per-flag diff and push to a peer instance; maintainers question the need and point to Enterprise environments.
  - [first-hand; Unleash; 2022-07] https://github.com/orgs/Unleash/discussions/1826 - 1 upvote, 2 comments. Team running 4 instances wants bulk updates to keep them consistent and reduce manual errors; maintainer suggests import with drop=true.
  - [first-hand; Unleash; 2019-09] https://github.com/Unleash/unleash/issues/496 - 5 comments. Author creates the same toggle on dev, staging and prod instances by keeping three tabs open and copying name, description and strategy by hand.
  - [first-hand; Unleash; 2018-02] https://github.com/Unleash/unleash/issues/302 - 1 thumbs-up, 2 comments. Team changes an integration cluster, tests, then repeats the changes on a separate production instance; asks for mark-state, diff, apply and rollback.

### S3-33 - Common flags are recreated and synced across projects by hand
- Problem: A team with several projects, environments or instances recreates the same flags in each one, sets defaults one at a time, and toggles them one by one for changes that span everything. Copies drift, and copying a rule between environments can have side effects in the others.
- Who: Administrators of multi-project setups; a FeatBit user with separate dev/stage and prod instances. Team size not stated. | Frequency: per release | Small-team relevance: medium - multi-project sprawl grows with company size; dev/staging/prod drift exists from day one
- Today: Manual re-entry; one-off copy functions; scripts against the API.
- Rated strong: Four first-hand FeatBit threads plus GrowthBook bugs; this is new evidence for already-known problem 3.
- Flagsmith (partial): Compare Environments view, environment clone in the CLI and feature import/export exist; applying changes from one environment to another is still an open request (#542) (research/01).
- Competitors: FeatBit: copy to environment, relay proxy sync. GrowthBook: environment inheritance (per a 2026 audit note), import/export still open (#443). OpenFeature CLI: compare and push.
- Agent (yes): The agent diffs environments or projects, explains each difference, and prepares the promotion as a batch. A person approves the batch; the agent applies it and re-reads to confirm. The shortlist dropped this idea because Flagsmith's dashboard already compares environments.
- Evidence (6 entries):
  - [first-hand; FeatBit; 2026-10] https://github.com/featbit/featbit/issues/1014 - Open, user-filed: with several projects and environments, common flag keys are recreated and defaulted by hand in each, which is 'repetitive, time-consuming, and error-prone'. 1 thumbs-up.
  - [first-hand; FeatBit; 2026-11] https://github.com/featbit/featbit/issues/1092 - Open, contributor-filed: for changes spanning applications an admin must find and toggle the same flag in every project and environment; copy-to-environment does not keep copies in sync. 0 comments.
  - [first-hand; FeatBit; 2024-11] https://github.com/featbit/featbit/discussions/680 - User asks how to copy a flag's targeting users and rules to another environment; maintainers say it is not supported. 2 upvotes, 3 comments.
  - [first-hand; FeatBit; 2023-09] https://github.com/featbit/featbit/issues/496 - User plans two FeatBit instances (dev/stage and prod) and has no neat way to move flags between them. 1 thumbs-up; closed with a relay-proxy suggestion.
  - [first-hand; GrowthBook; 2023-10] https://github.com/growthbook/growthbook/issues/1797 - Open bug, user-filed: copying an allocation rule from one environment to another changed the A/B traffic split in all environments; a second user confirms. 1 thumbs-up, 3 comments.
  - [second-hand; GrowthBook; 2026-08] https://github.com/growthbook/growthbook/issues/6663 - Open bug, staff-filed: deleting a shared rule from one environment in the UI removes it from every environment. 0 comments.

### S1-18 - Segments and shared flags must be duplicated across projects by hand
- Problem: A company that splits its flags into several Flagsmith projects (mobile, front end, back end) has no way to share a segment or a flag between them. When a segment is needed everywhere, someone creates and later updates it in every project, and a missed update in one project breaks behaviour there.
- Who: A startup with separate mobile, front-end and back-end projects (ravindra-dyte, Dyte); customers relayed by staff with iOS and Android projects. | Frequency: per flag | Small-team relevance: medium - the first-hand voice is a startup; but Free allows only one project, so this starts at the first paid tier
- Today: Create, update and duplicate the segment in each project manually; put everything in one project and accept unused flags in each client.
- Rated moderate: One clear first-hand account from a startup and three staff statements that customers ask for this often.
- Flagsmith (missing): Segments and flags are scoped to one project. Flag dependencies (GA Nov 2026) work within a project only. No cross-project compare or sync.
- Competitors: General knowledge, not verified in this pass: Unleash segments can be global across projects. Not verified for others.
- Agent (yes): The agent treats one project's segment as the master copy, detects divergence in the others, and proposes the edits to bring them back in line. Detection runs on a schedule on its own; the sync writes are approved per project.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2023-02] https://github.com/Flagsmith/flagsmith/issues/1944 - User at a company with Mobile, FE and BE projects: they create, update and duplicate segments in every project by hand, which is error-prone, and a missed update could break everything. Open since Feb 2023, 3 comments; told it is wanted but not near the top.
  - [second-hand; Flagsmith; 2024-04] https://github.com/Flagsmith/flagsmith/issues/3751 - Staff: customers hold a small set of remote config they want to use in another project; asks for a cross-project compare. Open, 1 thumbs-up.
  - [second-hand; Flagsmith; 2024-04] https://github.com/Flagsmith/flagsmith/discussions/3767 - Staff discussion of shared environments for iOS and Android apps with some common and some platform-specific flags. 1 upvote, 4 comments, no decision.
  - [second-hand; Flagsmith; 2022-11] https://github.com/Flagsmith/flagsmith/issues/1674 - Dependent flags epic: staff say they are often asked for a shared project combined with platform-specific ones. Intra-project dependencies went GA on 6 Nov 2026; cross-project was explicitly left out. 4 thumbs-up, 8 comments.

## B3. Flags managed as code drift from dashboard edits

A team keeps flags in Terraform or Git for review, but people still edit in the dashboard, so state and reality diverge. Short of Terraform there is no light flags-as-code workflow with a preview step, and bringing existing flags under Terraform means hand-writing definitions.

### S1-04 - Terraform or Git as source of truth drifts from dashboard edits
- Problem: Teams that declare flags and overrides in Terraform and review them in pull requests find that changes made in the dashboard are invisible to Terraform. Overrides added by hand are never removed on apply, priorities come back different from what was declared, and there is no report of what differs between the declared and the live state.
- Who: Platform engineers managing Flagsmith with the Terraform provider; one fintech team (deepforest), one multi-environment cross-team pipeline (chris-richmond), one organisation newly adopting Flagsmith… | Frequency: per release | Small-team relevance: medium - startups with an infrastructure-as-code habit hit this quickly; teams that only use the dashboard never do
- Today: Delete all segment overrides through the API before every apply; remove hand-made overrides manually; write an import block for each resource created outside Terraform.
- Rated moderate: Several first-hand accounts in the Terraform provider repo, with a documented destructive workaround; the people speaking run fairly mature platform set-ups.
- Flagsmith (partial): A Terraform provider exists (features, states, segments, multivariate options, data sources since v0.12.0). It manages only resources it knows about; the whole-set segment override resource (#219) is not built. No drift report between any declared state and the live environment.
- Competitors: General knowledge, not verified in this pass: Flipt, flagd and GO Feature Flag read flag definitions straight from Git, so there is nothing to drift; LaunchDarkly, Unleash, ConfigCat and Statsig have Terraform providers with the same class of drift.
- Agent (yes): The agent compares declared state (Terraform files, or a flagsmith.json in the repo) with the live environment and reports what was changed outside the repo and by whom, using the audit log where available. On its own it produces the diff and a draft PR that adopts the change, or a draft revert; a human chooses which.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/212 - User keeps Terraform files as single source of truth; overrides added in the dashboard for experiments survive apply. Their workaround was deleting all segments through the API first, then removing them by hand. 6 comments, closed in favour of #219.
  - [first-hand; Flagsmith; 2026-05] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/231 - Requested segment priority is ignored and auto-assigned, so Terraform fails with an inconsistent-result error. Open, 1 thumbs-up.
  - [first-hand; Flagsmith; 2024-07] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/153 - User in a multi-environment, cross-team pipeline needed to reference flags and segments created outside Terraform; 1 thumbs-up; data sources shipped two years later in v0.12.0 (Aug 2026).
  - [first-hand; Flagsmith; 2025-11] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/201 - New adopter plans for developers to create flags in Terraform in the same PR as the consuming code, with values managed in the dashboard under change requests. 4 comments, closed after clarification.
  - [second-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/219 - Maintainer proposal for a resource that owns the complete set of segment overrides for a flag and environment; calls the current import route error-prone. Open, 0 comments.
  - [second-hand; Flagsmith; 2024-05] https://github.com/Flagsmith/flagsmith/discussions/3983 - Staff-opened discussion: some users have asked for a pure GitOps workflow with environment definitions held entirely in code. 2 upvotes, 1 comment pointing at Terraform.

### S5-14 - Flags managed as code in Terraform drift from the dashboard
- Problem: Teams that manage flags in Terraform or OpenTofu want every change reviewed in a PR, but the dashboard stays editable, the provider cannot express every dashboard state, and existing resources are hard to import. A rename in the UI breaks state, plans succeed and applies fail, and parts of the lifecycle still need side scripts.
- Who: Platform-minded engineers; one manages several hundred flags in Terraform, others are just starting (configured in the UI first, then moving to Terraform) | Frequency: per release | Small-team relevance: medium - flags-as-code is more common on platform-minded teams, though two reporters were small teams just adopting the…
- Today: Editing the state file by hand; guessing import IDs; side scripts next to Terraform; agreeing not to touch the dashboard.
- Rated strong: Independent first-hand reports against three vendors' providers, including the most-reacted issue in LaunchDarkly's provider repo.
- Flagsmith (partial): The Terraform docs page shows only a `flagsmith_feature` resource with import; segments, per-environment states and handling of dashboard edits are not mentioned (page checked).
- Competitors: All four vendors ship Terraform providers with the gaps above; LaunchDarkly's v3 provider added a plan-time warning for prerequisite deletion; Vercel Flags keeps definitions in code.
- Agent (yes): An agent compares the flag configuration declared in git with live Flagsmith state (CLI `--json`), explains each difference in plain words, and proposes either a PR that updates the files or a Flagsmith change that restores the declared state. It detects and explains by itself; a human picks the direction and approves the write.
- Evidence (10 entries):
  - [first-hand; LaunchDarkly; 2026-06] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/482 - Provider could not represent a state the dashboard allows (no off variation set); 16 thumbs-up, the most in that repo; 3 comments.
  - [first-hand; LaunchDarkly; 2025-12] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/372 - Deleting a flag used as a prerequisite passes plan and then fails apply with a 409, breaking the deployment pipeline; 2 thumbs-up, 3 comments.
  - [first-hand; LaunchDarkly; 2024-07] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/215 - Cannot deprecate a flag from Terraform; a commenter who manages several hundred flags says they cannot practically use the option; 3 thumbs-up, 4 comments.
  - [first-hand; DevCycle; 2025-04] https://github.com/DevCycleHQ/terraform-provider-devcycle/issues/174 - Changing an environment's name or key in the UI breaks Terraform state with a 404; the fix was manual state surgery; open since Apr 2025.
  - [first-hand; DevCycle; 2025-04] https://github.com/DevCycleHQ/terraform-provider-devcycle/issues/175 - Provider has no import capability; open since Apr 2025.
  - [first-hand; DevCycle; 2026-01] https://github.com/DevCycleHQ/terraform-provider-devcycle/issues/201 - Wants feature status managed in Terraform; says doing half with Terraform and half with a separate script feels wrong; open, 2 comments.

### S8-11 - Dashboard edits and Terraform state drift apart
- Problem: A team that manages Flagsmith flags in Terraform still has people changing things in the dashboard. Overrides added in the UI are not removed on the next apply, a feature deleted in the console breaks the plan, and some states the UI can produce cannot be expressed in the provider. Nobody gets a list of what was changed outside code.
- Who: Platform-minded engineers at teams using Terraform as the source of truth; one reporter keeps .tf files in GitHub while letting users experiment in the dashboard. | Frequency: weekly | Small-team relevance: medium - only teams that already put flags in Terraform; several Flagsmith reports come from one customer
- Today: Import the stray resources by hand; state surgery; tell people not to use the dashboard.
- Rated strong: Repeated first-hand reports on Flagsmith's own provider in 2023 and 2026, and the same pattern on two other providers.
- Flagsmith (partial): The provider manages features, feature states, segments, tags, multivariate options, projects and environments. It does not detect or reconcile out-of-band dashboard changes; a single-source-of-truth override resource is proposed.
- Competitors: No vendor was found with a drift report between IaC state and the live account; LaunchDarkly and others fix individual modelling gaps.
- Agent (yes): A drift reporter reads the Terraform state or plan and the live project through the CLI, lists every difference with who changed it (audit log, where the plan has it), and offers two fixes per item: a PR that adopts the change into HCL, or an API call that reverts it. A person picks; the tool never applies on its own.
- Evidence (7 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/212 - Closed, 6 comments: Terraform is their source of truth, but segment overrides added in the UI survive `terraform apply`; staff confirm this is how the provider works.
  - [first-hand; Flagsmith; 2023-03] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/68 - Closed, 3 comments: deleting a Terraform-managed feature in the console crashed the provider; reporter calls it game-breaking.
  - [first-hand; Flagsmith; 2026-02] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/206 - Closed, 9 comments: segment overrides created through Terraform did not appear in the Flagsmith UI.
  - [first-hand; DevCycle; 2025-04] https://github.com/DevCycleHQ/terraform-provider-devcycle/issues/174 - Open, 1 comment: renaming an environment in the UI breaks Terraform state; the fix is manual state surgery.
  - [first-hand; LaunchDarkly; 2026-06] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/482 - Closed, 16 thumbs-up, 3 comments: the UI lets the off variation be 'not set' but the provider could not model it.
  - [first-hand; LaunchDarkly; 2023-06] https://github.com/launchdarkly/terraform-provider-launchdarkly/issues/151 - Closed, 14 comments: a dynamic block makes unrelated environments show up as changes.

### S8-13 - No reviewable flags-as-code workflow short of Terraform
- Problem: A team wants flag definitions in a file in the repository, changed by pull request, with a plan that shows the diff and an apply on merge. With Flagsmith the only declarative route is Terraform, which many product teams do not run. Without it, flag changes are dashboard clicks with no review.
- Who: Engineering teams that manage everything else through Git; one Unleash commenter provisions fresh environments per tenant and calls the gap a deal breaker. | Frequency: continuous | Small-team relevance: medium - attractive to Git-centric startups; others are content with a dashboard
- Today: Terraform; a home-made script against the API; or dashboard only.
- Rated strong: Requests with 6 and 7 thumbs-up on two vendors, a Flagsmith discussion acknowledging user asks, and three file-first products built around the idea.
- Flagsmith (partial): Terraform provider only. The CLI writes a `flagsmith.json` binding and can output the environment document, but there is no manifest with plan and apply.
- Competitors: Flipt and GO Feature Flag store flags as files in Git; the OpenFeature CLI has manifest `pull`, `push --dry-run` and `compare`; LaunchDarkly offers Terraform and Crossplane.
- Agent (yes): A manifest file per project with `plan` (diff against the live project through the CLI) and `apply` on merge; the pull-request review is the approval. An agent drafts manifest changes from a prompt and flags dashboard edits made outside the file. Apply to production runs only from a merged PR.
- Evidence (7 entries):
  - [first-hand; GrowthBook; 2024-11] https://github.com/growthbook/growthbook/issues/3326 - Closed, 7 thumbs-up, 2 comments: asks for a Terraform or Pulumi provider to cut ClickOps; a user points to a community provider; moved to a discussion.
  - [first-hand; Unleash; 2024-03] https://github.com/Unleash/terraform-provider-unleash/issues/126 - Open, 6 thumbs-up, 7 comments: the provider deliberately has no flag resource; users want one because they manage everything in Terraform, and one calls it a deal breaker.
  - [second-hand; Flagsmith; 2024-05] https://github.com/Flagsmith/flagsmith/discussions/3983 - 2 upvotes, opened by Flagsmith staff: some users have asked for a pure GitOps workflow with environment definitions stored in code; a colleague replies that Terraform overlaps.
  - [second-hand; PostHog; 2025-07] https://github.com/PostHog/posthog/issues/34877 - Open, 2 thumbs-up, 0 comments (author's affiliation not confirmed): teams with a project per environment recreate flags by hand; asks for a provider or CLI to define config as code and promote it.
  - [second-hand; Flipt; 2023-05] https://github.com/orgs/flipt-io/discussions/1652 - 5 upvotes, by the Flipt team: filesystem backends for GitOps, since shipped.
  - [second-hand; OpenFeature; unknown] https://github.com/open-feature/action - README: compares the flag manifest in Git with a remote source to give GitOps for flags.

### S2-05 - Flags cannot be managed as reviewed code (Terraform or Git)
- Problem: A team that manages all infrastructure in Terraform or wants flag changes to go through pull requests cannot do so for flags: the vendor's Terraform provider deliberately has no flag resource, so flags are the one thing changed by hand in a UI with no review. Teams script the admin API in migration style instead and hit rollback problems.
- Who: Platform and infrastructure engineers; teams that want pull-request review on flag changes; size not stated | Frequency: per flag | Small-team relevance: high - a pull request is the approval workflow small teams already have, and Flagsmith's Free plan has no change reques…
- Today: Scripts against the admin API run as migrations; managing flags in the UI outside the IaC repo; choosing a Git-native tool.
- Rated strong: Top-voted open request on the Unleash Terraform provider, open over two and a half years, plus independent Git-workflow requests on Flipt.
- Flagsmith (exists): Flagsmith has a Terraform provider with feature, feature_state, mv_feature_option, segment, tag, project and environment resources (docs/resources listing read through gh). No Git-native sync was found; not checked further.
- Competitors: Flipt v2 is Git-native: flags are files, environments can be branched, and merge proposals (Pro) follow the pull-request model. Unleash's Terraform provider omits a flag resource by design.
- Agent (maybe): An agent could turn a requested flag change into a pull request against a flags-as-code repo, with the Terraform plan as the diff, so PR review is the human approval; it applies after merge and reports the result.
- Evidence (5 entries):
  - [first-hand; Unleash; 2024-03] https://github.com/Unleash/terraform-provider-unleash/issues/126 - Open since 2024-03, 6 thumbs-up, 7 comments. Users want flags in Terraform; one needs only kill-switch existence plus data sources; the provider README says flags are deliberately unsupported; maintainer marked it as tracked internally in 2026-11.
  - [first-hand; Unleash; 2022-07] https://github.com/Unleash/unleash/issues/1793 - Team manages Unleash config through source-controlled migration scripts calling the API; a failed migration cannot be rolled back because archived names cannot be reused.
  - [first-hand; Flipt; 2023-04] https://github.com/orgs/flipt-io/discussions/1487 - User asks for audit history, RBAC and change requests; maintainer replies the Git backend provides history, CODEOWNERS and pull-request review.
  - [first-hand; Flipt; 2024-09] https://github.com/orgs/flipt-io/discussions/3496 - Wants each application to deploy its own flag config alongside the app and have the server combine them.
  - [second-hand; Flipt; 2023-12] https://github.com/flipt-io/flipt/issues/2497 - Maintainer epic on UI writes for Git backends, 5 hearts; a user comment (2 reactions) prefers conflict handling through Git and PR checks.

### S3-39 - Managing the flag platform as code is second-class
- Problem: A platform-minded team wants flags, environments, metrics and the instance's own bootstrap defined in code and applied through CI. Official infrastructure-as-code support is missing or community-run, two-way Git sync is declined, and parts of the product cannot be configured from files.
- Who: DevOps and platform engineers, often self-hosting on Kubernetes. Team size not stated. | Frequency: continuous | Small-team relevance: low - infrastructure-as-code for the flag platform is a platform-team habit; small teams usually click
- Today: Community Terraform providers; REST scripts; clicking through the UI.
- Rated moderate: A 7-thumbs-up request and three related first-hand asks; the vendor has declined part of it.
- Flagsmith (partial): Flagsmith publishes a Terraform provider (known from earlier work, not re-verified this round), and a 'pure GitOps workflow' request sits in its Discussions (research/01).
- Competitors: GrowthBook: REST API, new CLI with full API coverage, config.yml for some objects, community Terraform provider. FeatBit has a Terraform provider repository.
- Agent (maybe): A reconciler: desired state in a repo file, the tool computes the plan against Flagsmith and applies it after a person approves the plan. That is conventional tooling; the agent part is only explaining the plan.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2024-11] https://github.com/growthbook/growthbook/issues/3326 - User-filed, 7 thumbs-up: a Terraform or Pulumi provider to reduce 'ClickOps'; a 2026 commenter points to a community provider. Closed September 2026 into a discussion.
  - [first-hand; GrowthBook; 2023-05] https://github.com/growthbook/growthbook/issues/1310 - Open, user-filed: deploying on Kubernetes, they cannot bootstrap the organisation declaratively. 2 comments; a 2026 audit note says it is still valid.
  - [first-hand; GrowthBook; 2025-05] https://github.com/growthbook/growthbook/issues/4067 - User-filed: fact tables, the preferred way to define metrics, cannot be set through config.yml when self-hosting. 1 thumbs-up; closed September 2026.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/6814 - Staff thread asking whether an official Terraform/Pulumi provider is needed and what people currently do by clicking. 1 upvote, 1 comment.
  - [second-hand; GrowthBook; 2025-10] https://github.com/growthbook/growthbook/issues/4702 - Staff-relayed request for two-way Git sync of flag values; closed September 2026 with the maintainer saying it is not planned and GrowthBook stays the source of truth.

### S8-12 - Bringing existing flags under Terraform means hand-writing HCL and imports
- Problem: A team that started in the dashboard and now wants flags in Terraform has to write a resource block and an import for every existing feature, state and segment, looking up UUIDs and numeric ids one at a time. Imports have crashed or needed undocumented ids.
- Who: Engineers adopting infrastructure as code after starting in the UI. | Frequency: one-off | Small-team relevance: medium - happens once, when a growing team formalises its setup
- Today: Write HCL by hand; turn on the dashboard's JSON view to find ids; recreate resources instead of importing.
- Rated moderate: First-hand reports on three providers, but each is a one-off migration task with few reactions.
- Flagsmith (partial): Import exists and data sources for feature, organisation, project, segment and user were added. Nothing generates configuration from a live project.
- Competitors: None found that generates HCL from an existing account.
- Agent (yes): A generator reads a project through the API and writes resource blocks plus `import` blocks, then runs `terraform plan` to show a zero-change plan as proof. Generation is automatic; a person reviews and merges the PR.
- Evidence (5 entries):
  - [first-hand; Statsig; 2026-03] https://github.com/statsig-io/terraform-provider-statsig/issues/13 - Open, 1 comment: they configured Statsig in the UI and want to move it under Terraform; import of environments failed until they guessed an id format.
  - [first-hand; DevCycle; 2025-04] https://github.com/DevCycleHQ/terraform-provider-devcycle/issues/175 - Open, 1 comment: the provider has no import capability.
  - [first-hand; Flagsmith; 2024-07] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/153 - Closed, 1 thumbs-up, 2 comments: a multi-environment, cross-team setup needs data sources to reference features created outside Terraform.
  - [first-hand; Flagsmith; 2023-04] https://github.com/Flagsmith/terraform-provider-flagsmith/issues/81 - Closed, 2 comments, title only: `flagsmith_feature_state` import crash (one of three import-crash issues filed in 2023).
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/third-party-integrations/ci-cd/terraform - Flagsmith's Terraform docs tell users to enable the JSON view in account settings to find the UUIDs and ids some resources need.

## B4. No snapshot, point-in-time view or undo for an environment's flag configuration

Nobody can see what an environment's flags looked like at a past moment, take a snapshot before a risky change, or roll the whole environment back. Export and import do not round-trip reliably enough to serve as a backup.

### S1-39 - No snapshot or undo for an environment's flag configuration
- Problem: If someone deletes an environment, runs a destructive import, or makes a string of changes they regret, there is no straightforward way to put things back as they were. Exports are per environment, leave out segment overrides and expire after two weeks, and the CLI does not yet offer an undo for a mutation.
- Who: Administrators and developers on any plan; raised by Flagsmith's founder and engineers. | Frequency: per incident | Small-team relevance: medium - small teams have fewer guard rails against a mistaken delete, but also less configuration to lose
- Today: Ask support to restore a soft-deleted environment; recreate configuration from memory or screenshots; keep configuration in Terraform.
- Rated weak: Vendor-voiced only; no customer account of lost configuration was found.
- Flagsmith (unknown): Environments are soft-deleted with no restore in the UI. Feature versioning keeps per-flag history in v2 environments; not checked whether a one-click revert to an earlier version exists.
- Competitors: not checked
- Agent (yes): Before every change it makes, the agent saves the affected flag's full state (default, variants, overrides, priorities) to the repository, and takes a nightly snapshot of each environment. 'Undo the last change' or 'restore staging to Tuesday' then becomes a computed diff that a human approves.
- Evidence (3 entries):
  - [second-hand; Flagsmith; 2024-03] https://github.com/Flagsmith/flagsmith/issues/3621 - Staff: sometimes you want to recover an environment you deleted; environments are soft-deleted but there is no way to undelete one in the UI. Open since Mar 2024, 5 comments, a community attempt stalled.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith-cli/issues/65 - Planned CLI work: show the diff when confirming a mutation and hint an undo command afterwards. Open, so neither exists today.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/administration-and-security/data-management/bulk-import-and-export - Docs: the destructive overwrite import strategy should be used with caution; exports omit segment overrides and are available for only two weeks.

### S2-21 - No way to see flag state at a past moment
- Problem: During an investigation someone asks what the flags looked like at a given time, or wants all changes in a project in one place, or wants to roll a set of changes back together. The tool offers a per-flag event log; reconstructing a past state means replaying events by hand.
- Who: Developers and operators investigating behaviour after the fact; size not stated | Frequency: per incident | Small-team relevance: medium - useful in any incident; Flagsmith's audit history is a paid feature, so a small team has nothing to replay
- Today: Read the event log up to the timestamp; keep periodic JSON exports; rely on memory.
- Rated moderate: Four first-hand requests in one vendor; none in Flipt, where Git history answers it.
- Flagsmith (partial): Audit log endpoints and per-flag versions exist (research/01); audit history is effectively absent on Free. A point-in-time environment view was not found; not checked in docs.
- Competitors: Unleash has an event log with project scope and search but no snapshot; in Flipt the Git history is the state at any commit.
- Agent (yes): Take scheduled snapshots of each environment into Git, or rebuild state at time T from the audit log; diff any two points and propose reverting chosen flags. Snapshots and diffs are autonomous; a revert needs approval.
- Evidence (4 entries):
  - [first-hand; Unleash; 2024-10] https://github.com/orgs/Unleash/discussions/8577 - Asks for a snapshot or historical view of toggles at a past date and time for an environment; maintainer confirms no built-in support and suggests replaying events.
  - [first-hand; Unleash; 2022-09] https://github.com/Unleash/unleash/issues/2060 - 5 comments. Finds it painful to track date-wise logs flag by flag and wants project-level history in one place.
  - [first-hand; Unleash; 2018-02] https://github.com/Unleash/unleash/issues/302 - Wants to mark the current state, diff against it and roll a set of changes back.
  - [first-hand; Unleash; 2022-06] https://github.com/Unleash/unleash/issues/1695 - Team exports all toggles to a bucket so they can roll back after an error.

### S2-03 - Export and import do not round-trip reliably
- Problem: An engineer who relies on export/import to back up, restore or move flag configuration finds that the exported file fails validation or import, that the errors depend on what is already in the target, or that an import option wipes environments or API keys. The failure shows up at import time, which is when the backup was needed.
- Who: Self-hosting developers and platform engineers; one reporter backs up about 40 toggles to a cloud bucket with a Python script | Frequency: one-off | Small-team relevance: medium - mostly bites self-hosters who use export as their backup or seeding path
- Today: Hand-edit the exported file; write custom backup scripts against the admin API; re-run imports until they pass.
- Rated strong: Six threads read, several with 9 to 21 comments, across both vendors.
- Flagsmith (partial): Bulk import/export exists; the docs say it omits segments, segment overrides, tags, owners, schedules and custom fields, that exports expire after two weeks, and that the 'Overwrite Destructive' strategy replaces target state including overrides. Round-trip bugs not checked.
- Competitors: Flipt added a CUE schema and 'flipt validate'; Unleash replaced its old state import with environment import/export plus a validate endpoint.
- Agent (maybe): A tool could dry-run an import against the target and report what would be created, overwritten or dropped, and round-trip-check each export so a backup is known good. The human approves the real import.
- Evidence (7 entries):
  - [first-hand; Flipt; 2023-11] https://github.com/flipt-io/flipt/issues/2421 - 5 comments. Config built in the UI with JSON-list attachments exported fine but failed validate and import.
  - [first-hand; Flipt; 2023-09] https://github.com/flipt-io/flipt/issues/2086 - 9 comments. Import reports an error that validate does not, and a second run of the same import reports nothing.
  - [first-hand; Flipt; 2023-04] https://github.com/flipt-io/flipt/issues/1553 - 21 comments, 1 thumbs-up. Export over an existing file dropped existing flags and did not add new ones.
  - [first-hand; Unleash; 2022-06] https://github.com/Unleash/unleash/issues/1695 - 14 comments. Author backs up toggles as JSON to a bucket for rollback; restoring through the API created toggles with only their names.
  - [first-hand; Unleash; 2023-05] https://github.com/Unleash/unleash/issues/3662 - Import of an export from another instance on the same version failed when features used tags; fixed in 4.23.2.
  - [first-hand; Unleash; 2023-04] https://github.com/Unleash/unleash/issues/3447 - Starting OSS with drop-before-import removed the development and production environments, leaving the instance unusable.

## B5. Per-pull-request preview environments have no matching flag configuration

Teams with a preview deployment per pull request cannot give each one its own flag state without creating and deleting flag environments by hand.

### S2-25 - Per-pull-request preview environments are too many to manage by hand
- Problem: A team that creates a preview environment for every pull request cannot reasonably create and maintain a matching flag environment for each. They want a way to set flags per preview, for example an override in the URL, without touching shared configuration.
- Who: A developer on a team using per-PR previews; size not stated | Frequency: per release | Small-team relevance: medium - per-PR previews are common at startups on modern hosting platforms
- Today: A context field naming the preview and a constraint per flag; a private flag server per developer.
- Rated weak: One direct first-hand request and one older related thread; the rest is vendor documentation.
- Flagsmith (partial): Environments can be cloned through the CLI and API (research/01); automation per pull request was not checked.
- Competitors: Flipt v2 has branched environments backed by Git. Unleash suggests constraints on a context field.
- Agent (yes): A CI bot clones an environment when a pull request opens, sets the flags named in the PR description, comments the environment key, and deletes it on merge. Non-production, so it can run without approval.
- Evidence (3 entries):
  - [first-hand; Unleash; 2023-05] https://github.com/orgs/Unleash/discussions/3816 - Asks for a recommended way to handle one preview environment per pull request; told to use constraints on a context field.
  - [first-hand; Unleash; 2019-02] https://github.com/Unleash/unleash/issues/389 - 2 thumbs-up, 8 comments. Asks how to handle local development: a private instance per developer, or a shared one that fills with garbage.
  - [second-hand; Flipt; unknown] https://docs.flipt.io/v2/introduction - Docs: any environment can be branched into a full copy to test flag changes without affecting production.

### S3-53 - Short-lived preview environments need isolated flag configuration
- Problem: A team spins up many temporary environments (per branch or per customer demo) and wants each to have its own flag state without cluttering the dashboard or being set up by hand.
- Who: One staff-relayed GrowthBook customer creating hundreds of environments a month. | Frequency: continuous | Small-team relevance: medium - preview deployments per pull request are common at startups; inferred, not stated
- Today: Share one environment and accept interference; scripts to clone and delete environments.
- Rated weak: A single staff-relayed request.
- Flagsmith (partial): The CLI has environment create, clone and delete (research/01), so the pieces exist; nothing manages their lifecycle. Not checked further.
- Competitors: GrowthBook added environment inheritance per a 2026 audit note (not verified).
- Agent (maybe): A CI step more than an agent: clone an environment when a preview deploy starts and delete it when the PR closes, with a report of leftovers.
- Evidence (1 entries):
  - [second-hand; GrowthBook; 2024-08] https://github.com/growthbook/growthbook/issues/2933 - Open; filed by GrowthBook support staff relaying a customer: they stand up hundreds of short-lived environments every month that need isolated configuration, and doubt the UI copes with more than a few. 1 thumbs-up, 1 comment; a 2026 audit note says part of i…

### S8-31 - Per-PR preview environments have no matching flag environment
- Problem: A team that spins up a preview deployment for each pull request has nowhere to set flags for just that preview. Previews share the development environment's flags, so testing a flag on one PR changes every other preview.
- Who: Teams using preview deployments; not stated. | Frequency: per release | Small-team relevance: medium - common at startups on Vercel-style hosting, but identity overrides often suffice
- Today: Share one environment; override per identity; hard-code values in the preview.
- Rated weak: Vendor documentation only; no first-hand request found.
- Flagsmith (partial): The CLI can clone, create and delete environments; nothing ties that to a PR's lifecycle.
- Competitors: LaunchDarkly integrates with environment-as-a-service providers; Flipt evaluates against a Git reference.
- Agent (yes): A GitHub Action clones an environment when a PR opens, passes its key to the preview deployment, applies any flag values declared in the PR description, and deletes the environment when the PR closes. It only touches environments it created, so it runs without approval.
- Evidence (3 entries):
  - [second-hand; LaunchDarkly; unknown] https://launchdarkly.com/docs/llms.txt - LaunchDarkly lists environments-as-a-service integrations (Okteto, Release, Roost.ai) that auto-create environments.
  - [second-hand; Flipt; unknown] https://docs.flipt.io/llms.txt - Flipt has a guide on evaluating with references for preview environments.
  - [second-hand; Flagsmith; unknown] https://github.com/Flagsmith/flagsmith-cli - CLI README: `flagsmith environment clone` exists, along with create and delete.

## B6. Flag values carrying JSON or config are saved without validation

A flag whose value is JSON, a number or a config string can be saved with the wrong shape or content. The error surfaces at runtime in the application.

### S1-02 - Flag values can be saved with the wrong shape or content
- Problem: Teams that store configuration (JSON, YAML, numbers) in flag values have no way to say what a valid value looks like. Anyone with edit rights can save a value the application cannot parse, and the mistake is only found at runtime. Teams that want to hand value editing to non-engineers or other teams cannot do so safely.
- Who: Platform or backend engineers who use flags for remote config; one wants to give control to external teams (graytonio), one validates in application code on every read (jxramos). Company size not sta… | Frequency: per flag | Small-team relevance: high - small teams lean on remote config heavily and have no reviewer to catch a malformed value
- Today: Validate in application code at read time; rely on change-request review; restrict who can edit values.
- Rated strong: Three independent customers asked for the same thing in 2022, 2024 and 2025, and it is the top open user-authored request by reactions (though only 4).
- Flagsmith (missing): The dashboard value editor has format modes (the issue thread mentions JSON, TOML, YAML and XML front-end validation) but there is no per-flag schema or regex and nothing on the API side. Issue #3457 is still open; no docs page for value validation appears in the docs sitemap.
- Competitors: General knowledge, not verified in this pass: GrowthBook supports JSON Schema validation of feature values (paid tier). Not checked for others.
- Agent (yes): The agent keeps a schema per flag (in the repo, or inferred from the current value and the code that reads it), checks every proposed value against it and against the previous value's shape, and refuses to write a value that fails. It validates on its own; a human approves the write and any schema change.
- Evidence (3 entries):
  - [first-hand; Flagsmith; 2024-02] https://github.com/Flagsmith/flagsmith/issues/3457 - Most thumbs-upped open user request in the repo: 4 thumbs-up, 5 comments, open since Feb 2024. Author wants regex or JSON/YAML validity checks so external teams can change values safely; a second user adds a +1 for JSON Schema.
  - [first-hand; Flagsmith; 2022-09] https://github.com/Flagsmith/flagsmith/issues/1441 - Earlier request from a different customer for a schema and allowed ranges on flag values; says their in-house config tool used JSON Schema. 6 comments; closed Apr 2024 in favour of #3457.
  - [first-hand; Flagsmith; 2025-10] https://github.com/Flagsmith/flagsmith/issues/6193 - Third user asks for an optional JSON Schema per flag so validation moves from runtime to configuration time; closed as duplicate of #3457.

### S2-22 - Flag values carrying JSON or config are not validated or typed
- Problem: Teams put JSON and other configuration in variant payloads. The tool accepts a non-JSON string in a JSON field or a shape the code does not expect, and the error appears at runtime when the application parses it. There is no schema, and client code has no types for flags or payloads.
- Who: Developers using flags for remote configuration; one company using flags 'throughout' | Frequency: per flag | Small-team relevance: high - startups lean on flags as remote config and have no review step for values
- Today: Validate in application code; paste JSON through an external linter; hand-written types.
- Rated strong: Seven threads over five years, with the vendor acknowledging the schema gap in 2026.
- Flagsmith (unknown): Flagsmith values are typed as string, number, boolean or JSON (docs); schema validation was not found and not checked further. research/01 lists a pre-flight value check as a gap.
- Competitors: Unleash 8.3's changelog lists a 'feature schema modal' and its Next.js SDK has an experimental type generator; Flipt had an experimental 'typed' generator, now archived.
- Agent (yes): Before a value change is approved, parse it, compare its shape with the previous value and with how the code reads it, and block on mismatch; generate typed accessors for the flags a repo uses. Checks are autonomous; the human approves the change.
- Evidence (7 entries):
  - [first-hand; Unleash; 2021-08] https://github.com/Unleash/unleash/issues/928 - 8 comments. A variant of type JSON was saved with a plain string and failed when parsed in code; asks for validation on save.
  - [first-hand; Unleash; 2026-02] https://github.com/orgs/Unleash/discussions/11383 - 2 upvotes; maintainer reply has 3. Proposal for dynamic config; maintainer says variant payloads are close but lack schema support and links a proof-of-concept branch.
  - [first-hand; Unleash; 2023-07] https://github.com/Unleash/unleash/issues/4350 - Request for variant payloads to conform to a schema so SDKs can be type safe; closed 2026-03, a month after a maintainer said elsewhere that schema support did not exist yet.
  - [first-hand; Unleash; 2023-08] https://github.com/Unleash/unleash/issues/4565 - 1 thumbs-up. Generate available flags and variants from the instance to strictly type client code; closed 2026-03.
  - [first-hand; Unleash; 2023-08] https://github.com/orgs/Unleash/discussions/4450 - 2 upvotes, 5 comments. The JSON editor for variants is a plain text box; author with long JSON wants resize, prettify and tabs.
  - [first-hand; Unleash; 2023-02] https://github.com/orgs/Unleash/discussions/2878 - User comment (2 upvotes) asking for dynamic config beyond booleans.

### S3-29 - Invalid flag configuration is accepted with a warning, serving wrong values
- Problem: An engineer pushes a flag file or value that does not match the schema. The service logs a warning, loads it anyway, and applications receive defaults or even values from unrelated flags. Validation exists as a separate CLI or library, so it is only run by teams that wired it into CI.
- Who: Platform and backend engineers on flagd and GO Feature Flag; one requester plans for thousands of teams, others are single teams. | Frequency: per flag | Small-team relevance: medium - file-based tools are popular with small teams; the endpoint request comes from a very large organisation
- Today: Run a linter in CI; write a custom validation step; find out in production.
- Rated strong: Five first-hand reports across two tools over two years, plus a maintainer summary of the inconsistency.
- Flagsmith (partial): Flagsmith is not file-based, so schema-invalid files do not arise, but flag values themselves are unvalidated: 'Feature Value Validation Settings' is among its most thumbs-upped open requests (#3457, per research/01).
- Competitors: GO Feature Flag: goff-cli lint and a relay-proxy validation endpoint (2026). flagd: published JSON schema, playground. GrowthBook: JSON Schema validation on flag values, extended to string and number flags in v5.0.
- Agent (yes): A pre-change check: before a flag value is saved, the agent validates it against a schema kept in the repo or against the shape of the previous value and of the code's fallback, and blocks or warns. It checks on its own; a person approves overrides.
- Evidence (6 entries):
  - [first-hand; OpenFeature; 2024-12] https://github.com/open-feature/flagd/issues/1487 - Open, 2 thumbs-up, 3 comments: a config that violates the schema produces a log warning and is accepted 'nevertheless without error'; asks for an option to reject it.
  - [first-hand; OpenFeature; 2025-10] https://github.com/open-feature/flagd/issues/1819 - Open bug: flags with unsupported array variants were served anyway and queries returned non-deterministic values from other, unrelated flags. 1 comment.
  - [first-hand; GO Feature Flag; 2026-10] https://github.com/thomaspoignant/go-feature-flag/issues/6351 - User-filed: the linter is the only way to validate a flag file, so tools must embed the Go module or shell out; asks for a validation endpoint. Closed November 2026 as implemented. 3 comments.
  - [first-hand; GO Feature Flag; 2025-11] https://github.com/thomaspoignant/go-feature-flag/issues/4201 - User-filed: their team stores flags as JSON and wants programmatic validation before the client loads them, because an invalid flag errors at runtime. Closed with an example. 2 comments.
  - [first-hand; GO Feature Flag; 2024-07] https://github.com/thomaspoignant/go-feature-flag/issues/2090 - User-filed bug: when validating a config, the useful YAML error was overwritten by a generic one. Fixed the next day. 4 comments.
  - [second-hand; OpenFeature; 2026-10] https://github.com/open-feature/flagd/issues/2112 - Open, maintainer-filed: implementations only warn on invalid config; strict mode exists in Java and JS, not in .NET or Go, and Python has no schema validation. 1 comment.

### S4-29 - JSON payloads are edited by hand with nothing checking them
- Problem: Flags carry JSON payloads used as remote configuration. People type the JSON into a small text box, nothing validates it against what the app expects, other edits to the flag or its experiment wipe it, and agents cannot set it at all. A malformed or missing payload reaches production as a runtime error.
- Who: Developers using flags as remote config; forum posters; an outside MCP user | Frequency: per flag | Small-team relevance: medium - remote config through flags is a common shortcut at small companies with no config service
- Today: Keep the canonical JSON in a file and paste it in; add defensive parsing in the app; re-enter payloads after they disappear.
- Rated moderate: One voted bug, two MCP requests and three forum threads read by title; no single strong source.
- Flagsmith (unknown): Not checked. Flagsmith flag values hold strings, numbers or JSON text; whether any schema check exists was not reviewed.
- Competitors: PostHog: a remote-config flag type and encrypted payloads, no schema validation found. Hypertune and Statsig dynamic configs have typed schemas (not checked in this slice).
- Agent (yes): Keep a JSON schema per flag in the repo. On any proposed value change the agent validates against the schema, shows a field-level diff per environment, and applies after approval; a CI check fails a PR whose code expects a field the current value lacks.
- Evidence (6 entries):
  - [first-hand; PostHog; 2025-08] https://github.com/PostHog/mcp/issues/97 - An outside user could not update a flag payload from Claude Code; open.
  - [first-hand, UNVERIFIED; PostHog; 2024-10] https://posthog.com/questions/what-could-cause-feature-flag-payload-to-be-reset - Forum thread asking what could reset a flag payload; 1 reply. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2024-10] https://posthog.com/questions/failed-to-edit-my-feature-flag-payload - Forum thread; 2 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2025-12] https://posthog.com/questions/payload-shape - Forum thread 'Payload shape'; 1 reply. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog/issues/52773 - Adjusting an experiment's distribution wiped the payloads on its flag; 2 thumbs-up, from a support ticket; fixed 2026-11.
  - [second-hand; PostHog; 2025-09] https://github.com/PostHog/mcp/issues/137 - 'Allow editing feature flag JSON payloads' in the MCP server; open, empty body.

### S4-17 - The API accepts flag definitions that later break evaluation
- Problem: The flag API stores definitions it does not validate. A script or internal tool that omits a field or sends the wrong type creates a flag that crashes the UI, and in several cases one such flag made every flag request for the whole project return an error, so all SDKs fell back to defaults.
- Who: Teams managing flags through scripts, internal tools or agents; a customer case relayed by PostHog | Frequency: one-off | Small-team relevance: medium - small teams script less, but agents now write through the same unvalidated API
- Today: Find the broken flag by hand and fix or delete it; add validation in the calling script.
- Rated moderate: Five vendor-filed issues in a year including a project-wide outage mode, tied to at least one customer incident; no user votes.
- Flagsmith (unknown): Not checked how strictly Flagsmith's API validates segment rules and multivariate weights.
- Competitors: PostHog is adding server-side validation and made the evaluator skip unparseable flags.
- Agent (maybe): An agent or CLI wrapper could validate a proposed flag or segment against the schema and a dry-run evaluation before sending it, and refuse to write on failure; value depends on Flagsmith's API having the same gap, which was not checked.
- Evidence (5 entries):
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog/issues/50084 - API does not validate flag filter structure; found when a customer's internal tool omitted a field and crashed the product; 12 comments, open.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/98879 - One unparseable property filter in one flag made every flag request for the team return HTTP 500; 'not a hypothetical failure mode'; fixed 2026-11 by skipping the bad flag.
  - [second-hand; PostHog; 2025-12] https://github.com/PostHog/posthog/issues/43729 - 'Flags API allows creating invalid flag definitions'; 5 comments, closed.
  - [second-hand; PostHog; 2026-03] https://github.com/PostHog/posthog/issues/49715 - API accepts empty filters that the UI rejects; 5 comments, closed.
  - [second-hand; PostHog; 2025-10] https://github.com/PostHog/posthog/issues/38896 - API allows a flag with empty condition sets; 1 thumbs-up, closed.

### S5-26 - Remote-config values are published without validation
- Problem: A remote-config value, often JSON, is edited in a dashboard text box and published straight to production. A typo, a missing field or the wrong type breaks the app at runtime, and people re-type the same values across environments and rules.
- Who: Engineers and non-engineers who edit configuration values; team size not stated | Frequency: per release | Small-team relevance: medium - common wherever non-engineers edit config; severity depends on how much config lives in flags
- Today: Paste the JSON through a validator first; defensive parsing with defaults in code; restrict who may edit; duplicate values by hand.
- Rated weak: Vendor changelogs and marketing; no first-hand issue was read in full. One vendor says customers asked for it.
- Flagsmith (unknown): Not checked whether Flagsmith validates JSON or typed values before saving.
- Competitors: ConfigCat: JSON validation and predefined variations. DevCycle: variable schemas. Reflag: typed payloads. Tggl: allowed-value constraints.
- Agent (yes): Before publishing a value change, an agent validates it against a schema inferred from how the code reads the flag (or a stored JSON Schema), diffs it against the current value in each environment, and warns or blocks. The check runs by itself; publishing waits for approval.
- Evidence (7 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Array Custom Data Type' 4 votes, 'Reusable Variable Schemas' 1.
  - [first-hand; Statsig; 2025-08] https://github.com/statsig-io/terraform-provider-statsig/issues/10 - '[statsig_dynamic_config] default_value type is incorrect'; open (seen in issue list only; body not read).
  - [second-hand; ConfigCat; 2026-07] https://github.com/configcat/docs/blob/master/website/docs/news.mdx - ConfigCat added optional JSON validation for text settings so invalid JSON cannot be published (Jul 2026).
  - [second-hand; ConfigCat; 2026-02] https://github.com/configcat/docs/blob/master/website/docs/news.mdx - ConfigCat's predefined variations entry opens with 'You asked for a structured way to reuse feature flag values' and lists preventing typos and invalid values.
  - [second-hand; DevCycle; 2025-09] https://devcycle.productlane.com/changelog - DevCycle added AI-drafted variable schemas built from a feature's current values (Sep 2025).
  - [second-hand; Reflag; unknown] https://github.com/reflagcom/docs/blob/main/product-handbook/type-safety.md - Reflag's generated types also check that a remote-config payload's shape matches what the code expects.

## B7. Changes that must happen together are made one flag at a time

A release that needs several flags flipped together, across services or repositories, is done as separate manual edits. There is no way to freeze flag changes during a critical period.

### S1-35 - Flags can only be changed one at a time
- Problem: A person who needs to change several flags together, for example everything belonging to one release or all flags carrying a tag, has to open and save each one. There is no bulk edit in the dashboard and no notion of a group of flags that ships or rolls back together.
- Who: Release owners in organisations that tie several flags to one release; raised by Flagsmith's solutions staff from customer conversations. | Frequency: per release | Small-team relevance: medium - small teams ship releases with a handful of related flags and do them by hand
- Today: Edit flags one by one; script the API; use one parent flag where possible.
- Rated weak: Mostly staff-voiced and closed without being built; one user comment on a related epic.
- Flagsmith (partial): Flag dependencies (GA Nov 2026) let one flag gate others within a project. Change requests can contain several flags through the API. No bulk edit in the dashboard and no release grouping; release pipelines (closed beta) move single flags through stages.
- Competitors: General knowledge, not verified in this pass: Unleash supports bulk enable, archive and tagging from the flag list; LaunchDarkly has release pipelines and prerequisite flags.
- Agent (yes): The agent takes a set (a tag, a list, 'everything for release 4.2') and a target state, shows the per-flag diff for the whole set, and applies it as one change request or one approved batch, with a recorded inverse so the set can be rolled back together.
- Evidence (3 entries):
  - [first-hand; Flagsmith; 2022-11] https://github.com/Flagsmith/flagsmith/issues/1674 - Dependent flags: a user asks whether one flag could switch on several others, like a keystone flag. Intra-project dependencies went GA Nov 2026. 4 thumbs-up, 8 comments.
  - [second-hand; Flagsmith; 2025-06] https://github.com/Flagsmith/flagsmith/issues/5717 - Staff: flags can only be managed individually in the UI and the API; a change request can hold several flags through the API but the UI cannot build one. Closed Nov 2026 in a clear-out of year-old internal issues.
  - [second-hand; Flagsmith; 2024-04] https://github.com/Flagsmith/flagsmith/issues/3826 - Staff: no grouping of features other than tags; asks for a release that groups flags so they deploy and roll back together. 1 heart, 2 comments; closed May 2025 when user research pivoted the idea into release pipelines.

### S6-23 - Flags that must be flipped together across repos
- Problem: One feature is often gated by a front-end flag and a back-end flag, or by flags in several services. The dependency is written down nowhere. Turning on one without the other breaks the feature, and removing one can re-enable something that conflicts with another.
- Who: Engineers on teams with a separate front end and API, or several services | Frequency: per release | Small-team relevance: medium - even a three-person team has a front end and an API with separate flags
- Today: Naming conventions, a note in the ticket, tribal knowledge, or nested 'flags for flags'.
- Rated moderate: One first-hand breakage and four first-hand descriptions of the coordination problem; research/08 has one more asking for automatic conflict detection.
- Flagsmith (unknown): Not checked whether Flagsmith supports prerequisite or dependent flags.
- Competitors: LaunchDarkly has prerequisite flags (not checked here).
- Agent (yes): The agent traces flagged front-end code to the endpoints it calls and the flags gating them, records the pairs, and warns when someone asks to enable or remove one without the other. It proposes an ordered plan (back end first, then front end); a human approves each flip.
- Evidence (6 entries):
  - [first-hand; none; 2026-06] https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m - Engineering manager: front-end and API features were gated by separate flags in two repos with an undocumented dependency; enabling the front-end flag alone broke the feature.
  - [first-hand; none; 2023-02] https://news.ycombinator.com/item?id=34707222 - Asks how to tie one flag to a cross-team feature rolling out across several projects; a per-app flag library broke down across services. (HN Algolia API, read twice.)
  - [first-hand; none; 2021-11] https://news.ycombinator.com/item?id=29282658 - Changes with sweeping incompatibilities or schema changes are hard to flag without conditionals everywhere. (HN Algolia API, read twice.)
  - [first-hand; none; 2020-10] https://news.ycombinator.com/item?id=24930641 - When a data structure changes, the consuming code and UI also have to go behind flags across the system. (HN Algolia API, single pass.)
  - [first-hand; none; 2024-06] https://news.ycombinator.com/item?id=40814787 - Built their own flag system and found it less useful when many services and APIs must change together. (HN Algolia API, single pass.)
  - [second-hand; LaunchDarkly; 2024-04] https://blog.devcycle.com/netlifys-migration-to-devcycle-from-launchdarkly/ - Vendor case study: Netlify built nested 'flags for flags', and a naming convention was the only way to tell them apart, which a senior developer says confused the team.

### S2-37 - No way to freeze flag changes during critical periods
- Problem: During a sales peak, a database migration or an incident, administrators want every flag change blocked while SDKs keep working. Without a freeze they rely on announcements and trust, and automations keep writing.
- Who: Instance administrators; reported by the vendor as a common request | Frequency: per incident | Small-team relevance: low - a small team can agree a freeze verbally, though an agent with write access changes that
- Today: Announce a freeze in chat; revoke write tokens temporarily.
- Rated weak: Only vendor-reported demand; no first-hand request was found.
- Flagsmith (unknown): Not checked.
- Competitors: Unleash has a maintenance mode that makes the admin side read-only while SDKs continue to fetch.
- Agent (yes): An agent with write access should read a freeze calendar or an incident flag and refuse or queue changes during it, telling the requester why. Lifting the freeze is a human action.
- Evidence (2 entries):
  - [second-hand; Unleash; 2023-01] https://github.com/orgs/Unleash/discussions/2878 - Vendor comment (2 upvotes): a common request from admins is a maintenance mode to lock updates during events such as Black Friday or migrations.
  - [second-hand; Unleash; 2022-12] https://github.com/Unleash/unleash/issues/2699 - Vendor issue specifying maintenance mode: lock all changes, UI read-only, client API unaffected; shipped in 4.22.

