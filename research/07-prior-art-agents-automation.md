# 07 - Prior art: AI agents, MCP servers, bots and automation for feature-flag and experimentation workflows

Research date: 2026-11-25. Purpose: decide where an entry for Toggle Wars Track 02 ("AI Agents and Feature Flags") would be new rather than a re-implementation.

## 0. Method and evidence labels

- Tools used: web search and page fetch only (49 calls). No browser automation.
- **[opened]** = I fetched the page this session and the claim comes from its content. Page content reaches me through a summarising fetch tool, so exact tool names and short quotes are as that tool returned them; re-check anything load-bearing against the live page.
- **[unverified]** = seen only in a search-result snippet or directory listing; the page itself was not opened.
- **[not checked]** = stated from background knowledge, not re-verified this session. Treat as a lead, not a fact.
- **could not confirm** = I looked and did not find it.
- I could not find the Toggle Wars hackathon page through search, so the brief's description of the track and starter ideas is taken as given.

## 1. Headline findings

1. **Every major vendor now ships an MCP server plus a skills pack.** The primitive operations (create a flag, toggle it, edit targeting, list stale flags) are commodity. An entry that is "an agent that calls the Flagsmith MCP to create/toggle flags" has no novelty on its own.
2. **LaunchDarkly has productised three of the five starter ideas.** Its Release Autopilot (announced 16 Nov 2026, nine days before this research) classifies PRs, wraps changes in flags with developer sign-off, runs guarded releases, and opens cleanup PRs. It is the reference implementation judges may have in mind.
3. **Stale-flag cleanup PRs are the single most crowded workflow** in the whole category: LaunchDarkly, PostHog, Unleash, DevCycle, GrowthBook and Uber's Piranha all address it, and Flagsmith has publicly named an LLM-generated cleanup PR as its own likely next step.
4. **Flagsmith has the raw data but almost none of the packaged workflows.** Its MCP server exposes evaluation data, code references, health events, lifecycle counts, change requests, release pipelines and (Beta) experiments and metrics. I found no official Flagsmith skills repo, no cleanup automation, no guarded rollout, no experiment readout help.
5. **The least-served areas across the industry** are: reviewing the risk of a flag *change* before a human approves it, cross-environment drift, incident triage that uses flags as the lever (exists for LaunchDarkly only, recommend-only), experiment health auditing, and testing flag combinations.

## 2. Vendor-shipped AI / agent features

### 2.1 Flagsmith (the target platform)

**MCP server** - [opened] https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server

Tool groups listed on the docs page:

| Group | Tools |
|---|---|
| Feature flags | `create_feature`, `update_feature`, `get_feature_flag`, `list_project_features` |
| Versioned environments (v2) | `create_environment_feature_version`, `create_environment_feature_version_state`, `get_environment_feature_versions`, `get_environment_feature_version_states`, `publish_environment_feature_version`, `update_environment_feature_version_state` |
| Non-versioned (v1) | `update_feature_state`, `update_environment_feature_state` |
| Multivariate | `create_/list_/update_/delete_feature_multivariate_option` |
| Segments and overrides | `create_/get_/list_/update_project_segment`, `create_segment_override`, `list_feature_segments`, `delete_feature_segment` |
| Org / project / env | `get_project`, `update_project`, `list_projects_in_organization`, `list_environments`, `list_project_environments`, `list_organizations`, `list_organization_groups`, invites |
| Feature insights | `get_feature_evaluation_data`, `get_feature_code_references`, `get_feature_external_resources`, `get_feature_health_events`, `get_feature_lifecycle_counts` |
| Experiments (Beta) | `create_experiment`, `get_experiment`, `list_experiments`, `update_experiment`, `get_experiment_exposures`, `get_experiment_results` |
| Metrics (Beta) | `create_metric`, `get_metric`, `list_metrics`, `update_metric` |
| Enterprise only | `add_feature_to_release_pipeline`, `get_release_pipeline`, `list_project_release_pipelines`, `create_environment_feature_change_request`, `list_environment_change_requests`, `list_project_change_requests`, `list_organization_roles` |

What the page does **not** list (each is a gap an entry would have to fill through the Admin API directly):
- No identity tools - nothing to look up a user's traits or evaluate flags for an identity.
- No audit-log tool.
- No tool to approve or reject a change request (create and list only). Approval stays in the Flagsmith UI, which suits the "human approves" judging criterion.
- No delete-feature or archive-feature tool (delete exists only for multivariate options and segment overrides).
- The server is described as early access. Experiment exposure/result tools return null until values are computed. One active experiment per feature. The older Gram-hosted server was due to shut down 30 June 2026.

**Launch blog** - [opened] https://flagsmith.com/blog/flagsmith-mcp-server
Positions the server for developers (wrap new code in a flag from the IDE), release managers (check status, start a canary, schedule a ramp, file a change request) and hygiene (find stale flags, compare a flag across environments, change requests spanning several flags). These are described as things you can prompt for, not as shipped workflows. No skills or plugin are mentioned.

**Stale flag detection** - [opened] https://docs.flagsmith.com/managing-flags/stale-flags
- A feature is stale when nothing about it has changed in any environment for longer than the project threshold (default 30 days). This is **change-based, not evaluation-based**.
- Scale-up and Enterprise plans only; requires Feature Versioning on at least one environment.
- Permanent tags exempt a flag.
- The documented cleanup is fully manual: filter by the Stale tag, read Code References, remove the code, delete the flag. Only the tagging is automatic.

**Code References** - [opened] https://www.flagsmith.com/blog/code-references-announcement
- Populated by a GitHub Actions workflow that scans on the customer's CI runner and uploads file paths and line numbers only. GitHub today; GitLab on the roadmap.
- The post describes an internal hackathon prototype that, given a stale flag, opens a GitHub issue listing every file to update. The post says it is not in production.
- It names an LLM-generated removal PR as a plausible next step once the data layer is solid. **Implication: the stale-flag PR agent is the idea Flagsmith itself most expects.**

**Official skills repo / coding-agent setup prompt** - could not confirm.
- A GitHub org search for repositories matching "skill" returned zero results. [opened] https://github.com/orgs/Flagsmith/repositories?q=skill
- https://github.com/Flagsmith/skills returned 404.
- Third-party Flagsmith skills exist: a community SKILL.md on claudskills.com, a Membrane-published skill on skills.sh (27 installs), and a "flagsmith-testing" skill on Tessl. [unverified] https://claudskills.com/skills/flagsmith/ , https://www.skills.sh/membranedev/application-skills/flagsmith , https://tessl.io/registry/testland/flagsmith-testing/quality
- A search snippet says Flagsmith's contributor docs mention a CLAUDE.md and a Flagsmith CLI with browser login. [unverified] https://docs.flagsmith.com/project-and-community/development
- If the hackathon materials link an official skills repo or setup prompt, I did not reach it; check the hackathon resources page directly.

**Internal hackathon** - [opened] https://www.flagsmith.com/blog/2026-lisbon-offsite-and-hackathon
Three teams built three features in eight hours with Claude Code and launched to production, under themes including quick iteration and experimentation. The post does not say what the features were.

### 2.2 LaunchDarkly (the most complete; the benchmark)

**Hosted MCP server** - [opened] https://launchdarkly.com/docs/home/getting-started/mcp.md
Toolsets for feature management, AgentControl configs, experimentation and observability (logs, traces, errors). Includes `get-removal-readiness`, which classifies a flag as safe / caution / blocked for removal, and `get-skills` / `load-skill` so agents can pull skills from the server. No formal approval step beyond the client's run-tool confirmation.

**Agent skills** - [opened] https://github.com/launchdarkly/agent-skills (the `launchdarkly/ai-tooling` repo; 44 skills, 32 stars)

| Area | Skills (selected) | What they do |
|---|---|---|
| Decide | `should-flag-change`, `should-auto-approve` | Advisory, read-only: should this PR ship behind a flag; rate review risk low/medium/high |
| Create and release | `launchdarkly-flag-create`, `launchdarkly-flag-targeting`, `flag-release`, `flag-and-release-change` | Create flags matching codebase conventions; manage rules and rollouts; start a release from a release plan; compose the full decide-create-wire-release flow |
| Guard | `launchdarkly-guarded-rollout` | Progressive rollout with metric monitoring and rollback |
| Approvals | `launchdarkly-approval-requests` | Create, chase and apply approval requests |
| Hygiene | `launchdarkly-flag-discovery`, `launchdarkly-flag-cleanup`, `launchdarkly-flag-drift` | Find stale flags; remove a flag from code; fix mismatch between in-code fallback values and the LaunchDarkly default rule |
| Release Autopilot settings | onboarding, settings, cleanup settings, archival settings, release plans | Configure the automation; these confirm before every write |
| Experiments and metrics | `launchdarkly-experiment-guide`, `-setup`, `-hypothesis-builder` (draft), `launchdarkly-metric-choose`, `-create`, `-instrument` | Pick a test, grade a hypothesis, create the experiment, choose and instrument metrics |
| Observability | `investigate`, `alert-investigation`, `create-fix-pr` | Root-cause from telemetry and open a fix PR |
| AWS DevOps Agent | `experiment-orchestration` | Product goal to experiment to rollout |

Note what is absent from that list: no experiment *readout* or *health* skill, and no skill that explains why a specific user got a variation.

**Release Autopilot** - [opened] https://launchdarkly.com/blog/release-autopilot-releases-that-run-themselves/ (dated 16 Nov 2026, described as generally available)
1. Change classifier: reads the PR diff, repo guidance and existing flags; posts one of four recommendations (create a flag, reuse one, leave as is, ship unflagged).
2. Auto-flagging: creates or reuses the flag and pushes a commit wrapping the change. Requires developer sign-off. A search snippet of the docs says this part is still beta. [unverified] https://launchdarkly.com/docs/home/release-autopilot
3. Release plans: per-environment plans that start once the change is live there.
4. Guarded releases: each stage compared against a control with guardrail metrics; can roll back automatically.
5. Auto-cleanup: finds ready flags, runs safety checks, removes the check and dead code, delivers a PR for review.

**Vega flag cleanup** - [opened] https://launchdarkly.com/docs/home/flags/manage/flag-cleanup-vega
Triggered manually per flag or daily per project. Checks that the flag serves one variation across critical environments, then opens a GitHub PR (one per repository). It still opens a PR for a non-stale flag, with a warning. GitHub only; not available in EU or federal instances; daily automation needs the Release Autopilot add-on. Humans review and merge.

**Guarded rollouts** - [opened] https://launchdarkly.com/docs/home/releases/guarded-rollouts.md
Progressive traffic increase with attached metrics; regression flagged by sequential testing; choice of notify, auto-rollback, or both; rolls back if minimum sample is not met. Select plans only. A search snippet says Enterprise plus the Guardian add-on. [unverified] https://launchdarkly.com/docs/home/releases/regression-detection

**AWS DevOps Agent integration** - [opened] https://launchdarkly.com/blog/feature-flags-aws-devops-agent/ (19 June 2026)
During release review the agent recommends wrapping risky changes in a flag. During an incident it queries the LaunchDarkly MCP for relevant flags and recommends disabling one as a first containment step, then proposes phased re-enablement. Recommend-only: a human makes the change. The post does not explain how the flag is correlated with the incident.

**Slack app** - approvals and flag toggles from Slack. [unverified] https://launchdarkly.com/docs/integrations/slack/approvals

**AI Configs / AgentControl** - a separate product for managing LLM prompts and agent configs at runtime (11 skills in the repo above). It is flags *for* AI, not AI *for* flags; out of scope here.

Reception: I found no independent reviews of Release Autopilot or Vega. Coverage located was vendor posts and one trade-press item. [unverified] https://sdtimes.com/?p=61708

### 2.3 Unleash

**MCP server** - [opened] https://raw.githubusercontent.com/unleash/unleash-mcp/HEAD/README.md
The README at HEAD describes 11 intent-level tools: `search`, `inspect`, `evaluate` (is a flag on for a given context in an environment), `release`, `kill_switch`, `experiment`, `manage_flag` (define, set dependencies, mark complete, archive), `configure`, `audit` (who changed what, up to 31 days), `docs`, `send_feedback`. `release`, `kill_switch` and `experiment` open a change request where the environment requires one. `manage_flag` cannot delete.

Conflict to note: that README describes an alpha run from source, while a search snippet of Unleash release notes says the MCP server is generally available with a remote OAuth version in beta, and an npm package `@unleash/mcp` exists. An older tool listing shows a `cleanup_flag` tool that returns removal instructions. [unverified] https://docs.getunleash.io/release-notes/2026/5/26 , https://glama.ai/mcp/servers/Unleash/unleash-mcp/tools/cleanup_flag

Unleash blog posts describe asking an assistant to fetch stale flags and generate cleanup PRs, and recommend an engineer approve agent-proposed changes. [unverified] https://www.getunleash.io/blog/using-mcp-to-control-your-feature-flags

### 2.4 GrowthBook

**Skills plugin** - [opened] https://github.com/growthbook/skills and https://docs.growthbook.io/integrations/ai-agents/agent-skills
The broadest experiment coverage of any vendor:
- Flags (17): `flag-create`, `flag-search` (including staleness), `flag-graph` (prerequisites, dependents, linked experiments), `flag-toggle`, `flag-targeting`, `flag-schedule`, `flag-ramp` (multi-step schedule with advance / pause / rollback / approve-step), `flag-monitoring` (guardrail-monitored rollout with optional auto-rollback), `flag-review`, `flag-publish`, `flag-cleanup` (archive, verify, delete after inlining code), and others.
- Experiments (6): `experiment-brainstorm` (ideas from past stopped tests), `experiment-design` (hypothesis, variations, metrics, sample size), `experiment-launch`, `experiment-analyze` (SRM, lifts, intervals, guardrails), `experiment-stop` (declare winner, optional temporary rollout), `learnings`.
- Guardrails: draft, review, publish flow; two-step deletes. No explicit approval gate is described on the ship-winner step.
- Installable as a Claude Code plugin and via `npx skills add`.

### 2.5 PostHog

- **Experiments over MCP** - [opened] https://posthog.com/docs/experiments/surfaces/mcp : estimate sample size and runtime, create with backing flag, launch, pause, resume, end, read results and timeseries, ship a winning variant, archive, manage holdouts. No approval step described; no claim that it interprets results.
- **Stale flag cleanup skill** - [opened] https://tessl.io/registry/skills/github/PostHog/posthog/cleaning-up-stale-feature-flags : lives in the PostHog repo. Classifies rollout state, traces every reference, keeps the retained path, runs tests, opens one draft PR per flag only with explicit authorisation. Staleness uses evaluations (none in 30+ days) or config. Long exclusion list (experiments, kill switches, scheduled changes, dependent flags). It never archives the flag; that is a later human step after deploy. This is the most careful public cleanup design I found and worth reading before building anything similar.
- Flag MCP tools include bulk operations, scheduled changes, cross-project copy and a read-only mode. [unverified] https://posthog.com/docs/feature-flags/surfaces/mcp
- PostHog AI ("Max") flag or experiment features: could not confirm.

### 2.6 DevCycle

**MCP reference** - [opened] https://docs.devcycle.com/cli-mcp/mcp-reference
CRUD for features and variables, `cleanup_feature` (returns a cleanup prompt for the coding agent rather than doing the removal), `get_feature_audit_log_history`, self-targeting overrides for testing (`set_self_targeting_override` and related), evaluation counts. Tools that can affect production are marked for confirmation; destructive ones need extra confirmation.
The MCP server reportedly began as an internal hackathon prototype. [unverified] https://www.zenml.io/llmops-database/building-a-production-ready-mcp-server-for-ai-agents-to-manage-feature-flags

### 2.7 Statsig

**Agent skills** - [opened] https://docs.statsig.com/integrations/agent-skills
Three skills: `statsig` (manage experiments, gates, configs, segments, layers and audit logs through the Statsig MCP), `statsig-create-cloud-metric`, `statsig-dashboard`. The page lists no workflows and no approval steps.
Statsig marks gates stale automatically and sends monthly email or Slack nudges to owners. [unverified] https://docs.statsig.com/feature-flags/permanent-and-stale-gates

### 2.8 Harness FME (formerly Split)

**FME MCP tools** - [opened] https://developer.harness.io/feature-management-experimentation/use-fme/release-agent/mcp-tools.md
Generic `harness_list/get/create/update/delete/execute` tools over FME resources: flags, definitions, segments, metrics, experiments, experiment alerting, rollout status, experiment results (read-only). Flag actions include kill, restore, reallocate, archive. Changes through MCP are applied directly, with no approval step in the tools. Cleanup is only an example prompt, not a feature.
Release Agent is an in-app chatbot that can summarise flag and experiment metrics ("AI Summarize"). [unverified] https://developer.harness.io/docs/platform/harness-ai/core-capabilities/in-your-pipelines/release-agent

### 2.9 Datadog (and Eppo)

**Feature Flags MCP toolset** - [opened] https://docs.datadoghq.com/feature_flags/feature_flag_mcp_server/
`create_datadog_feature_flag` (creates and implements in code), `check_datadog_flag_implementation`, list tools, and `update_datadog_feature_flag_environment`, which cannot modify production. No cleanup, rollout, guardrail or experiment tools on that page.
Eppo-specific agent features: could not confirm (not reached within budget).

### 2.10 Optimizely Opal - all [unverified]

- Feature Flag Implementation agent: generates a portable SKILL.md to implement a flag in a codebase. https://support.optimizely.com/hc/en-us/articles/48122834517901
- Feature Experimentation Governance agent: read-only HTML report on flag sprawl, stale active flags, cleanup opportunities. https://support.optimizely.com/hc/en-us/articles/48122483430797
- Variation Generator agent: suggests variations from a hypothesis. https://www.optimizely.com/agents/variation-generator-agent
- Opal's built-in tools list top and bottom experiments but reportedly cannot fetch detailed results for a named experiment. https://support.optimizely.com/hc/en-us/articles/39681583418125

### 2.11 ConfigCat - [unverified]

MCP server with flag CRUD, `list-staleflags` (zombie flag report), `get-code-references`, audit logs. https://configcat.com/docs/advanced/mcp-server/

## 3. Open-source and third-party tools

| Tool | What it does | Status |
|---|---|---|
| Uber Polyglot Piranha | Rule-based (tree-sitter) refactoring that deletes stale flag code. You configure flag API names and rules. Returns transformed code; does not open PRs. About 2.5k stars. Supports only languages Uber uses; new languages unlikely. | [opened] https://github.com/uber/piranha |
| Flagsmith code-references CI | Reusable GitHub workflow that scans a repo for Flagsmith feature names and uploads references. | [opened via blog] https://www.flagsmith.com/blog/code-references-announcement ; repo https://github.com/Flagsmith/ci [unverified] |
| LaunchDarkly find-code-references action | Equivalent scanner for LaunchDarkly. | [unverified] https://launchdarkly.com/docs/integrations/github-actions/find-code-references |
| GrowthBook code references | Equivalent for GrowthBook. | [unverified] https://docs.growthbook.io/features/code-references |
| OpenFeature CLI | Flag manifest, typed accessor codegen, manifest compare, pull/push to remote providers. | [unverified] https://openfeature.dev/docs/reference/other-technologies/cli |
| OpenFeature MCP server | Local server: SDK installation guidance and OFREP evaluation over stdio. Early. | [unverified] https://openfeature.dev/docs/reference/other-technologies/mcp/ |
| Terraform providers | Unleash has an official provider plus a community one for flag logic; UI toggles drift from Terraform state. | [unverified] https://www.getunleash.io/blog/how-to-automate-feature-flag-configuration-with-terraform |
| LaunchDarkly Slack app | Approvals and toggles in Slack. | [unverified] https://launchdarkly.com/docs/integrations/slack/approvals |
| FlagShark | Appeared in a search for flag scanning tools; not examined. | [unverified] https://github.com/FlagShark/flagshark |
| IDE extensions, flag linters, Flagsmith Terraform provider, Flagsmith Slack integration, Flagsmith LaunchDarkly importer | Not reached within budget. | could not confirm this session |

## 4. Agent skills ecosystem summary

| Vendor | Official skills pack | Install | Breadth |
|---|---|---|---|
| LaunchDarkly | Yes, 44 skills | `npx skills add`, also served over MCP | Flags, release automation, experiments, metrics, observability |
| GrowthBook | Yes, about 28 workflows | Claude Code plugin, `npx skills add` | Flags, experiments, analytics |
| Statsig | Yes, 3 skills | skills CLI | Thin wrapper over MCP |
| PostHog | Skills inside the main repo (stale flag cleanup confirmed) | via registries | At least cleanup |
| Optimizely | Opal agents; one generates a SKILL.md | Opal | [unverified] |
| Harness | An FME skills plugin is mentioned on the MCP tools page | - | Not examined |
| Unleash, DevCycle, ConfigCat, Datadog | MCP servers; no skills pack confirmed | - | - |
| **Flagsmith** | **Could not confirm any official pack** | - | Third-party only |

A Flagsmith skills pack would be new, but a pack of thin wrappers would score low on creativity because it mirrors what four vendors already ship.

## 5. Hackathon projects and community demos

- DevCycle's MCP server started as a hackathon proof of concept covering flag creation, incident investigation and stale flag cleanup. [unverified] https://www.zenml.io/llmops-database/building-a-production-ready-mcp-server-for-ai-agents-to-manage-feature-flags
- Flagsmith's own hackathon prototype: stale flag to GitHub issue with file list (not shipped). [opened] https://www.flagsmith.com/blog/code-references-announcement
- A lablab.ai hackathon entry describes an autonomous rollout and rollback engine using reinforcement learning and multi-agent ensembles. [unverified] https://lablab.ai/ai-hackathons/milan-ai-week-hackathon/hidden-layer/featureflag-autonomous-ai-decison-rollout-system
- An AI Engineer talk on agents and feature flags distinguishes suggest, auto-approve and auto-execute authority levels. [unverified] https://ai.engineer/talks/agents-need-feature-flags
- Flagsmith previously co-hosted a "Hack the Flag" hackathon on HackQuest. [unverified] https://www.hackquest.io/hackathons/HackTheFlag
- LaunchDarkly's 2025 hackathon recap: the URL I fetched returned a docs index, not the post. could not confirm contents.
- I found no Devpost or dev.to project combining an LLM agent with Flagsmith specifically. Absence of search hits is weak evidence; Devpost galleries were not searched directly.

## 6. Adjacent patterns that could be transplanted

| Pattern | Where it exists | Transplant to Flagsmith |
|---|---|---|
| Incident agent recommends a flag as the containment lever | AWS DevOps Agent with LaunchDarkly, recommend-only. [opened] https://launchdarkly.com/blog/feature-flags-aws-devops-agent/ | Flagsmith has no equivalent. Join audit log + health events + alert window; propose a kill via change request. |
| Flag-change-to-error correlation | FeatBit describes an agent pulling telemetry and flag change history to pick the flag to roll back; a OneUptime guide describes per-cohort error comparison; Resolve AI cites a rollout-correlated memory spike. [unverified] https://featbit.co/ai-rollback-strategy , https://oneuptime.com/blog/post/2026-01-30-flag-error-rate-tracking/markdown , https://resolve.ai/prompt-library/Averted-a-Production-Incident-by-investigating-a-Memory-Spike | Same. |
| Threshold-driven flag automation, with a warning against disabling every recently changed flag | Unleash blog. [unverified] https://www.getunleash.io/blog/what-are-autonomous-feature-flags | Design caution: rank suspects, do not mass-disable. |
| Wrong-flag risk | A Rootly post reports an AI agent flipping the wrong flag in the wrong system during staging validation. [unverified] https://rootly.com/blog/stop-trying-to-review-ais-code-faster-bet-on-rollbacks-instead | Supports human approval and explicit environment confirmation. |
| Progressive delivery controllers with automated metric analysis | Argo Rollouts analysis templates, Flagger. [not checked] | Step, measure, promote or abort, applied to a flag percentage rather than a deployment. |
| Removal-readiness classification (safe / caution / blocked) | LaunchDarkly `get-removal-readiness`. [opened] | Reuse the three-state verdict for other decisions: approve a change request, ship a winner, promote to production. |
| Risk rating of a change | LaunchDarkly `should-auto-approve` rates PR review risk. [opened] | Rate the risk of a *flag change request*, which nobody was found doing. |

## 7. Coverage matrix

W = well served, P = partly served, U = essentially unserved (industry-wide). "Flagsmith today" reflects what I could confirm.

| # | Workflow | Industry | Who covers it | Flagsmith today |
|---|---|---|---|---|
| 1 | Create flag from a request | W | All MCP servers; LD `flag-create`; GrowthBook `flag-create` | Primitive only (`create_feature`). No ticket-to-flag workflow. |
| 2 | Wrap code in a flag | W | LD Release Autopilot classifier + auto-flagging, `should-flag-change`; Datadog create-and-implement; AWS DevOps Agent release review | Only via a general coding agent plus MCP. No PR bot. |
| 3 | Rollout planning and progressive ramp | P-W | LD release plans, `flag-release`; GrowthBook `flag-ramp`; Unleash release templates | Release pipeline and versioning tools (pipelines Enterprise). No planner. |
| 4 | Guardrail monitoring and auto-rollback | W (paid tiers) | LD guarded rollouts; GrowthBook `flag-monitoring`; Argo/Flagger at infra level [not checked] | `get_feature_health_events` is read-only. No guarded rollout confirmed. |
| 5 | Incident triage via flag changes | P | AWS DevOps Agent + LD (recommend-only); LD observability skills; Unleash `audit` | None. No audit tool in MCP. |
| 6 | Explain a user's flag state | P | Unleash `evaluate`; DevCycle self-targeting; LD `/flag` lookups | No identity tools in MCP. |
| 7 | Stale flag detection | W | LD discovery + readiness; PostHog; Statsig; GrowthBook; ConfigCat and Optimizely [unverified] | Stale tag, change-based, paid plans; code references; lifecycle counts. |
| 8 | Dead-code removal PR | W | LD Vega; PostHog skill; GrowthBook; Unleash; DevCycle prompt; Piranha | Not shipped. Internal prototype opens an issue only. |
| 9 | Archive flag | W | LD auto-archival; GrowthBook; Unleash; Harness | No archive or delete-feature tool listed in MCP. |
| 10 | Experiment design | P | GrowthBook brainstorm + design; LD guide + hypothesis builder (draft); PostHog sample-size estimate | Beta `create_experiment` / `create_metric`. No design help. |
| 11 | Experiment monitoring / health | P | GrowthBook `experiment-analyze` (SRM); LD guarded rollouts (SRM); Harness experiment alerting | `get_experiment_exposures` raw. No health checks. |
| 12 | Experiment readout | P | GrowthBook analyze + learnings; Harness AI Summarize [unverified]; Opal (limited) [unverified] | `get_experiment_results` raw. No interpretation. |
| 13 | Ship winner | P-W | PostHog; GrowthBook `experiment-stop`; LD AWS orchestration skill | None. |
| 14 | Environment sync / drift | U-P | LD `flag-drift` covers code default vs dashboard only; OpenFeature manifest compare [unverified]; Terraform | Named as a prompt idea in the launch blog. No workflow. |
| 15 | Migration between vendors | U | OpenFeature as an abstraction; no agent found | could not confirm an importer this session. |
| 16 | Governance / audit / ownership | P | LD approvals skill + Slack app; `should-auto-approve`; Unleash `audit`; DevCycle audit tool; Opal governance report [unverified] | Change requests create/list (Enterprise). No approve tool, no audit tool, no reviewer. |
| 17 | Testing flag combinations | U | Nothing found. DevCycle self-targeting and Datadog implementation check are adjacent | None. |

## 8. White-space areas, ranked

Ranking weighs: gap for Flagsmith users, evidence of demand (a vendor ships or sells it elsewhere), fit to the judging criteria, and how few of 5,800 registrants are likely to pick it.

**1. Change-request reviewer: a risk brief before a human approves a flag change.**
Nobody was found analysing the blast radius of a flag *change* (identities and segments affected, evaluation volume, code paths from code references, experiments in flight, conflicting overrides, time of day). LaunchDarkly rates PR risk and automates approval mechanics, not this. Flagsmith's MCP creates and lists change requests but cannot approve them, so the human-approval step is structural, not bolted on. Caveat: change requests are Enterprise-only, so a demo needs a plan that includes them or a self-built approval step in Slack or GitHub.

**2. Experiment auditor and readout for Flagsmith's Beta experiments, with "ship winner" as the last step rather than the whole idea.**
Flagsmith exposes raw exposures and results and nothing that checks sample ratio mismatch, underpowered tests, early stopping or guardrail regressions, or writes a decision memo. GrowthBook has this; LaunchDarkly's skills stop at setup. It fits the hackathon's experimentation theme and turns starter idea 4 into an agent whose value is sometimes refusing to ship. Caveat: Beta tools return null until computed; needs seeded data.

**3. Incident triage with flags as the remediation lever ("what changed, and which flag do we turn off?").**
Exists only for LaunchDarkly via AWS DevOps Agent, recommend-only and with the correlation step unexplained. For Flagsmith nothing exists and the MCP lacks audit tools, so an entry must add them through the Admin API. Strong time-saved story. Caveat: needs a telemetry source and a convincing simulated incident; heed the mass-disable and wrong-flag cautions in section 6.

**4. Guarded rollout for open-source Flagsmith: ramp, watch metrics, propose rollback.**
LaunchDarkly gates this behind select plans and GrowthBook ships it; I confirmed no Flagsmith equivalent, only read-only health events. This is a familiar idea taken somewhere new rather than a new idea, and some entrants will attempt it. Caveat: statistical credibility is the hard part; a threshold check will look thin beside sequential testing.

**5. Environment drift and promotion: explain why staging and production differ, then raise the change to align them.**
No vendor skill was found for cross-environment drift. Flagsmith's own launch blog lists comparing a flag across environments as a use case, which suggests demand, and list tools make it buildable with core (non-Enterprise) tools. Caveat: much drift is intentional; the agent needs a way to learn that, or it becomes noise.

**6. Evaluation-aware removal readiness and ownership routing (the step before a cleanup PR).**
Flagsmith's Stale tag only measures time since last change, needs a paid plan and versioning, and says nothing about whether the flag is still evaluated. Combining `get_feature_evaluation_data`, code references and lifecycle counts into a safe / caution / blocked verdict with an owner attached is new for Flagsmith. Caveat: it sits next to the most crowded starter idea, so judges may read it as "another cleanup tool" unless the verdict and routing are the focus.

**7. Historical "what did this user see, and why" for support teams.**
Starter idea 5 covers the present tense. Reconstructing a past evaluation from flag versions, segment membership and audit history was not found anywhere. Caveat: the MCP has no identity or audit tools, so this is mostly Admin API work, and whether Flagsmith retains enough history to reconstruct past trait values is unconfirmed.

### Areas that look empty mainly because demand is weak or the fit is poor

- **Testing flag combinations (matrix 17).** Genuinely unserved, but teams rarely invest here, a credible demo needs a real test suite, and combinatorial explosion makes the output hard to trust. High creativity, low "a team would use it".
- **Vendor migration agent (matrix 15).** Commercially interesting to Flagsmith, but it is a one-off task, needs a second vendor account to demo, and does not match "works with Flagsmith on a team's behalf" day to day.
- **Terraform / GitOps drift bots.** Teams that manage flags in Terraform already get plan and apply; flags-as-code is a minority practice.
- **Another MCP wrapper, IDE extension or skills pack of thin CRUD wrappers.** Empty for Flagsmith specifically, but it duplicates what four vendors ship and carries no workflow insight.
- **Fully autonomous flag changes with no approval.** Empty on purpose: every vendor examined keeps a person in the loop for production, and the judging criteria reward approval.

## 9. Starter ideas, most to least crowded

1. **Agent that opens PRs to remove stale flags** - most crowded. LaunchDarkly Vega (GA, daily automation), LaunchDarkly cleanup skill, PostHog skill, GrowthBook `flag-cleanup`, Unleash and DevCycle cleanup prompts, Piranha. Flagsmith has publicly described this as its own likely next step and already prototyped the issue-opening version.
2. **PR reviewer that wraps risky code in flags** - LaunchDarkly Release Autopilot does exactly this (classifier plus auto-flagging with sign-off), launched this month; also `should-flag-change` and AWS DevOps Agent release review.
3. **Feature request to flagged rollout** - every MCP server creates flags; LaunchDarkly `flag-and-release-change` and release plans and GrowthBook `flag-ramp` cover the rollout half. Slightly less crowded if it starts from a ticket rather than a PR, which I did not find.
4. **Roll out the winning variant after approval** - PostHog and GrowthBook do it; LaunchDarkly has an orchestration skill. Nothing for Flagsmith, whose experiments are Beta. Room exists if the entry is about validity, not the final toggle.
5. **Bot that explains which flags a user sees** - least crowded by vendors. Unleash `evaluate` and LaunchDarkly lookups are primitives; no dedicated explainer was found, and Flagsmith's MCP has no identity tools. Expect many hackathon entries anyway because it is the easiest of the five to build.

## 10. Practical notes for building on Flagsmith

- Confirm the live tool list with the MCP `tools/list` call; the docs say available tools depend on the deployment and plan.
- Plan gates: change requests, release pipelines and roles tools are Enterprise; stale detection is Scale-up or Enterprise and needs feature versioning.
- Expect to call the Admin API directly for identities, audit logs, approving change requests and archiving or deleting features.
- Code references exist only if the GitHub Actions scanner is installed in the demo repo.
- PostHog's cleanup skill (section 2.5) is a good model for exclusions and for treating flag names and tool output as data rather than instructions.

## 11. What I could not confirm

- The Toggle Wars page, its resources, any official Flagsmith skills repo, and any Flagsmith coding-agent setup prompt.
- Eppo agent features; PostHog AI (Max) flag features; Statsig MCP tool list; Harness Release Agent details.
- Optimizely Opal, ConfigCat, OpenFeature CLI and MCP, FeatBit, Unleash blog claims: search snippets only.
- Argo Rollouts and Flagger specifics: background knowledge, not re-checked.
- IDE extensions, flag linters, Flagsmith's Terraform provider, Slack integration and LaunchDarkly importer.
- Independent user reception of any vendor's agent features. Everything found was vendor-authored.
- Fetch failures: an AWS blog post on the DevOps Agent integration (page body not returned), LaunchDarkly's 2025 hackathon recap (returned a docs index), `docs.flagsmith.com/llms.txt` (404).
