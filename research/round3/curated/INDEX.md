# Curated problem statements (stage one, de-duplicated)

314 collected statements from eight slices merged into 61 problem statements; 23 set aside as not addressable by an agent or tool built on Flagsmith.

Columns: members = collected statements merged in; slices = how many of the eight independent source slices raised it; first-hand = evidence entries where a user describes their own need (verified ones in brackets).

## A. Flag lifecycle and code hygiene

| ID | Problem | Members | Slices | Evidence | First-hand |
|---|---|---|---|---|---|
| A1 | Nobody is told when a flag is stale or ready to remove | 8 | 6 | 47 | 30 (29) |
| A2 | Removing a finished flag from the code and the platform stops at a report | 2 | 2 | 14 | 5 (5) |
| A3 | Code-reference scans miss flags behind wrappers, constants and generated names | 5 | 3 | 31 | 21 (21) |
| A4 | 'Safe to remove' is judged on empty or misleading data | 4 | 4 | 11 | 9 (9) |
| A5 | In-code fallback values disagree with what the platform serves | 4 | 4 | 25 | 20 (20) |
| A6 | Leftover segments, overrides, identities and experiment flags pile up after a rollout | 3 | 3 | 14 | 5 (5) |
| A7 | Flag keys and values are unchecked strings in code | 9 | 7 | 53 | 30 (27) |
| A8 | No trustworthy register of flags: purpose, owner, type and expiry | 3 | 2 | 19 | 9 (9) |

## B. Environments, flags as code, validation

| ID | Problem | Members | Slices | Evidence | First-hand |
|---|---|---|---|---|---|
| B1 | Copying a flag's full configuration between environments is manual | 6 | 6 | 34 | 18 (16) |
| B2 | Flag config drifts between separate projects or instances | 3 | 3 | 14 | 10 (10) |
| B3 | Flags managed as code drift from dashboard edits | 7 | 5 | 45 | 33 (33) |
| B4 | No snapshot, point-in-time view or undo for an environment's flag configuration | 3 | 2 | 14 | 11 (11) |
| B5 | Per-pull-request preview environments have no matching flag configuration | 3 | 3 | 7 | 2 (2) |
| B6 | Flag values carrying JSON or config are saved without validation | 6 | 5 | 34 | 21 (18) |
| B7 | Changes that must happen together are made one flag at a time | 3 | 3 | 11 | 6 (6) |

## C. Approvals, agent safety, notifications, audit

| ID | Problem | Members | Slices | Evidence | First-hand |
|---|---|---|---|---|---|
| C1 | No approval step or change history on free, open-source and homegrown setups | 4 | 3 | 19 | 12 (12) |
| C2 | Scripts and agents cannot route changes through the approval workflow | 5 | 3 | 29 | 13 (13) |
| C3 | Agent writes to production are not gated, scoped or environment-aware | 6 | 4 | 28 | 7 (7) |
| C4 | Agent and scripted changes cannot be previewed, and can silently wipe configuration | 7 | 5 | 37 | 18 (18) |
| C5 | Flag-change notifications and webhooks do not say what changed | 12 | 5 | 59 | 27 (26) |
| C6 | The reason for a change is not recorded where teammates look | 3 | 2 | 18 | 5 (5) |
| C7 | Team conventions for new flags are not enforced at creation | 8 | 7 | 42 | 19 (19) |
| C8 | Keys and tokens used by automation are broad and long-lived | 6 | 5 | 30 | 17 (16) |
| C9 | Asking about or approving a flag change means leaving chat | 3 | 2 | 11 | 2 (2) |

## D. Targeting, customers, support, verifying what is live

| ID | Problem | Members | Slices | Evidence | First-hand |
|---|---|---|---|---|---|
| D1 | Finding out why a user gets a flag value, or what a customer has switched on | 8 | 7 | 42 | 23 (19) |
| D2 | Per-customer enablement and beta lists are maintained by hand | 5 | 5 | 24 | 14 (14) |
| D3 | Account- and plan-level entitlements built on flags drift from billing | 4 | 4 | 25 | 19 (16) |
| D4 | Targeting by behaviour or by data held in another system | 1 | 1 | 5 | 2 (0) |
| D5 | Nobody checks that a targeting change reaches the intended users | 8 | 6 | 31 | 15 (13) |
| D6 | Seeing a variant as yourself without changing it for everyone | 6 | 4 | 41 | 20 (18) |
| D7 | The dashboard says one thing and users get another; kill switches are never exercised | 7 | 5 | 33 | 27 (21) |

## E. Developer workflow, testing, rollout, incidents, cost

| ID | Problem | Members | Slices | Evidence | First-hand |
|---|---|---|---|---|---|
| E1 | Setting up known flag states for tests, CI and local runs is hand-rolled | 6 | 4 | 50 | 43 (43) |
| E2 | Flagged code ships with one state untested | 1 | 1 | 10 | 9 (9) |
| E3 | Pull requests, tickets and editors do not show the flags a change touches | 4 | 2 | 20 | 7 (7) |
| E4 | Deciding whether a change deserves a flag | 3 | 3 | 13 | 8 (7) |
| E5 | From ticket to flag, code and rollout plan is assembled by hand | 3 | 3 | 9 | 2 (2) |
| E6 | A gradual rollout is manual steps, and nothing stops it when errors rise | 8 | 7 | 33 | 9 (9) |
| E7 | Timed and scheduled flag changes need a paid plan or someone at the keyboard | 6 | 6 | 22 | 10 (10) |
| E8 | Flag changes are not visible next to errors and monitoring during an incident | 5 | 4 | 17 | 6 (6) |
| E9 | Cannot tell what is driving metered flag usage and cost | 5 | 5 | 27 | 14 (12) |

## F. Experimentation

| ID | Problem | Members | Slices | Evidence | First-hand |
|---|---|---|---|---|---|
| F1 | Nothing checks an experiment's setup before it launches | 10 | 6 | 50 | 17 (16) |
| F2 | No way to tell beforehand whether traffic supports a test, or how long it must run | 4 | 4 | 22 | 7 (7) |
| F3 | Nobody watches a running experiment | 5 | 3 | 17 | 3 (3) |
| F4 | Diagnosing an uneven split or polluted exposure count is detective work | 3 | 3 | 15 | 7 (2) |
| F5 | Changing or restarting a running experiment loses data or biases it | 5 | 3 | 21 | 5 (5) |
| F6 | Turning results into a decision and a record is manual | 5 | 4 | 24 | 8 (8) |
| F7 | Experiment results and lessons do not reach people outside the tool | 6 | 4 | 26 | 7 (7) |
| F8 | Slicing, exporting and re-analysing experiment results | 6 | 3 | 23 | 11 (10) |
| F9 | Experiment metrics break silently, are rebuilt each time, or cannot be expressed | 4 | 2 | 17 | 3 (3) |
| F10 | Concurrent experiments share users and nobody can see it | 2 | 2 | 9 | 1 (1) |
| F11 | A first experiment stalls on wiring and on the flag-versus-experiment model | 3 | 3 | 13 | 7 (6) |
| F12 | Agents cannot run the experiment lifecycle, and report stale numbers | 4 | 3 | 17 | 7 (7) |
| F13 | Choosing what to test and writing a testable hypothesis | 2 | 2 | 7 | 1 (1) |
| F14 | Non-engineers cannot run page tests without an engineer | 2 | 2 | 8 | 3 (3) |

## G. Migration, onboarding, agent tooling, other

| ID | Problem | Members | Slices | Evidence | First-hand |
|---|---|---|---|---|---|
| G1 | Outgrowing env-var, YAML or database-table flags and migrating by hand | 2 | 2 | 14 | 9 (9) |
| G2 | Switching flag vendors means rewriting call sites and re-creating flags | 9 | 6 | 55 | 28 (28) |
| G3 | Long path from sign-up to a first working flag | 4 | 3 | 22 | 12 (12) |
| G4 | No packaged agent workflows for Flagsmith; the MCP server lacks intent-level tools | 9 | 3 | 52 | 22 (22) |
| G5 | Rolling out a model or prompt change with a quality signal | 1 | 1 | 4 | 2 (2) |
| G6 | User data is sent to the flag vendor without anyone reviewing it | 1 | 1 | 5 | 5 (5) |
| G7 | Flag tools show evaluations, not whether a feature was adopted | 1 | 1 | 4 | 2 (2) |

## Set aside at curation

- **Targeting features missing from the product itself (operators, stickiness, dependencies, app-version targeting):** S2-10 Missing constraint operators force workaround encodings; S2-11 Percentage rollouts hash a fixed identifier; no control over stickiness; S2-40 Every evaluation must carry all user attributes; S4-27 Targeting by app version for mobile releases; S4-28 One flag should follow another; S3-44 Flag prerequisites are missing, or invisible when testing; S2-28 Flags that depend on other flags are tracked in application code
- **SDK and runtime behaviour (server rendering, late identity, many workers, multiple projects, OpenFeature exposure standard, shell use):** S5-08 Server-rendered apps flicker or block while client flags load; S4-23 Flag-gated UI flickers or breaks with server rendering; S6-20 Flags in Next.js App Router: flicker or hand-built server plumbing; S5-09 SDKs stumble when the user is only known after start-up; S4-21 Local evaluation across many workers or serverless functions; S5-36 One client SDK cannot read several projects or environments; S3-40 OpenFeature has no standard for experiment exposure, so teams hand-roll it; S2-39 Using flags from shell scripts, scheduled jobs and infrastructure code
- **Cost and effort of self-hosting:** S2-41 Running the flag service yourself costs more than expected; S6-27 Self-hosting a flag server is extra infrastructure for a tiny team; S3-37 Self-hosted analytics and audit data grows until it hurts; S3-50 Self-hosted upgrades and syncs depend on hand-written scripts
- **Quality of the vendor's API, CLI and docs:** S1-14 The management API behaves inconsistently for anyone scripting it; S2-38 API documentation and specs disagree with real behaviour; S5-19 Flag CLIs and APIs behave badly in unattended scripts
- **Non-engineers editing flags in file-based tools (Flagsmith has a dashboard):** S3-30 Non-engineers cannot change flags in file-based tools
