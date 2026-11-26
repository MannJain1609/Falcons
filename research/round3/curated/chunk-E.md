# Chunk E: Developer workflow, testing, rollout, incidents, cost

Each problem statement below merges several collected statements (the members). Up to six evidence entries are shown per member, first-hand and verified ones first; the full entries are in the slice files `../S*.json` under the member ID.

## E1. Setting up known flag states for tests, CI and local runs is hand-rolled

Tests and local runs depend on live flag state or the vendor's cloud. Each team writes its own fake client, mock or seeding script to get a known state.

### S5-01 - Mocking flags in unit tests and Storybook is hand-rolled
- Problem: A developer writing unit tests or Storybook stories for flagged code needs to force each flag value without calling the vendor. Official mock helpers cover one SDK and one test runner (React with Jest), so teams hand-roll mocks for server SDKs, Vitest and newer SDK generations. Where override APIs exist there is often no reset, so one test's override leaks into the next.
- Who: Front-end and back-end engineers writing tests; team size not stated in the issues | Frequency: per flag | Small-team relevance: high - any team that tests flagged code hits it; no platform team needed
- Today: Hand-written jest/vi mocks of the SDK module, importing the SDK's internal React context, copying the vendor's mock library into their own monorepo and renaming jest to vi, tracking override state by hand between tests.
- Rated strong: Highest reaction counts in LaunchDarkly's SDK trackers (30, 21, 9), open for years, and the same request appears independently at Statsig and DevCycle.
- Flagsmith (partial): Checked docs.flagsmith.com/best-practices/testing-with-flags and the JavaScript SDK page: no mock provider, test helper or unit-test guidance. SDKs accept default flags and a preloaded state object, which can be used to fake values.
- Competitors: LaunchDarkly: jest-launchdarkly-mock (React + Jest only) and test data sources in server SDKs. Statsig: localMode / disable_network plus override and clear-override APIs. Reflag: testing API with layered overrides (Apr 2026). ConfigCat: flag override data sources.
- Agent (maybe): A tool could read the project's flags through the Flagsmith CLI (`flagsmith eval --js` or the API) and generate a typed test fixture or mock provider for the repo's test runner; an agent could then add both-branch tests for each flag touched in a PR. Nothing is written to Flagsmith, so normal PR review is the approval.
- Evidence (11 entries):
  - [first-hand; LaunchDarkly; 2020-05] https://github.com/launchdarkly/react-client-sdk/issues/30 - Asks for a MockedProvider so Storybook and tests can supply flag values without contacting LaunchDarkly; 21 thumbs-up, 22 comments, closed.
  - [first-hand; LaunchDarkly; 2021-09] https://github.com/launchdarkly/jest-launchdarkly-mock/issues/12 - Asks for mocking of the Node server SDK; 30 thumbs-up, 8 comments, open since Sept 2021; commenters say they need it and one has been fighting it for days.
  - [first-hand; LaunchDarkly; 2023-04] https://github.com/launchdarkly/jest-launchdarkly-mock/issues/56 - Asks for Vitest support; author ported the library into their monorepo by renaming jest to vi; 9 thumbs-up, 6 comments, open since Apr 2023.
  - [first-hand; LaunchDarkly; 2021-10] https://github.com/launchdarkly/jest-launchdarkly-mock/issues/13 - Asks for mocking of the JS client SDK; 6 thumbs-up, 6 comments, open (seen in issue list only; body not read).
  - [first-hand; LaunchDarkly; 2024-08] https://github.com/launchdarkly/js-core/issues/538 - After moving to the new SDK packages all test cases failed because no mock exists; another user says they wrote a small mock themselves; 1 thumbs-up, 3 comments.
  - [first-hand; LaunchDarkly; 2021-11] https://github.com/launchdarkly/flutter-client-sdk/issues/10 - Cannot instantiate or mock LDClient in unit tests; 3 thumbs-up, 11 comments.

### S5-02 - Local and CI test runs still depend on the vendor cloud
- Problem: A team running Playwright or Cypress suites wants each test to flip flags without calling the vendor's cloud and without parallel workers changing each other's flag state. Vendor dev servers still phone home at start-up, keep state in a binary file that has to be committed, and share one state across workers. Local development with a dummy key still makes network calls or behaves differently from release builds.
- Who: Engineers who own end-to-end tests and CI; team size not stated | Frequency: continuous | Small-team relevance: high - small teams lean on end-to-end suites and cannot afford a vendor environment per developer
- Today: Commit the dev server's SQLite database to the repo; point each worker at a separate state directory through an environment variable; run a single worker; keep a dedicated vendor environment (or one per developer) for tests; wrap the SDK hook to read localStorage or cookie overrides.
- Rated moderate: Several first-hand reports, but three of the most specific ones come from one reporter; reaction counts are low.
- Flagsmith (partial): CLI page documents `flagsmith environment document` and `flagsmith eval --js`, and SDKs support local evaluation and preloaded state, but no local dev server or per-test override mechanism is documented (CLI and JS SDK pages checked; server-side offline mode not checked).
- Competitors: LaunchDarkly: ldcli dev-server (local flag server with overrides and a UI). Statsig: localMode / disable_network. ConfigCat: flag overrides from a local file or map. Reflag: fallback provider and testing API.
- Agent (maybe): A tool could serve a local Flagsmith-compatible flag source seeded from `flagsmith environment document`, namespaced per test worker, and an agent could write the per-test override fixtures from the flags each spec touches. Everything is local and nothing is written to Flagsmith, so no approval step is needed.
- Evidence (10 entries):
  - [first-hand; LaunchDarkly; 2025-06] https://github.com/launchdarkly/ldcli/issues/564 - Parallel Playwright workers across several services need independent flag state; otherwise limited to one worker; workaround was a state-directory environment variable; 3 comments.
  - [first-hand; LaunchDarkly; 2025-10] https://github.com/launchdarkly/ldcli/issues/632 - Dev server started with --sync-once still calls LaunchDarkly; reporter does not want CI to reach the vendor cloud; open, 4 comments.
  - [first-hand; LaunchDarkly; 2025-11] https://github.com/launchdarkly/ldcli/issues/634 - Reporter commits the dev server's SQLite database to the repo so CI can start it offline; asks for a diffable text file instead; 1 comment.
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/ldcli/issues/943 - A CLI release changed the dev server's bind address without clear notes and broke the reporter's docker-compose development setup; open.
  - [first-hand; LaunchDarkly; 2020-10] https://github.com/launchdarkly/react-client-sdk/issues/53 - Wants localStorage or cookie overrides for headless-browser and Cypress tests and for local dev; vendor suggested one environment per developer; 2 thumbs-up, 17 comments.
  - [first-hand; Statsig; 2021-06] https://github.com/statsig-io/statsig-feedback/issues/6 - Adding IDs to gate rules by hand does not work for automated testing flows; asks for temporary overrides; 12 comments.

### S8-10 - Tests and local runs depend on live flag state
- Problem: A developer writing unit, integration or end-to-end tests needs each test to run with known flag values. With Flagsmith they either point tests at a real environment and change it through the API, which collides when tests run in parallel, or mock the SDK by hand. There is no documented test harness or local server seeded from a file.
- Who: Developers and QA engineers; includes people new to Flagsmith. | Frequency: continuous | Small-team relevance: high - a team without a platform group has nobody to build the harness
- Today: Drive a dedicated test environment through the API; hand-written mocks; `defaultFlags`; an offline handler where the SDK has one.
- Rated strong: First-hand questions in Flagsmith's own discussions, an open docs request from its own staff, and matching requests on three other vendors' trackers.
- Flagsmith (partial): Server SDKs have an offline mode and offline handler (docs say still in development for some SDKs); the CLI can write the environment document or `evaluate --js` output to a file. No test helper, no local server with per-test overrides.
- Competitors: LaunchDarkly has SDK test data sources and a CLI dev server with overrides; OpenFeature has an in-memory provider and a React test provider.
- Agent (yes): A tool snapshots an environment with `flagsmith environment document`, serves it locally to the SDK, and exposes per-test overrides so parallel workers do not collide. An agent can add the fixture, wire the test helper into the repo, and list which changed code paths lack a flag-on or flag-off test. Everything is local; a person only reviews the PR.
- Evidence (8 entries):
  - [first-hand; Flagsmith; 2021-08] https://github.com/Flagsmith/flagsmith/discussions/282 - 2 upvotes: user cannot see how to set flag values in unit tests to cover both paths; the answer is to drive the API against a test environment.
  - [first-hand; Flagsmith; 2023-06] https://github.com/Flagsmith/flagsmith/discussions/2313 - 1 upvote: new user asks to serve flags from a local JSON file instead of calling the API.
  - [first-hand; LaunchDarkly; 2025-11] https://github.com/launchdarkly/ldcli/issues/634 - Closed, 1 comment: to start the dev server in CI without calling LaunchDarkly they must commit a SQLite file; wants state loaded from a text file.
  - [first-hand; LaunchDarkly; 2025-06] https://github.com/launchdarkly/ldcli/issues/564 - Closed, 3 comments: parallel Playwright workers need independent flag state on one machine.
  - [first-hand; Unleash; 2019-02] https://github.com/Unleash/unleash/issues/389 - Closed, 2 thumbs-up, 8 comments: asks whether each developer should run a private instance for local development.
  - [first-hand; PostHog; 2022-12] https://github.com/PostHog/posthog/issues/13160 - Closed, 42 thumbs-up, 27 hearts, 12 comments: wants a test environment so testing does not pollute production flags; commenters call manual syncing tedious and error-prone.

### S1-16 - Setting up known flag states for tests and CI is manual
- Problem: A developer who wants tests to run with each flag on and off, or wants a fresh Flagsmith in CI with known flags, has to work it out alone. There is no documented approach for unit, integration or end-to-end tests, a self-hosted instance needs a user and key created before anything can be scripted, and configuration made in the dashboard is not easily stored next to the code.
- Who: Developers evaluating or adopting Flagsmith, often on the self-hosted open-source build; several were at evaluation stage. | Frequency: per release | Small-team relevance: high - this is an adoption-stage problem and adoption-stage users are disproportionately small teams
- Today: Drive the admin API from test set-up code; mock the SDK; export flags to a JSON file with the CLI and load it in offline mode; create the first admin user by hand.
- Rated moderate: Five first-hand questions over five years, mostly from people at the adoption stage, and a still-unwritten docs page with 2 thumbs-up.
- Flagsmith (partial): Building blocks exist: offline mode and local files in server SDKs, CLI export of an environment document, environment cloning, and a 2023 fix for creating the first user without the UI (per #2601). No guide and no tool ties them together; the testing docs page does not cover automated tests.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly SDKs ship a test data source and file data source; OpenFeature has an in-memory provider for tests; Unleash supports bootstrap files.
- Agent (yes): The agent reads the flags a codebase uses and the live environment, then generates test fixtures: an offline environment document, a parametrised on/off matrix for the flags a changed file touches, or a short-lived cloned environment per pull request that it deletes afterwards. Generating fixtures is automatic; creating or deleting environments asks first.
- Evidence (7 entries):
  - [first-hand; Flagsmith; 2021-08] https://github.com/Flagsmith/flagsmith/discussions/282 - User asks how to manipulate flag values in unit tests to cover both code paths; answer is to drive the API. 2 upvotes.
  - [first-hand; Flagsmith; 2022-05] https://github.com/Flagsmith/flagsmith/issues/1041 - User wants to set up Flagsmith entirely programmatically but an admin API key can only be made through the UI; says this would stop them from initial testing. Open since May 2022, 5 comments.
  - [first-hand; Flagsmith; 2023-08] https://github.com/Flagsmith/flagsmith/issues/2577 - Evaluating user wants to keep flag configuration beside source code for repeatable tests against the SDK; a second user says the existing import/export is not a full solution. Closed Feb 2024 when feature import/export launched, 4 comments.
  - [first-hand; Flagsmith; 2023-08] https://github.com/Flagsmith/flagsmith/issues/2601 - Same user runs Flagsmith in testcontainers and had to create a user by hand for every new container. Closed Nov 2023 as fixed.
  - [first-hand; Flagsmith; 2023-06] https://github.com/Flagsmith/flagsmith/discussions/2313 - New user asks whether flags can be served from a local JSON file instead of calling the API. 1 upvote.
  - [second-hand; Flagsmith; 2024-08] https://github.com/Flagsmith/flagsmith/issues/4524 - Staff-opened request for a docs page on unit, integration and end-to-end testing with flags. Open since Aug 2024, 2 thumbs-up, 0 comments, not written.

### S2-24 - Testing both sides of a flag needs a home-made fake client
- Problem: A developer wants unit, integration and end-to-end tests to run with a flag forced on and forced off. Most SDKs ship no fake or mock, and the export format cannot be fed to the SDK as a bootstrap file, so each team writes its own fake client, mocks hooks, or tests only one path.
- Who: Front-end and back-end developers writing automated tests; one team new to the tool using Selenium | Frequency: per flag | Small-team relevance: high - small teams have no test-infrastructure group to build the fake
- Today: Home-made fake client class; mocking the hook; bootstrap files with polling disabled; a dedicated test user.
- Rated strong: The same request appears in five SDK repos and two discussions across six years.
- Flagsmith (partial): Flagsmith SDKs have offline mode and default flags, and an environment export for offline mode exists (issues #2024 and #3226 closed; docs not read in detail). Ready-made test helpers were not checked.
- Competitors: Unleash has a fake client in Java only, bootstrap files and a browser Toolbar for local overrides; the requester cites a competitor's Jest mock.
- Agent (maybe): Generate a test fixture from an environment's current state and, for each new flag in a pull request, generate or flag missing tests for the on and off paths. It opens a PR; humans review as with any code.
- Evidence (7 entries):
  - [first-hand; Unleash; 2022-05] https://github.com/Unleash/unleash/issues/1619 - Team that just adopted the tool cannot reliably control flags in Selenium tests and wants a fake proxy for CI; told to use bootstrap, and that a server is not planned.
  - [first-hand; Unleash; 2025-01] https://github.com/Unleash/unleash-js-sdk/issues/241 - Open (reopened), 3 comments. Wants an official fake client for integration tests; maintainers say it is not a priority.
  - [first-hand; Unleash; 2025-01] https://github.com/Unleash/unleash-node-sdk/issues/700 - Wants a fake facade like the Java SDK's to manipulate flag values in unit and integration tests.
  - [first-hand; Unleash; 2022-07] https://github.com/Unleash/unleash-react-sdk/issues/68 - 6 comments. Wants a mock provider for components using flag hooks; a commenter shares a hand-written mock client.
  - [first-hand; Unleash; 2019-04] https://github.com/Unleash/unleash-go-sdk/issues/36 - 9 comments. Asks for an interface or fake client for Go tests.
  - [first-hand; Unleash; 2025-01] https://github.com/orgs/Unleash/discussions/9117 - Used the UI export as an SDK bootstrap file to mock flags in CI; the formats are incompatible.

### S2-04 - Seeding a fresh local, CI or per-tenant instance with known flags
- Problem: A developer spins up a flag server in Docker for local work or CI, or provisions a new tenant environment, and needs it to start with a known set of flags, variants and API tokens. There is no first-class way to declare that starting state, and one vendor removed its startup file import before restoring it.
- Who: Developers running local or CI instances; a team that provisions per-tenant and test infrastructure with Terraform | Frequency: continuous | Small-team relevance: high - small teams run local Docker instances and CI without a platform team to script this
- Today: curl scripts against the admin API after the container starts; environment variables for initial tokens; startup import file; Flipt's local file backend.
- Rated strong: Six first-hand accounts with the same need from different angles (local dev, CI, tenants).
- Flagsmith (unknown): Not checked how a fresh self-hosted Flagsmith is seeded. Related pieces exist: bulk import/export, organisation import/export, an environment export for offline mode, and a Terraform provider with feature resources.
- Competitors: Unleash re-added startup import (IMPORT_FILE variables) after complaints; Flipt's file and Git backends make seeding a file copy.
- Agent (maybe): A CLI-style tool could snapshot a Flagsmith environment into a seed file and replay it into a local or ephemeral instance; it needs little judgement, so it is more a tool than an agent. No approval needed for non-production targets.
- Evidence (7 entries):
  - [first-hand; Unleash; 2025-02] https://github.com/Unleash/unleash/issues/9297 - 3 comments. Wants to pass a default set of flags to the container, created if missing and then overridden by changes made in the UI.
  - [first-hand; Unleash; 2024-02] https://github.com/Unleash/unleash/issues/6306 - 5 comments. A Quarkus dev-services integration depended on file import at startup, which the new import/export dropped; maintainer says it was not widely adopted.
  - [first-hand; Unleash; 2022-12] https://github.com/orgs/Unleash/discussions/2677 - Author writing an adapter wants CI to start Unleash in Docker and create toggles and variants through the admin API; solved the token part with an init-token variable.
  - [first-hand; Unleash; 2023-03] https://github.com/orgs/Unleash/discussions/3292 - Wants to create an API token by API request so a local dev environment can come up without opening the UI.
  - [first-hand; Unleash; 2025-06] https://github.com/Unleash/terraform-provider-unleash/issues/126 - Comment in a thread with 6 thumbs-up: team provisions fresh infrastructure for tenants and test environments with Terraform and needs flags set there; calls the gap a 'deal breaker'.
  - [first-hand; Flipt; 2023-09] https://github.com/flipt-io/flipt/issues/2113 - 6 comments. Team wants to export production config across all namespaces so developers can import the same setup locally; per-namespace export makes that error-prone.

## E2. Flagged code ships with one state untested

A feature goes out behind a flag with only the 'on' path (or only the 'off' path) tested. The other state breaks when the flag is flipped.

### S6-15 - Flagged code ships with one state untested
- Problem: Code behind a flag is developed and tested with the flag on, then merged with the flag off, or the reverse. Nobody tests every combination, tests do not pin flag state, and CI either ignores flags or depends on the flag service. The untested state is found in production.
- Who: Developers and QA on teams of any size; includes a contractor at a startup and a team new to flags | Frequency: per flag | Small-team relevance: high - a small team has no QA function to catch the untested state, and coding agents now make the same mistake
- Today: Parametrised tests for both values where someone remembers, manual toggling during development, and a full regression pass by QA.
- Rated strong: Eight first-hand accounts over six years and several team sizes, two of them on Flagsmith's own launch thread; research/08 read the 'flags in CI' thread but did not record this as a pain.
- Flagsmith (partial): The CLI can snapshot an environment (`flagsmith environment document`, `flagsmith eval --js > flags.json`) and `evaluate <feature> --test` exits non-zero when a flag is off. The JavaScript SDK docs do not mention mocking flags in tests. Server SDK offline mode was not checked.
- Competitors: none found that generate or enforce both-state tests.
- Agent (yes): On a PR that adds or reads a flag, the agent runs the tests twice, once against a snapshot of production flag values and once with the new flag on, and reports which state has no test covering it. It can add the missing test cases to the PR; the human reviews them.
- Evidence (10 entries):
  - [first-hand; none; 2026-08] https://news.ycombinator.com/item?id=49228581 - Launching behind a flag often skips integration and end-to-end testing, so the flagged path stays untested until launch. (HN Algolia API, read twice.)
  - [first-hand; Flagsmith; 2020-10] https://news.ycombinator.com/item?id=24931446 - On the Bullet Train (now Flagsmith) thread: asks how to test when three or more flags touch the same component and the combinations multiply. (HN Algolia API, read twice.)
  - [first-hand; Flagsmith; 2020-10] https://news.ycombinator.com/item?id=24928722 - Same thread: asks whether every flag permutation must be tested for a flag spanning front end and back end, and how to choose. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-05] https://news.ycombinator.com/item?id=35897591 - With permanent overlapping flags the UI has to be checked with one flag, both and none, and it gets worse as more overlap. (HN Algolia API, read twice.)
  - [first-hand; none; 2023-06] https://news.ycombinator.com/item?id=36348057 - Argues for deterministic flag values in the test suite and explicit tests of the enabled state alongside the disabled one. (HN Algolia API, read twice.)
  - [first-hand; DevCycle; 2023-02] https://roman.pt/posts/feature-flags-at-building-radar/ - Contractor at Building Radar: flags are often on in development and staging but off in production; 'Don't forget about the OFF state'. They write pytest cases for both values.

## E3. Pull requests, tickets and editors do not show the flags a change touches

A reviewer cannot see which flags a diff adds, reads or removes, or their current state. Linking a flag to its ticket and pull request is manual, and there is no editor integration.

### S8-01 - Pull requests do not show which flags their diff touches
- Problem: A reviewer cannot tell from a pull request which flags the diff adds, removes or still reads, or what state those flags are in. In Flagsmith a comment appears on a PR only after someone opens the flag, goes to its Links tab and picks that PR by hand. Flag-affecting code is approved blind, and nobody notices the PR that deletes the last reference to a flag.
- Who: Engineers and reviewers; team size not stated. The competitor Actions are run on every PR by their users. | Frequency: per release | Small-team relevance: medium - cheap to adopt on one repo; value grows with the number of flags
- Today: Link the flag to the PR by hand in Flagsmith; grep the diff; or nothing.
- Rated moderate: Two vendors ship it and their trackers show real use and friction, but no request for it was found in Flagsmith's own tracker.
- Flagsmith (partial): GitHub and GitLab integrations post a state comment on a PR or issue that was linked by hand, and on every later flag change. Nothing reads the diff.
- Competitors: LaunchDarkly and DevCycle ship GitHub Actions that comment with flags added or removed by the diff; LaunchDarkly's also creates the flag link.
- Agent (yes): A GitHub Action or bot lists the project's features with the CLI, scans the PR diff for them, posts one comment with each flag's state per environment, and creates the flag-to-PR link through the API. It also warns on 'last reference removed' and 'key not found in Flagsmith'. All of that is automatic; any follow-up write (create, archive) waits for a person.
- Evidence (6 entries):
  - [first-hand; LaunchDarkly; 2024-12] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/138 - Open, 5 thumbs-up, 3 comments: the Action rebuilds its Docker image on every run (over a minute); a commenter is considering removing it from PR workflows.
  - [first-hand; LaunchDarkly; 2024-06] https://github.com/launchdarkly/find-code-references-in-pull-request/issues/121 - Open, 0 comments: user wants flags found in a PR written to the Jira custom field, because the Jira app only connects flags manually.
  - [first-hand; DevCycle; 2023-06] https://github.com/DevCycleHQ/feature-flag-pr-insights-action/issues/24 - Closed, 1 comment: user asks for no comment when nothing changed, because bot comments make PRs messy; vendor added an option.
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly/find-code-references-in-pull-request - README: the Action comments on a PR whenever a flag reference is found in the diff and creates a flag link in LaunchDarkly automatically.
  - [second-hand; DevCycle; unknown] https://github.com/DevCycleHQ/feature-flag-pr-insights-action - README: comments on each PR with the features added or removed by the change; the docs list the same for GitLab merge requests.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/third-party-integrations/project-management/github - Flagsmith's GitHub integration: a flag is attached to an issue or PR in four manual steps from the feature's Link tab; no scan of the diff.

### S1-37 - Linking flags to tickets and pull requests is manual
- Problem: Teams want each flag tied to the ticket or pull request it belongs to, so that work on the ticket and the state of the flag stay connected. A Jira integration was the second most upvoted idea in Flagsmith's forum. The integrations that now exist link by hand, the link is one-directional in Jira, and they break down in large GitLab or GitHub organisations.
- Who: Teams using Jira, GitHub or GitLab with Flagsmith; several customers per Flagsmith staff, one team evaluating self-hosted with about 1,775 GitLab projects. | Frequency: per flag | Small-team relevance: medium - small teams use GitHub or Linear more than Jira; the wish to create the flag from the ticket is general
- Today: Paste the ticket link into the flag description or a custom field; link through the integration panel by hand; nothing.
- Rated moderate: Clear demand signal for ticket linkage (7 upvotes) that Flagsmith has partly met; the remaining gaps are specific and small.
- Flagsmith (partial): GitHub, GitLab and Jira integrations exist and can link a flag to an issue, pull request or merge request and comment flag state on it. Links are made by hand; Jira automations cannot read the fields.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly has Jira and GitHub integrations including flag links in Jira issues; Unleash has a Jira plugin.
- Agent (yes): Starting from a ticket, the agent creates the flag with the team's naming and metadata, links the two, and when the ticket or pull request closes, proposes the next step (enable in production, or schedule cleanup). Creating a flag in non-production can be automatic; anything in production waits for a person.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2025-09] https://github.com/Flagsmith/flagsmith-jira-integration/issues/37 - User cannot read the flag fields in Jira automations, so cannot trigger follow-up work when a ticket with a flag is marked Done. Open.
  - [first-hand; Flagsmith; 2026-09] https://github.com/Flagsmith/flagsmith/issues/8552 - User evaluating self-hosted: the GitLab project picker loads only the first 100 projects with no search, so about 94% of their 1,775 projects cannot be selected. Open, 2 comments.
  - [second-hand; Flagsmith; 2023-04] https://github.com/Flagsmith/flagsmith/discussions/2133 - Staff: several customers have asked for a Jira integration, including creating a flag from a Jira issue. 7 upvotes, second most upvoted discussion; marked implemented Apr 2024.
  - [second-hand; Flagsmith; 2024-07] https://github.com/Flagsmith/flagsmith-jira-integration/issues/34 - Staff: Flagsmith does not show which Jira issue a feature is associated with; it can only be done by hand with custom fields. Open.

### S8-05 - Flag state cannot be seen or changed from the editor
- Problem: A developer writing code that reads a Flagsmith flag has to switch to the dashboard to find the exact key, check what it is set to in each environment, or flip it to test a path. Flagsmith has no VS Code or JetBrains extension. On a shared environment the only switch available is the global one, which affects every teammate.
- Who: Developers; one reporter describes working in a larger team where global toggles are risky. | Frequency: continuous | Small-team relevance: medium - saves context switches for anyone, but small teams with few flags feel it less
- Today: Keep the dashboard open in a browser tab; copy keys by hand; ask a coding agent through the MCP server.
- Rated moderate: Four vendors ship an extension and their trackers show use; no request for one was found in Flagsmith's tracker.
- Flagsmith (missing): No editor extension in the Flagsmith organisation's repos or integrations docs. Editors are reached only through the MCP server.
- Competitors: LaunchDarkly, ConfigCat, DevCycle and Statsig ship VS Code extensions; ConfigCat also ships a JetBrains plugin; LaunchDarkly's IntelliJ plugin repo is archived.
- Agent (yes): An editor extension (or MCP-backed helper) that resolves a flag key under the cursor with `flagsmith flag get` for each environment, and offers 'enable for me only', which writes an identity override rather than a global change. Reads are automatic; every write shows the target environment and asks for confirmation.
- Evidence (6 entries):
  - [first-hand; LaunchDarkly; 2024-02] https://github.com/launchdarkly/ld-vscode/issues/117 - Closed, 4 comments: developer on a larger team can rarely flip the global flag state and wants to add or remove only themselves as a target from the editor; vendor added Quick Targeting.
  - [first-hand; ConfigCat; 2025-11] https://github.com/configcat/vscode-extension-configcat/issues/42 - Closed, 1 thumbs-up, 4 comments: user says the extension is not useful without searching flags by name or key.
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly/ld-vscode - README lists hover details, flag-key autocomplete, a flag explorer, create boolean flag, toggle flag, 'flags in file' and a flag lens.
  - [second-hand; ConfigCat; unknown] https://github.com/configcat/vscode-extension-configcat - README: toggle flags, add targeting or percentage rules, find usages and create flags from VS Code.
  - [second-hand; Statsig; unknown] https://github.com/statsig-io/statsig-code - README lists a flag summary, hover insights, CodeLens and diagnostics among its features.
  - [second-hand; Flagsmith; 2026-02] https://github.com/Flagsmith/flagsmith/issues/6676 - Open, by Flagsmith staff, title only: get the MCP server listed in the VS Code Marketplace - Flagsmith's editor story is MCP, not an extension.

### S8-21 - Linear, Trello and Azure Boards users have no flag integration
- Problem: A startup that plans in Linear, or a team on Trello or Azure Boards, cannot link a Flagsmith flag to a ticket, create a flag from the ticket, or see rollout status there. Flagsmith's project-management integrations are Jira (SaaS only), GitHub and GitLab.
- Who: Product and engineering at startups using Linear or other non-Jira trackers; not stated in a source. | Frequency: per flag | Small-team relevance: high - by this researcher's judgement, not a source: Linear is common at the startup stage the team targets
- Today: Paste the flag URL into the ticket.
- Rated weak: Competitor documentation only; no user request was found.
- Flagsmith (missing): No Linear, Trello, Asana or Azure DevOps integration.
- Competitors: Reflag integrates with Linear; ConfigCat with Trello and monday.com; LaunchDarkly with Trello and Azure DevOps; FeatBit with Azure DevOps.
- Agent (yes): A Linear agent: mention it on an issue to create a flag named after the issue and link the two, and it posts rollout changes back to the issue. Flag creation happens on the mention, which is the human request; production changes still confirm.
- Evidence (4 entries):
  - [second-hand; Reflag; unknown] https://docs.reflag.com/integrations/linear.md - Reflag's Linear integration: mention @reflag to create a flag for an issue or change access and stage, and broadcast flag changes to the linked issue or project.
  - [second-hand; ConfigCat; unknown] https://configcat.com/docs/integrations/overview/ - ConfigCat has a Trello Power-Up and a monday.com app that toggle features from a card or board item.
  - [second-hand; FeatBit; unknown] https://github.com/featbit/featbit-azure-devops-extension - FeatBit publishes an Azure DevOps extension (repo description; README not read).
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/third-party-integrations/ - Flagsmith's integrations index lists Jira, GitHub, GitLab, Slack and a ServiceNow page that says it is not supported.

## E4. Deciding whether a change deserves a flag

Small teams have no rule for which changes go behind a flag. It is decided ad hoc at review time, or not at all.

### S6-02 - Deciding which changes deserve a flag at all
- Problem: A developer on a small team has no rule for when a change should go behind a flag. Some flag nothing and learn in an incident; others flag everything and bury the code in conditionals, including changes such as schema migrations that a flag cannot protect. People new to flags ask for a guide, and experienced solo developers write their own criteria.
- Who: Solo developers and small teams starting with flags; one speaker runs two products with a few thousand monthly active users | Frequency: per release | Small-team relevance: high - this is the first question a small team hits, before any tool question
- Today: Personal rules of thumb, or none. One solo developer flags money paths and third-party APIs on the critical path and skips small or irreversible changes.
- Rated moderate: One detailed first-hand account and several short ones; much of the rest is opinion that flags are overkill for small teams, which is itself the decision problem.
- Flagsmith (unknown): Not checked. Nothing in the Flagsmith docs pages opened for this slice advises whether a given change should be flagged.
- Competitors: none found in this slice. The hackathon organisers list 'PR reviewer that wraps risky code in flags' as a starter idea, so expect other entries here.
- Agent (yes): A PR reviewer applies explicit criteria (touches billing code, a third-party call on a critical path, a schema migration that a flag cannot undo) and says flag or no flag with the reason. On approval it creates the flag in Flagsmith and wraps the code; it never flags on its own.
- Evidence (6 entries):
  - [first-hand; none; 2026-05] https://dev.to/alexcloudstar/feature-flags-for-solo-developers-in-2026-when-you-need-them-when-you-do-not-and-what-i-actually-17hi - Solo developer with a few thousand MAU spells out his own when-to-flag rules (money paths, third-party APIs on the critical path, segment rollouts; not small, irreversible or pre-launch changes). Two reader comments agree enterprise tools are oversized.
  - [first-hand; none; 2025-08] https://news.ycombinator.com/item?id=44822233 - Commenter says they have never needed more than on/off and that a platform is unnecessary without A/B tests, gradual rollouts or a metrics platform. (HN Algolia API, read twice.)
  - [first-hand; none; 2021-11] https://news.ycombinator.com/item?id=29282658 - Runs homegrown flags: fine for showing a tab, but risky changes with schema changes are hard to flag without cluttering the code. (HN Algolia API, read twice.)
  - [first-hand; none; 2025-12] https://news.ycombinator.com/item?id=46447224 - Separates two uses: hiding unfinished code (an env var is enough, build it) and rollouts or A/B tests (buy it). (HN Algolia API, read twice.)
  - [first-hand, UNVERIFIED; none; 2022-04] https://news.ycombinator.com/item?id=30902258 - Ask HN titled 'Do you have a guide on how to use feature flags?' (8 points, 5 comments). Seen in a search listing only; thread not opened.
  - [second-hand; none; 2020-10] https://news.ycombinator.com/item?id=24930030 - On the Bullet Train (now Flagsmith) thread (111 points, 30 comments): small teams can usually skip flags unless they need A/B tests; general opinion. (HN Algolia API, read twice.)

### S7-13 - Deciding at review time whether a change needs a flag
- Problem: A developer or reviewer has to judge, for each pull request, whether the change is risky enough to ship behind a flag, and then create and wire it. The judgement varies by reviewer, and what counts as risky differs by team and industry.
- Who: Developers and reviewers; a contributor to Unleash's MCP asked for team-specific risk categories | Frequency: per release | Small-team relevance: medium - small teams flag less, but have no reviewer to spare
- Today: Reviewer judgement; team guidelines in a wiki.
- Rated moderate: Mostly vendor material plus one user proposal; an organisers' starter idea that LaunchDarkly has already productised and another entrant is building.
- Flagsmith (missing): No classifier, skill or GitHub app. Not checked: whether the GitHub integration does more than link flags to issues and PRs.
- Competitors: LaunchDarkly (skills, Release Autopilot, GitHub Agent HQ agent) and Unleash (`featureops`).
- Agent (yes): A PR check that scores the diff against a team-editable risk list, recommends flag or no flag with reasons, and on approval creates the Flagsmith flag and pushes the wrapping commit.
- Evidence (5 entries):
  - [first-hand; Unleash; 2026-04] https://github.com/Unleash/unleash-mcp/issues/51 - Proposal for configurable risk categories and weights, because what is risky differs for finance, healthcare and others. Closed when the tool was dropped in v2, 1 comment.
  - [first-hand; Flagsmith; 2026-11] https://github.com/kcprabin/Flagsmith_Agent - A third-party release-readiness agent on Google ADK and the Flagsmith MCP that checks whether risky changes are guarded; created 25 Nov 2026, 0 stars.
  - [second-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/ai-tooling/blob/HEAD/skills.json - `should-flag-change` decides whether a committed change should ship behind a flag; `should-auto-approve` rates review risk low, medium or high.
  - [second-hand; LaunchDarkly; 2026-11] https://launchdarkly.com/docs/home/release-autopilot - Release Autopilot reviews a pull request marked ready and recommends a flag and release plan; a person approves before the flag is created and the code wrapped. Private GitHub repositories, select plans.
  - [second-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-claude-skills - `featureops` skill evaluates a change for risk, creates flags with consistent naming and wraps code.

### S2-16 - Fixed risk scoring for 'should this change be behind a flag'
- Problem: A tool that decides whether a code change should be wrapped in a flag uses one built-in taxonomy (authentication and payments critical, API changes high, refactors low). Teams in regulated or specialised domains need their own categories and weights, such as audit logging or patient data, and cannot supply them.
- Who: One contributor describing regulated fintech and healthcare teams; not a named deployment | Frequency: per release | Small-team relevance: medium - small teams want sensible defaults more than tuning, but the organisers' PR-reviewer idea needs some notion of…
- Today: Accept the default scoring; decide by hand in code review.
- Rated weak: A single proposer, who writes about hypothetical teams rather than their own; the vendor then removed the tool.
- Flagsmith (missing): No risk-evaluation tool appears in Flagsmith's MCP tool list (research/01); not checked beyond that.
- Competitors: Unleash's first MCP server had an evaluate_change tool with fixed weights and removed it in the rewrite; the risk step now lives in a forkable Claude skill.
- Agent (yes): A PR reviewer reads team-declared risk rules from the repo, scores the diff, and proposes a flag where the score is high, with its reasoning. It only comments and drafts; a human accepts the wrap and the flag creation.
- Evidence (2 entries):
  - [first-hand; Unleash; 2026-04] https://github.com/Unleash/unleash-mcp/issues/51 - Proposal for a repo config file and presets for risk categories and weights; closed as not planned 2026-11 because the tool was dropped in the server's second version.
  - [second-hand; Unleash; 2026-11] https://github.com/Unleash/unleash-claude-skills - README: the 'featureops' skill evaluates a change for risk, creates flags, wraps code and plans rollouts, and ships as a template teams fork and adapt.

## E5. From ticket to flag, code and rollout plan is assembled by hand

Going from a feature request to a created flag, wired code and a rollout plan is several manual steps, with launch preconditions kept in one person's head. Agents that create a flag stop there, and the flag is never evaluated.

### S7-14 - Ticket to flag, code and rollout plan is assembled by hand
- Problem: When a feature request arrives in an issue tracker or chat, someone creates the flag in one tool, links it in another, wraps the code and writes down a rollout plan. The pieces are done by hand and often not linked.
- Who: not stated | Frequency: per release | Small-team relevance: unknown - no user voice found
- Today: Create the flag in the dashboard and paste links between tools.
- Rated weak: Vendor material only; no first-hand request found in this slice.
- Flagsmith (missing): No agent in an issue tracker or chat tool. Flagsmith links flags to Jira and GitHub items (from earlier notes; not re-checked).
- Competitors: Reflag's Linear agent; LaunchDarkly's GitHub agent.
- Agent (yes): An agent assigned to a ticket drafts the flag, the code change and a rollout plan as one proposal. A person approves the plan before the flag is created.
- Evidence (2 entries):
  - [second-hand; Reflag; 2025-10] https://reflag.com/blog/coding-agent-feature-flags - Reflag describes a Linear agent that creates flags from issues, manages targeting and posts access changes as comments.
  - [second-hand; LaunchDarkly; 2026-11] https://github.com/launchdarkly/launchdarkly-github-agent - A GitHub Agent HQ agent that, when assigned to an issue or PR, detects rollout candidates and creates the flag; 8 stars.

### S4-15 - The agent creates a flag and stops; it is never used
- Problem: Developers now build features by talking to a coding agent and rarely open the flag dashboard. When asked, the agent creates the flag through MCP and stops: it does not add the check to the code, try it on and off locally, confirm the targeting matches the developer, or plan the rollout. PostHog reports that flag creation through MCP is growing fast but many of those flags are never evaluated.
- Who: Developers using coding agents; PostHog's flags team describing its own usage data | Frequency: per flag | Small-team relevance: high - small teams are the heaviest users of coding agents and have no release process to fall back on
- Today: Developer wires the flag by hand after the agent creates it; or the flag is abandoned.
- Rated moderate: Vendor-voiced, but it is a statement about the vendor's own usage data and is the top item in its quarterly plan; no user issue found.
- Flagsmith (partial): Flagsmith ships an official coding-agent prompt that sets up an experiment end to end; nothing found in research/01 for a flag-by-default or wire-and-verify flow. Not re-checked this round.
- Competitors: PostHog plans a skill that creates the flag, adds the SDK check, toggles it locally both ways, checks targeting and proposes a rollout; not shipped as of its Q4 plan. LaunchDarkly has agent skills (earlier rounds).
- Agent (yes): Matches the organisers' 'feature request to flagged rollout' starter idea. The differentiator PostHog names is verification: the agent creates the Flagsmith flag, adds the check, runs the code with the flag on and off, confirms the evaluation was recorded, and proposes a rollout plan; a human approves the PR and the production enablement.
- Evidence (5 entries):
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog.com/blob/master/contents/teams/feature-flags/objectives.mdx - Q4 2026 objective: agents create the flag and stop without wiring, local testing or a rollout plan; 'MCP flag creation is booming, but many of those flags are never evaluated'. Success metric is the share of agent-created flags that get evaluated.
  - [second-hand; PostHog; 2025-12] https://github.com/PostHog/wizard/issues/204 - 'Add feature flags product integration' to the setup wizard; open since 2025-12 with no comments.
  - [second-hand; PostHog; 2025-12] https://github.com/PostHog/wizard/issues/205 - 'Add experiments product integration' to the setup wizard; open since 2025-12.
  - [second-hand; PostHog; 2026] https://github.com/PostHog/posthog.com/blob/master/contents/docs/model-context-protocol/use-cases.mdx - PostHog's MCP use-case page shows a prompt that creates a flag and wires it into a failing code path in the repo, presented as the intended end-to-end use.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog.com/blob/master/contents/teams/experiments/objectives.mdx - Experiments team Q4 2026: treat MCP as the primary surface, interview customers who use experiments through agents and learn why they still come to the UI; build an AI-driven wizard for a first experiment.

### S6-28 - Launch preconditions for a flag live in one engineer's head
- Problem: A flag is often off for a reason that is not about code: a translation is missing, a legal requirement applies in one market, a dependent flag is off, a customer has not been told. The person who flips it, often a product manager, does not know, and the flag tool has nowhere that stops them.
- Who: Engineers and product managers at small B2B companies | Frequency: per release | Small-team relevance: medium - in a small company the product manager or founder flips flags directly
- Today: A verbal warning, a note in the ticket, or the flag description if anyone fills it in.
- Rated weak: Two first-hand incidents in this slice; research/08 section G has two related accounts about documentation and customer notice lagging a rollout.
- Flagsmith (unknown): Flags have a description field and paid plans have change requests; a per-flag checklist that blocks enabling was not looked for. Not checked.
- Competitors: none found.
- Agent (yes): The agent keeps a short precondition list with each flag (translations present, dependent flag on, docs page live, named customers notified), checks what it can automatically when someone asks to enable the flag in production, and shows the unmet items to the approver instead of flipping it.
- Evidence (2 entries):
  - [first-hand; none; 2023-08] https://news.ycombinator.com/item?id=37090308 - Engineer shipped English-only copy behind a flag and warned that a second language was a legal requirement in one country; the product manager enabled it anyway for a big US customer, and within hours an angry customer called and the founder got involved. (HN…
  - [first-hand; none; 2026-06] https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m - Engineering manager: an undocumented dependency between two flags meant enabling one alone broke the feature; he now says cross-system flag dependencies must be written where people will see them.

## E6. A gradual rollout is manual steps, and nothing stops it when errors rise

Ramping a feature means repeating the same edit at each percentage, watching dashboards, and reverting by hand if someone notices a problem. An alert cannot turn a flag off, and a plain rollout has no metric read-out.

### S1-22 - A gradual rollout is several manual steps repeated at every stage
- Problem: To roll a boolean flag out to a percentage of users, a developer creates a segment with a percentage-split rule, adds a segment override on the flag, then comes back to raise the percentage each time, and finally removes the override and the segment. Flagsmith's own onboarding work describes this as a few manual steps and tested demand for something better with a placeholder screen.
- Who: Any developer doing a percentage rollout in Flagsmith; reported by Flagsmith's own product team and one SaaS user. | Frequency: per release | Small-team relevance: medium - small teams do percentage rollouts but often skip the ladder altogether
- Today: Follow the documented manual procedure; set a reminder to raise the percentage; skip gradual rollout and flip the flag for everyone.
- Rated moderate: The vendor's own description of the manual procedure plus one user's complaint about its debris; adds Flagsmith mechanics to an already-known theme.
- Flagsmith (partial): Percentage rollout is done with a percentage-split segment and an override. Release Pipelines (closed beta) automate timed stages and can abort on Feature Health; Experimentation can ramp exposure. Nothing generally available steps a plain flag up a ladder.
- Competitors: General knowledge, not verified in this pass: Unleash has a native gradual-rollout strategy with a percentage slider; LaunchDarkly has percentage, progressive and guarded rollouts; GrowthBook Safe Rollouts and Statsig scheduled rollouts automate the ramp.
- Agent (yes): The agent creates the split segment and override, raises the percentage on a schedule, checks a health signal between steps, and removes the segment and override at 100%. It prepares each step on its own and asks a human before each increase and before cleanup.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2026-05] https://github.com/Flagsmith/flagsmith/issues/7468 - SaaS user notes that creating segments for frequent operations such as gradual rollout of a simple boolean leaves orphaned segments to clean up. Open, 3 comments.
  - [first-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/7973 - User: scheduled changes reach local-evaluation SDKs up to one refresh interval late because the SDK cannot know a change is coming. Open.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/8036 - Staff onboarding issue: gradual rollout today requires several manual steps (create a segment with a percentage split, add an override, raise the percentage over time); a fake-door screen was added to gauge interest. Closed Aug 2026.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/managing-flags/release-pipeline - Release Pipelines are in closed beta by request to support; stages have On Enter and Wait For triggers and enable/disable actions; a pipeline cannot be modified once published; aborted flags are only visible in the audit log.

### S4-09 - Ramping a rollout or experiment in stages is manual
- Problem: To ramp from 5% upwards a person changes the percentage, waits, opens the exposures view, checks the split and the guardrail metrics, and repeats. Nothing guides or records the loop, and scheduled changes only move percentages on a timer without checking anything.
- Who: Engineers and product managers running experiments; one outside user asking for automatic phased release | Frequency: per release | Small-team relevance: medium - small teams ramp less formally, but the ones who do have no tooling
- Today: Edit the rollout percentage by hand at each step; scheduled flag changes on fixed dates.
- Rated moderate: Clear description of the manual loop from the vendor and two user requests, none with votes; theme already evidenced in earlier rounds.
- Flagsmith (partial): Scheduled flags and release pipelines are paid features; the experiment `rollout` endpoint exists but is not an MCP tool (shortlist).
- Competitors: PostHog: scheduled changes and an MCP tool to set a condition's rollout; ramp plans are only a request. GrowthBook Safe Rollouts and Statsig have guarded ramps (earlier rounds).
- Agent (yes): This is shortlist idea 5: the agent proposes a ladder, checks split health and guardrails at each rung, and asks for approval before every increase.
- Evidence (4 entries):
  - [first-hand; PostHog; 2024-04] https://github.com/PostHog/posthog/issues/21981 - An outside user asks for automatic phased releases instead of manually adjusting the percentage and internal/external audiences; closed 2025-06 as covered by scheduled changes.
  - [first-hand; PostHog; 2025-11] https://github.com/PostHog/posthog/issues/41413 - A user asks for an estimate of the time needed when raising an experiment's share from X% to Y%; open.
  - [second-hand; PostHog; 2026-09] https://github.com/PostHog/posthog/issues/106346 - 'Progressive ramp workflow with validation checkpoints': describes the manual loop step by step and says no product feature guides or records it; open.
  - [second-hand; PostHog; 2023-01] https://github.com/PostHog/posthog/issues/13842 - 'Automated/scheduled rollouts' roadmap issue; shipped 2024-03 as scheduled flag changes (time-based only).

### S2-30 - The team's standard rollout recipe is repeated by hand per flag
- Problem: A team has a fixed way to release, for example on only for client versions that contain the code and then wider in steps, and repeats it by hand for each flag. Templates and automatic progression sit on enterprise tiers, and where templates exist later stages are still started manually.
- Who: Teams with a release convention; one with a large user base where 1% is already many users | Frequency: per release | Small-team relevance: medium - small teams have a recipe too, usually unwritten
- Today: Follow a checklist; click through each stage; finish the last step in the UI.
- Rated moderate: Two first-hand reports plus vendor documentation of the shipped answer; adds competitor detail to the known rollout-babysitting problem.
- Flagsmith (partial): Release pipelines exist on paid plans; nothing on Free (research/01).
- Competitors: Unleash made automated release management generally available in v8 (2026-06): templates, time-based milestone progression and metric safeguards. Flipt has none; its progressive-rollout RFC from 2023 drew no comments.
- Agent (yes): Store the team's recipe as a file; the agent applies each stage, waits the soak time, checks a guardrail, and asks for approval before every increase in exposure.
- Evidence (4 entries):
  - [first-hand; Unleash; 2026-07] https://github.com/Unleash/unleash-mcp/issues/69 - Team's production convention (100% rollout behind a client-version constraint) cannot be applied by the agent tooling and is finished by hand.
  - [first-hand; Unleash; 2024-07] https://github.com/Unleash/unleash/issues/7650 - 3 thumbs-up. With a large user base 1% steps are too coarse; wants 0.1% or 0.01% steps to limit the spread of bugs. Declined at the time.
  - [second-hand; Unleash; unknown] https://docs.getunleash.io/concepts/release-templates - Docs: release templates are sequences of milestones (Enterprise); later milestones are started manually.
  - [second-hand; Unleash; unknown] https://docs.getunleash.io/concepts/impact-metrics - Docs: release plans can advance after a time condition, and safeguards disable the environment or pause automation when a metric crosses a threshold.

### S7-18 - Rollouts are not stopped or reverted when errors rise
- Problem: When someone widens a flag's exposure and errors climb afterwards, nothing connects the two or offers the revert. A person has to be watching graphs at the right time and know which edit to undo.
- Who: PostHog's flags team, which links an older feature request; rollout owners in general | Frequency: per release | Small-team relevance: medium - small teams lack the traffic for fast statistical detection
- Today: Watch dashboards after each step; revert by hand.
- Rated moderate: Three vendors ship it and a fourth is building it from a customer request; no first-hand voice in this slice. Adds to a problem earlier rounds already listed.
- Flagsmith (missing): Release pipelines (paid) stage a rollout; feature health events are readable through MCP. Nothing stops or reverts on a metric.
- Competitors: LaunchDarkly guarded rollouts, GrowthBook Safe Rollouts, Unleash safeguards; PostHog rollback suggestions in progress.
- Agent (yes): After each exposure increase the agent watches a named metric for a set window and, on a rise, posts the evidence with a prepared revert. The person approves each increase and the revert.
- Evidence (4 entries):
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog/issues/113606 - PostHog is building rollback suggestions: when an exposure increase is followed by a rise in errors, tell the editor and the flag creator and offer a one-click revert. Open, 1 comment; links an older feature request.
  - [second-hand; LaunchDarkly; 2026-11] https://mcp.launchdarkly.com/mcp - `start-guarded-rollout` and `stop-guarded-rollout` tools; stopping can roll back or forward.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills - `flag-monitoring` sets up a monitored rollout with guardrail metrics and optional auto-rollback; `flag-ramp` manages multi-step schedules.
  - [second-hand; Unleash; 2026-11] https://docs.getunleash.io/llms.txt - Unleash documents impact metrics, automated milestone progression and safeguards on release plans.

### S4-08 - Reverting a bad flag change depends on someone noticing
- Problem: After a flag's exposure is increased, the person who changed it has to watch error and product metrics themselves and revert by hand. Edits that cut access produce no errors at all, and until late 2026 there was no way to restore a flag to a previous version. With agents now editing flags, a wrong edit has no fast undo.
- Who: Engineers releasing features; teams with lean on-call (relayed by PostHog staff) | Frequency: per release | Small-team relevance: medium - small teams have fewer changes to watch but nobody dedicated to watching them
- Today: Watch dashboards after each change; re-enter the old conditions by hand from the history tab; call the API from an alerting tool.
- Rated moderate: A two-year-old request with low votes, but the vendor has made it a quarterly objective and describes the manual work plainly. Overlaps the already-evidenced incident and rollout themes.
- Flagsmith (partial): Feature Health can mark a feature unhealthy from Grafana/Prometheus alerts but does not disable the flag; feature versions exist; a kill-switch request has been open since 2022 (research/01).
- Competitors: PostHog: restore-version endpoint and MCP tool (2026-11), rollback suggestions in progress. LaunchDarkly guarded rollouts, GrowthBook Safe Rollouts, Statsig (earlier rounds).
- Agent (yes): After any exposure increase the agent watches a named error or guardrail signal for a soak window and, on a breach, drafts the exact revert to the previous version; a human approves the revert (or pre-authorises auto-revert for flags marked low-risk).
- Evidence (4 entries):
  - [second-hand; PostHog; 2024-06] https://github.com/PostHog/posthog/issues/22883 - 'Auto rollback for feature flags' on a metric drop or error rise; 3 thumbs-up, open since 2024-06; a user asked in 2025-03 whether it was being built; a 2026-09 proposal adds an opt-in scout that turns a flag off on a threshold breach.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog/issues/113606 - Tracking issue for rollback suggestions: an edit that increases exposure opens an observation window, errors are scored, and the editor is offered a one-click revert; open.
  - [second-hand; PostHog; 2026-11] https://github.com/PostHog/posthog/issues/131126 - States that a person or an agent can edit a flag badly with no fast undo, and that an edit which cuts access produces no errors so no revert is offered; restore-past-version shipped 2026-11.
  - [second-hand; PostHog; 2026-10] https://github.com/PostHog/posthog.com/blob/master/contents/teams/feature-flags/objectives.mdx - Q4 2026 objective 'Auto rollback and rollout': users watch their own metrics after a flag ships; PostHog wants to watch for them, with a dry-run bar of 90% correct recommendations before customers see them.

### S8-24 - An alert cannot turn a flag off
- Problem: When monitoring fires for a feature behind a flag, Flagsmith can mark the feature unhealthy, but a person still has to notice and switch it off. Teams ask for a rollback that an alert can trigger, at least as a prompt.
- Who: On-call engineers; PostHog's issue says users have asked. | Frequency: per incident | Small-team relevance: medium - small teams have fewer alerts wired up, and SREs in earlier research preferred deploy rollbacks
- Today: Human watches alerts and flips the flag; a custom webhook consumer that calls the API.
- Rated moderate: Three vendors ship triggers and one records user demand; related to known items 4 and 5 but about the hook itself.
- Flagsmith (partial): Feature health takes alerts and marks health; release pipelines can abort on unhealthy. It does not disable a flag.
- Competitors: LaunchDarkly flag triggers, Unleash signals and actions, FeatBit flag triggers.
- Agent (yes): The agent receives the alert, looks up recent changes to the feature, and posts 'disable X in production?' with that context and one button. In non-production it can act on its own; in production it waits for the click, then runs `flagsmith flag disable` and confirms with an evaluation.
- Evidence (5 entries):
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/managing-flags/feature-health-metrics - Feature health marks features or environments unhealthy when a provider (Grafana or Prometheus Alertmanager, or a generic webhook) sends an alert; no automatic flag change is described.
  - [second-hand; PostHog; 2024-06] https://github.com/PostHog/posthog/issues/22883 - Open, 3 thumbs-up, 4 comments, filed by PostHog staff: users asked for rollback when a metric drops or errors rise; a maintainer says a general inbound webhook would be the route.
  - [second-hand; LaunchDarkly; unknown] https://launchdarkly.com/docs/llms.txt - LaunchDarkly has flag triggers with Datadog, Dynatrace, Honeycomb, New Relic and Splunk Observability pages.
  - [second-hand; Unleash; unknown] https://docs.getunleash.io/llms.txt - Unleash has signals (external events over HTTP) and actions that run in response, marked beta.
  - [second-hand; FeatBit; unknown] https://docs.featbit.co/llms.txt - FeatBit's index lists flag triggers.

### S6-11 - No metric read-out for a plain rollout
- Problem: A team rolling a feature out by percentage wants to know whether it moved a metric, without designing a formal experiment. Flag-only tools leave them to build their own logging and analysis; experiment tools impose rules and waiting that a team which has already decided to ship does not want.
- Who: Engineers and product managers doing percentage rollouts; the main speaker describes larger companies, one other is evaluating a flag startup | Frequency: per release | Small-team relevance: medium - small teams rarely formalise experiments, so a light read-out fits them, but no small-team speaker asked for it
- Today: Custom logging plus a dashboard query per rollout, or no measurement at all.
- Rated weak: Two distinct users, one speaking for large companies, plus a vendor admission; this extends the already-evidenced rollout-babysitting pain rather than adding a new one.
- Flagsmith (partial): Experimentation attaches metrics to a multivariate flag and Feature Health takes alerts from monitoring tools (research/01). A metric read-out for an ordinary percentage rollout was not found.
- Competitors: Statsig shows metric impact on every feature gate; GrowthBook Safe Rollouts and LaunchDarkly guarded rollouts cover the same ground (research/00).
- Agent (yes): Covered by the shortlisted rollout-ramp idea: the agent wraps a rollout in a Flagsmith experiment with a guardrail metric, reads results at each step and reports 'no harm seen' or 'regression'. A human approves each increase.
- Evidence (4 entries):
  - [first-hand; GrowthBook; 2022-03] https://news.ycombinator.com/item?id=30518099 - On GrowthBook's Launch HN: with plain flagging teams 'have to build their own logging and analysis', while experiments are constrained by statistical rigour; asks for rollouts with metric tracking. (HN Algolia API, read twice.)
  - [first-hand; GrowthBook; 2022-03] https://news.ycombinator.com/item?id=30518534 - Same commenter: treating every rollout as an experiment makes shipping wait on analysis and causes disputes with product managers who have already decided to ship. (HN Algolia API, read twice.)
  - [first-hand; none; 2018-03] https://news.ycombinator.com/item?id=16539002 - Asks a flag startup for performance comparison between flag cohorts. (HN Algolia API, read twice.)
  - [second-hand; GrowthBook; 2022-03] https://news.ycombinator.com/item?id=30518249 - GrowthBook founder admits a gap between pure flags and experiments and plans lightweight event tracking. (HN Algolia API, single pass.)

### S3-22 - Release-validation ('do no harm') tests are not first-class
- Problem: A team wants to ramp a change gradually and only confirm it does not hurt guardrail metrics, rather than prove a win. Decision automation expects a goal metric, experiments cannot ramp on a schedule, and rollout schedules themselves can misbehave.
- Who: Engineering teams validating releases; enterprise customers via staff, plus GO Feature Flag users. | Frequency: per release | Small-team relevance: medium - earlier rounds found SREs prefer canary deploys; small teams without that tooling lean on flags
- Today: Run it as a normal A/B test with a dummy goal metric; step the percentage by hand.
- Rated moderate: Recent and consistent, but all vendor-filed; adds to already-known problem 5 (babysitting a rollout).
- Flagsmith (partial): Metrics can carry a 'should not increase' or 'should not decrease' direction, and the rollout percentage can be edited. No ramp schedule on experiments; release pipelines are paid (research/01).
- Competitors: GrowthBook: Safe Rollouts with guardrails and ramp schedules, also through its REST API. GO Feature Flag: progressive and scheduled rollouts in the flag file.
- Agent (yes): The rollout-ramp idea already in the shortlist: the agent steps exposure up a ladder, reads the guardrail after each soak, and states the smallest harm it could have detected. Every increase and any rollback is approved by a person.
- Evidence (4 entries):
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/issues/7655 - Open, staff-filed: release-validation experiments use guardrails without goal metrics, and the decision framework and auto-ship skip them; asks that thin evidence not be read as no harm.
  - [second-hand; GrowthBook; 2026-05] https://github.com/growthbook/growthbook/issues/5861 - Open; filed by GrowthBook support staff relaying a customer: can an experiment ramp up to its 50/50 split on a schedule? 0 comments.
  - [second-hand; GrowthBook; 2025-11] https://github.com/growthbook/growthbook/issues/4807 - Staff-filed for a large enterprise: ramp traffic automatically over about 60 minutes to help autoscaling. Closed September 2026.
  - [second-hand; GO Feature Flag; 2026-01] https://github.com/thomaspoignant/go-feature-flag/issues/4630 - Bug: a progressive rollout kept increasing its percentage past the configured end date. 2 thumbs-up. Closed in three days.

## E7. Timed and scheduled flag changes need a paid plan or someone at the keyboard

A launch at a set time, a recurring change, or a staged schedule needs a paid feature or a person online at that moment. Scheduled changes sometimes misfire and nobody verifies the outcome.

### S2-29 - Scheduling a flag change for a set time
- Problem: Someone wants a flag to turn on or off at a given date and time, for a launch or a maintenance window, without being at the keyboard. The open-source tools have no scheduler or reserve it for paid tiers, so people set an alarm or write a custom strategy with dates.
- Who: Developers and release owners; requests relayed from community chat | Frequency: per release | Small-team relevance: high - launches at fixed times are routine, and scheduling is paid on Flagsmith
- Today: Be online at the time; a custom activation strategy with from and to dates; a cron job calling the API.
- Rated moderate: Two first-hand requests five years apart; one still open.
- Flagsmith (partial): Scheduled flags exist on paid Flagsmith plans (a live_from field); not on Free or open-source self-hosted, and docs and pricing disagree on the tier (research/01).
- Competitors: Unleash schedules changes through change requests (Enterprise). Flipt: open since 2023.
- Agent (yes): A human approves the change and the time up front; the agent holds it, re-checks the flag's state at the scheduled moment, applies it if nothing has drifted, and posts a confirmation. It asks again if the state has changed since approval.
- Evidence (2 entries):
  - [first-hand; Flipt; 2023-10] https://github.com/flipt-io/flipt/issues/2203 - Open since 2023-10, 3 comments. Maintainer relays a community request to enable a flag at a certain date and time for a release; the requester confirms the use case.
  - [first-hand; Unleash; 2018-07] https://github.com/Unleash/unleash/issues/338 - 1 thumbs-up. Asks how to turn a toggle on at a set time for a maintenance window; told to write a custom strategy.

### S1-31 - Recurring and precisely timed flag changes are not supported
- Problem: A team that needs a flag on for a maintenance window every day, or needs a change to take effect at an exact moment, cannot express that. Schedules are one-off, identity overrides cannot be scheduled at all, and SDKs running local evaluation only notice a scheduled change at their next poll.
- Who: Operations-minded teams with maintenance windows and timed launches (tianli91, cloorc); customers relayed by staff. | Frequency: weekly | Small-team relevance: medium - timed launches are common at startups; recurring windows less so
- Today: Pass the current time as a trait and write a segment on it; publish the change by hand at the right moment; poll more often.
- Rated weak: Two first-hand requests three years apart and one staff issue; no reactions on any.
- Flagsmith (partial): One-off scheduled changes exist on paid plans for environment defaults and segment overrides. No recurrence, no scheduling of identity overrides, no advance notice of schedules to local-evaluation SDKs.
- Competitors: none found for recurring schedules
- Agent (yes): A scheduled agent can provide what the product lacks: it applies and reverts a flag on a recurring timetable, or publishes an identity override at a set time, after a human approves the timetable once. Each run verifies the state afterwards and reports.
- Evidence (3 entries):
  - [first-hand; Flagsmith; 2023-02] https://github.com/Flagsmith/flagsmith/issues/1914 - User wants maintenance mode on every day from 5:00 to 5:30; maintainer suggests a segment on a current-time trait supplied by the application. Open since Feb 2023, 1 comment.
  - [first-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/7973 - User: with local evaluation a scheduled change is seen up to a full refresh interval late, and the SDK cannot know one is coming. Open, 0 comments.
  - [second-hand; Flagsmith; 2026-08] https://github.com/Flagsmith/flagsmith/issues/8289 - Staff: identity overrides cannot be given a future live date, so a timed rollout for a tenant or service has to be published by hand at the moment it is needed. Open.

### S8-29 - Timed launches need a paid plan and can miss the minute
- Problem: A team wants a flag to turn on at a set time for a launch. In Flagsmith scheduling is on Scale-up and Enterprise only, so Free and open-source users set an alarm and click. Where scheduling exists, services that evaluate locally pick the change up only at their next poll after the scheduled time.
- Who: Engineers and product managers running launches; a Flipt request came from its Discord. | Frequency: per release | Small-team relevance: high - Free and open-source users have no scheduling, and launches at a fixed hour are routine
- Today: Stay up and click; a cron job that calls the API.
- Rated moderate: One first-hand Flagsmith issue and vendor-relayed requests at two others; scheduling itself is common elsewhere.
- Flagsmith (partial): Scheduled flags on Scale-up and Enterprise. Not on Free or open source. Local evaluation sees the change at the next poll.
- Competitors: LaunchDarkly, FeatBit and GO Feature Flag have scheduled changes; Unleash documents scheduling through constraints.
- Agent (yes): A scheduler takes 'turn X on for segment Y in production at 09:00 Tuesday', gets approval at the time of the request, runs the CLI update at the set time, verifies with an evaluation and posts the result. It can warn when the environment's SDKs poll too slowly to hit the minute.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/7973 - Open: a scheduled change reaches local-evaluation SDKs only on the first poll after the go-live time; asks for upcoming changes in the environment document.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/managing-flags/scheduled-flags - Scheduled flags are available only on Scale-up and Enterprise plans.
  - [second-hand; Flipt; 2023-10] https://github.com/flipt-io/flipt/issues/2203 - Open since October 2023, 3 comments: scheduled flags that turn on or off at a set time, raised from a Discord request.
  - [second-hand; PostHog; 2023-01] https://github.com/PostHog/posthog/issues/13842 - Closed, 16 hearts, 1 thumbs-up, 3 comments: roll a flag out on a date or over a time frame.

### S7-19 - An agent cannot schedule a flag change for later
- Problem: A team wants a change to take effect at a set time, sometimes with an approval attached, and wants to arrange it from the same agent conversation. Where scheduling is not exposed they finish in the dashboard.
- Who: An engineering team at a LaunchDarkly customer using MCP plus an internal skill | Frequency: per release | Small-team relevance: medium - scheduling is a paid feature on Flagsmith
- Today: Use the dashboard; set a reminder and apply the change by hand.
- Rated moderate: One first-hand request with a reaction; two vendors ship it.
- Flagsmith (partial): Scheduled flags exist in the dashboard on paid plans (from the brief). No MCP tool or CLI command for them.
- Competitors: PostHog scheduled-change tools; GrowthBook `flag-schedule`; ConfigCat schedules through change requests.
- Agent (yes): The agent prepares the change and the time, shows both, and on approval either uses the platform schedule or holds the change and applies it itself at the time, re-reading state first.
- Evidence (3 entries):
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/91 - Asks for the approval-request tool to accept a date for when the change applies; alternative considered is the UI. Open, 1 reaction.
  - [second-hand; PostHog; 2026-11] https://posthog.com/docs/feature-flags/surfaces/mcp - Five scheduled-change tools cover enable or disable, release conditions and variants, including recurring schedules.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/skills - `flag-schedule` time-gates a rule with a start and end.

### S5-28 - Timed flag and experiment changes need someone at the keyboard
- Problem: Flag and experiment changes often have to happen at a set time: a launch, the end of an experiment, a customer go-live. Someone has to be online to do it, or remember to check that the scheduled change fired. Channel notifications are all-or-nothing, so people either miss changes or mute the channel.
- Who: Engineers and PMs coordinating launches and experiments; team size not stated | Frequency: per release | Small-team relevance: medium - a small team has nobody on call for a midnight launch
- Today: Calendar reminders; someone online at launch time; a noisy Slack channel; cron scripts against the API.
- Rated weak: Mostly vendor changelogs and low-count board votes; one first-hand issue.
- Flagsmith (partial): Scheduled flags exist on paid plans (brief), and Slack and webhook integrations exist (docs sitemap). Scheduling the end of an experiment and 'schedule fired' notifications were not checked.
- Competitors: Statsig: scheduled experiment stop. ConfigCat and LaunchDarkly: scheduled changes with approval. Reflag: notification policies.
- Agent (yes): An agent holds the schedule: at the agreed time it re-checks the preconditions (experiment healthy, no open incident), asks for a final go in chat, makes the change through the Flagsmith API and posts the result. It matters most on Free, where native scheduling is not available.
- Evidence (5 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Feature Flag Start / Schedule Hit Notification' 5 votes, 'Automatic Triggers for Feature Statuses' 2 (planned), 'Experiment Winner Automation' 1, 'Feature…
  - [first-hand; LaunchDarkly; 2026-10] https://github.com/launchdarkly/mcp-server/issues/91 - Team needs to schedule a flag change together with its approval request through MCP; open, 1 thumbs-up.
  - [second-hand; Statsig; 2026-10] https://www.statsig.com/updates - Statsig's 'Schedule Experiment Stop' entry says stopping at a specific moment used to mean 'someone had to be at the keyboard'.
  - [second-hand; ConfigCat; 2026-08] https://github.com/configcat/docs/blob/master/website/docs/news.mdx - ConfigCat added scheduled changes (Aug 2026) and, after customer feedback, more control over what Slack notifications show (Jan 2026).
  - [second-hand; Reflag; 2026-03] https://reflag.com/changelog - Reflag added notification policies because not every targeting change needs the same visibility in Slack or Linear.

### S3-42 - Scheduled and progressive changes misfire and nobody verifies the outcome
- Problem: A flag change is scheduled or set to ramp. It runs twice, stops short, keeps going past its end, or leaves an unpublished draft, and no one checks because scheduling was meant to remove the need to be there.
- Who: Engineers relying on scheduled flag changes; several bug reporters across four tools. | Frequency: per release | Small-team relevance: medium - scheduling is how a small team avoids being online at release time; inferred
- Today: Check by hand at the scheduled time; find out from users.
- Rated moderate: The same class of defect reported in four tools within a year, all as bug reports; no feature request for verification was found.
- Flagsmith (partial): Scheduled flags exist on paid plans (research/01). A bug of this class was filed and closed in July 2026 (#8127, title only). No post-change verification was found; not checked further.
- Competitors: None found: each vendor fixed its bug.
- Agent (yes): A verifier: for every scheduled change the agent records the intended end state, evaluates the flag shortly after the due time, and reports a match or a mismatch with the audit trail. Autonomous and read-only; rollback is proposed for approval.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2026-10] https://github.com/growthbook/growthbook/issues/7359 - Open bug, user-filed: two rules with identical schedules on one flag; one ran, the other left a paused schedule with unpublished drafts. 1 thumbs-up, 0 comments.
  - [first-hand; FeatBit; 2026-11] https://github.com/featbit/featbit/issues/1057 - Open bug, contributor-filed: with more than one API instance, a due flag schedule can be applied twice, producing duplicate audit entries and change events. 0 comments.
  - [second-hand; GO Feature Flag; 2026-01] https://github.com/thomaspoignant/go-feature-flag/issues/4630 - Bug: progressive rollout percentage kept rising past the end date. 2 thumbs-up; fixed in three days.
  - [second-hand; GO Feature Flag; 2026-07] https://github.com/thomaspoignant/go-feature-flag/issues/5533 - Bug: scheduled rollout steps were applied in list order instead of by date. Closed the same day.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/8127 - Closed Flagsmith issue titled 'Enabled features can disagree with the flags actually served after a scheduled change' (title and state only).

## E8. Flag changes are not visible next to errors and monitoring during an incident

When something breaks, the on-call engineer cannot see recent flag changes beside error and performance data, and an error report does not show which flags that user had.

### S1-07 - Finding which flag change across projects coincided with an incident
- Problem: During a deployment problem, a team wanted to know whether a flag or segment change somewhere in their organisation was responsible. With flags spread over several projects there was no single view filtered to flag and segment changes, so they clicked through each project's audit log.
- Who: A customer running a large deployment across several Flagsmith projects, relayed by Flagsmith's founder. | Frequency: per incident | Small-team relevance: low - the speaker has many projects; a startup usually has one
- Today: Open the audit log in each project in turn.
- Rated weak: One customer, relayed second-hand, and the organisation-level view shipped this month; recorded only as Flagsmith-specific evidence for the already-known incident theme.
- Flagsmith (exists): Organisation audit log page with scope filter shipped Nov 2026 (paid plans). Not checked whether it filters by event type or time window.
- Competitors: General knowledge, not verified in this pass: LaunchDarkly's audit log is account-wide with filters, and Datadog and Rootly overlay LaunchDarkly flag changes on incidents.
- Agent (maybe): Given an incident start time, the agent pulls every flag, segment and override change in the preceding window across all projects and ranks them by likely relevance to the affected service. Read-only; a human decides on any rollback. Depends on audit history, which Free does not have.
- Evidence (2 entries):
  - [second-hand; Flagsmith; 2024-03] https://github.com/Flagsmith/flagsmith/issues/3659 - Staff relays a customer who hit an issue in a large deployment and could not get one view of flag and segment changes across projects; the alternative listed is lots of clicking. Labelled priority-customer, open since Mar 2024, 3 comments.
  - [second-hand; Flagsmith; 2026-11] https://github.com/Flagsmith/flagsmith/releases - Releases v2.291.0 to v2.293.0 (13 to 19 Nov 2026) add organisation-level audit logs, an organisation audit log page and a filter by scope.

### S5-32 - Flag changes are not visible next to monitoring data
- Problem: When errors rise, the on-call engineer wants flag changes on the same timeline as the error graph, and ideally a rollout that stops itself. Without an integration they open the flag tool's audit log in another tab and line up timestamps by hand.
- Who: On-call engineers; team size not stated | Frequency: per incident | Small-team relevance: low - earlier rounds found cross-team incident triage is mainly a large-company pain; the board votes do not show who v…
- Today: Audit log in a second tab; Slack change notifications; webhooks into the monitoring tool; asking in chat who changed something.
- Rated moderate: Already-evidenced items 4 and 5. New evidence is a 12-vote board item and three vendors shipping integrations; no new first-hand account.
- Flagsmith (partial): Datadog, Dynatrace, Grafana, New Relic and Sentry integration pages and a Feature Health page exist (docs sitemap); the audit log has no MCP tool and little history on Free (research/01).
- Competitors: DevCycle: Dynatrace integration and an MCP incident guide. Statsig: PagerDuty and alerts. LaunchDarkly: guarded rollouts with regression detection.
- Agent (yes): Covered by the team's ideas 4 and 5: an agent lists recent Flagsmith changes for an incident window and proposes a revert for approval.
- Evidence (5 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'DataDog APM Integration' 12 votes (joint sixth), 'New Relic Integration' 2, 'Grafana Integration' 2, 'Specific Rollout Triggers' 2, 'Webhook for Feature E…
  - [second-hand; DevCycle; unknown] https://github.com/DevCycleHQ/devcycle-docs/blob/main/docs/cli-mcp/mcp-guides/mcp-incident-investigation.md - DevCycle documents asking an AI client, during an incident, for recent production flag changes from the audit log and reverting one from the client.
  - [second-hand; DevCycle; 2025-09] https://devcycle.productlane.com/changelog - DevCycle shipped a Dynatrace integration that sends feature changes and evaluation traces, because teams could not easily see how flags affect performance.
  - [second-hand; Statsig; 2026-08] https://www.statsig.com/updates - Statsig added a PagerDuty integration (Aug 2026) and topline metric alerts (Nov 2025).
  - [second-hand; LaunchDarkly; 2026-06] https://launchdarkly.com/docs/home/changelog/archive.md - LaunchDarkly documented regression detection in guarded rollouts (Jun 2026), investigating guarded rollout errors (Nov 2025) and Release Autopilot (Nov 2026).

### S8-34 - An error report does not show which flags the user had
- Problem: When an error comes in, the engineer wants to know which flag values that user was served. Flagsmith sends flag change events to Sentry natively, but per-evaluation tracking works only for teams that adopted the OpenFeature provider; one team says this is why they stay on another vendor.
- Who: Engineers triaging errors; one commenter's team still uses LaunchDarkly for this. | Frequency: per incident | Small-team relevance: medium - cheap to set up once, pays off at the first confusing bug
- Today: Look up the user in the dashboard and reason about what they would have got; add tags by hand.
- Rated weak: One first-hand comment on another vendor's tracker plus documentation.
- Flagsmith (partial): Sentry change tracking and Datadog RUM are native; Sentry evaluation tracking needs the OpenFeature provider.
- Competitors: LaunchDarkly has a Sentry integration; DevCycle annotates Rollbar errors.
- Agent (maybe): A one-off setup agent adds the wiring in the application: after each Flagsmith evaluation, attach the flag values to the Sentry or Datadog scope, and open a PR. Useful, but it is a single change rather than recurring work.
- Evidence (4 entries):
  - [first-hand; PostHog; 2023-09] https://github.com/PostHog/posthog/issues/17361 - A commenter says seeing which flags were enabled when an error occurs, through Sentry, is a big reason their team still uses LaunchDarkly.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/third-party-integrations/observability-and-monitoring/sentry - Flagsmith's Sentry page: change tracking is built in; evaluation tracking is currently only possible through the OpenFeature provider.
  - [second-hand; DevCycle; unknown] https://docs.devcycle.com/integrations/ - DevCycle's Rollbar integration adds feature and variable data to error logs.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/javascript - Flagsmith's JS SDK documents a Datadog RUM integration for flag values.

### S2-32 - Flag evaluations are invisible in tracing and monitoring
- Problem: An operator wants flag evaluations and the flag service's own health in the monitoring stack they already use: traces that show which flag decided a request, and metrics when sync from Git or upstream fails. The components expose little, so failures show up as application symptoms.
- Who: Operators and SREs running the flag service; size not stated | Frequency: continuous | Small-team relevance: low - needs an observability stack and someone watching it
- Today: Auto-instrumentation with mixed results; scraping Prometheus endpoints; reading logs.
- Rated moderate: Four first-hand threads; the edge request has been open three years.
- Flagsmith (unknown): Not checked.
- Competitors: Flipt has OpenTelemetry export and later closed an issue adding Git sync metrics (#4590, title only); Unleash exposes Prometheus metrics and impact metrics.
- Agent (no): 
- Evidence (4 entries):
  - [first-hand; Unleash; 2023-10] https://github.com/Unleash/unleash-edge/issues/310 - Open since 2023-10, 6 thumbs-up, 9 comments. Wants APM reporting through OpenTelemetry for the edge component.
  - [first-hand; Unleash; 2024-03] https://github.com/orgs/Unleash/discussions/6455 - 2 upvotes. Tried OpenTelemetry auto-instrumentation to get traces from the server with varying success.
  - [first-hand; Flipt; 2025-08] https://github.com/orgs/flipt-io/discussions/4556 - Asks whether any metric is exposed when sync from a Git backend fails; none was.
  - [first-hand; Unleash; 2024-03] https://github.com/Unleash/unleash-edge/issues/440 - 10 comments. Application name is lost in usage metrics exposed to Prometheus when clients connect through Edge.

### S1-40 - No overview of how a team's flag use changes over time
- Problem: An engineering lead wants to see whether flag use is healthy: how many flags are created and removed each month, how often states change, whether adoption is slowing. Flagsmith shows per-flag analytics and API usage but not this team-level picture, and does not alert when it shifts.
- Who: Engineering managers; one customer brief relayed by Flagsmith's founder. | Frequency: weekly | Small-team relevance: low - a small team can see all its flags on one screen
- Today: None documented; count flags by hand or query the API.
- Rated weak: A single second-hand customer brief with one upvote.
- Flagsmith (partial): A Flag Lifecycle dashboard (epic #7001) and lifecycle counts exist; per-flag evaluation analytics and an organisation usage page exist. No trend report or alert on creation, removal or change rates was found.
- Competitors: General knowledge, not verified in this pass: Unleash has an insights page with flag creation, archival and health trends; LaunchDarkly has flag health and usage views.
- Agent (yes): A weekly digest: flags created, archived and changed, flags past their expected life, experiments running, and anything unusual compared with the previous month. Entirely read-only and automatic.
- Evidence (2 entries):
  - [second-hand; Flagsmith; 2023-05] https://github.com/Flagsmith/flagsmith/discussions/2171 - Founder relays a customer who wants insight into usage and adoption, with alerts if either slows, for stronger team management; lists flags created, removed, used and changed over time. 1 upvote, 0 comments.
  - [second-hand; Flagsmith; unknown] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server - The MCP tool list includes a lifecycle-counts tool and per-flag evaluation data, so the raw numbers for such a report are reachable.

## E9. Cannot tell what is driving metered flag usage and cost

Bills and quotas are tied to request counts. Teams cannot see which code path or client is generating the requests, are surprised by spikes, and write scripts to investigate.

### S4-20 - Cannot tell what is generating billed flag requests
- Problem: Flag usage is billed per request and teams cannot see which service, environment or SDK is making them. People discover a bill many times higher than their own count, then find by trial and error that a misconfigured worker count, local-evaluation polling, or stale flags still evaluated on page load was responsible.
- Who: Engineers at cost-sensitive companies; customers relayed through several support tickets; forum posters | Frequency: continuous | Small-team relevance: high - small teams on free or metered plans feel request caps directly
- Today: Ask support for an internal breakdown; estimate from the flag-called event, which does not match billed requests; audit SDK settings by hand.
- Rated strong: A two-year-old issue with quoted customer numbers and repeated support tickets, a second 2026 issue from the support team, and a 10-reply forum thread.
- Flagsmith (unknown): Not checked what usage breakdown Flagsmith shows. Relevant because Flagsmith Free allows 50,000 requests a month (brief).
- Competitors: PostHog: a 'cutting costs' guide, evaluation contexts so client-only or server-only flags are not evaluated everywhere, and a planned flag-evaluations table. No per-source breakdown yet.
- Agent (maybe): An agent with repo access could audit every SDK initialisation for polling interval, local-evaluation mode and call sites in hot paths, estimate requests per deployment, and compare with Flagsmith's usage data, then propose config changes as a PR for approval. It cannot see the vendor's request logs.
- Evidence (6 entries):
  - [first-hand, UNVERIFIED; PostHog; 2026-05] https://posthog.com/questions/billable-requests-are-1-000-higher-than-actual-sdk-request-volume - Forum thread 'Billable requests are 1,000x higher than actual SDK request volume'; 10 replies, unresolved. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [first-hand, UNVERIFIED; PostHog; 2025-02] https://posthog.com/questions/our-service-is-consuming-300k-feature-flag-requests-every-day-even-with-server-side-evaluation - Forum thread about a service consuming about 300k flag requests a day despite server-side evaluation; 0 replies. (Title, date and reply count seen in the forum topic listing only; thread body not opened.)
  - [second-hand; PostHog; 2024-08] https://github.com/PostHog/posthog/issues/24641 - 'Detailed usage breakdown & billing transparency for Feature Flags': quotes customers billed 33M requests against an expected 3.5M, and one who found 12 instances running instead of 4; 4 thumbs-up, 2 comments adding three more tickets (2025-06, 2025-11); open.
  - [second-hand; PostHog; 2026-04] https://github.com/PostHog/posthog/issues/56930 - PostHog's customer-facing team: nothing in a project links billed flag requests to a source; asks for source and distribution (for example by IP); 1 thumbs-up, open.
  - [second-hand; PostHog; 2025-03] https://github.com/PostHog/posthog/issues/30548 - Request for an event to monitor flag endpoint usage; open.
  - [second-hand; PostHog; 2026] https://github.com/PostHog/posthog.com/blob/master/contents/docs/feature-flags/cleaning-up-stale-flags.mdx - PostHog docs: a request is billable when it evaluates at least one active flag even if code no longer checks that flag, so forgotten flags keep requests billable.

### S1-30 - API usage spikes and plan limits take teams by surprise
- Problem: Teams find out they have exceeded their request allowance after the fact. A misconfigured SDK can multiply request volume overnight, alert emails have fired at the wrong thresholds, and until recently the usage page did not show where the organisation stood within its billing period or which project or SDK was responsible.
- Who: Organisation admins and whoever owns the bill; customers relayed by staff, plus one production user hit by an SDK regression. | Frequency: continuous | Small-team relevance: high - the Free plan's 50,000 requests a month is easy to exhaust with one polling misconfiguration
- Today: Watch the usage page; wait for the email; ask support.
- Rated moderate: One first-hand incident and three staff issues; much of the dashboard side shipped between Aug and Oct 2026.
- Flagsmith (partial): Threshold emails exist. From v2.266.0 to v2.285.0 the usage page gained plan-limit and billing-period views, projected end-of-period usage, and breakdowns by project, environment, request type and SDK. Spike detection (the second half of #3236) was not found.
- Competitors: not checked
- Agent (maybe): The agent polls the usage API daily, compares against the previous week and the plan limit, and when usage jumps names the environment and SDK responsible and the likely cause (polling interval, local evaluation falling back). Reporting only; no approval needed.
- Evidence (4 entries):
  - [first-hand; Flagsmith; 2025-09] https://github.com/Flagsmith/flagsmith-python-client/issues/155 - User: after a patch upgrade, local evaluation fell back to an API call per flag check, a tenfold or greater rise in production request volume. Closed Oct 2025 as fixed in a later major version, 1 thumbs-up, 6 comments.
  - [second-hand; Flagsmith; 2024-01] https://github.com/Flagsmith/flagsmith/issues/3236 - Staff: customers are sometimes caught by surprise by API usage and overages; asks for alerts near the limit and on unusual spikes. Closed Oct 2024 with threshold emails.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/8183 - Staff epic: usage shows a rolling window while billing uses a fixed period, there is no view of where you stand mid-period, and a restricted organisation cannot open the usage page to see the cause. Open.
  - [second-hand; Flagsmith; 2026-07] https://github.com/Flagsmith/flagsmith/issues/7976 - Staff: usage notification emails fired at 90% and 100% while the organisation was far below its limit. Closed as fixed.

### S6-06 - Request-metered pricing cannot be forecast; hot-path reads burn quota
- Problem: A developer cannot tell from a pricing page how many 'requests', 'API calls' or 'MAU' their app will generate until it is integrated. Flags read inside loops or on every page multiply calls, limits and spend caps are hard to find, and the first signal is a bill or a blocked plan.
- Who: Developers at small companies and side-project owners evaluating or running a usage-priced flag or analytics tool | Frequency: continuous | Small-team relevance: high - a surprise bill or a blocked free plan matters most to a team with no procurement or finance buffer
- Today: Back-of-envelope estimates before sign-up, checking a usage page now and then, adding caching after a surprise, or leaving for a free or self-built option.
- Rated moderate: One vivid first-hand bill surprise and several first-hand complaints that the unit is unguessable; no account names Flagsmith.
- Flagsmith (partial): Free Cloud is capped at 50,000 requests a month (brief). There is a Usage tab and an organisation usage-data endpoint (research/01); docs say paid plans get an email and a grace period when over the limit (search result, not opened). No forecast from code or traffic was found.
- Competitors: none found. PostHog has billing limits, but the commenter above could not find them in time.
- Agent (yes): An agent scans the repo for flag reads per request, per page and inside loops, combines that with traffic to forecast monthly requests against the plan, and watches the Flagsmith usage-data endpoint for drift. It opens a PR to cache or switch to local evaluation; a human approves the change.
- Evidence (8 entries):
  - [first-hand; PostHog; 2024-04] https://news.ycombinator.com/item?id=39984487 - After rough estimates, enabling PostHog ran up a bill of more than $10,000 in about half a day; billing limits were hard to find and the fix went through sales. The commenter moved to free tools and homemade flags. (HN Algolia API, read twice.)
  - [first-hand; none; 2018-03] https://news.ycombinator.com/item?id=16539002 - On a flag startup's Launch HN: a plan of 10,000 API calls with 30 flags a page is only about 300 page loads; 'it's tough to have any idea what an API call is'. (HN Algolia API, read twice.)
  - [first-hand; none; 2018-03] https://news.ycombinator.com/item?id=16540494 - Hard to justify a service that caps API calls the buyer cannot control; asks for a unit such as MAU or features. (HN Algolia API, single pass.)
  - [first-hand; none; 2025-08] https://news.ycombinator.com/item?id=44810344 - On a 2025 flag Show HN: cannot tell how big the free tier is; the pricing slider appears to charge $39 above zero requests. The founder replies there is no hard cap and that he watches usage himself. (HN Algolia API, single pass.)
  - [first-hand; LaunchDarkly; 2026-11] https://news.ycombinator.com/item?id=50391642 - MAU pricing counts anonymous visits; estimates about $10K a month on LaunchDarkly against about $2K for 100M requests on PostHog. (HN Algolia API, single pass.)
  - [first-hand; DevCycle; 2023-02] https://roman.pt/posts/feature-flags-at-building-radar/ - Contractor at Building Radar: a flag checked inside a GraphQL resolver was evaluated hundreds of times in a loop; the SDK did not cache by default, so the team added caching.

### S5-34 - Finding what drives metered usage takes custom scripts
- Problem: Plans are metered by requests, monthly users or contexts, and teams learn they are near the limit from an email or an invoice. Working out which app, SDK setting or code pattern drives the volume (re-initialising the SDK, short polling intervals, hot-reload loops) takes custom scripts.
- Who: Whoever owns the vendor bill, usually an engineer on a small team; not stated in sources | Frequency: unknown | Small-team relevance: high - free and low tiers have hard caps (Flagsmith Free allows 50,000 requests a month)
- Today: Read the usage page; ad-hoc scripts against the vendor's APIs; trial and error with polling settings.
- Rated weak: No first-hand issue found; inferred from vendor documentation and one unofficial tool. Pure pricing complaints were left out.
- Flagsmith (partial): An efficient-API-usage best-practice page exists (docs sitemap, not read). Usage alerts or a per-SDK breakdown were not checked.
- Competitors: ConfigCat documents the common causes; LaunchDarkly Labs has an unofficial explorer. No vendor found that points at the code causing the volume.
- Agent (maybe): An agent could read usage figures through the Flagsmith API, scan the repo for patterns that multiply requests (a client created per request, short polling, no local evaluation) and propose a PR. Read-only on Flagsmith.
- Evidence (4 entries):
  - [first-hand; DevCycle; unknown] https://devcycle.productlane.com/request - DevCycle public feature-request board (viewed 2026-11; titles and upvote counts only, no descriptions): 'Alerts for Approaching MAU Contract Limit' 1 vote.
  - [second-hand; LaunchDarkly; unknown] https://github.com/launchdarkly-labs/ld-context-explorer - LaunchDarkly staff built an unofficial tool for investigating client-side monthly context counts and which attributes drive the volume.
  - [second-hand; ConfigCat; unknown] https://github.com/configcat/docs/blob/master/website/docs/advanced/troubleshooting.mdx - ConfigCat's troubleshooting page, drawn from customer reports, lists creating the SDK more than once, over-frequent polling and a hot-reload case that causes 'too many requests'.
  - [second-hand; Statsig; unknown] https://docs.statsig.com/faq - Statsig's FAQ has entries on what counts as a billable event and how to monitor billable volume.

### S3-36 - Large ID lists and bot traffic inflate payload and bill
- Problem: A team targets flags at long lists of user IDs. The lists ship inside the SDK payload to every client, slowing evaluation and raising CDN or edge-storage costs, and a burst of bot traffic can run usage up with no cap or alert.
- Who: Engineers at teams with client-side SDKs and usage-based billing; one user reports tens of millions of CDN requests a month, another evaluates 300,000 IDs across 50+ flags. | Frequency: continuous | Small-team relevance: medium - usage-priced plans bite small budgets first; the largest lists belong to bigger companies
- Today: Trim lists by hand; preprocess flag files; move membership checks into application code.
- Rated moderate: A 6-thumbs-up issue and three more first-hand reports; the vendor shipped a fix for the payload half in v5.2.
- Flagsmith (unknown): Not checked how Flagsmith handles very large identity lists. The Free plan allows 50,000 requests a month, and an organisation usage-data endpoint exists (research/01).
- Competitors: GrowthBook: Remote Saved Groups (v5.2). GO Feature Flag: audience segments under discussion.
- Agent (maybe): A usage watcher: read the usage endpoint daily, project the month-end figure against the plan limit, and name the environment or SDK key driving growth. Autonomous and read-only; it is a monitor more than an agent.
- Evidence (5 entries):
  - [first-hand; GrowthBook; 2024-04] https://github.com/growthbook/growthbook/issues/2385 - Open, 6 thumbs-up, 2 comments: wants a size limit on saved groups because large ones raise data-transfer bills; a commenter cites high Cloudflare costs.
  - [first-hand; GrowthBook; 2025-11] https://github.com/growthbook/growthbook/issues/4788 - Open, 1 thumbs-up, 3 comments: a user running tens of millions of CDN requests a month wants usage broken down by SDK connection and time.
  - [first-hand; GO Feature Flag; 2026-11] https://github.com/thomaspoignant/go-feature-flag/issues/6440 - Open, 7 comments: a team targeting about 300,000 IDs across many flags finds inline lists slow reloads and evaluation; proposes audience segments resolved outside the flag file.
  - [second-hand; GrowthBook; 2025-06] https://github.com/growthbook/growthbook/issues/4156 - Open; filed by GrowthBook support staff relaying a customer: wants notifications when CDN usage crosses thresholds to protect against runaway pricing from bots. 2 comments. A sibling issue (#4157) asks for a hard cap.
  - [second-hand; GrowthBook; 2026-11] https://github.com/growthbook/growthbook/releases/tag/v5.2.0 - v5.2 shipped Remote Saved Groups: upload CSVs with millions of IDs without growing the client payload.

