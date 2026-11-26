# Chunk G: Migration, onboarding, agent tooling, other

Each problem statement below merges several collected statements (the members). Up to six evidence entries are shown per member, first-hand and verified ones first; the full entries are in the slice files `../S*.json` under the member ID.

## G1. Outgrowing env-var, YAML or database-table flags and migrating by hand

A small team starts with flags in environment variables, a config file or a table, outgrows it, and then moves every flag and call site to a platform by hand.

### S6-04 - Outgrowing env-var, YAML or table flags, then migrating by hand
- Problem: A startup's flags begin as environment variables, a YAML file or a database table. As it grows, flipping one needs a redeploy or rebuild, two patterns coexist in the code, there is no targeting, audit trail or view of what is on, and behaviour differs between services. Moving to a flag service means finding every ad-hoc read and re-creating each flag and its per-environment value by hand.
- Who: Engineers at startups; speakers include a senior engineer at a tech startup (Kin), two solo founders, and several commenters describing homegrown systems | Frequency: one-off | Small-team relevance: high - env vars and a table are where small teams start, and the speakers here are startups and solo founders
- Today: Wrapper functions, lint rules to force one access pattern, a tracking shim to see which env flags are read, then a gradual manual move to a library or service.
- Rated strong: Three detailed practitioner posts from startups and solo founders plus five HN accounts; research/08 section E has five more, mostly from larger companies.
- Flagsmith (partial): The API and CLI can create flags in bulk and there are feature import and export endpoints (research/01). Nothing found that reads env vars, YAML or a table and migrates the code.
- Competitors: none found for homegrown-to-vendor moves; vendor importers target other vendors.
- Agent (yes): An agent inventories ad-hoc flags in the repo (FLAG_ env lookups, YAML keys, table rows), proposes a mapping to Flagsmith flags with per-environment values, creates them, and opens a PR that routes reads through the SDK while still comparing against the old source. A human approves the mapping and the PR; removal of the old source is a second approved step.
- Evidence (10 entries):
  - [first-hand; none; 2026-08] https://www.kin.com/careers/tech-blog/from-yaml-to-flipper-the-evolution-of-feature-flag-tooling-at-kin/ - Kin (a startup) went YAML file, then env vars in a secrets manager, then Flipper. Two patterns coexisted and usage was hard to see, so they added a wrapper that reports reads to Datadog and a RuboCop rule. The author lists what env flags lack: targeting, grad…
  - [first-hand; none; 2026-05] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer went YAML file, DB row, third-party service (deleted after two weeks), then a Postgres table with a wrapper, admin page and audit log.
  - [first-hand; none; unknown] https://dev.to/raxxostudios/feature-flags-without-a-vendor-the-minimal-setup-i-ship-3md2 - Solo founder: changing an env-var flag triggers a rebuild of two to five minutes, which he calls unacceptable in an emergency, so emergency flags moved to an edge config store. Post dated Jul 9, year not shown.
  - [first-hand; none; 2024-10] https://news.ycombinator.com/item?id=41944171 - A single flags table works at first; as the flag count grows, reporting ends up in a messy spreadsheet (OpenFeature thread, 194 points, 64 comments). (HN Algolia API, read twice.)
  - [first-hand; none; 2025-08] https://news.ycombinator.com/item?id=44810256 - Own flag logic is trivial at first, then grows: distribution across services, broadcasting updates, caching, audit logs, rollouts, multi-platform. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-02] https://news.ycombinator.com/item?id=34707222 - django-waffle worked in a monolith but exposed coordination problems across services, one reason the commenter's company moved to LaunchDarkly around 2018. (HN Algolia API, read twice.)

### S3-38 - Moving flags in from config files or another vendor is manual
- Problem: A team adopting a flag platform has existing flags in configuration files, environment variables or another vendor. Recreating them with their targeting logic, then rewriting every call site, is done by hand.
- Who: Teams migrating; one FeatBit user is moving complex flags from Microsoft.FeatureManagement JSON files. Team size not stated. | Frequency: one-off | Small-team relevance: medium - startups outgrowing config-file flags are the natural case, but only one source says so directly
- Today: Manual recreation; one-off scripts; vendor importers where they exist.
- Rated moderate: One first-hand migration account plus vendor investment in importers; thin on direct complaints.
- Flagsmith (partial): A LaunchDarkly importer and feature import/export endpoints exist (research/01). Importers for config files or other vendors were not found; not checked beyond that.
- Competitors: GrowthBook: Statsig importer plus a coding-agent migrator; LaunchDarkly importer. OpenFeature: provider-neutral SDK reduces code rewrites.
- Agent (yes): The agent reads the existing flag definitions (config file or another vendor's export), proposes equivalent Flagsmith features and segments, and prepares the code changes at each call site as a PR. A person approves the mapping before anything is created, and reviews the PR.
- Evidence (4 entries):
  - [first-hand; FeatBit; 2024-12] https://github.com/featbit/featbit/discussions/680 - A commenter is trying to migrate 'very complex' flags from Microsoft.FeatureManagement JSON files with custom contextual filters into FeatBit. Thread has 2 upvotes, 3 comments.
  - [second-hand; OpenFeature; 2023-10] https://github.com/open-feature/ofep/issues/90 - Cross-provider CLI proposal lists flag export/import between providers and help with provider migrations in code among its use cases. 5 thumbs-up, 12 comments. Author's affiliation not verified.
  - [second-hand; GrowthBook; 2025-11] https://github.com/growthbook/growthbook/releases/tag/v4.2.0 - GrowthBook shipped a Statsig importer and code migration tool; the org also has a 'claude-statsig-to-growthbook-sdk-migrator' subagent repository (seen in the repo list).
  - [second-hand; GrowthBook; 2022-07] https://github.com/growthbook/growthbook/issues/443 - Open, 6 thumbs-up: export and import features between GrowthBook instances; a 2025 staff comment adds experiments (already cited in round 1).

## G2. Switching flag vendors means rewriting call sites and re-creating flags

Moving from one flag tool to another means inventorying flags, re-creating them, and rewriting every SDK call. Importers exist only for some sources and can silently change behaviour.

### S6-05 - Switching flag vendors means rewriting call sites and re-creating flags
- Problem: A team that leaves a flag vendor, usually over price, finds the vendor's SDK calls spread through the codebase. They have to re-create every flag, targeting rule and per-user state in the new tool, swap the calls, run both tools side by side and check they agree. Small teams do this more than once as vendors reprice or get acquired.
- Who: Engineering teams at startups and scale-ups: GitBook (10 to 30 engineers), Motion, Netlify, a small mobile team, and several HN commenters | Frequency: one-off | Small-team relevance: high - the moves are driven by cost at small scale, and a small team has no spare people for a multi-month migration
- Today: A vendor's importer for the flag definitions, a home-made abstraction layer or OpenFeature for the calls, custom scripts for user-level state, and weeks to months of gradual cut-over.
- Rated strong: Six first-hand accounts plus three vendor case studies with named customers; research/08 adds a commenter whose company used three flag services in five years.
- Flagsmith (partial): A LaunchDarkly import endpoint exists (research/01) and Flagsmith has OpenFeature providers and a blog guide on moving from LaunchDarkly to OpenFeature (search result, not opened). Nothing rewrites code or checks that old and new evaluations agree.
- Competitors: DevCycle has an open-source importer; Reflag offers a done-for-you migration; Statsig publishes a LaunchDarkly migration guide (search result, not opened).
- Agent (yes): An agent inventories the old vendor's SDK calls, imports flag definitions into Flagsmith, opens a codemod PR to OpenFeature or the Flagsmith SDK, then evaluates a sample of identities against both vendors and reports any flag that disagrees. A human approves the PR and the cut-over per environment.
- Evidence (10 entries):
  - [first-hand; LaunchDarkly; 2023-06] https://news.ycombinator.com/item?id=36153871 - Team found LaunchDarkly 'extremely expensive' and its calls spread through the codebase, so they built a GPT-4 based removal tool and published it (Show HN: LaunchDarkly Remover). (HN Algolia API, read twice.)
  - [first-hand; LaunchDarkly; 2022-06] https://news.ycombinator.com/item?id=31748961 - An in-house system needed one engineer; migrating it to LaunchDarkly took a team more than a year and support was poor. (HN Algolia API, read twice.)
  - [first-hand; GrowthBook; 2023-02] https://news.ycombinator.com/item?id=34707581 - Moved from a LaunchDarkly subscription costing thousands of dollars a month to a $29 GrowthBook plan with no loss of capability. (HN Algolia API, read twice.)
  - [first-hand; GrowthBook; 2025-04] https://news.ycombinator.com/item?id=43654405 - Team replaced Firebase feature flags with GrowthBook as part of moving anything that costs real money off Firebase. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-10] https://news.ycombinator.com/item?id=41942650 - Switching flag SaaS vendors means refactoring code; commenter values OpenFeature for that reason. (HN Algolia API, read twice.)
  - [first-hand; Statsig; 2025-09] https://news.ycombinator.com/item?id=45111944 - Implemented Statsig at two companies as a LaunchDarkly alternative; on its acquisition by OpenAI wonders how other customers will react (81-comment thread). (HN Algolia API, read twice.)

### S5-12 - Moving between flag vendors is mostly manual
- Problem: A team switching flag vendors, or leaving a home-grown system, must move flag definitions, targeting rules and segments, rewrite every SDK call, and rebuild permissions. Vendor importers accept almost only LaunchDarkly as a source, skip multivariate flags or rules they cannot map, and leave the code rewrite and the checking to the team.
- Who: Engineers leading a migration; one requester is moving off an in-house system; a small team (Thrive) lists 'easy to leave' as a buying criterion | Frequency: one-off | Small-team relevance: medium - rare per team, but acquisitions and shutdowns in 2025-26 made it topical and small teams have nobody to spare …
- Today: Run the vendor's import wizard for definitions and check by hand; write scripts against management APIs; put OpenFeature or an internal wrapper in front of the SDK; run two providers side by side.
- Rated moderate: Two first-hand voices; the weight comes from every vendor in the slice shipping an importer and documenting what it leaves out.
- Flagsmith (partial): Import-from-LaunchDarkly page: brings projects, environments, boolean and multivariate flags; segments, targeting rules, tags and permissions are not mentioned; no code rewrite; no other source vendors (page checked).
- Competitors: ConfigCat, Reflag, Statsig, DevCycle and Flagsmith each import from LaunchDarkly only. LaunchDarkly Labs pairs a Statsig-to-LaunchDarkly CLI with a coding-agent skill for the code rewrite.
- Agent (yes): An agent inventories the source vendor through its API, maps flags, segments and rules onto Flagsmith, lists what cannot be mapped, creates everything in a non-production Flagsmith environment, and drafts the SDK swap PR or an OpenFeature shim. Humans approve the rule translation and anything touching production; the agent then verifies by evaluating sample identities on both sides.
- Evidence (9 entries):
  - [first-hand; DevCycle; 2025-08] https://github.com/DevCycleHQ/feature-importer/issues/174 - Importer only supports LaunchDarkly; requester is migrating from an in-house system and asks for CSV input; told to script against the management API; 5 comments.
  - [first-hand; none; 2026-09] https://github.com/Thrive-feedback/Thrive-monorepo-2/issues/108 - A small team's selection criteria include being easy to leave, through OpenFeature or their own thin wrapper; open.
  - [second-hand; ConfigCat; unknown] https://github.com/configcat/docs/blob/master/website/docs/advanced/migration-from-launchdarkly.mdx - ConfigCat's guide says its wizard migrates flags and segments, and that there is no automation for changing application code or for teams and permissions.
  - [second-hand; Reflag; unknown] https://github.com/reflagcom/docs/blob/main/product-handbook/flag-import.md - Reflag's LaunchDarkly import skips multivariate flags and rules that explicitly serve false, and approximates some operators.
  - [second-hand; Statsig; unknown] https://github.com/statsig-io/migrations - Statsig's open migration script advises testing with 5-10 flags first and includes a delete-by-tag function to clean up after a failed migration.
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly-labs/statsig-to-ld - LaunchDarkly Labs CLI migrates definitions, metrics and targeting from Statsig and hands the SDK call rewrite to a bundled coding-agent skill.

### S8-27 - Switching vendors means rewriting every SDK call site by hand
- Problem: After flag definitions are imported, the application still calls the old vendor's SDK everywhere. Replacing initialisation, evaluation calls and context objects across a codebase is mechanical but large, and vendors have started publishing coding-agent helpers for it.
- Who: Developers at teams migrating flag vendors; not stated. | Frequency: one-off | Small-team relevance: medium - a small codebase is easier to convert, but there is nobody spare to do it
- Today: Search and replace; a wrapper layer; adopt OpenFeature first.
- Rated weak: Vendor repos only, read at description level; no first-hand account. May overlap slice S7.
- Flagsmith (missing): Nothing found in the Flagsmith organisation's repos.
- Competitors: LaunchDarkly Labs and GrowthBook publish Claude Code subagents for Statsig migrations.
- Agent (yes): A codemod agent maps the old SDK's calls to Flagsmith's or to OpenFeature with the Flagsmith provider, converts a module at a time, runs the tests, and opens PRs. It checks each converted key exists in Flagsmith. People review and merge.
- Evidence (3 entries):
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly-labs/statsig-to-ld-agent - Repo description (README not read): a Claude Code subagent to migrate from Statsig's SDK to LaunchDarkly's.
  - [second-hand; GrowthBook; unknown] https://github.com/growthbook/claude-statsig-to-growthbook-sdk-migrator - Repo description (README not read): a Claude Code subagent to migrate from Statsig's SDK to GrowthBook's.
  - [second-hand; DevCycle; unknown] https://github.com/DevCycleHQ/feature-importer - The importer README has a 'Code Migration' section.

### S7-32 - Moving flags and SDK calls from another vendor
- Problem: Switching flag vendors means inventorying flags, mapping concepts that do not line up, re-creating flags and rewriting every SDK call, then proving behaviour is unchanged.
- Who: Teams migrating between flag tools | Frequency: one-off | Small-team relevance: medium - startups switch tools more readily than enterprises
- Today: Vendor importers for flag definitions; manual code rewrite.
- Rated weak: Vendor material only; a Flagsmith spike on importing dependent flags from LaunchDarkly was seen by title only.
- Flagsmith (unknown): A LaunchDarkly importer exists (from earlier notes; not checked here). No agent-driven code migration found.
- Competitors: Unleash migration skill; a GrowthBook subagent repo for moving from Statsig's SDK (seen in the repo list only).
- Agent (yes): Inventory the old vendor's flags and read sites, create Flagsmith equivalents, rewrite calls on a branch, and run a parity check per flag. A person approves the mapping and merges.
- Evidence (2 entries):
  - [second-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-claude-skills - `migrate-gitlab-flags` skill: inventory, concept mapping, provisioning, SDK rewrite and behaviour-parity checks; manual invocation only.
  - [second-hand; OpenFeature; 2026-11] https://github.com/open-feature/mcp - The README lists code generation and migration among the server's purposes.

### S2-34 - Moving to a new flag tool or version is manual work
- Problem: A team switching from another vendor, a built-in flags feature or an older major version must inventory flags, map concepts, recreate configuration and rewrite every SDK call site. Text search misses aliased imports and argument-order differences, and users want a vendor-neutral API so the next move is cheaper.
- Who: Teams migrating from GitLab flags, LaunchDarkly, or between major versions; developers arriving at a company that already uses the tool | Frequency: one-off | Small-team relevance: high - startups outgrow home-made or built-in flags and have nobody to run a migration project
- Today: Text search and manual edits; vendor migration guides; running old and new side by side.
- Rated strong: Includes the single most-upvoted thread in the slice; migration pain shows up from several directions.
- Flagsmith (partial): Flagsmith has a LaunchDarkly importer and OpenFeature providers (research/01); rewriting call sites in code is not covered.
- Competitors: Unleash published OpenFeature providers and a Claude skill that migrates GitLab Feature Flags; Flipt has a LaunchDarkly-to-OpenFeature guide.
- Agent (yes): Inventory flags and call sites in a repo that uses another vendor, environment variables or home-made flags; create the equivalents in Flagsmith; rewrite call sites in a pull request. A human approves the mapping table before creation and reviews the PR.
- Evidence (6 entries):
  - [first-hand; Unleash; 2023-05] https://github.com/orgs/Unleash/discussions/3896 - 35 upvotes and 13 comments, the most-upvoted item found in either repo. Users ask for OpenFeature support; one calls it future table stakes and says it was among the first things they checked.
  - [first-hand; Unleash; 2023-05] https://github.com/Unleash/unleash-edge/issues/183 - 10 thumbs-up. Users on GitLab's built-in flags hit its rate limit of 500 requests per IP per minute and want to put Edge in front.
  - [first-hand; Unleash; 2025-04] https://github.com/Unleash/unleash/issues/9801 - 4 comments. Team migrating from proxy to Edge got 404s from the browser client until they generated a new token type.
  - [first-hand; Flipt; 2025-05] https://github.com/flipt-io/flipt/issues/3828 - User on the v2 announcement asks what migration looks like for those on a database backend.
  - [second-hand; Flipt; 2026-06] https://github.com/flipt-io/docs/issues/408 - Author of a lint tool points out the migration guide's text-search step misses aliased imports and the changed argument order between the two SDK APIs.
  - [second-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-claude-skills - README: a 'migrate-gitlab-flags' skill inventories flags, maps concepts, provisions them and changes SDK usage.

### S1-26 - Flags imported from LaunchDarkly can behave differently without warning
- Problem: A team migrating from LaunchDarkly runs the importer and gets a success message, but some flags now evaluate differently: boolean flags that were on but serving false come in inverted, segments with several rules match far fewer users because OR became AND, and fixed-variation rules on multivariate flags come in at zero percent. Nothing reports the mismatch, so it is found in production or not at all.
- Who: Teams migrating from LaunchDarkly to Flagsmith; reporters include outside developers using the importer and Flagsmith staff. | Frequency: one-off | Small-team relevance: medium - leaving LaunchDarkly for cost is a common move at Series A and B; a small team has no spare people to audit hu…
- Today: Spot-check flags by hand after import; fix segments and overrides manually; keep both systems running and compare.
- Rated strong: Four open correctness bugs, three first-hand from Oct and Nov 2026, against the feature with the most reactions in the whole repository.
- Flagsmith (partial): A built-in LaunchDarkly importer exists (the docs say it brings in flags and segments). It has no post-import verification and at least four open fidelity bugs; dependent flags are not imported (#8508).
- Competitors: General knowledge, not verified in this pass: GrowthBook, Statsig and DevCycle also ship LaunchDarkly importers. None found that checks the imported flags evaluate the same as the source.
- Agent (yes): After an import, the agent evaluates a sample of real and synthetic users against both LaunchDarkly and Flagsmith for every flag and environment and reports each disagreement with its cause. The comparison is read-only and automatic; proposed fixes to segments or overrides are approved by a human before cut-over.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2026-10] https://github.com/Flagsmith/flagsmith/issues/8721 - Outside user: importer merges every rule of a segment and its included users into one all-must-match rule, so imported segments match far fewer identities than the source. Open, 2 comments including two volunteers with fixes.
  - [first-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/issues/9033 - Outside user who ran the importer in their own project: a rule serving a fixed variation is imported as an override with 0% for every variation, so matching users get the control. Open, 1 comment.
  - [first-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/issues/9032 - Same user: imported segment overrides are linked to another environment's copy of the segment. Open, 1 comment.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/8047 - Staff bug: importer copies LaunchDarkly's on/off toggle into Flagsmith's enabled state and ignores the served variation, inverting flags that are on but serve false; the mismatch is silent and the import reports success. Open.
  - [second-hand; Flagsmith; 2023-06] https://github.com/Flagsmith/flagsmith/issues/2348 - The original LaunchDarkly importer request: 6 thumbs-up, joint highest in the repository, 9 comments; a commenter warned about the two meanings of LaunchDarkly's boolean toggle before it was built. Shipped Oct 2023.

### S8-26 - Migration importers are lossy and limited to LaunchDarkly
- Problem: A team moving to Flagsmith from another vendor gets an importer only for LaunchDarkly, and its output must be checked by hand: targeting rules have been imported with different logic from the source. Teams on Unleash, GrowthBook, PostHog or a homegrown system have no importer.
- Who: Teams switching flag vendors, often to cut cost; size not stated. | Frequency: one-off | Small-team relevance: medium - one-off, but it decides whether a small team can switch at all
- Today: Run the importer and compare flags by eye; rebuild by hand; write a script.
- Rated moderate: Flagsmith's docs tell users to verify the import by hand and three correctness bugs were opened in October and November 2026, but the reporters may be contributors reading the code rather than migrating customers.
- Flagsmith (partial): LaunchDarkly importer in the dashboard and API. No importer for other vendors and no verification step.
- Competitors: DevCycle, Statsig and Reflag import from LaunchDarkly; Statsig also publishes an Optimizely template; LaunchDarkly imports from other tools. No vendor was found with a parity check.
- Agent (yes): A migration verifier takes a sample of real or synthetic users, evaluates every flag in the source system and with `flagsmith evaluate --identity --trait`, and lists mismatches by flag and segment with the rule that differs. It can also import from other vendors' APIs or a JSON file. A person approves cutover flag by flag.
- Evidence (6 entries):
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/administration-and-security/data-management/import-from-launchdarkly - The LaunchDarkly importer page cautions that the data models differ, strongly recommends checking results by hand, and warns that import overwrites existing environments and flags.
  - [second-hand; Flagsmith; 2026-10] https://github.com/Flagsmith/flagsmith/issues/8721 - Open, 2 comments (author's role not confirmed; may be a contributor reading the code): the importer joins segment rules and included users with AND where LaunchDarkly uses OR, so imported segments match far fewer identities.
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/issues/9033 - Open, 1 comment, title only: importer sets 0 percent for every variation on multivariate rule overrides.
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/issues/9032 - Open, 1 comment, title only: importer links segment overrides to another environment's segment.
  - [second-hand; DevCycle; unknown] https://github.com/DevCycleHQ/feature-importer - README: imports environments, features and variables from another provider; supports one LaunchDarkly API version.
  - [second-hand; Statsig; unknown] https://github.com/statsig-io/migrations - README: script to migrate LaunchDarkly flags to Statsig; recommends starting with 5 to 10 flags in a test environment.

### S5-13 - SDK generation changes and vendor renames force rewrites
- Problem: Vendors replace SDK generations and rename products, and each time the customer rewrites imports, options and test helpers. Features the team relied on (overrides, local mode, mocks) are missing or renamed in the new package, and regressions show up only in CI or production.
- Who: Engineers who maintain the flag integration; includes open-source maintainers (Sentry's Python SDK, Vercel's flags adapters) | Frequency: one-off | Small-team relevance: medium - a small team absorbs each forced upgrade with no dedicated owner
- Today: Follow the migration guide by hand; pin the old version; write local shims for missing helpers.
- Rated moderate: Three first-hand reports plus vendor documentation of six major-version migrations in one year at a single vendor.
- Flagsmith (unknown): Not checked. The JS SDK page refers to `@flagsmith/cli` as the legacy CLI next to the newer Go CLI, so Flagsmith has at least one such transition of its own.
- Competitors: Vendors publish migration guides; LaunchDarkly Labs pairs a migration CLI with a coding-agent skill. No vendor found offering automated SDK-upgrade PRs.
- Agent (maybe): A coding agent could apply an SDK major-version migration as a PR and run the tests. Flagsmith API access adds little, so the fit with Track 02 is loose.
- Evidence (9 entries):
  - [first-hand; Statsig; 2024-05] https://github.com/statsig-io/js-client-monorepo/issues/1 - After moving to the new JS client the team could not find the override methods or the localMode option they used for tests and Storybook; 1 comment.
  - [first-hand; LaunchDarkly; 2024-08] https://github.com/launchdarkly/js-core/issues/538 - All tests failed after switching to the new SDK packages because the mock library does not cover them; 1 thumbs-up, 3 comments.
  - [first-hand; Statsig; 2025-04] https://github.com/statsig-io/statsig-server-core/issues/5 - User could not find how to set local mode in the new core SDK; it had been renamed; 1 comment.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/ldcli/issues/943 - A minor CLI release contained a breaking change that broke the reporter's setup; open.
  - [first-hand; Statsig; 2025-09] https://github.com/statsig-io/statsig-server-core/issues/20 - 'core dump after migrating from legacy python SDK, observed in GitHub Actions CI'; open, 3 comments (seen in issue list only; body not read).
  - [first-hand; Statsig; 2026-01] https://github.com/vercel/flags/issues/239 - Title asks to move the Statsig adapter from one Statsig server package to its replacement; open (seen in search results only; body not read).

### S2-27 - Upgrades and SDK differences silently change who gets what
- Problem: A team upgrades the flag server or an SDK and existing users start receiving different variants, or every flag evaluates to off, with nothing in the release notes and health checks still green. Different SDKs can also bucket the same user differently. Nobody finds out until behaviour changes in production.
- Who: Self-hosting teams upgrading across versions; developers comparing evaluation results across versions and SDKs | Frequency: one-off | Small-team relevance: medium - affects self-hosters and anyone mixing SDKs; a small team is least likely to have upgrade tests
- Today: Read changelogs; debug the server code; compare evaluation results by hand after noticing a problem.
- Rated moderate: Five recent first-hand reports, each a different incident with the same shape.
- Flagsmith (unknown): Not checked for upgrades. research/01 cites an open Flagsmith bug (#2186, 16 comments) where percentage-split segments evaluate differently between the Core API and local evaluation.
- Competitors: Unleash maintains a shared client specification and a common evaluation engine; Flipt uses one Rust engine and a test corpus. Neither gives users a before-and-after check for their own flags.
- Agent (yes): Record evaluation results for a fixed sample of identities in each environment before an upgrade or SDK change, re-run afterwards and report every flag whose result changed. Fully autonomous and read-only; humans decide whether to proceed.
- Evidence (5 entries):
  - [first-hand; Flipt; 2026-09] https://github.com/flipt-io/flipt/issues/6514 - 1 thumbs-up, 4 comments. Upgrade from 2.8.0 to 2.12.0 made all evaluations return not-found while health checks returned 200, with no warning logged; cause was a schema-version default.
  - [first-hand; Flipt; 2026-11] https://github.com/flipt-io/flipt/issues/6753 - Open. A change in 2.9.0 alters which variant existing users get for rules whose distributions do not sum to 100; not mentioned in changelog or upgrade notes.
  - [first-hand; Unleash; 2025-11] https://github.com/Unleash/unleash/issues/10990 - 9 comments. After upgrading from v6 to v7 all flags returned false; found by debugging the code, not from the migration guide.
  - [first-hand; Unleash; 2026-10] https://github.com/Unleash/unleash/issues/12754 - A minor release removed type, description and stale from the client API, marked breaking in the changelog but absent from highlights and the upgrade guide.
  - [first-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-node-sdk/issues/927 - Open. Non-ASCII user IDs get different rollout and variant buckets in the Node SDK than in Edge and the Go and Python SDKs.

## G3. Long path from sign-up to a first working flag

A new user has to choose a tool, install and configure the SDK, and get one flag working. Coding agents wire the SDK wrongly without vendor guidance.

### S6-03 - Long path from sign-up to a first working flag
- Problem: A developer trying a flag tool wants one flag working in their app within the hour. Instead they meet gated or thin docs, no example for their framework, and concepts (identities, segments, environments) they have to decode before anything evaluates. Setup time varies from minutes to 'quite some time' depending on the tool.
- Who: Developer at a small startup doing the first integration; one is CTO of a growing consumer site, one a two-to-few person startup | Frequency: one-off | Small-team relevance: high - a small team abandons a tool that does not work in the first sitting
- Today: Read docs, copy a quickstart, ask in the vendor's chat or on a forum, or drop the tool and try the next.
- Rated moderate: Five first-hand accounts, but they are short and span 2018 to 2025; the one Flagsmith-specific account was already noted in research/01.
- Flagsmith (partial): Flagsmith has official coding-agent prompts for experiment setup and for running locally (research/01). Its Next.js guide covers Pages and App Router with server-state hydration. No first-flag wizard was found in the docs pages opened.
- Competitors: GrowthBook is praised for a 15-minute setup. A third-party 'Sourcewizard - AI installs SDKs in your codebase' appeared as a Show HN in Nov 2025 (listing only, not opened).
- Agent (yes): An agent detects the framework, installs the SDK, creates one flag through the CLI or MCP, wraps a real component, then proves the flag evaluates on and off with `flagsmith evaluate`. The human approves the diff and the flag name.
- Evidence (7 entries):
  - [first-hand; none; 2022-03] https://news.ycombinator.com/item?id=30519669 - Small fast-moving startup had GrowthBook working in about 15 minutes with under 10 changed lines, and calls that far quicker than other services (Launch HN, 148 points, 43 comments). (HN Algolia API, read twice.)
  - [first-hand; none; 2022-03] https://news.ycombinator.com/item?id=30526297 - Team whose internal A/B tool had grown complex got flags and A/B tests into a Vue front end in a few hours. (HN Algolia API, read twice.)
  - [first-hand; none; 2025-09] https://news.ycombinator.com/item?id=45110965 - Commenter spent 'quite some time' setting up a Statsig integration at a former employer. (HN Algolia API, read twice.)
  - [first-hand; Flagsmith; 2024-04] https://news.ycombinator.com/item?id=39937193 - Developer onboarding to Flagsmith could not work out how to use an arbitrary string as an identity to decide who gets a feature. (HN Algolia API, read twice.)
  - [first-hand; none; 2018-03] https://news.ycombinator.com/item?id=16540119 - CTO of a growing site signed up reluctantly and found no examples or indication of integration effort for React. (HN Algolia API, read twice.)
  - [first-hand; none; 2018-03] https://news.ycombinator.com/item?id=16540860 - Developer refuses to sign up just to read the docs and leaves. (HN Algolia API, read twice.)

### S7-31 - Installing the SDK and a first flag in an existing app
- Problem: A developer adopting a flag tool has to pick the right SDK, initialise it in the right place, wire identity, and add a first flag. Vendors now do this with one command; where they do not, the developer follows a guide by hand.
- Who: Developers onboarding to a flag tool | Frequency: one-off | Small-team relevance: high - first-day experience for a startup trying the tool
- Today: Follow the quick-start guide; paste a prompt into an agent.
- Rated moderate: No first-hand request, but adoption of PostHog's wizard (207 stars) shows use.
- Flagsmith (partial): Two official prompts. No installer command, skill or MCP tool for SDK setup outside the experiment flow.
- Competitors: PostHog wizard, LaunchDarkly onboarding skills, GrowthBook onboarding agent, DevCycle install prompts, Reflag `new`, OpenFeature install tool.
- Agent (yes): One command that detects the stack, shows the planned edits, and after approval installs the SDK, wires identity and creates a first flag, then verifies an evaluation arrives.
- Evidence (5 entries):
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/wizard - `npx @posthog/wizard@latest` instruments an app with an agent across 16+ frameworks; 207 stars.
  - [second-hand; PostHog; 2025-12] https://github.com/PostHog/wizard/issues/204 - PostHog staff issue to extend the wizard to install and configure feature flags. Open, 0 comments.
  - [second-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/ai-tooling/blob/HEAD/skills.json - Onboarding skills detect the stack, plan, apply the SDK install and create a first flag.
  - [second-hand; OpenFeature; 2026-11] https://github.com/open-feature/mcp - `install_openfeature_sdk` returns install guidance per language; the README warns agents may not complete tasks correctly.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent - Flagsmith offers a copy-paste prompt for experiment setup and another for running Flagsmith locally.

### S3-41 - Coding agents wire flag SDKs wrongly without vendor guidance
- Problem: Developers increasingly let a coding agent add flags and experiments. Without a vendor-written skill, the agent makes the usual mistakes: evaluating before the provider is ready, wrong hook order, wrong payload shapes for stop or update calls.
- Who: Developers using Claude Code, Cursor or similar. Evidence is from maintainers and vendors, not end users. | Frequency: per flag | Small-team relevance: high - a small team is the most likely to delegate flag wiring to an agent; inferred, not stated
- Today: Paste docs into the prompt; write project rules by hand.
- Rated weak: Vendors and maintainers are all moving this way, but no end-user complaint was found in this slice.
- Flagsmith (partial): An official experiment-setup prompt exists and a 'flagsmith skills' spike is open in the CLI repo; no public skills repository was found (research/01).
- Competitors: GrowthBook: about 30 workflows as Agent Skills, shared by its MCP server, plugin and in-app assistant. FeatBit: featbit-skills and a release-decision skills catalogue. OpenFeature: skill proposed.
- Agent (yes): This is Track 04 territory: a skill that encodes Flagsmith's correct call order and failure modes, and a checker that reviews agent-written flag code against it.
- Evidence (4 entries):
  - [first-hand; GO Feature Flag; 2025-09] https://github.com/thomaspoignant/go-feature-flag/issues/3848 - Contributor proposes an MCP layer for GO Feature Flag to help understand and extend flags; closed May 2026 after going stale. 6 comments.
  - [second-hand; OpenFeature; 2026-09] https://github.com/open-feature/spec/issues/436 - Open, maintainer-filed: publish an official OpenFeature skill for coding agents that teaches the abstractions and catches common smells such as evaluating before the provider is ready. 2 thumbs-up, 0 comments.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills - GrowthBook's skills repository (30 stars in the repo list) has four skills with reference files for experiment brainstorm, design, launch, analyze, stop and learnings, and for flag create, cleanup, ramp, review and more.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith-cli/issues/67 - Open Flagsmith CLI issue titled 'Spike: flagsmith skills' (title and state only; 1 comment).

### S6-01 - Picking a flag tool takes days and is often guessed
- Problem: An engineer at a small company who is told to 'get us feature flags' faces a dozen look-alike tools. They have to work out by hand which ones have a usable SDK for their stack, can be self-hosted, publish a price and cover what they need. With no time for a bake-off, some pick on a peer's recommendation and migrate again within months.
- Who: The one engineer or head of engineering who chooses the tool. Speakers include a young YC company, a .NET shop needing self-hosting, and a startup head of engineering. | Frequency: one-off | Small-team relevance: high - the choice lands on one engineer with no platform team and no time for a bake-off
- Today: A day or more reading docs and pricing pages, a hand-made shortlist, a spike on one or two tools, or simply following a peer's recommendation.
- Rated moderate: Four first-hand accounts from 2023 to 2026 plus one vendor-hosted case; only one puts a number on the effort (a day), and none describes a bad outcome except the Motion case.
- Flagsmith (unknown): Not a product feature. Flagsmith's comparison pages were not checked. Two of the evaluators above shortlisted Flagsmith; one found its Java SDK error reporting weak.
- Competitors: none found: vendors publish comparison pages, but nothing assesses a given codebase's fit.
- Agent (maybe): An agent reads the repo (languages, frameworks, hosting, existing ad-hoc flags) and reports how Flagsmith fits: SDK coverage, expected request volume against plan limits, self-hosting needs. It then builds a proof-of-concept branch with one real flag. A human approves before an account is created or anything is merged.
- Evidence (6 entries):
  - [first-hand; none; 2023-06] https://news.ycombinator.com/item?id=36302549 - On the DevCycle Launch HN (56 points, 34 comments) a commenter lists 12 candidate tools including Flagsmith and says they have more candidates than they can try. (HN Algolia API, read twice.)
  - [first-hand; none; 2024-07] https://news.ycombinator.com/item?id=41100742 - Evaluator for an employer needing self-hosting and a .NET SDK sorted nine tools by hand; Flagsmith, GO Feature Flag, flagd and Statsig made the shortlist, five others were ruled out as too expensive or not self-hostable. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-09] https://news.ycombinator.com/item?id=37631508 - Spent a day comparing Unleash, Flagsmith, Flipt and FeatureHub for Java and Ruby with remote config; found Flagsmith less polished and leaned to FeatureHub. (HN Algolia API, read twice.)
  - [first-hand; none; 2026-03] https://news.ycombinator.com/item?id=47587864 - At a young YC company, evaluated A/B and flag vendors; contact-us pricing ruled several out and GrowthBook won on self-hosting and bring-your-own storage. (HN Algolia API, read twice.)
  - [first-hand; none; 2018-03] https://news.ycombinator.com/item?id=16541724 - Commenter on a flag startup's launch says no published pricing makes them assume it is too expensive. (HN Algolia API, single pass.)
  - [second-hand; Statsig; 2022-11] https://statsig.com/blog/why-motion-engineering-head-replaced-launchdarkly-with-statsig - Statsig-hosted summary of a Medium post by Motion's head of engineering: he chose LaunchDarkly on peer recommendations with little evaluation, judged it a mistake within three months, and spent about three more months moving off.

## G4. No packaged agent workflows for Flagsmith; the MCP server lacks intent-level tools

Every team writes its own agent instructions for Flagsmith. Simple intents take multi-call sequences that agents get wrong, whole areas are missing from the MCP server and CLI, tool catalogues crowd the agent's context, and missing capabilities fail quietly.

### S7-01 - Every team writes its own agent instructions for Flagsmith
- Problem: A developer who connects a coding agent to Flagsmith gets 54 API-shaped tools and a CLI, but nothing that tells the agent how to do a job such as a safe rollout, a flag cleanup or an experiment. Each team writes and maintains its own instruction files or private skills. LaunchDarkly, GrowthBook, PostHog, Unleash, Statsig and FeatBit publish these workflows; Flagsmith has two open issues and nothing published.
- Who: Developers using coding agents. One LaunchDarkly customer team says it builds cross-team internal skills on top of the vendor MCP (size not stated). Flagsmith's own frontend team keeps a private inst… | Frequency: continuous | Small-team relevance: high - a small team has nobody to write and maintain agent instructions
- Today: Hand-written CLAUDE.md context files or private skills; re-explaining the workflow in each prompt.
- Rated strong: Two first-hand user statements of writing their own skills, Flagsmith's own two open issues, and Flagsmith engineers doing the same by hand.
- Flagsmith (missing): No published skills, plugin or rules. Open issues flagsmith#6789 and flagsmith-cli#67; marketplace listing epics #7717, #6675, #6676 are open. Two official copy-paste prompts exist (experiment setup, run locally).
- Competitors: LaunchDarkly (49 live skills, served over MCP and as plugins), GrowthBook (29 workflows, also used by its in-app assistant), PostHog (plugin plus skills store on the MCP server), Unleash (Claude plugin), Statsig (3), FeatBit (2).
- Agent (yes): A skills pack for the Flagsmith CLI and MCP that encodes each workflow with its stop points, installed by one command. The skills decide which calls are read-only and run freely, and where to stop for a person.
- Evidence (8 entries):
  - [first-hand; Flagsmith; unknown] https://github.com/Flagsmith/flagsmith/blob/main/frontend/.claude/context/feature-flags/mcp-workflows.md - Flagsmith's own frontend team maintains a hand-written file of rules for using the Flagsmith MCP from Claude Code (verify the project first, create once, no duplicates).
  - [first-hand; LaunchDarkly; 2026-07] https://github.com/launchdarkly/ai-tooling/issues/93 - User wants official skills for the LaunchDarkly CLI; current workaround is writing their own. Open, 2 reactions, 0 comments.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/89 - Customer says they are creating cross-team skills for managing flag rollouts on top of the hosted MCP. Closed, 2 comments.
  - [second-hand; Flagsmith; 2026-02] https://github.com/Flagsmith/flagsmith/issues/6789 - Flagsmith staff issue to publish skills that tell agents when and how to use the MCP across the flag lifecycle. Open since Feb 2026, 0 comments, 0 reactions.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith-cli/issues/67 - Flagsmith staff spike for a `flagsmith skills` installer; says they must first decide which basic skills to ship. Open, linked to Linear on 2026-11-17.
  - [second-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/ai-tooling/blob/HEAD/skills.json - skills.json lists 61 entries, 49 live after 12 deprecated redirects; repo has 32 stars.

### S1-13 - The MCP server lacks intent-level tools and several whole areas
- Problem: Someone driving Flagsmith from a coding agent finds that simple intents need several low-level calls and that the right calls depend on whether the environment uses v2 versioning. The agent can fail to find a way to do something as basic as turning a flag on. Identity overrides, audit logs, scheduled changes and the experiment start, pause and complete actions have no tools.
- Who: Developers using Claude Code or similar agents with Flagsmith's MCP server, on SaaS and self-hosted. | Frequency: continuous | Small-team relevance: high - small teams are the likeliest to drive Flagsmith from a coding agent rather than build tooling
- Today: Fall back to raw API calls, or the CLI's generic api command; do the step in the dashboard.
- Rated moderate: Two first-hand reports plus the vendor's own docs and bug reports; the product is months old so volume is low.
- Flagsmith (partial): Hosted MCP server with about 54 tools, split on the docs page into a core set and an Enterprise set. Toggle support was fixed in Apr 2026 (#7052). Experiment lifecycle endpoints exist in the API but not as tools.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly, Unleash, GrowthBook, PostHog and Statsig publish MCP servers; coverage not compared here.
- Agent (yes): A thin layer of intent-level tools over the MCP server, CLI and API: 'turn X on in staging', 'give customer Y feature Z', 'start experiment'. It detects the environment's versioning mode and picks the right calls on its own, shows the plan, and asks before any write to production.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7051 - User: wanted to toggle flags through MCP; his agent reported that the server had no simple enable-flag tool, and he calls direct API calls a pain. Closed Apr 2026 with a fix. 3 comments.
  - [first-hand; Flagsmith; 2026-09] https://github.com/Flagsmith/flagsmith/issues/8498 - Self-hosted user: after an upgrade every MCP tool call returned 401 although OAuth succeeded; he traced it to a dependency bump and found his own workaround. Closed same day.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - Docs call it an early release. Version tools apply only to v2-versioning environments and segment-override tools only to the others; no tools are listed for identity overrides, audit logs or scheduled changes; experiment tools are create, get, list, update, e…
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7679 - Staff: the published OpenAPI schema disagrees with live responses, so a client that validates responses, such as the MCP server, fails on most endpoints. Open, 2 thumbs-up.
  - [second-hand; Flagsmith; 2026-09] https://github.com/Flagsmith/flagsmith/issues/8486 - Staff: the SaaS MCP server leaks memory and is killed every few days, dropping in-flight requests; closed Nov 2026 as moved to the internal tracker.

### S7-02 - Simple intents need multi-call sequences that agents get wrong
- Problem: An engineer asks an agent to do one thing, such as turn a flag on in production. The Flagsmith MCP exposes REST-shaped tools split by versioning mode, so the agent has to pick between v1 and v2 state tools, create and publish a version, and so on. Agents report that the capability does not exist, or take the wrong path.
- Who: Developers using an agent with the Flagsmith MCP; one user reported it directly | Frequency: per flag | Small-team relevance: high - the first thing a new user tries with the MCP
- Today: Fall back to the dashboard or raw API calls; add private instructions that spell out the call sequence.
- Rated moderate: One first-hand Flagsmith user report plus two vendors that rebuilt their servers for this reason.
- Flagsmith (partial): Toggling is possible since #7052 through the state and version tools, but there are no intent-level tools (enable, roll out to N%, kill).
- Competitors: Unleash has `release`, `kill_switch`, `experiment`; LaunchDarkly has `toggle-flag`; GrowthBook moved the logic into skills over a generic API tool.
- Agent (yes): A thin layer of intent tools over the CLI or API that picks the right versioning path, reads state back to confirm, and asks before touching a production environment.
- Evidence (6 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7051 - User asked for flag toggling through the MCP; their agent told them there was no simple enable-flag tool. Closed as fixed by #7052, 3 comments.
  - [first-hand; Flagsmith; unknown] https://github.com/Flagsmith/flagsmith/blob/main/frontend/.claude/context/feature-flags/mcp-workflows.md - Flagsmith's internal agent rules still state that enabling a flag must be done by hand in the web UI, which shows how agent knowledge of the tool surface goes stale.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - 54 tools, several of which apply only to v1 or only to v2 feature versioning; no single toggle or rollout tool is listed.
  - [second-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-mcp - Unleash rebuilt its MCP as 11 intent-level tools such as `release`, `kill_switch` and `evaluate`.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/7092 - GrowthBook says it rebuilt its MCP around four tools instead of 20+ endpoint tools. 2 upvotes.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/138733 - An MCP flag edit replaces the whole filters object and erases descriptions of other release conditions. Open, 1 comment.

### S7-03 - Flag tool and skill catalogues crowd the agent's context window
- Problem: A developer who adds a flag vendor's MCP server or plugin to their agent pays for every tool schema and skill description in every session, whether or not flags are touched. With several servers connected the agent runs out of room or loops on compaction.
- Who: Developers running coding agents with several MCP servers; one reporting organisation analysed 949 sessions | Frequency: continuous | Small-team relevance: medium - matters once several MCP servers are connected
- Today: Disable the plugin; connect the MCP only when needed; call the REST API directly.
- Rated strong: Two first-hand reports with measurements and reactions; token cost of Flagsmith's 54 tools was not measured.
- Flagsmith (partial): 54 tools with no filter and no on-demand skills. The CLI is a lower-cost route for agents.
- Competitors: PostHog single-tool mode and `?tools=` filters; LaunchDarkly `?toolsets=`; GrowthBook four tools; Statsig default set plus `discover_tools`.
- Agent (maybe): CLI-first skills, or a small proxy that exposes a handful of intent tools and loads detail on demand. No approval question arises.
- Evidence (6 entries):
  - [first-hand; PostHog; 2026-07] https://github.com/PostHog/ai-plugin/issues/147 - Plugin loads about 114 skills, roughly 11-15k tokens per session; across 949 sessions the skills were invoked zero times against 46 MCP tool uses. Open, 6 reactions, 4 comments.
  - [first-hand; PostHog; 2026-03] https://github.com/PostHog/posthog/issues/52683 - 44 tool schemas take an estimated 50k+ tokens and cause compaction loops; a commenter measured 260k tokens against about 6k through the direct API. Open, 1 reaction, 3 comments.
  - [second-hand; PostHog; 2026-11] https://posthog.com/mcp.md - PostHog now defaults to a single `exec` tool so the full list stays out of context.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook-mcp - GrowthBook's MCP is four tools; workflows load on demand.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith-cli/issues/87 - Flagsmith spike on a token-efficient output format for CLI results. Open, 0 comments.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - 54 tools are registered with no toolset or tool filter described.

### S7-34 - Flagsmith's docs are not built for agents, so they guess
- Problem: An agent working with Flagsmith beyond the MCP tools has to work out REST paths and payloads itself. There is no llms.txt or docs tool, the published schema disagrees with live responses, and instructions written once go out of date.
- Who: Developers and agents calling the Flagsmith API or CLI `api` command; Flagsmith's own engineers | Frequency: continuous | Small-team relevance: medium - hits anyone building on the API with an agent, including hackathon entrants
- Today: Read the swagger file and experiment; copy paths from Flagsmith's own prompt.
- Rated moderate: Verified absence and a Flagsmith issue with two reactions; no outside user complaint found.
- Flagsmith (missing): No llms.txt, no docs tool in the MCP. The experiment prompt embeds the needed API paths.
- Competitors: LaunchDarkly, PostHog, GrowthBook, Statsig and Unleash publish llms.txt or docs tools.
- Agent (maybe): A docs and recipes skill kept in step with the live API by a nightly check. No approval question arises.
- Evidence (5 entries):
  - [first-hand; Flagsmith; unknown] https://github.com/Flagsmith/flagsmith/blob/main/frontend/.claude/context/feature-flags/mcp-workflows.md - Flagsmith's internal agent rules still describe a limitation that an issue closed in April 2026 as fixed.
  - [second-hand; Flagsmith; 2026-06] https://github.com/Flagsmith/flagsmith/issues/7679 - The OpenAPI schema does not match live responses and breaks strict validation for any client built from it. Open, 2 reactions, 0 comments.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/llms.txt - The URL returned HTTP 404 on 25 Nov 2026.
  - [second-hand; Unleash; 2026-11] https://docs.getunleash.io/integrate/mcp - Unleash offers an llms.txt index, a docs MCP endpoint and a `docs` tool in its server.
  - [second-hand; LaunchDarkly; 2026-11] https://mcp.launchdarkly.com/mcp - `get-doc` and `search-docs` tools return documentation to the agent.

### S1-15 - The CLI cannot yet do several everyday things
- Problem: A developer using the Flagsmith CLI cannot create a flag in a project that has required metadata fields, cannot list flags given only an environment, gets no diff when confirming a mutation and no hint of how to undo it. Flagsmith is still deciding which agent skills to ship with the CLI.
- Who: Developers and coding agents using the v2 Go CLI; reported by Flagsmith's own engineers. | Frequency: continuous | Small-team relevance: medium - the CLI is the lowest-friction automation surface for a small team
- Today: Use the generic api command with a hand-built body; pass the project explicitly; use the dashboard.
- Rated weak: Almost entirely vendor-voiced backlog items; useful as a map of what the CLI cannot do rather than as demand evidence.
- Flagsmith (partial): CLI v2 (Go) shipped mid-2026 with flag create, update, eval, JSON output and a generic api command. Mutation diffs, undo hints, metadata support and a skills installer are open.
- Competitors: not checked
- Agent (maybe): An entrant could supply what the skills spike has not: a small set of packaged skills (create flag with required metadata, diff before mutate, undo last change). Each skill shows a diff and waits for confirmation before writing.
- Evidence (5 entries):
  - [first-hand; Flagsmith; 2025-11] https://github.com/Flagsmith/flagsmith/issues/6303 - User wants CLI exports that diff cleanly between environments. Open, 1 comment.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith-cli/issues/93 - In a project with required metadata fields, feature create always fails with a 400 because the command has no way to send metadata. Open.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith-cli/issues/66 - Listing flags with only an environment given fails with a 'no project' error. Open, 1 comment.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith-cli/issues/65 - Planned: show the diff when confirming a mutation and hint an undo command after it. Open.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith-cli/issues/67 - Spike on a skills installer for popular LLM harnesses; the team first needs to decide what basic set of skills to ship. Open, moved to internal tracker Nov 2026.

### S7-37 - When the agent hits a missing capability, the request fails quietly
- Problem: A user asks an agent for something the flag tool's agent surface cannot do. The agent says it cannot, or works around it another way, and the vendor never hears. The same gap is met again by the next user.
- Who: Users of vendor MCP servers; one Flagsmith user learned of a gap only from the agent's reply | Frequency: unknown | Small-team relevance: low - mainly the vendor's problem
- Today: File an issue by hand, if the user bothers.
- Rated weak: One first-hand instance; the rest shows vendors trying to capture the signal.
- Flagsmith (missing): The MCP server logs events and errors on Flagsmith's side; no tool for the agent to report a gap.
- Competitors: Unleash `send_feedback`; PostHog has a channel that is not yet wired up.
- Agent (maybe): A wrapper that records each request it could not satisfy and, with the user's consent, files it as a de-duplicated issue.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2026-03] https://github.com/Flagsmith/flagsmith/issues/7051 - A user reported a missing capability by relaying what the agent told them. Closed, 3 comments.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/95834 - PostHog's channel for agents to report missing capabilities recorded nothing in 90 days because it was never registered. Open, 1 comment.
  - [second-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-mcp - `send_feedback` lets the agent report a tool error, an unsupported request or a wrong result, after asking the user once.
  - [second-hand; GrowthBook; 2026-09] https://github.com/growthbook/growthbook/discussions/7092 - GrowthBook asks users to paste one prompt that worked and one that did not.

### S7-36 - Self-hosted and open-source users get fewer agent features
- Problem: A team that self-hosts for cost or control finds the hosted agent surface is not for them: the remote server is paid-only or region-limited, some tools are enterprise-only, and they must run and watch the MCP server themselves.
- Who: An open-source Unleash user; a GO Feature Flag user | Frequency: one-off | Small-team relevance: high - open-source self-hosting is common among cost-conscious startups
- Today: Run the local server with a personal token; rely on community tools.
- Rated moderate: Two first-hand requests from open-source users of other tools; Flagsmith's position is from its docs.
- Flagsmith (partial): The MCP server is open source and runs against self-hosted Flagsmith, with 47 core tools. Change requests, release pipelines and roles tools need Enterprise.
- Competitors: Unleash and GrowthBook ship local servers for open source; LaunchDarkly has no open-source edition.
- Agent (no): 
- Evidence (4 entries):
  - [first-hand; Unleash; 2026-06] https://github.com/Unleash/unleash/issues/12272 - The docs promised a remote MCP server that open source cannot enable; Unleash confirmed it is Enterprise only. Closed, 4 comments.
  - [first-hand; GO Feature Flag; 2025-09] https://github.com/thomaspoignant/go-feature-flag/issues/3848 - A user asked for an MCP layer; the maintainer closed it pointing to community tools. Closed, 6 comments.
  - [second-hand; Flagsmith; 2026-09] https://github.com/Flagsmith/flagsmith/issues/8486 - Flagsmith's own hosted MCP server leaked memory and was killed every few days, dropping in-flight requests. Closed and tracked internally.
  - [second-hand; Flagsmith; 2026-11] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - Self-hosted users run the MCP server themselves; 7 of 54 tools appear only on paid or Enterprise deployments.

### S5-18 - Vendor MCP servers lack tools that agent workflows need
- Problem: People building agent workflows on a vendor's MCP server keep meeting missing or cut-off tools: no audit log, no code references, no evaluate-for-user, no cleanup-readiness fields, no owning-team field, lists truncated without pagination. They fall back to the CLI or REST API and write private skills to cover the gap.
- Who: Engineers building internal agent workflows on flag tools; team size not stated | Frequency: continuous | Small-team relevance: medium - affects teams already building on MCP; it mirrors Flagsmith's own gaps
- Today: Use the CLI or raw REST instead; pin the MCP tool list; write private skills.
- Rated moderate: Many specific first-hand requests in 2026, all against LaunchDarkly's servers; other vendors' MCP repos have almost no issues.
- Flagsmith (partial): Flagsmith's MCP server has about 54 tools but none for the audit log, identities and overrides, experiment lifecycle, or approving and publishing change requests; the CLI's generic `api <path>` reaches the rest (research/01).
- Competitors: LaunchDarkly and Statsig add tools release by release; LaunchDarkly groups hosted tools into toolsets (Nov 2026).
- Agent (yes): A Track 02 tool can wrap the Flagsmith CLI's `api` command for the operations MCP lacks (audit log, identity overrides, experiment start and complete) behind typed, paginated, annotated tools. Reads run freely; writes go through an approval prompt.
- Evidence (9 entries):
  - [first-hand; LaunchDarkly; 2026-08] https://github.com/launchdarkly/mcp-server/issues/85 - List and get tools omit the stale-readiness fields, so MCP clients cannot find flags ready for code removal; closed.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/97 - Hosted get_segment cuts target lists after ten values with no pagination or exact lookup, so membership cannot be verified; open.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/93 - Wants an 'evaluate flags for a context' tool so customer-success staff can see which flags a customer has on; open.
  - [first-hand; LaunchDarkly; 2026-07] https://github.com/launchdarkly/mcp-server/issues/80 - Asks for a code-reference statistics tool for cleanup workflows; open, 1 thumbs-up, 2 comments.
  - [first-hand; LaunchDarkly; 2026-04] https://github.com/launchdarkly/mcp-server/issues/67 - Asks for an audit-log tool; a commenter mentions pinning MCP tool contracts; open.
  - [first-hand; LaunchDarkly; 2026-05] https://github.com/launchdarkly/ai-tooling/issues/58 - get-flag omits the maintainer team, so flags cannot be filtered by owning team through MCP; open.

## G5. Rolling out a model or prompt change with a quality signal

A team shipping an AI feature wants to roll out a new model or prompt gradually and judge it on a quality measure, not only on errors.

### S6-21 - Rolling out a model or prompt change with a quality signal
- Problem: A team shipping an LLM feature wants to move a small share of users to a new model or prompt, see whether quality, cost or downstream parsing got worse, and roll back fast. Flags can hold the model name or prompt version, but the quality signal lives elsewhere and the comparison is done by eye.
- Who: Developers adding LLM features at small companies; one runs an LLM support tool, one is a solo founder | Frequency: per release | Small-team relevance: medium - most startups now ship LLM features, but few in this slice described the rollout as painful
- Today: Keep model upgrades behind a flag, widen by hand over days, replay a batch of saved inputs before deploy, and watch logs.
- Rated weak: Two short first-hand mentions; everything else found was vendor content or generic advice. A targeted Hacker News search for flags with prompts or models returned almost nothing first-hand.
- Flagsmith (partial): Flag values and multivariate flags can carry a model name or prompt version, and Experimentation can compare variants on an event metric. Prompt storage, evals and automatic rollback are not provided (Flagsmith blog).
- Competitors: LaunchDarkly, GrowthBook, Statsig and PostHog all publish AI-rollout features or guides (search results, not opened).
- Agent (yes): The agent creates a multivariate flag for the model or prompt version, starts at a small share, reads an agreed quality event (parse failures, thumbs-down, cost per call) through a Flagsmith experiment, and proposes widen or roll back. A human approves each step.
- Evidence (4 entries):
  - [first-hand; none; 2026-02] https://news.ycombinator.com/item?id=46885944 - Commenter on a small Ask HN (11 points): keeps model upgrades behind feature flags and rolls them out gradually after a minor prompt change broke downstream parsers; uses versioned prompts, schemas and batch replays. Opened through the HN API item endpoint.
  - [first-hand; none; unknown] https://dev.to/raxxostudios/feature-flags-without-a-vendor-the-minimal-setup-i-ship-3md2 - Solo founder ran an AI feature at 5% for a day, then widened it over four days, using a hand-built percentage rollout. Post dated Jul 9, year not shown.
  - [second-hand; Flagsmith; unknown] https://www.flagsmith.com/blog/progressive-delivery-llm-powered-features - Flagsmith blog by an outside author: use a flag to select a prompt version held in a separate prompt store, measure with product metrics, user feedback and evals; rollback is manual. Examples are hypothetical.
  - [second-hand; none; 2026-04] https://dev.to/saqueib/why-ai-feature-rollouts-fail-before-the-model-does-bgk - Developer argues one on/off switch is too blunt for AI features and proposes layered switches per provider, feature and scenario. Hypothetical examples; no incident.

## G6. User data is sent to the flag vendor without anyone reviewing it

Traits and identifiers are passed to the flag service for targeting, and nobody reviews what personal data is leaving.

### S6-26 - User data sent to the flag vendor without anyone reviewing it
- Problem: Targeting needs user attributes, so identifiers, emails, plan and spend data flow to the flag vendor. Small teams either avoid vendors for this reason or integrate without checking what they send, then face a data-processing agreement and privacy-policy change they did not plan for.
- Who: Developers and founders at small companies, especially in the EU or selling to enterprises | Frequency: one-off | Small-team relevance: medium - decisive for some small teams, irrelevant to others
- Today: Self-host, keep event data in their own warehouse, evaluate on the client so the vendor never sees user data, or build in-house.
- Rated moderate: Four first-hand accounts that data exposure shapes the choice of tool; none describes a compliance failure. Research/08 has one more on the paperwork a vendor triggers.
- Flagsmith (unknown): Flagsmith can be self-hosted and supports local evaluation. Whether it reports which traits are being sent was not checked.
- Competitors: GrowthBook and Statsig evaluate locally and read metrics from the customer's warehouse; self-hosted options avoid the question.
- Agent (maybe): A read-only audit: the agent lists every trait the code sends to Flagsmith and every trait stored on identities, marks the ones that look like personal data, and shows which segments actually use them. The human decides what to drop or hash.
- Evidence (5 entries):
  - [first-hand; none; 2022-03] https://news.ycombinator.com/item?id=30519191 - Self-hosts GrowthBook over existing click-stream views; 'Sending data to a third party is starting to become old school'. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-02] https://news.ycombinator.com/item?id=34706405 - Sees no reason to pay a third party and share user data for something as simple as plan-based flags. (HN Algolia API, read twice.)
  - [first-hand; Statsig; 2026-05] https://news.ycombinator.com/item?id=48288874 - Company that grew from two people on Statsig valued client-side evaluation that keeps user data off the vendor's servers. (HN Algolia API, read twice.)
  - [first-hand; none; 2025-04] https://news.ycombinator.com/item?id=43654405 - Team moved analytics to open source to own its data when it moved flags off Firebase. (HN Algolia API, read twice.)
  - [first-hand; Flagsmith; 2020-10] https://news.ycombinator.com/item?id=24930742 - On the Bullet Train (now Flagsmith) thread: wants privacy compliance and ideally no SDK from a flag service. (HN Algolia API, single pass.)

## G7. Flag tools show evaluations, not whether a feature was adopted

After a rollout a team can see that a flag was evaluated, not whether customers actually used the feature.

### S5-24 - Flag tools show evaluations, not whether the feature was adopted
- Problem: After a feature is switched on, the team wants to know whether the customers who got it actually used it and what they think. Flag tools report evaluations, not usage, so someone joins flag exposure with product analytics by hand for each feature.
- Who: PMs and engineers at product-led B2B companies; team size not stated | Frequency: per release | Small-team relevance: high - small teams have no analyst to do the join
- Today: Send the flag state to Amplitude, Mixpanel or Segment as a property; ad-hoc warehouse queries; an in-app feedback widget from another vendor.
- Rated weak: Vendor positioning and board votes without descriptions; one loosely related first-hand issue.
- Flagsmith (partial): Flag analytics shows evaluation counts; analytics integrations and the new Experimentation metrics exist (docs sitemap). No per-feature adoption view was found; not checked in depth.
- Competitors: Reflag: launch monitor with exposure, adoption and feedback per company. Statsig: product analytics alongside gates.
- Agent (maybe): With warehouse access an agent could write a note two weeks after rollout for each flag: identities exposed (Flagsmith) against identities that fired the feature's usage event (warehouse), by segment. Read-only; no approval.
- Evidence (4 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Segment Integration' 8 votes, 'Amplitude Integration' 5, 'Google Analytics Integration' 5, 'Exportable List of Users in Experiment/Variations' 2, 'Number …
  - [first-hand; Statsig; 2022-09] https://github.com/statsig-io/statsig-feedback/issues/31 - Needs the experiment group IDs a user is in so they can be sent to a third-party tool for reporting; closed.
  - [second-hand; Reflag; unknown] https://github.com/reflagcom/docs/blob/main/product-handbook/launch-monitor/README.md - Reflag's launch monitor shows, per flag, the companies exposed, the companies that used the feature, and in-app feedback.
  - [second-hand; Reflag; unknown] https://reflag.com/ - Reflag's home page lists adoption tracking and in-app feedback collection next to flags.

