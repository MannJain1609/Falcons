# S7 - Agent surface matrix: what sits on top of each flag platform

Research date: 25 Nov 2026. Sources are vendor docs, repo READMEs and repo source read this session
(GitHub through `gh`; docs through a summarising fetch tool, so re-check any wording you plan to quote).

## How to read the table

- **yes / partial / no**: the capability as shipped, with the source that shows it.
- **n/f**: not found in the sources I read for that vendor. Treat it as unknown, not as "no".
- **planned / requested**: an open issue or roadmap post, not a shipped feature.
- **Flagsmith gap?**: YES = one or more competitors ship it and Flagsmith does not; partial = Flagsmith has
  part of it. The `S7-nn` ID is the matching problem statement in `S7-agent-surfaces.json`.
- Column order: Flagsmith, then LaunchDarkly (benchmark), then the startup-segment competitors, then OpenFeature.
- Tggl: I found no MCP server, skills, AI assistant or rules on its developer docs or GitHub org, so its column is `n/f` apart from an old CLI repo.
- GO Feature Flag has no official agent tooling; its docs list community skills and the OpenFeature MCP server.

## Flagsmith in one paragraph (re-verified)

Hosted MCP server at `mcp.flagsmith.com` with 54 tools (47 core, 7 enterprise), generated from the OpenAPI
spec, OAuth or organisation API key, also runnable locally or self-hosted. Tool annotations come from the HTTP
method, so only DELETE calls are marked destructive. One OAuth scope (`mcp`); no read-only mode, tool filter,
confirmation parameter or automatic change-request routing. Go CLI v2 with `--json`, `--jq`, a generic `api`
command, and `evaluate --identity`, which prints the reason (environment default, segment override, identity
override) and variant. Two official copy-paste prompts (experiment setup; run locally). No published skills, no
plugin, no llms.txt, no in-product assistant (a chatbot was built as a widget and parked), no background agents.
The earlier prior-art note could not find the experiment prompt or the CLI evaluation reason; both exist.


### 1. Access and plumbing

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hosted (remote) MCP server | yes [F1] | yes; not EU or federal [L1] | yes [P3] | yes [G1] | yes [S1] | partial: Enterprise only [U2] | yes [D1] | no: local npx [C1] | no: local npx or Docker [FL1] | partial: HTTP server you deploy [FB1] | no [GO1] | yes [R1] | n/f [T1] | no: local [O1] | no |
| OAuth sign-in instead of a static key in config | yes [F1] | yes [L1] | yes [P3] | yes [G1] | partial: enterprise-managed auth; writes need an API key [S1] | yes, on the remote server [U2] | yes, on the remote server [D1] | no: basic-auth credentials [C1] | no [FL1] | no: token headers [FB1] | no [GO1] | yes [R1] | n/f [T1] | n/a | no (early client bugs, e.g. [F17]) → S7-35 |
| Local or self-hostable MCP server | yes [F1] | yes, fewer tools [L8] | n/f | yes [G1] | n/f | yes [U1] | yes [D1] | yes [C1] | yes [FL1] | yes [FB1] | no [GO1] | n/f | n/f [T1] | yes [O1] | no; self-hosters run it themselves → S7-36 |
| Tool surface: count and shape | 54 API-shaped tools generated from the OpenAPI spec [F1] [F2] | 169 tools in 8 toolsets [L2] | 1,336 tools in 79 categories; default mode is one `exec` tool [P3] | 4 tools: 2 skill loaders, API read, API write [G1] | 18 default tools plus `discover_tools` [S1] | 11 intent-level tools [U1] | 23 tools [D1] | about 90, one per API endpoint [C1] | 36 tools [FL1] | 15 tools [FB1] | no [GO1] | tool names not published [R1] | n/f [T1] | 2 tools [O1] | partial: API-shaped, no intent-level tools → S7-02 |
| Official Agent Skills pack | no; two open issues [F5] [F6] | yes: 61 entries, 49 live [L3] | yes: 368 SKILL.md files; 17 flag and experiment workflows plus 17 per-language flag skills [P4] | yes: 4 router skills, 29 workflow files [G2] | yes: 3, marked experimental [S2] | yes: 2 [U3] | partial: Cursor prompt files [D2] | no: plugin bundles the MCP only [C2] | no (internal PR-review agents only) [FL2] | yes: 2 [FB2] | partial: community skill [GO1] | partial: rules files [R1] | n/f [T1] | partial: community skill [GO1] | YES → S7-01 |
| Plugin or marketplace install (Claude Code, Cursor, Codex) | no; marketplace listing issues open [F15] | yes: Claude, Cursor, Codex manifests; GitHub Agent HQ agent [L3] [L7] | yes: Claude Code, Cursor, Codex, Antigravity [P5] | yes: Claude plugin, Cursor Marketplace [G1] [G2] | no: skills CLI only [S2] | yes: Claude Code plugin [U3] | n/f | yes: Claude and Cursor manifests [C2] | no | no: skills CLI only [FB2] | no [GO1] | n/f | n/f [T1] | no | YES → S7-01 |
| Skills served on demand over MCP (not loaded up front) | no | yes: `get-skills`, `load-skill` [L2] | yes: `skill-list`, `skill-get` [P3] | yes: `growthbook_list_skills`, `growthbook_read_skill` [G1] | partial: `discover_tools` finds operations, not skills [S1] | partial: `docs` tool [U1] | no [D1] | no [C1] | no [FL1] | no [FB1] | no [GO1] | n/f | n/f [T1] | no [O1] | YES → S7-01, S7-03 |
| Agent-readable docs (llms.txt, docs tool) | no: docs.flagsmith.com/llms.txt returned 404 on 25 Nov 2026 | yes: `get-doc`, `search-docs` [L2] | yes: llms.txt [P12] | yes: llms.txt [G3] | yes: llms.txt, docs MCP [S1] | yes: llms.txt, docs MCP, `docs` tool [U2] | partial: `install_devcycle_sdk` [D1] | partial: `get-sdk-documentation` [C1] | n/f | n/f | no [GO1] | n/f | n/f [T1] | partial: `install_openfeature_sdk` [O1] | YES → S7-34 |
| Rules or instruction files for the customer's repo | no | partial: Vega reads CLAUDE.md / AGENTS.md [L6] | partial: wizard installs skills [P6] | n/f | n/f | n/f | yes: prompt files [D2] | n/f | n/f | n/f | no [GO1] | yes: `reflag rules` [R1] | n/f [T1] | n/f | yes → S7-12 |
| CLI an agent can drive (JSON output, API passthrough) | yes: `--json`, `--jq`, `api`, `eval --test` [F3] | yes (ldcli); users ask for skills for it [L11] | n/f | partial: `gb-call` helper inside skills [G2] | n/f | n/f | yes (dvc) [D1] | n/f | n/f | n/f | no [GO1] | yes [R1] | partial: tggl-cli, last updated 2024 | yes [O2] | no |
| Session pinned to one project or environment | partial: CLI `flagsmith.json`; nothing in MCP [F3] | n/f | yes: project-pin headers [P3] | n/f | partial: `get_context` [S1] | n/f | yes: `select_project` [D1] | n/f | partial: `FLIPT_ENVIRONMENT` default [FL1] | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-11 |

### 2. Write safety

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Read-only mode or write-level switch | no: one OAuth scope (`mcp`); scope mapping is an open spike [F2] [F8] | yes: `writes=none / additive / destructive`, chosen by the client [L1] | yes: `?readonly=true` [P3] | partial: separate read and write tools [G1] | yes: read-only users get read tools only [S1] | no: `--dry-run` was removed in v2 [U2] | no [D1] | no [C1] | no [FL1] | no [FB1] | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-04 |
| Toolset or tool filtering | no (plan gating only) [F1] | yes: `toolsets=` [L1] | yes: `features=`, `tools=`, single-tool mode [P3] | by design: 4 tools [G1] | yes: default set plus discovery [S1] | by design: 11 tools [U1] | no [D1] | no [C1] | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-03 |
| Tool annotations that separate reads from destructive writes | partial: set from the HTTP method; only DELETE counts as destructive [F2] | hosted: yes [L2]; local server: no [L12] | yes: `exec-read` / `exec-write` split [P5] | yes [G1] | n/f | partial: per tool, not per action [U5] | markers in docs [D1] | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-05 |
| Server-side confirmation on risky writes | no in MCP; the CLI prompts unless `--yes` [F3] | partial: Release Autopilot settings skills confirm each write [L3] | partial: plugin hook asks before sensitive writes, Claude Code only [P5] | partial: review-gated toggle, two-step delete in skills [G2] | yes: `confirmation` on updates and destructive calls [S1] | partial: tool text tells the agent to ask before some deletes [U5] | yes: marked tools need confirmation [D1] | no [C1] | no [FL1] | no [FB1] | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-05 |
| Writes to protected environments become change requests automatically | partial: `create_environment_feature_change_request` exists (paid); the agent must choose it [F1] | yes: approvals toolset and skill [L2] [L3] | n/f | yes: draft, review, publish [G2] | partial: review policies still apply [S1] | yes: `release`, `kill_switch`, `experiment` open a change request [U1] | n/f | partial: 16 change-request tools; the agent chooses [C1] | partial: branch plus `propose_branch` [FL1] | no [FB1] | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-05 |
| Agent can follow, approve or apply approval requests | partial: create and list only [F1] | yes: create, get, apply [L2] | n/f | yes: `flag-review`, `flag-publish` [G2] | partial: review actions via `api_destructive` [S1] | no: only a human approves, by design [U2] | n/f | yes, including `approve-change-request` and `apply-change-request` [C1] | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-06 |
| Preview, diff or blast radius before applying | no; a diff on confirm is an open CLI issue [F9] | n/f | yes: `feature-flags-user-blast-radius-create` [P1] | partial: draft revisions and revert [G2] | n/f | no [U2] | n/f | partial: proposed changes on a change request [C1] | partial: `list_branch_changes` [FL1] | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-07 |
| Agent identity visible in the audit trail | partial: the MCP names itself to the API; audit-log display not documented [F2] | yes: one token per agent shows in change history [L1] | n/f | n/f | n/f | partial: acts as the token's user [U2] | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-30 |

### 3. Flag authoring

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Create a flag from natural language | yes [F1] | yes [L2] | yes [P1] | yes [G2] | yes [S1] | yes [U1] | yes [D1] | yes [C1] | yes [FL1] | yes, Boolean only [FB1] | no [GO1] | yes [R1] | n/f [T1] | no [O1] | no |
| Create a flag that fits repo conventions and wrap the code | no (an internal Claude command only) [F16] | yes: `launchdarkly-flag-create` [L3] | yes: `instrument-feature-flags` plus 17 language skills [P4] | yes: `flag-create` with collision check [G2] | partial: generic `statsig` skill [S2] | yes: `featureops` [U3] | yes: insert-variable prompt [D2] | partial: SDK docs tool [C1] | n/f | n/f | no [GO1] | yes: rules plus a `/flag` command [R1] | n/f [T1] | n/f | YES → S7-12 |
| Decide whether a change should be behind a flag | no | yes: `should-flag-change`; Autopilot auto-classification [L3] [L4] | partial: `instrument-feature-flags` after a PR review [P4] | n/f | n/f | yes: `featureops`; the `evaluate_change` tool was dropped in v2 [U3] [U2] | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-13 |
| Bot that flags a pull request by itself (GitHub app) | no | yes: Release Autopilot auto-flag; GitHub Agent HQ agent [L4] [L7] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-13 |
| Rate review risk; auto-approve low-risk changes | no | yes: `should-auto-approve` [L3] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-13 |
| Ticket or chat message to flag | no | partial: assign the agent on a GitHub issue [L7] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | yes: Linear agent [R1] | n/f [T1] | n/f | YES → S7-14 |

### 4. Targeting and debugging

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Edit targeting rules and segments | yes [F1] | yes [L2] | yes [P1] | yes [G2] | yes [S1] | yes [U1] | yes [D1] | yes [C1] | yes [FL1] | partial: rollout and target user [FB1] | no [GO1] | yes [R1] | n/f [T1] | n/f | no |
| Evaluate flags for a given user | partial: CLI `evaluate --identity`; no MCP tool [F3] | partial: requested [L13] | yes [P1] | n/f | n/f | yes: `evaluate` [U1] | no [D1] | n/f | yes [FL1] | yes [FB1] | no [GO1] | n/f | n/f [T1] | yes: `ofrep_flag_eval` [O1] | partial → S7-08 |
| Explain why a user got a value | partial: the CLI prints reason and variant [F10] | n/f | yes: evaluation reasons [P1] | n/f | n/f | yes [U2] | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-08 |
| Test a rule against named users before or after a change | partial: by hand with the CLI [F3] | n/f | yes: `feature-flags-test-evaluation-create` [P1] | n/f | n/f | yes: `evaluate` [U1] | partial: self-targeting overrides [D1] | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-09 |
| Dependency graph (prerequisites, dependents, linked experiments) | n/f | n/f | yes [P1] | yes: `flag-graph` [G2] | n/f | yes: `inspect` [U2] | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | not assessed |
| Copy or promote config across environments or projects | partial: CLI `environment clone`; dashboard compare [F3] | yes: `copy-flag-config` [L2] | yes: copy tool and skill [P1] [P4] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-20 |
| Detect drift between code fallback and platform default | no | yes: `launchdarkly-flag-drift` [L3] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-17 |
| Ask what changed and who changed it | no MCP tool [F1] | yes: `search-change-history`, `get-changes` [L2] | yes [P1] | partial: `flag-revisions` [G2] | yes: `log_read` [S1] | yes: `audit`, 31 days [U1] | yes [D1] | yes [C1] | n/f | yes [FB1] | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-10 |

### 5. Rollout

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Schedule a change | no MCP tool (dashboard feature, paid) | partial: read only; create requested [L14] | yes: 5 scheduled-change tools [P1] | yes: `flag-schedule` [G2] | n/f | n/f | n/f | partial: schedule on a change request [C1] | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-19 |
| Multi-step ramp the agent can advance, pause or roll back | partial: `add_feature_to_release_pipeline` (paid) [F1] | yes: release plans, automated rollout config [L2] | n/f | yes: `flag-ramp` [G2] | n/f | yes: `release` with a release template [U1] | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-18 |
| Guarded rollout: metric watch with automatic stop or rollback | no | yes: `start-guarded-rollout`, `stop-guarded-rollout` [L2] | planned: rollback suggestions [P11] | yes: `flag-monitoring` [G2] | n/f | yes: impact metrics and safeguards, Enterprise [U4] | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-18 |
| Release plan that starts by itself after a deploy | no | yes [L4] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-18 |
| Kill switch as one tool call | partial: through state-update tools [F14] | yes: `toggle-flag` [L2] | n/f | yes: `flag-toggle` [G2] | n/f | yes: `kill_switch` [U1] | n/f | n/f | yes: `toggle_flag` [FL1] | yes: `toggle_feature_flag` [FB1] | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-02 |

### 6. Lifecycle and cleanup

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Find stale flags | partial: lifecycle counts and evaluation data; the Stale tag is paid [F1] | yes: `search-stale-flags` [L2] | yes [P10] | yes: `flag-search` [G2] | yes: stale-gate example prompt [S1] | partial: `manage_flag` marks flags stale [U2] | partial: evaluation counts [D1] | yes: `list-staleflags` [C1] | n/f | n/f | no [GO1] | yes [R2] | n/f [T1] | n/f | partial → S7-15 |
| Removal-readiness verdict | no | yes: `get-removal-readiness` [L9] | partial: classification inside the cleanup skill [P10] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-16 |
| Guided code cleanup (skill or prompt) | partial: cleanup GitHub issue with a prompt [F12] | yes [L3] | yes [P10] | yes: `flag-cleanup` [G2] | n/f | yes: `featureops` [U3] | yes: `cleanup_feature` [D1] | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-15 |
| One-click AI cleanup pull request from the product | no | yes: Vega, GitHub only [L5] | partial: PostHog AI coding task [P7] | n/f | yes [S3] | n/f | n/f | n/f | n/f | n/f | no [GO1] | yes [R2] | n/f [T1] | n/f | YES → S7-15 |
| Scheduled, automatic cleanup pull requests | no | yes: daily, needs an add-on [L5] | partial: scouts report; write access requested [P13] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | yes [R2] | n/f [T1] | n/f | YES → S7-15 |
| Archive the flag after cleanup | no | yes: auto-archive or an approval request [L4] | n/f | partial: two-step archive then delete [G2] | n/f | partial: `manage_flag` archives [U1] | n/f | n/f | n/f | n/f | no [GO1] | yes [R2] | n/f [T1] | n/f | YES → S7-15 |
| Code references readable by the agent | yes [F1] | yes [L2] | n/f | n/f | n/f | n/f | n/f | yes [C1] | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | no |

### 7. Experimentation

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Pick what to test | no | yes: `launchdarkly-experiment-guide` [L3] | n/f | yes: `experiment-brainstorm` [G2] | n/f | n/f | n/f | n/f | n/f | yes [FB2] | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-21 |
| Check or grade a hypothesis | no | yes [L3] | n/f | yes: in-app Check hypothesis [G3] | yes [S3] | n/f | n/f | n/f | n/f | yes [FB2] | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-21 |
| Estimate sample size or runtime | no | n/f | yes [P2] | yes: `experiment-design` [G2] | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-22 |
| Create experiment and metrics | yes [F1] | yes [L2] | yes [P2] | yes [G2] | yes [S1] | partial: splits audiences, no analysis [U2] | n/f | n/f | n/f | yes [FB2] | no [GO1] | n/f | n/f [T1] | n/f | no |
| Instrument the app (SDK, exposure, events) | yes: official prompt [F4] | yes: `launchdarkly-metric-instrument` [L3] | yes [P4] | partial: `gb-setup` [G2] | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | no |
| Pre-launch checklist or setup audit | no | partial: confirm an event is flowing [L3] | yes: `auditing-experiments-flags` [P4] | yes: `experiment-launch` handles checklist failures [G2] | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-23 |
| Start, pause, stop from the agent | partial: not in MCP; REST through `flagsmith api` [F4] | yes [L2] | yes [P2] | yes [G2] | partial [S1] | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-24 |
| Diagnose a broken experiment (zero exposures, uneven split) | partial: dashboard warning and a troubleshooting list [F4] | n/f | yes: `diagnosing-experiment-health`, `debugging-experiments` [P9] | yes: SRM check in `experiment-analyze` [G2] | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-25 |
| Background watch on running experiments | no | n/f | yes: Signals scout [P8] | planned [G4] | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-26 |
| Read results | yes [F1] | yes [L2] | yes [P2] | yes [G2] | yes [S1] | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | no; freshness → S7-27 |
| AI-written results summary | no | n/f | yes, one experiment at a time [P14] | yes [G3] | yes [S3] | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-28 |
| Stop with a winner or ship the variant | partial: REST only [F4] | yes [L2] | yes [P2] | yes: `experiment-stop` [G2] | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | partial → S7-24 |
| Learnings store; search past experiments | no | n/f | requested [P14] | yes [G2] [G3] | yes, beta [S3] | n/f | n/f | n/f | n/f | partial [FB2] | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-29 |

### 8. Onboarding and migration

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| One command or one prompt that instruments the app | partial: two copy-paste prompts [F4] | yes: onboarding skills [L3] | yes: wizard [P6] | yes: onboarding agent, `gb-setup` [G4] | n/f | n/f | yes: install prompts, `install_devcycle_sdk` [D1] [D2] | partial [C1] | n/f | n/f | no [GO1] | yes: `npx reflag new` [R1] | n/f [T1] | yes [O1] | partial → S7-31 |
| Migration from another vendor | no agent flow found | n/f | n/f | yes: Statsig SDK migrator subagent [G5] | n/f | yes: `migrate-gitlab-flags` [U3] | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | partial [O1] | yes → S7-32 |

### 9. In-product and autonomous

| Capability | Flagsmith | LaunchDarkly | PostHog | GrowthBook | Statsig | Unleash | DevCycle | ConfigCat | Flipt | FeatBit | GO Feature Flag | Reflag | Tggl | OpenFeature | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| In-product AI assistant | no: chatbot parked [F7] | yes: Vega [L6] | yes: PostHog AI [P7] | yes [G3] | yes: Statbot [S1] | n/f | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-33 |
| Slack or Linear agent | no | n/f | yes, beta [P7] | yes, beta [G4] | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | yes [R1] | n/f [T1] | n/f | YES → S7-33 |
| Incident investigation with a flag-change timeline | no | yes: `get-changes`, `investigate` [L2] [L3] | n/f | n/f | n/f | n/f | partial: MCP user guide [D1] | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | YES → S7-10 |
| Scheduled or event-driven agents | no | yes: Release Autopilot, daily cleanup, alert-triggered Vega [L4] [L5] [L6] | yes: Signals scouts for flags and experiments [P8] | n/f | n/f | n/f | n/f | n/f | n/f | n/f | no [GO1] | yes: self-cleaning [R2] | n/f [T1] | n/f | YES → S7-15, S7-26 |
| Agent feedback channel to the vendor | no | n/f | partial: channel exists but is not registered [P15] | n/f | n/f | yes: `send_feedback` [U1] | n/f | n/f | n/f | n/f | no [GO1] | n/f | n/f [T1] | n/f | yes → S7-37 |

## Appendix A - What each vendor ships, by surface

### Flagsmith

- **MCP server** [F1] [F2]: hosted at `https://mcp.flagsmith.com`; OAuth for interactive clients or `Authorization: Api-Key <organisation key>`; stdio through `uvx` with `FLAGSMITH_API_TOKEN`; self-hosters run it from `mcp/` in the main repo. The docs call it an early release.
- **54 tools** (47 core, 7 enterprise), one per tagged REST operation:
  - Feature versions and states, v2 (6): `create_environment_feature_version`, `create_environment_feature_version_state`, `get_environment_feature_version_states`, `get_environment_feature_versions`, `publish_environment_feature_version`, `update_environment_feature_version_state`
  - Feature states, v1 (4): `create_segment_override`, `delete_feature_segment`, `update_environment_feature_state`, `update_feature_state`
  - Features (9): `create_feature`, `get_feature_flag`, `update_feature`, `list_project_features`, `get_feature_code_references`, `get_feature_evaluation_data`, `get_feature_external_resources`, `get_feature_health_events`, `get_feature_lifecycle_counts`
  - Multivariate options (4): `create_`, `delete_`, `list_`, `update_feature_multivariate_option`
  - Segments (5): `create_project_segment`, `get_project_segment`, `list_project_segments`, `update_project_segment`, `list_feature_segments`
  - Projects and environments (5): `get_project`, `update_project`, `list_projects_in_organization`, `list_environments`, `list_project_environments`
  - Organisations (4): `list_organizations`, `list_organization_groups`, `list_organization_invites`, `create_organization_invite`
  - Experiments, beta (6): `create_experiment`, `get_experiment`, `list_experiments`, `update_experiment`, `get_experiment_exposures`, `get_experiment_results`
  - Metrics, beta (4): `create_metric`, `get_metric`, `list_metrics`, `update_metric`
  - Enterprise (7): `add_feature_to_release_pipeline`, `create_environment_feature_change_request`, `get_release_pipeline`, `list_environment_change_requests`, `list_organization_roles`, `list_project_change_requests`, `list_project_release_pipelines`
- **Not in the MCP tool list**: identity lookup or flag evaluation for a user, audit log, experiment start / pause / complete / results refresh, approving or publishing a change request, scheduled changes, deleting or archiving a feature.
- **Write safety** [F2]: annotations are set from the HTTP method (GET is read-only, DELETE is destructive, POST is non-idempotent), so a PUT or PATCH that flips a production flag is not marked destructive. One OAuth scope, `mcp`. Mapping scopes to permissions is an open spike [F8]. No read-only mode, tool filter, confirmation parameter or dry run.
- **CLI** [F3] [F11]: Go, v2. `--json`, `--jq`, `flagsmith api <path>`, `evaluate --identity` with reason and variant columns [F10], `eval --test` exits non-zero when a flag is off, prompts before mutations unless `--yes`. Open issues: show a diff on confirm and hint an undo command [F9]; `feature create` cannot send required metadata.
- **Skills, plugins, rules**: none published. Open: a skills.sh skill [F6], a `flagsmith skills` installer [F5], marketplace listings [F15]. The main repo holds internal agent files only (`AGENTS.md`, `CLAUDE.md`, `.gemini/`, `frontend/.claude/` with a hand-written `mcp-workflows.md` [F16]).
- **llms.txt**: `https://docs.flagsmith.com/llms.txt` returned 404.
- **In-product AI**: none. A Gram Elements chatbot was prototyped as an embedded widget and parked [F7].
- **Coding-agent setup flows** [F4]: one prompt that sets up an experiment end to end (CLI plus `flagsmith api`, not MCP; stops for approval before code edits), and one that runs Flagsmith locally.
- **Background agents**: none.

### LaunchDarkly (benchmark)

- **Hosted MCP** [L1] [L2]: `https://mcp.launchdarkly.com/mcp`, OAuth (2-hour tokens, re-authorise every 90 days). 169 tools in toolsets `flags`, `approvals`, `agent-control`, `experiments`, `account`, `observability`, `releases`, `guides`. `?toolsets=` and `?writes=none|additive|destructive` narrow what the client sees; the docs say these are not access controls and that roles are. Not available in the EU or federal instances, which use the local server [L8] (about 20 tools, API key).
- **Tools worth knowing** [L2]: `get-flags`, `toggle-flag`, `update-flag-targeting`, `copy-flag-config`, `archive-flag`, `delete-flag`, `search-stale-flags`, `get-removal-readiness`, `get-rollout-completeness`, `get-flag-health`, `get-flag-code-references`, `get-flag-extinctions`, `get-flag-status-across-envs`, `get-flag-scheduled-changes`, `create-approval-request`, `get-approval-requests`, `apply-approval-request`, `create-flag-release`, `create-flag-release-plan`, `start-guarded-rollout`, `stop-guarded-rollout`, `create-experiment`, `start-experiment-iteration`, `stop-experiment-iteration`, `get-experiment-results`, `search-change-history`, `get-changes`, `get-skills`, `load-skill`, `get-doc`, `search-docs`.
- **Agent skills** [L3]: `skills.json` has 61 entries; 12 are deprecated `aiconfig-*` redirects, leaving 49 live. Full list in Appendix B.
- **Plugins**: Claude Code, Cursor and Codex manifests in `ai-tooling`; a Kiro power; a GitHub Agent HQ / Copilot CLI agent that creates flags from PRs and issues and removes stale flags [L7].
- **Vega** [L6] [L5]: in-product agent on Anthropic models (managed, or your own Anthropic or OpenAI key on Enterprise). Investigates logs, traces, errors and alerts and can open fix PRs; can run when an alert threshold is breached. Flag cleanup: per flag from a button, or daily per project (needs the Release Autopilot add-on); checks the flag serves one variation across critical environments; opens one GitHub PR per repository; never merges. Reads `CLAUDE.md` or `AGENTS.md` from the repo.
- **Release Autopilot** [L4]: on a PR marked ready for review it recommends a flag and release plan (auto-classification); after approval it creates the flag and wraps the change (auto-flag); starts each environment's release after deploy (auto-release); opens a cleanup PR once lifecycle checks pass (auto-cleanup); archives the flag or files an approval request (auto-archive). Private GitHub repositories only; select plans; needs a model key or LaunchDarkly inference.

### PostHog

- **MCP** [P3]: `https://mcp.posthog.com/mcp`, OAuth or a personal API key. 1,336 tools in 79 categories. Most clients get "CLI mode": a single `exec` tool through which the agent searches and calls the rest. `?readonly=true`, `?features=`, `?tools=`, and project-pin headers.
- **Feature-flag tools** [P1]: `create-feature-flag`, `feature-flag-get-definition`, `feature-flag-get-all`, `update-feature-flag`, `delete-feature-flag`, `feature-flags-status-retrieve`, `feature-flags-evaluation-reasons-retrieve`, `feature-flags-test-evaluation-create`, `feature-flags-user-blast-radius-create`, `feature-flags-dependent-flags-retrieve`, `feature-flags-my-flags-retrieve`, `feature-flags-activity-retrieve`, `feature-flags-copy-flags-create`, `feature-flags-bulk-delete-create`, `feature-flags-bulk-keys-retrieve`, `feature-flags-bulk-update-tags-create`, `scheduled-changes-list / -get / -create / -update / -delete`.
- **Experiments over MCP** [P2]: sample-size and runtime estimate, create with backing flag, duplicate, launch, pause, resume, end, reset, freeze exposures, ship a variant, archive, results, timeseries, audit trail, holdouts, shared metrics. No approval step described.
- **Plugin** [P5]: Claude Code, Cursor, Codex, Antigravity. In Claude Code a hook asks before sensitive writes; `exec-read` / `exec-write` can be split.
- **Skills** [P4]: 368 SKILL.md files. Flag and experiment workflows: `instrument-feature-flags`, `cleaning-up-stale-feature-flags`, `auditing-experiments-flags`, `copying-flags-across-projects`, `finding-deleted-feature-flags`, `creating-experiments`, `configuring-experiment-rollout`, `configuring-experiment-analytics`, `managing-experiment-lifecycle`, `finding-experiments`, `diagnosing-experiment-health`, `debugging-experiments`, `analyzing-experiment-session-replays`, `scanning-experiments-with-replay-vision`, `diagnosing-sdk-health`, `signals-scout-feature-flags`, `signals-scout-experiments`; plus 17 per-language feature-flag skills.
- **Wizard** [P6]: `npx @posthog/wizard@latest`, 16+ frameworks, also installs the MCP server. A feature-flags program for the wizard is an open request.
- **PostHog AI** [P7]: in-app assistant that creates flags, starts coding tasks that end in a PR, keeps memory, and answers in Slack (beta).
- **Background** [P8]: Signals scouts run in a sandbox with read-only analytics and write reports to an inbox. The flags scout looks for evaluation cliffs, ghost flags, response shifts and flag debt; the experiments scout for sample ratio mismatch, contamination, exposure stalls, mid-run flag edits and experiments that outlive their use. Write access for scouts is an open request [P13]. Rollback suggestions after an exposure increase are being built [P11].

### GrowthBook

- **MCP** [G1]: hosted `https://mcp.growthbook.io/mcp` with OAuth, or `npx @growthbook/mcp`. Four tools: `growthbook_list_skills`, `growthbook_read_skill`, `growthbook_api_read`, `growthbook_api_write`. Rebuilt from 20+ endpoint tools [G4].
- **Skills** [G2]: `feature-flags` (17 workflows), `experiments` (6), `analytics` (6), `gb-setup`. Call the REST API through a bundled helper; no MCP needed. Claude Code and Cursor plugins.
- **In-app AI** [G3]: results summary when an experiment is stopped, hypothesis check, similar-experiment detection, SQL generation, metric descriptions, an AI assistant with switchable skills. OpenAI, default `gpt-4o-mini`; self-hosted needs its own key and an Enterprise licence.
- **Also** [G4]: Slack app (beta) where tagging `@growthbook` talks to the assistant and approves actions; an onboarding agent. Roadmap for 5.2: experiment design checks, guided launches, proactive health monitoring, smarter notifications.

### Statsig

- **MCP** [S1]: 18 default tools (`get_context`, `search`, `fetch`, `gate_read`, `experiment_read`, `dynamic_config_read`, `metric_read`, `log_read`, `gate_create`, `experiment_create`, `dynamic_config_create`, `gate_update`, `experiment_update`, `dynamic_config_update`, `discover_tools`, `api_read`, `api_write`, `api_destructive`). Updates and destructive calls need a `confirmation`. Read-only users get the read tools. Review policies still apply.
- **Skills** [S2]: `statsig`, `statsig-dashboard`, `statsig-create-cloud-metric`; the repo calls itself experimental.
- **In-product AI** [S3]: hypothesis advisor, AI experiment summaries (exportable as PDF), natural-language experiment search (beta, Warehouse Native), stale-gate cleanup PR in one click through the GitHub integration. The MCP docs also mention Statbot in the console.

### Unleash

- **MCP v2** [U1] [U2]: 11 tools named after intents: `search`, `inspect`, `evaluate`, `release`, `kill_switch`, `experiment`, `manage_flag`, `configure`, `audit`, `docs`, `send_feedback`. Remote server on the instance at `/api/admin/mcp` (Enterprise only, OAuth, 24-hour token); local server for any instance including open source. Writes open a change request where the environment requires one; only a human approves. No delete. The v0.5 tools `evaluate_change`, `detect_flag`, `wrap_change`, `cleanup_flag` were removed.
- **Skills** [U3]: Claude Code plugin with `featureops` (risk-evaluate a change, create and wrap, plan rollout, clean up) and `migrate-gitlab-flags`.
- **Automation that is not AI** [U4]: release templates, impact metrics, automated milestone progression and safeguards (Enterprise).

### DevCycle

- **MCP** [D1]: 23 tools; remote with OAuth or local `dvc-mcp`. Production-affecting tools are marked as needing confirmation, destructive ones extra confirmation. `cleanup_feature` returns a cleanup prompt; `get_feature_audit_log_history`; self-targeting override tools; evaluation counts; `install_devcycle_sdk`.
- **Prompts** [D2]: Cursor prompt files for cleanup, inserting a variable and installing each SDK.

### ConfigCat

- **MCP** [C1]: local `npx @configcat/mcp-server` with Management API basic-auth credentials. About 90 tools, one per endpoint, including `list-staleflags`, `get-code-references`, audit logs, and 16 change-request tools that let the agent create, approve and apply a change request.
- **Plugin** [C2]: Claude Code and Cursor manifests that bundle the MCP server; no skills in the repo.

### Flipt

- **MCP** [FL1]: separate packages for Flipt v1 and v2. v2 has 36 tools, including branch environments (`create_branch`, `propose_branch`, `list_branch_changes`), flag evaluation, and writes that carry the resource revision so conflicting edits are rejected.
- `flipt-io/agents` [FL2] holds PR-review and issue-triage agents for Flipt's own repos, not for customers.

### FeatBit

- **MCP** [FB1]: self-deployed .NET server, 15 tools: projects, environments, flags (create, toggle, archive, rollout), `add_flag_target_user`, audit logs, `evaluate_feature_flags`.
- **Skills** [FB2]: `featbit` and `featbit-experimentation` (intent, hypothesis, rollout, measurement, analysis, decision, learning).
- **Release decision agent** [FB3]: Bayesian A/B tests and bandits driven by skills, with an activity log per experiment.

### GO Feature Flag

- No official agent tooling. The docs list a community skill and the OpenFeature MCP server through OFREP [GO1]. A request for an MCP layer was closed pointing there [GO2].

### Reflag

- Remote MCP at `https://app.reflag.com/api/mcp`, set up by `npx reflag mcp`; `reflag rules` writes agent rules; a `/flag` Cursor command; a Linear agent that creates flags from issues [R1].
- Self-cleaning flags: stale detection, Slack reminders, AI-generated GitHub PRs on demand or automatically, auto-archive [R2].

### Tggl

- Nothing found: no MCP server, skills, rules or assistant on the developer docs [T1] or in the GitHub org.

### OpenFeature

- `@openfeature/mcp` [O1]: local, two tools, `install_openfeature_sdk` and `ofrep_flag_eval`. The OpenFeature CLI [O2] generates typed accessors from a flag manifest.

## Appendix B - Skill lists

### LaunchDarkly: 49 live skills [L3]

- **Feature flags (13)**: `launchdarkly-flag-create` (create a flag that fits the codebase), `launchdarkly-flag-targeting` (toggles, rollouts, rules, copy between environments), `launchdarkly-flag-command` (resolve a `/flag` lookup), `launchdarkly-flag-discovery` (audit flags, find stale ones), `launchdarkly-flag-cleanup` (remove a flag from code), `launchdarkly-flag-drift` (code fallback against default rule), `launchdarkly-flag-qualitative-feedback-setup` (feedback widget), `launchdarkly-guarded-rollout`, `launchdarkly-approval-requests` (request, chase, apply), `should-flag-change` (does this change need a flag), `should-auto-approve` (rate review risk low / medium / high), `flag-release` (start a release from a plan), `flag-and-release-change` (decide, create, wire, release for one PR).
- **Release Autopilot (5)**: `launchdarkly-release-autopilot-onboarding`, `launchdarkly-release-autopilot-settings`, `launchdarkly-release-plans`, `launchdarkly-automations-cleanup-settings`, `launchdarkly-automations-archival-settings`.
- **Experiments (3)**: `launchdarkly-experiment-guide` (from no idea to a ready experiment), `launchdarkly-experiment-hypothesis-builder` (grade or draft a hypothesis), `launchdarkly-experiment-setup` (create, start iterations, stop with a winner).
- **Metrics (3)**: `launchdarkly-metric-choose`, `launchdarkly-metric-create`, `launchdarkly-metric-instrument`.
- **Observability (5)**: `investigate`, `alert-investigation`, `create-fix-pr`, `create-graph`, `observability-plugin-setup`.
- **Onboarding (6)**: `onboarding`, `mcp-configure`, `sdk-install`, `detect`, `plan`, `apply`.
- **AWS DevOps Agent (1)**: `experiment-orchestration` (goal to experiment to guarded rollout).
- **AgentControl (13)**: `agent-graphs`, `built-in-metrics`, `configs-create`, `configs-targeting`, `configs-update`, `configs-variations`, `custom-metrics`, `legacy-sdk-migrate`, `migrate`, `online-evals`, `projects`, `snippets`, `tools`. These manage LLM prompts and agent configs, not flags.
- 12 deprecated redirects: `aiconfig-agent-graphs`, `-ai-metrics`, `-create`, `-custom-metrics`, `-migrate`, `-online-evals`, `-projects`, `-snippets`, `-targeting`, `-tools`, `-update`, `-variations`.

### GrowthBook: 29 workflow files in 4 skills [G2] (the README says 27)

- **feature-flags (17)**: `flag-create`, `flag-search`, `flag-graph`, `flag-toggle`, `flag-targeting`, `flag-rules`, `flag-experiment`, `flag-schedule`, `flag-ramp`, `flag-monitoring`, `flag-prerequisites`, `flag-default-value`, `flag-metadata`, `flag-revisions`, `flag-review`, `flag-publish`, `flag-cleanup`.
- **experiments (6)**: `experiment-brainstorm`, `experiment-design`, `experiment-launch`, `experiment-analyze`, `experiment-stop`, `learnings`.
- **analytics (6)**: `analytics-explore`, `dashboard-create`, `dashboard-edit`, `metric-create`, `metric-search`, `sql-query`.
- **gb-setup**.

### Others

- Unleash [U3]: `featureops`, `migrate-gitlab-flags`.
- Statsig [S2]: `statsig`, `statsig-dashboard`, `statsig-create-cloud-metric`.
- FeatBit [FB2]: `featbit`, `featbit-experimentation`.
- PostHog [P4]: listed in Appendix A.
- Flagsmith: none.

## Appendix C - What users ask these agents to do (issue trackers)

Counts are reactions (r) and comments (c) as seen on 25 Nov 2026.

| Issue | Ask or complaint | State | Problem |
|---|---|---|---|
| [Flagsmith #7051](https://github.com/Flagsmith/flagsmith/issues/7051) | Agent said there was no simple tool to enable a flag | closed, c=3 | S7-02 |
| [Flagsmith #6789](https://github.com/Flagsmith/flagsmith/issues/6789), [cli #67](https://github.com/Flagsmith/flagsmith-cli/issues/67) | Publish Flagsmith skills; decide which to ship | open | S7-01 |
| [Flagsmith #7035](https://github.com/Flagsmith/flagsmith/issues/7035) | Map OAuth scopes to permissions | open | S7-04 |
| [Flagsmith cli #65](https://github.com/Flagsmith/flagsmith-cli/issues/65) | Show a diff on confirm; hint an undo command | open | S7-07 |
| [Flagsmith cli #93](https://github.com/Flagsmith/flagsmith-cli/issues/93) | `feature create` fails where metadata is required | open | S7-12 |
| [Flagsmith #7679](https://github.com/Flagsmith/flagsmith/issues/7679) | OpenAPI schema does not match live responses | open, r=2 | S7-34 |
| [LaunchDarkly mcp #93](https://github.com/launchdarkly/mcp-server/issues/93) | Customer-success staff want to ask which flags a customer has; took minutes | open | S7-08 |
| [LaunchDarkly mcp #99](https://github.com/launchdarkly/mcp-server/issues/99), [#91](https://github.com/launchdarkly/mcp-server/issues/91), [#89](https://github.com/launchdarkly/mcp-server/issues/89) | See applied approval requests; schedule with approval; approvals for segments | mixed, #91 r=1 | S7-06, S7-19 |
| [LaunchDarkly mcp #88](https://github.com/launchdarkly/mcp-server/issues/88) | Agent replaces a whole rule clause, giving huge diffs | closed | S7-07 |
| [LaunchDarkly mcp #80](https://github.com/launchdarkly/mcp-server/issues/80) | Removal-readiness reported zero code references and a false "safe" | open, r=1, c=2 | S7-16 |
| [LaunchDarkly mcp #67](https://github.com/launchdarkly/mcp-server/issues/67) | Audit log tool, to find who last touched an ownerless flag | open | S7-10 |
| [LaunchDarkly mcp #96](https://github.com/launchdarkly/mcp-server/issues/96) | Deleting a flag carries no destructive hint | open | S7-05 |
| [LaunchDarkly mcp #70](https://github.com/launchdarkly/mcp-server/issues/70) | Cannot set the off variation; default is unsafe for multivariate flags | open, r=1 | S7-12 |
| [LaunchDarkly ai-tooling #93](https://github.com/launchdarkly/ai-tooling/issues/93) | Official skills for the CLI; user writes their own | open, r=2 | S7-01 |
| [Unleash mcp #85](https://github.com/Unleash/unleash-mcp/issues/85) | Check whether a flag is on for a specific user | closed, r=3, c=4 | S7-08, S7-09 |
| [Unleash mcp #125](https://github.com/Unleash/unleash-mcp/issues/125) | Agent can switch change requests off, then write directly | closed | S7-05 |
| [Unleash mcp #51](https://github.com/Unleash/unleash-mcp/issues/51) | Configurable risk categories for the change evaluator | closed | S7-13 |
| [Unleash #12272](https://github.com/Unleash/unleash/issues/12272) | Remote MCP is not in open source despite the docs | closed, c=4 | S7-36 |
| [PostHog ai-plugin #147](https://github.com/PostHog/ai-plugin/issues/147) | About 114 skills loaded into every session | open, r=6, c=4 | S7-03 |
| [PostHog #52683](https://github.com/PostHog/posthog/issues/52683) | 44 tool schemas fill the context window | open, r=1, c=3 | S7-03 |
| [PostHog #104559](https://github.com/PostHog/posthog/issues/104559) | Always allow reads, prompt on writes | closed, r=1, c=3 | S7-04 |
| [PostHog ai-plugin #195](https://github.com/PostHog/ai-plugin/issues/195) | Skill guidance gave wrong numbers with no error | closed | S7-27 |
| [PostHog #63635](https://github.com/PostHog/posthog/issues/63635) | `refresh: true` returned cached experiment results | closed, r=1 | S7-27 |
| [PostHog #101996](https://github.com/PostHog/posthog/issues/101996), [#101988](https://github.com/PostHog/posthog/issues/101988) | Let the cleanup scout finish the job: PR and flag change | open | S7-15, S7-04 |
| [PostHog #113606](https://github.com/PostHog/posthog/issues/113606) | Rollback suggestion when errors rise after an exposure increase | open | S7-18 |
| [PostHog #67207](https://github.com/PostHog/posthog/issues/67207) | Synthesis across experiments | open | S7-29 |
| [PostHog #138733](https://github.com/PostHog/posthog/issues/138733) | MCP edit erases release-condition descriptions | open | S7-30, S7-07 |
| [PostHog #56757](https://github.com/PostHog/posthog/issues/56757) | MCP token expires after a day | open | S7-35 |
| [GrowthBook #2051](https://github.com/growthbook/growthbook/issues/2051) | Notify when a feature goes stale; automate Jira cleanup tickets | open, r=7, c=4 | S7-15 |
| [GrowthBook #7656](https://github.com/growthbook/growthbook/issues/7656) | Stop when ready, up to a maximum runtime | open | S7-22 |
| [GrowthBook #7557](https://github.com/growthbook/growthbook/issues/7557), [#7556](https://github.com/growthbook/growthbook/issues/7556) | AI summary on scheduled stop; hypothesis check in every creation flow | open | S7-28, S7-21 |
| [GrowthBook #6478](https://github.com/growthbook/growthbook/issues/6478) | Post experiment comments through API or MCP | open, c=3 | S7-30 |
| [GrowthBook mcp #56](https://github.com/growthbook/growthbook-mcp/issues/56), [#29](https://github.com/growthbook/growthbook-mcp/issues/29) | Set targeting at experiment creation; per-environment rules | open | S7-24 |
| [GO Feature Flag #3848](https://github.com/thomaspoignant/go-feature-flag/issues/3848) | An MCP layer for the relay proxy | closed, c=6 | S7-36 |

## Appendix D - Corrections to earlier notes, and things not found

- **Pre-launch experiment check.** `00-shortlist.md` says it was not found at any vendor. Partial prior art exists: GrowthBook's `experiment-launch` workflow handles a pre-launch checklist [G2]; PostHog's `auditing-experiments-flags` and `diagnosing-experiment-health` skills check setup and exposures [P4] [P9]; PostHog's experiments scout watches running tests [P8]. I found nothing that drives scripted users through the app in a scratch environment and compares events sent against events recorded.
- **LaunchDarkly skill count.** 61 entries, 49 live, not 44.
- **Unleash MCP.** v2 is 11 intent tools; the remote server is Enterprise only; `cleanup_flag` and `evaluate_change` are gone.
- **PostHog AI.** Confirmed: it creates flags, summarises a single experiment, and starts coding tasks.
- **Flagsmith's internal `mcp-workflows.md`** [F16] still says flags cannot be enabled through the MCP. Issue #7051 was closed as fixed in April 2026, so that file is probably out of date.
- **Other hackathon entrants.** `kcprabin/Flagsmith_Agent` (created 25 Nov 2026) is a release-readiness agent on Google ADK plus the Flagsmith MCP. Flagsmith issue #9006 (18 Nov 2026) proposes a third-party integration for agent-run experiments with human approval.
- **Not found**: any vendor that verifies an agent's targeting change against a list of expected users before publishing; any vendor whose server stops an agent from weakening its own approval settings by default (Unleash fixed one case); any vendor that reports data freshness alongside experiment results returned to an agent; Statsig docs pages for its in-product AI (blog post only); a tool list for Reflag's MCP server; anything agent-related at Tggl.

## Sources

[F1]: https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server
[F2]: https://github.com/Flagsmith/flagsmith/blob/main/mcp/src/flagsmith_mcp/server.py
[F3]: https://github.com/Flagsmith/flagsmith-cli#readme
[F4]: https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent
[F5]: https://github.com/Flagsmith/flagsmith-cli/issues/67
[F6]: https://github.com/Flagsmith/flagsmith/issues/6789
[F7]: https://github.com/Flagsmith/flagsmith/issues/6572
[F8]: https://github.com/Flagsmith/flagsmith/issues/7035
[F9]: https://github.com/Flagsmith/flagsmith-cli/issues/65
[F10]: https://github.com/Flagsmith/flagsmith-cli/issues/73
[F11]: https://docs.flagsmith.com/integrating-with-flagsmith/CLI
[F12]: https://github.com/Flagsmith/flagsmith/issues/8071
[F14]: https://github.com/Flagsmith/flagsmith/issues/7051
[F15]: https://github.com/Flagsmith/flagsmith/issues/7717
[F16]: https://github.com/Flagsmith/flagsmith/blob/main/frontend/.claude/context/feature-flags/mcp-workflows.md
[F17]: https://github.com/Flagsmith/flagsmith/issues/8113
[L1]: https://launchdarkly.com/docs/home/getting-started/mcp-hosted
[L2]: https://mcp.launchdarkly.com/mcp
[L3]: https://github.com/launchdarkly/ai-tooling/blob/HEAD/skills.json
[L4]: https://launchdarkly.com/docs/home/release-autopilot
[L5]: https://launchdarkly.com/docs/home/flags/manage/flag-cleanup-vega
[L6]: https://launchdarkly.com/docs/home/getting-started/vega
[L7]: https://github.com/launchdarkly/launchdarkly-github-agent
[L8]: https://github.com/launchdarkly/mcp-server
[L9]: https://launchdarkly.com/docs/home/getting-started/mcp
[L11]: https://github.com/launchdarkly/ai-tooling/issues/93
[L12]: https://github.com/launchdarkly/mcp-server/issues/96
[L13]: https://github.com/launchdarkly/mcp-server/issues/93
[L14]: https://github.com/launchdarkly/mcp-server/issues/91
[P1]: https://posthog.com/docs/feature-flags/surfaces/mcp
[P2]: https://posthog.com/docs/experiments/surfaces/mcp
[P3]: https://posthog.com/mcp.md
[P4]: https://github.com/PostHog/skills
[P5]: https://github.com/PostHog/ai-plugin
[P6]: https://github.com/PostHog/wizard
[P7]: https://posthog.com/docs/posthog-ai
[P8]: https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/signals-scout-experiments/SKILL.md
[P9]: https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/diagnosing-experiment-health/SKILL.md
[P10]: https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/cleaning-up-stale-feature-flags/SKILL.md
[P11]: https://github.com/PostHog/posthog/issues/113606
[P12]: https://posthog.com/llms.txt
[P13]: https://github.com/PostHog/posthog/issues/101996
[P14]: https://github.com/PostHog/posthog/issues/67207
[P15]: https://github.com/PostHog/posthog/issues/95834
[G1]: https://github.com/growthbook/growthbook-mcp
[G2]: https://github.com/growthbook/skills
[G3]: https://docs.growthbook.io/integrations/ai
[G4]: https://github.com/growthbook/growthbook/discussions/7092
[G5]: https://github.com/growthbook/claude-statsig-to-growthbook-sdk-migrator
[S1]: https://docs.statsig.com/integrations/mcp
[S2]: https://github.com/statsig-io/agent-skills
[S3]: https://statsig.com/blog/statsig-ai-features
[U1]: https://github.com/Unleash/unleash-mcp
[U2]: https://docs.getunleash.io/integrate/mcp
[U3]: https://github.com/Unleash/unleash-claude-skills
[U4]: https://docs.getunleash.io/llms.txt
[U5]: https://github.com/Unleash/unleash-mcp/issues/125
[D1]: https://docs.devcycle.com/cli-mcp/mcp-reference
[D2]: https://github.com/DevCycleHQ/AI-Prompts-And-Rules
[C1]: https://github.com/configcat/mcp-server
[C2]: https://github.com/configcat/agent-plugin
[FL1]: https://github.com/flipt-io/mcp-server-flipt/blob/HEAD/packages/mcp-server-flipt-v2/README.md
[FL2]: https://github.com/flipt-io/agents
[FB1]: https://github.com/featbit/featbit-mcp/blob/HEAD/docs/mcp-tools-reference.md
[FB2]: https://github.com/featbit/featbit-skills
[FB3]: https://github.com/featbit/featbit-release-decision-agent
[GO1]: https://gofeatureflag.org/docs/next/tooling/ai-tools
[GO2]: https://github.com/thomaspoignant/go-feature-flag/issues/3848
[R1]: https://reflag.com/blog/coding-agent-feature-flags
[R2]: https://reflag.com/self-cleaning
[T1]: https://tggl.io/developers
[O1]: https://github.com/open-feature/mcp
[O2]: https://github.com/open-feature/cli

- F1: https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server
- F2: https://github.com/Flagsmith/flagsmith/blob/main/mcp/src/flagsmith_mcp/server.py
- F3: https://github.com/Flagsmith/flagsmith-cli#readme
- F4: https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent
- F5: https://github.com/Flagsmith/flagsmith-cli/issues/67
- F6: https://github.com/Flagsmith/flagsmith/issues/6789
- F7: https://github.com/Flagsmith/flagsmith/issues/6572
- F8: https://github.com/Flagsmith/flagsmith/issues/7035
- F9: https://github.com/Flagsmith/flagsmith-cli/issues/65
- F10: https://github.com/Flagsmith/flagsmith-cli/issues/73
- F11: https://docs.flagsmith.com/integrating-with-flagsmith/CLI
- F12: https://github.com/Flagsmith/flagsmith/issues/8071
- F14: https://github.com/Flagsmith/flagsmith/issues/7051
- F15: https://github.com/Flagsmith/flagsmith/issues/7717
- F16: https://github.com/Flagsmith/flagsmith/blob/main/frontend/.claude/context/feature-flags/mcp-workflows.md
- F17: https://github.com/Flagsmith/flagsmith/issues/8113
- L1: https://launchdarkly.com/docs/home/getting-started/mcp-hosted
- L2: https://mcp.launchdarkly.com/mcp
- L3: https://github.com/launchdarkly/ai-tooling/blob/HEAD/skills.json
- L4: https://launchdarkly.com/docs/home/release-autopilot
- L5: https://launchdarkly.com/docs/home/flags/manage/flag-cleanup-vega
- L6: https://launchdarkly.com/docs/home/getting-started/vega
- L7: https://github.com/launchdarkly/launchdarkly-github-agent
- L8: https://github.com/launchdarkly/mcp-server
- L9: https://launchdarkly.com/docs/home/getting-started/mcp
- L11: https://github.com/launchdarkly/ai-tooling/issues/93
- L12: https://github.com/launchdarkly/mcp-server/issues/96
- L13: https://github.com/launchdarkly/mcp-server/issues/93
- L14: https://github.com/launchdarkly/mcp-server/issues/91
- P1: https://posthog.com/docs/feature-flags/surfaces/mcp
- P2: https://posthog.com/docs/experiments/surfaces/mcp
- P3: https://posthog.com/mcp.md
- P4: https://github.com/PostHog/skills
- P5: https://github.com/PostHog/ai-plugin
- P6: https://github.com/PostHog/wizard
- P7: https://posthog.com/docs/posthog-ai
- P8: https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/signals-scout-experiments/SKILL.md
- P9: https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/diagnosing-experiment-health/SKILL.md
- P10: https://github.com/PostHog/skills/blob/HEAD/skills/omnibus/cleaning-up-stale-feature-flags/SKILL.md
- P11: https://github.com/PostHog/posthog/issues/113606
- P12: https://posthog.com/llms.txt
- P13: https://github.com/PostHog/posthog/issues/101996
- P14: https://github.com/PostHog/posthog/issues/67207
- P15: https://github.com/PostHog/posthog/issues/95834
- G1: https://github.com/growthbook/growthbook-mcp
- G2: https://github.com/growthbook/skills
- G3: https://docs.growthbook.io/integrations/ai
- G4: https://github.com/growthbook/growthbook/discussions/7092
- G5: https://github.com/growthbook/claude-statsig-to-growthbook-sdk-migrator
- S1: https://docs.statsig.com/integrations/mcp
- S2: https://github.com/statsig-io/agent-skills
- S3: https://statsig.com/blog/statsig-ai-features
- U1: https://github.com/Unleash/unleash-mcp
- U2: https://docs.getunleash.io/integrate/mcp
- U3: https://github.com/Unleash/unleash-claude-skills
- U4: https://docs.getunleash.io/llms.txt
- U5: https://github.com/Unleash/unleash-mcp/issues/125
- D1: https://docs.devcycle.com/cli-mcp/mcp-reference
- D2: https://github.com/DevCycleHQ/AI-Prompts-And-Rules
- C1: https://github.com/configcat/mcp-server
- C2: https://github.com/configcat/agent-plugin
- FL1: https://github.com/flipt-io/mcp-server-flipt/blob/HEAD/packages/mcp-server-flipt-v2/README.md
- FL2: https://github.com/flipt-io/agents
- FB1: https://github.com/featbit/featbit-mcp/blob/HEAD/docs/mcp-tools-reference.md
- FB2: https://github.com/featbit/featbit-skills
- FB3: https://github.com/featbit/featbit-release-decision-agent
- GO1: https://gofeatureflag.org/docs/next/tooling/ai-tools
- GO2: https://github.com/thomaspoignant/go-feature-flag/issues/3848
- R1: https://reflag.com/blog/coding-agent-feature-flags
- R2: https://reflag.com/self-cleaning
- T1: https://tggl.io/developers
- O1: https://github.com/open-feature/mcp
- O2: https://github.com/open-feature/cli
