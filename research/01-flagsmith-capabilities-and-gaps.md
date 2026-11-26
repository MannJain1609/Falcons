# 01 - Flagsmith itself: what an agent can use, and what Flagsmith users find painful

Research date: 2026-11-25. Scope: Flagsmith only (competitors are covered in the other files in this folder).

## How to read this file

- Every claim carries the URL it came from. I opened each URL unless the claim is marked **unverified** (search-result snippet only) or **could not confirm**.
- Pages were read through a fetch tool that returns a model-written summary of the page, so fine detail on docs pages may be slightly off. The one exception is the OpenAPI spec (https://api.flagsmith.com/api/v1/swagger.yaml), which I downloaded and searched directly. Where the spec and a docs page disagree, trust the spec.
- Sources I could not open: G2 and Capterra review pages (HTTP 403), `flagsmith.com/roadmap` (404). Review-site findings are therefore snippet-level only and marked unverified.
- I found no Reddit thread about Flagsmith in two searches. User-voiced evidence is thin overall; see the note at the top of Part B.

---

## Headline findings

1. **The MCP server is real, hosted and broad (54 tools), but it cannot run an experiment's lifecycle.** It can create and read experiments and metrics; it has no tool to start, pause or complete one. The REST API can do all of that. Flagsmith's own agent prompt uses the CLI plus raw API calls for this reason.
2. **"Set up an experiment from a prompt" already ships as an official Flagsmith prompt.** The hackathon page links it. Rebuilding it would duplicate Flagsmith's own work.
3. **"Roll out the winner" is one API call that already exists** (`POST .../experiments/{id}/complete/`), and the results endpoint already returns a `winner` and a `recommendation`. What does not exist is an approval step around it.
4. **Stale-flag cleanup is the most built-out area and also the one with an explicit open last mile.** Flagsmith has stale tagging, lifecycle stages, code references, and an endpoint that creates a GitHub "cleanup issue". Flagsmith's own blog says generating the removal PR is not in production.
5. **Native human approval (change requests) is paid-only and needs more than one seat.** The Free plan has one team member. A hackathon entrant on Free or on open-source self-hosted must build the approval step themselves.
6. **I could not find the "official Flagsmith skills repo".** `github.com/Flagsmith/skills` returns 404 and none of the 90 public repos in the org is a skills repo. There is no existing skill list to duplicate or learn from.

---

# Part A - Capability inventory

## A1. MCP server

Source: https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server

**Install and hosting**
- Hosted for SaaS at `https://mcp.flagsmith.com`; nothing to install.
- Self-hosted Flagsmith: run the server yourself. Source lives in the `mcp/` directory of the main repo (https://github.com/Flagsmith/flagsmith/tree/main/mcp - Python, `make install` / `make serve`).
- Local stdio option: launch with `uvx` from the Flagsmith repo's `mcp` subdirectory, with `TRANSPORT=stdio` and `FLAGSMITH_API_TOKEN`.
- Listed clients: Claude Code, Cursor, Claude Desktop, Codex CLI, Windsurf, Gemini CLI, VS Code, plus any client that speaks remote Streamable HTTP or stdio.

**Auth**
- OAuth for interactive clients (browser login on first connection).
- Organisation API key for CI and headless agents, sent as `Authorization: Api-Key <key>`. The page stresses the `Api-Key` prefix is required.
- Stdio mode uses an API key only.

**Status**
- The page calls it an early release that may be "rough around the edges".
- All experiment and metric tools are marked Beta.
- The older Gram-hosted server (`app.getgram.ai`) is deprecated and was due to shut down on 30 June 2026.
- A separate repo, https://github.com/Flagsmith/flagsmith-mcp (TypeScript, Speakeasy-generated, README says not ready for production, last updated March 2026), appears to be the older generation. Use the docs page above, not that repo.

**Core tools (47)**

| Group | Tools |
|---|---|
| Feature versions and states | `create_environment_feature_version`, `create_environment_feature_version_state`, `get_environment_feature_version_states`, `get_environment_feature_versions`, `publish_environment_feature_version`, `update_environment_feature_version_state`, `update_environment_feature_state`, `update_feature_state` |
| Features | `create_feature`, `get_feature_flag`, `update_feature`, `get_feature_code_references`, `get_feature_evaluation_data`, `get_feature_external_resources`, `get_feature_health_events`, `get_feature_lifecycle_counts` |
| Multivariate options | `create_feature_multivariate_option`, `delete_feature_multivariate_option`, `list_feature_multivariate_options`, `update_feature_multivariate_option` |
| Segments | `create_project_segment`, `create_segment_override`, `delete_feature_segment`, `get_project_segment`, `list_feature_segments`, `list_project_segments`, `update_project_segment` |
| Experiments (Beta) | `create_experiment`, `get_experiment`, `get_experiment_exposures`, `get_experiment_results`, `list_experiments`, `update_experiment` |
| Metrics (Beta) | `create_metric`, `get_metric`, `list_metrics`, `update_metric` |
| Projects and environments | `get_project`, `list_project_features`, `list_project_environments`, `list_environments`, `list_projects_in_organization`, `update_project` |
| Organisation | `list_organizations`, `list_organization_groups`, `list_organization_invites`, `create_organization_invite` |

**Enterprise tools (7)** - appear only with a paid SaaS plan or self-hosted Enterprise:
`add_feature_to_release_pipeline`, `create_environment_feature_change_request`, `get_release_pipeline`, `list_environment_change_requests`, `list_organization_roles`, `list_project_change_requests`, `list_project_release_pipelines`.

**How the tool list is built.** In the OpenAPI spec, exactly 54 operations carry an `mcp` tag, and their `operationId`s match the tool names above one for one (https://api.flagsmith.com/api/v1/swagger.yaml). So the MCP server is a tagged subset of the REST API. Anything not tagged is not an MCP tool.

**What the MCP server cannot do** (endpoints that exist in the spec but have no `mcp` tag):
- Start, pause, complete an experiment, change its rollout, or refresh its results. Flagsmith's own agent prompt confirms the MCP server cannot start experiments (https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent).
- Approve or publish (commit) a change request. It can create and list them only.
- Read the audit log.
- Read or write identities, traits, or identity overrides.
- Delete a feature or delete a segment (`delete_feature_segment` removes a segment override, not the segment).
- Manage tags, webhooks, warehouse connections, environments (create/clone), API keys.
- Create a GitHub cleanup issue, or list project-wide code references (only per-feature read).
- Tool behaviour also depends on whether the environment uses v2 feature versioning: `create_segment_override`, `delete_feature_segment` and `update_feature_state` are for non-v2 environments only.

## A2. CLI

Sources: https://docs.flagsmith.com/integrating-with-flagsmith/CLI and https://github.com/Flagsmith/flagsmith-cli (Go, described as the next-generation CLI; the coding-agent prompt requires v2 or later).

**Install**: Homebrew (`brew install Flagsmith/tap/flagsmith`), install script (`curl -fsSL https://get.flagsmith.com | sh`), npm (`@flagsmith/cli`), Go, Docker, release archives, PowerShell script on Windows. GitHub Action: `Flagsmith/setup-cli`.

**Commands**

| Command | What it does |
|---|---|
| `init` | Log in, pick project and environment, write `flagsmith.json` (no secrets, safe to commit) |
| `login` / `logout`, `auth status`, `auth token` | Browser OAuth (PKCE); print the active Admin API credential for scripts |
| `flag list / get / update / enable / disable / delete` | Per-environment flag state, including segment and identity override targeting; `update` sets value, type, and variant weights; `delete` removes segment or identity overrides |
| `feature list / get / create / update / delete` | Project-level feature definitions; `update` covers description and archive state |
| `feature variant list / add / update / delete` | Multivariate options |
| `segment list / get / create / update / delete` | Segments; `create` takes a rules file |
| `organisation`, `project`, `environment` (`list/get/create/update/delete`, plus `environment clone`) | Admin objects |
| `environment key list / create / delete` | Server-side SDK keys |
| `environment document` | Local-evaluation environment document |
| `evaluate` (alias `eval`) | Flags an SDK would resolve, optionally for `--identity` with traits; `--js` prints frontend hydration state; `<feature> --test` exits non-zero if disabled |
| `config` | Resolved context and where each value came from |
| `api <path>` | Call any Flagsmith endpoint with the CLI's credentials (`--sdk`, `-F`, `-f`) |

**Auth model**
- `FLAGSMITH_API_KEY` (Master/Organisation API key) for management commands.
- `FLAGSMITH_ENVIRONMENT_KEY` is enough for `eval`.
- OIDC trust relationship recommended in CI (GitHub Actions or any OIDC issuer).
- Self-hosted: `--api-url` / `FLAGSMITH_API_URL`; static keys are scoped per host via a suffixed variable name.

**JSON output**: yes. `--json` (or `FLAGSMITH_JSON_OUTPUT`) on commands, plus `--jq <expr>` to filter.

**Gaps**
- No `experiment`, `identity`, `audit`, or `change-request` command group in the README. Experiments are reachable only through `flagsmith api <path>`.
- No `--dry-run` or `--yes` style flags documented.
- Changing flags requires Flagsmith 2.263.0 or newer (matters for old self-hosted instances).
- The repo has no `skills`, `.claude`, or `agents` directory at top level (https://github.com/Flagsmith/flagsmith-cli/tree/main).

## A3. Admin (Management) API

Sources: https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/admin-api , https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/management-api/authentication , and the spec at https://api.flagsmith.com/api/v1/swagger.yaml (Swagger UI: https://api.flagsmith.com/api/v1/docs/). The spec has 342 paths.

**Auth**: `Authorization: Api-Key <token>` with an Organisation API key (created under Organisation > API Access), or `Authorization: Bearer <token>` from an OIDC exchange (`POST /api/v1/auth/oidc/token/`, tokens last one hour by default). A key is either full organisation admin or scoped to chosen RBAC roles; scoped keys and OIDC trust need Scale-Up or Enterprise. Base URL `https://api.flagsmith.com/`.

**Rate limit**: 500 requests per minute by default; self-hosted can change it with `USER_THROTTLE_RATE` (https://docs.flagsmith.com/administration-and-security/governance-and-compliance/system-limits). The docs claim anything doable in the dashboard is doable via the API.

**Operations that matter for an agent** (paths from the spec)

| Need | Endpoint(s) | Notes |
|---|---|---|
| Create / update / delete features | `/api/v1/projects/{project_pk}/features/` and `/{id}/` (GET, PUT, PATCH, DELETE) | List filters include `lifecycle_stage`, `is_archived`, `is_enabled`, `tags`, `owners`, `search`, `segment`, `identity`, `type`, `value_search` |
| Flag state per environment | `/api/v1/environments/{key}/featurestates/{id}/`; versioned: `/api/v1/environments/{pk}/features/{pk}/versions/` and `/{id}/publish/` | A newer `/api/__future__/environments/{key}/features/{id}/` (GET, PUT, PATCH) reads and sets what a flag serves in one call |
| Multivariate options | `/api/v1/projects/{pk}/features/{pk}/mv-options/` | |
| Segments and overrides | `/api/v1/projects/{pk}/segments/` (+ `/{id}/clone/`), `.../create-segment-override/`, `/api/v1/features/feature-segments/` | |
| Identities and identity overrides | `/api/v1/environments/{key}/identities/...featurestates/`, `/edge-identities/...edge-featurestates/`, `/edge-identity-overrides`, traits endpoints | Includes `clone-from-given-identity` |
| Change requests | Create: `/api/v1/environments/{key}/create-change-request/`; list: `.../list-change-requests/`; act: `/api/v1/features/workflows/change-requests/{id}/approve/` and `/commit/`; project-level (segments): `/api/v1/projects/{pk}/change-requests/{id}/approve/` and `/commit/` | Paid plans only (see A5) |
| Scheduling | A `live_from` field exists on feature-state, feature-version and change-request schemas | No dedicated scheduling endpoint; you schedule by setting `live_from` |
| Audit log | `/api/v1/audit/`, `/api/v1/projects/{pk}/audit/`, `/api/v1/organisations/{pk}/audit/` | Filters: `environments`, `project`, `search`, `is_system_event`, paging |
| Stale / lifecycle | `lifecycle_stage` filter on the features list; `/api/v1/environments/{pk}/feature-lifecycle-counts/`; `/api/v1/admin/dashboard/stale-flags/`; `stale_flags_limit_days` on projects | Lifecycle stages in the spec: `new`, `live`, `stale`, `permanent`, `needs_monitoring`, `to_remove` |
| Code references | `/api/v1/projects/{pk}/code-references/` (upload), `/api/v1/projects/{pk}/features/{pk}/code-references/` (read) | |
| GitHub | `/api/v1/organisations/{pk}/github/create-cleanup-issue/`, `/github/issues/`, `/github/pulls/`, `/github/repositories/`, `/github/repo-contributors/`; `feature-external-resources` links a flag to a PR or issue | A `/api/v1/gitlab-webhook/{uuid}/` path also exists |
| Feature health | `/api/v1/projects/{pk}/feature-health/events/` (+ `/{id}/dismiss/`), `/providers/`, inbound webhook `/api/v1/feature-health/{path}` | |
| Usage analytics | `/api/v1/projects/{pk}/features/{id}/evaluation-data/` (per-feature evaluations over N days); `/api/v1/organisations/{pk}/usage-data/` | |
| Experiments | `/api/v1/environments/{key}/experiments/` (+ `/{id}/`), and on an experiment: `/start/`, `/pause/`, `/complete/`, `/rollout/`, `/results/`, `/results/refresh/`, `/exposures/`, `/exposures/refresh/` | Statuses: `created`, `running`, `paused`, `completed` |
| Metrics | `/api/v1/environments/{key}/experiment-metrics/` | |
| Warehouse | `/api/v1/environments/{key}/warehouse-connections/` (+ `test-warehouse-connection`, `events`) | Docs only describe enabling via UI |
| Webhooks | `/api/v1/environments/{key}/webhooks/`, `/api/v1/organisations/{pk}/webhooks/`, `/api/v1/webhooks/test/` | |
| Release pipelines | `/api/v1/projects/{pk}/release-pipelines/` (+ `add-feature`, `remove-feature`, `publish-pipeline`, `clone`) | Paid |
| Import / export | `/api/v1/features/create-feature-export/`, `/feature-import/{environment_id}`, `/api/v1/projects/{pk}/imports/launch-darkly/` | A LaunchDarkly importer already exists |
| Tags | `/api/v1/projects/{pk}/tags/` | |

**Two endpoints worth knowing before designing an experiment agent**
- `POST .../experiments/{id}/complete/` completes an experiment and sets what the flag serves afterwards: control, one variant, or disabled. The body is a `rollout_decision` plus an optional `rollout_variant`.
- `GET .../experiments/{id}/results/` returns a statistics object with `winner`, `recommendation`, `chance_to_win`, `lift`, `p_value`, `significant`, `sample_size_warning`, and per-variant `evaluations`, `conversions`, `conversion_rate`. Results refresh is limited to once every 5 minutes (https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent).

**What has no API that I could find**
- No "explain why this identity gets this value" endpoint. The API and CLI return the resolved flags, not the reason (which segment or override matched).
- No dedicated diff endpoint between two environments (see issue #542 in Part B).
- No endpoint that removes a flag from code or opens a PR.
- Could not confirm from the spec alone: request bodies for `create-cleanup-issue` and `stale-flags` (the spec lists them with no body or response schema), and whether these two work on the Free plan.

**Reliability caveat for anyone generating a client from the spec**: an open issue reports the OpenAPI schema does not match live responses and breaks strict output validation (https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+is%3Aopen+sort%3Areactions-%2B1-desc - issue #7679, opened June 2026).

## A4. Features Flagsmith already ships that overlap the starter ideas

| Feature | What it does today | What it does not do | Source |
|---|---|---|---|
| **Experiment setup by coding agent** | An official prompt, run in Claude Code or similar, takes the user from idea to running A/B test: installs the CLI, creates the multivariate flag and variants, metric, and experiment, shows planned code changes and waits for approval, instruments the SDK, starts the experiment, optionally simulates traffic, reads results | Stops at reading results; does not complete the experiment or roll out the winner. Uses CLI + `flagsmith api`, not MCP | https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent |
| **Experimentation (Beta)** | Multivariate flag + warehouse events + built-in Bayesian engine (lift, credible intervals, win probability). Docs list "roll out the winner" as a manual step after analysis | No automatic ship-the-winner. One active experiment per feature. Flag is locked while an experiment runs | https://docs.flagsmith.com/experimentation , https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server |
| **Stale flag detection** | Tags a feature `Stale` when nothing has changed on it in any environment for longer than the project threshold (default 30 days). Permanent tags exclude a flag | Staleness is "not edited", not "not evaluated" and not "not in code". Tagging only: no PR, no deletion, no notification described | https://docs.flagsmith.com/managing-flags/stale-flags |
| **Feature lifecycle stages** | The API classifies features as `new`, `live`, `stale`, `permanent`, `needs_monitoring`, `to_remove`, with counts per environment and a list filter | Not documented in the docs pages I opened; classification rules could not be confirmed | https://api.flagsmith.com/api/v1/swagger.yaml |
| **Code references** | A GitHub Actions workflow (`Flagsmith/ci`) scans the repo for the project's flag names on push to the default branch and uploads file paths and line numbers. UI shows a per-flag reference count and a Usage tab grouped by repo | GitHub only (other VCS "coming soon"). Finds references by name; does not remove them | https://docs.flagsmith.com/managing-flags/code-references |
| **GitHub cleanup issue** | Flagsmith can create a GitHub issue for cleaning up a flag; an endpoint `github/create-cleanup-issue` exists, and an open issue mentions the issue body carrying a "Cleanup prompt" | Requires an org-wide write-access GitHub token, which a Flagsmith engineer calls "a heavy secret for a one-click outcome"; the proposal is to replace it with a pre-filled GitHub new-issue link. Produces an issue, not a PR | https://github.com/Flagsmith/flagsmith/issues/8071 , https://github.com/Flagsmith/flagsmith/issues/8865 |
| **Automated cleanup PR** | Not shipped. Flagsmith's blog describes a hackathon prototype that classifies flags and opens a GitHub issue listing files, says it is not in production, and floats LLM-generated removal PRs as a possible later step | Everything | https://www.flagsmith.com/blog/code-references-announcement |
| **GitHub integration** | GitHub App links a flag to issues and PRs, and posts a comment on the linked issue or PR whenever the flag changes | One-way (Flagsmith to GitHub). Does not review PR code or suggest flags. GitHub events do not update flags or tags (planned) | https://flagsmith.com/blog/how-to-guide-flagsmith-github-integration |
| **Change requests** | Four-eyes workflow per environment: create, approve (configurable count), publish. Covers environment defaults and segment overrides; separate project-level change requests for segment edits. API enforces it (direct writes return 409 `change_requests_enabled`) | Identity overrides bypass it. Segment creation is not gated. No reject flow (closing means deleting). Email-only notifications | https://docs.flagsmith.com/administration-and-security/governance-and-compliance/change-requests |
| **Scheduled flags** | Queue a flag change for a future time, standalone or through a change request | | https://docs.flagsmith.com/managing-flags/scheduled-flags |
| **Feature health** | Takes alerts from Grafana / Prometheus Alertmanager or a generic webhook and marks a feature (optionally an environment) unhealthy. Release pipelines can abort on unhealthy | Does not disable the flag by itself. Page still invites users to "join the Beta" | https://docs.flagsmith.com/advanced-use/feature-health |
| **Release pipelines** | Staged rollout pipelines; a feature can be added to a pipeline via API or MCP | Paid only | https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server |
| **Audit log** | API endpoints at org, project and global level | No MCP tool. Diff views are incomplete (see Part B) | https://api.flagsmith.com/api/v1/swagger.yaml |
| **"Which flags does this user see"** | `flagsmith evaluate --identity <id>` prints what an SDK would resolve for that identity | Gives the result, not the reason | https://docs.flagsmith.com/integrating-with-flagsmith/CLI |
| **Existing AI features** | MCP server, the coding-agent prompts (experiment setup, and a "run locally with a coding agent" prompt linked from the same page), and `Flagsmith/AGENTS.md` (internal coding rules for LLM agents, not a product feature) | No in-product AI assistant found | https://github.com/Flagsmith/AGENTS.md |

**The "official Flagsmith skills repo"**: could not find it.
- The hackathon page says winning Track 04 skills get merged into the official Flagsmith skills repo but does not link one (https://www.wemakedevs.org/hackathons/flagsmith). The Resources tab links only the Agent Skills spec (https://agentskills.io/specification), the CLI docs, the experimentation docs, a demo app (https://github.com/Flagsmith/experimentation-demo-app) and guides (https://www.wemakedevs.org/hackathons/flagsmith/resources).
- `https://github.com/Flagsmith/skills` returns 404. An org repo search for "skill" returns zero results (https://github.com/orgs/Flagsmith/repositories?q=skill). I listed all 90 public repos (https://github.com/orgs/Flagsmith/repositories?type=all&sort=updated , pages 1 to 3): none is a skills repo.
- Likely reading: the repo is private or not created yet. Treat "what skills already exist" as **none public**.
- Third-party Flagsmith skills exist on aggregator sites (membranedev on skills.sh, testland on Tessl, a claudskills.com listing) - **unverified**, search snippets only, none official.

## A5. Plan gating

Sources: https://www.flagsmith.com/pricing plus the per-feature docs pages cited in each row. The pricing page's feature matrix was only partly readable through the fetch tool, so rows citing docs pages are firmer than rows citing pricing.

**Flagsmith Cloud plans** (pricing page)

| | Free | Start-Up | Scale-Up | Enterprise |
|---|---|---|---|---|
| Price | $0 | $40/mo annual, $45 monthly | $250/mo annual, $300 monthly | Contact sales |
| Requests / month | 50,000 | 1,000,000 | 5,000,000+ | 5,000,000+ |
| Users in experiments | 100,000 | 500,000 | 2,000,000+ | 5,000,000+ |
| Team members | 1 | 3 | 5 included, up to 20 | 20+ |
| Projects | 1 | Unlimited | Unlimited | Unlimited |
| Flags, environments, identities, segments | Unlimited | Unlimited | Unlimited | Unlimited |

**Feature by feature**

| Capability | Free Cloud | Paid Cloud | Open-source self-hosted | Source |
|---|---|---|---|---|
| Flags, segments, identities, multivariate, API access | Yes | Yes | Yes | https://www.flagsmith.com/pricing |
| MCP core tools (47) | Yes, nothing indicates a plan limit | Yes | Yes, run it yourself | https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server |
| MCP enterprise tools (change requests, release pipelines, roles) | No | Yes (page says paid SaaS plan) | No (Enterprise only) | same |
| CLI | Yes | Yes | Yes (flag writes need 2.263.0+) | https://github.com/Flagsmith/flagsmith-cli |
| Experimentation (Beta) | Appears yes: Free has an experiment-users quota. Could not confirm from docs that Free can enable the managed warehouse | Yes; bring-your-own warehouse needs Scale-Up+ | Yes, no edition restriction. Set `EXPERIMENTATION_ENABLED=true`; can store events in the Flagsmith Postgres database for evaluation use | https://www.flagsmith.com/pricing , https://docs.flagsmith.com/experimentation/connect-a-warehouse , https://docs.flagsmith.com/experimentation/self-hosting |
| Change requests / approvals | No | Scale-Up and Enterprise only | No. Listed as an addition in the private-cloud / Enterprise images | https://docs.flagsmith.com/administration-and-security/governance-and-compliance/change-requests , https://docs.flagsmith.com/deployment-self-hosting/enterprise-edition |
| Scheduled flags | No | Docs: Scale-Up and Enterprise. Pricing page lists it under Start-Up. **The two sources conflict** | No (Enterprise images) | https://docs.flagsmith.com/managing-flags/scheduled-flags , https://www.flagsmith.com/pricing |
| Stale flag detection | No | Scale-Up and Enterprise; also needs feature versioning on at least one environment | Could not confirm | https://docs.flagsmith.com/managing-flags/stale-flags |
| Code references | Yes per the announcement ("available for all Flagsmith customers") | Yes | Announcement says it depends on setup | https://www.flagsmith.com/blog/code-references-announcement |
| RBAC, audit logs | Listed as Scale-Up governance features | Scale-Up+ | Could not confirm | https://www.flagsmith.com/pricing |
| RBAC-scoped API keys, OIDC trust | No. A Free-plan key is full organisation admin | Scale-Up+ | Could not confirm | https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/management-api/authentication |
| Release pipelines | No | Paid | No (Enterprise) | https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server |
| Feature health | Not stated | Not stated | Not stated | https://docs.flagsmith.com/advanced-use/feature-health |
| GitHub integration, webhooks | Not stated on the pages I opened | | | |

**What this means for a hackathon build**
- On Free Cloud or open-source self-hosted you get: flags, segments, identities, multivariate, experiments, metrics, code references, evaluation data, 47 MCP tools, the full CLI, and most of the REST API.
- You do **not** get native change requests, and Free has a single seat, so "a human approves changes" cannot lean on Flagsmith's own approval workflow. The approval gate has to live in your tool (a PR, a chat message, a terminal prompt).
- You probably do not get the `Stale` tag on Free. A cleanup agent on Free has to decide staleness itself, for example from evaluation data plus code references. Whether the `lifecycle_stage` filter returns useful values on Free: could not confirm; test it on day one.
- The Free-plan API key is full organisation admin. That is a real safety point for the "where does the agent stop" story.
- Free allows one project and 50,000 requests a month; simulated experiment traffic counts against that.
- Self-hosted SDKs send events to Flagsmith Cloud by default and must be pointed at the local API for experiments to record.

---

# Part B - What Flagsmith users find painful or missing

**Read this first: the evidence is thinner than the task hoped.**
- Flagsmith's GitHub issues carry very few reactions. The most-reacted open issues show single-digit thumbs-up counts, and many of the best-known requests were opened by Flagsmith staff, not customers.
- G2 and Capterra blocked the fetch tool. I found no Reddit thread. Hacker News has a handful of comments.
- So the ranking below leans on (a) open issues that have stayed open for years, (b) what Flagsmith's own docs describe as manual steps, and (c) what Flagsmith's engineers say is unfinished. That is good evidence of what is manual, and weaker evidence of how much customers mind.

## Ranked pain points

### 1. Removing a finished flag is manual from start to finish (strong, mostly vendor-voiced)
- Flagsmith's documented cleanup workflow is four manual steps: filter by the `Stale` tag, open each flag and read its code references, remove the flag from code, delete it in Flagsmith (https://docs.flagsmith.com/managing-flags/stale-flags).
- The code-references announcement describes teams losing track of which flags are still evaluated and being unable to size a removal, and says the PR-generating step is not in production (https://www.flagsmith.com/blog/code-references-announcement).
- The original stale-flags request stayed open from July 2021 to April 2024, carried a `priority-customer` label, and shipped as tagging only. Evaluation data, code usage, notifications and auto-cleanup were never part of it (https://github.com/Flagsmith/flagsmith/issues/184).
- The current cleanup-issue feature needs a broad GitHub token, which Flagsmith's own engineer wants to remove (https://github.com/Flagsmith/flagsmith/issues/8071).
- A Flagsmith staff member on Hacker News named flag creep as a common problem when flags are not deprecated (item 30116692 via https://hn.algolia.com/api/v1/search?query=flagsmith&tags=comment&hitsPerPage=40).
- Gap an agent could fill: decide staleness from real signals (evaluations, references, age), write the removal PR, and delete the flag only after the PR merges. Flagsmith is clearly heading here itself, so expect overlap within months.

### 2. Keeping environments in sync is done by hand (moderate to strong, user-voiced, long open)
- "Compare environments: apply features from one environment to another" has been open since December 2021 with 11 comments. A user says it would save a lot of manual time and remove a source of error in launch workflows. It must cover value, multivariate config and segment overrides (https://github.com/Flagsmith/flagsmith/issues/542).
- Related open requests: sync segment overrides across all environments (#1472, open since 2022), compare features across projects (#3751) - both in https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+is%3Aopen+sort%3Areactions-%2B1-desc .
- A "pure GitOps workflow" request sits in Discussions (https://github.com/Flagsmith/flagsmith/discussions?discussions_q=sort%3Atop).
- Note: in November 2026 a hackathon participant posted a mockup and demo on #542, so at least one other entrant is already working this angle.
- Gap an agent could fill: diff staging against production, explain the drift in plain language, and promote selected flags after approval. No diff endpoint exists; the agent would compute it from per-environment reads.

### 3. It is hard to see what actually changed (moderate)
- "Show before and after flag state changes" in integrations has been open since January 2022 and is among the most thumbs-upped open issues (#687).
- "Show segment rule changes (diff) in audit log detail view" was opened February 2026 (#6726).
- Change requests not showing before/after for multivariate values drew 15 comments before it was fixed (#2819, closed).
- "Better Webhook support" has 5 upvotes in Discussions.
- Sources: https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+is%3Aopen+sort%3Areactions-%2B1-desc , https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+sort%3Acomments-desc , https://github.com/Flagsmith/flagsmith/discussions?discussions_q=sort%3Atop
- Gap an agent could fill: a readable change summary ("what changed in production this week, and who is affected") built from the audit log and flag versions. Caveat: audit logs are a Scale-Up feature per the pricing page.

### 4. Working out why a given user gets a given flag value (moderate)
- "Implement a streaming Identity Debugger" is open since February 2024 with 14 comments (https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+sort%3Acomments-desc).
- An open bug with 16 comments: percentage-split segments evaluate differently between the Core API and local evaluation (#2186, same list).
- "View all users in a segment" is a Discussions request (https://github.com/Flagsmith/flagsmith/discussions?discussions_q=sort%3Atop).
- A Hacker News commenter found identities confusing during onboarding (item 39937193, same Algolia URL as above).
- TrustRadius lists searching users by traits as a con - **unverified**, search snippet.
- What exists: `flagsmith evaluate --identity` shows the result. What is missing: the reason.

### 5. Guardrails against a bad flag change (moderate)
- "Feature Value Validation Settings" sits at the top of the thumbs-up sort among open issues (#3457, opened February 2024).
- "Dependent flags" epic, open since November 2022 (#1674).
- "Add a kill switch for a flag/environment", open since January 2022 (#651).
- Source: https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+is%3Aopen+sort%3Areactions-%2B1-desc
- Gap an agent could fill: pre-flight checks on a proposed change (is the JSON value valid, does it match the previous shape, is a prerequisite flag on) before a human approves it.

### 6. Experiment setup has many steps and several silent failure modes (moderate, vendor docs only)
- Flagsmith's own page lists the common failures: no exposures because a variation has no key, the user was not identified before the flag request, or events were not flushed; conversions not counted because the event name or identifier does not match; local events going to Cloud (https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent).
- The managed warehouse can sit in a pending state for up to a few hours after the first event (https://docs.flagsmith.com/experimentation/connect-a-warehouse).
- Experimentation is in beta and I found no user complaints about it yet. Setup is already covered by Flagsmith's prompt; diagnosis ("why is my experiment showing zero exposures") and close-out are less covered.

### 7. Automation rough edges (moderate, recent, primary)
- The OpenAPI schema does not match live responses (#7679, June 2026, in the most-reacted open list above).
- The MCP server describes itself as an early release (https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server).
- This is build risk for an entrant more than a product idea: budget time for the API not behaving as documented.

### 8. Integrations and analytics gaps (weak to moderate)
- "JIRA integration" is the top-voted Discussion with 7 upvotes (https://github.com/Flagsmith/flagsmith/discussions?discussions_q=sort%3Atop); a `flagsmith-jira-integration` repo now exists (https://github.com/orgs/Flagsmith/repositories?type=all&sort=updated).
- Code references are GitHub-only (https://docs.flagsmith.com/managing-flags/code-references).
- G2 reviewers reportedly want more built-in analytics, find the GitHub integration limited, and report friction with Vercel-style hosting; a Capterra reviewer reportedly objects to on-premises pricing - all **unverified**, search snippets only.
- Older Hacker News comments describe Flagsmith as less polished than alternatives and criticise Java SDK error reporting (item 37631508, 2023, same Algolia URL).

## Things I looked for and did not find
- Any request in Flagsmith's issues or discussions for "turn a feature request into a flagged rollout" or "review my PR and wrap risky code in a flag". No demand evidence either way from Flagsmith's own channels.
- A public roadmap page with dated items. Docs reportedly point to GitHub for the roadmap (`docs.flagsmith.com/platform/roadmap` - **unverified**, not opened).
- Reddit threads about Flagsmith.

---

# Starter ideas checked against the evidence

| Starter idea | What Flagsmith already has | What is still open | Demand evidence in Flagsmith channels |
|---|---|---|---|
| Set up experiments from a prompt (the track's headline example) | Official coding-agent prompt does this end to end | Close-out, diagnosis, and anything after "read results" | n/a - already shipped |
| Feature request to flagged rollout | `create_feature` (MCP), `feature create` (CLI), release pipelines (paid), Jira and GitHub linking | The end-to-end chain from a ticket to a flag plus code plus rollout plan | None found |
| PR reviewer that wraps risky code in flags | GitHub App links flags to PRs and comments flag state on them | All of the review and wrapping logic | None found |
| Agent that opens PRs to remove stale flags | Stale tag (paid), lifecycle stages, code references, cleanup-issue endpoint with a cleanup prompt | The PR itself, staleness based on real usage, deleting the flag after merge. Flagsmith says it may build this | Strongest of the five, but mostly voiced by Flagsmith itself |
| Roll out the winning variant after approval | `complete` endpoint, `winner` and `recommendation` in results | The approval gate, the decision brief, sample-size guardrails. Not available through MCP. Could not confirm whether completing an experiment passes through change requests | None found (feature is new and in beta) |
| Bot that explains which flags a user sees | `flagsmith evaluate --identity` | The explanation of why | Moderate: Identity Debugger issue open since 2024 with 14 comments |

Not on the organizers' list but supported by the evidence: **environment drift and promotion** (pain point 2) and **pre-flight validation of a proposed change** (pain point 5).

---

# Source list

Opened:
- https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server
- https://docs.flagsmith.com/integrating-with-flagsmith/CLI
- https://docs.flagsmith.com/experimentation
- https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent
- https://docs.flagsmith.com/experimentation/connect-a-warehouse
- https://docs.flagsmith.com/experimentation/self-hosting
- https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/admin-api
- https://docs.flagsmith.com/integrating-with-flagsmith/flagsmith-api-overview/management-api/authentication
- https://docs.flagsmith.com/administration-and-security/governance-and-compliance/system-limits
- https://docs.flagsmith.com/administration-and-security/governance-and-compliance/change-requests
- https://docs.flagsmith.com/managing-flags/scheduled-flags
- https://docs.flagsmith.com/managing-flags/stale-flags
- https://docs.flagsmith.com/managing-flags/code-references
- https://docs.flagsmith.com/advanced-use/feature-health
- https://docs.flagsmith.com/best-practices/flag-lifecycle
- https://docs.flagsmith.com/deployment-self-hosting/enterprise-edition
- https://api.flagsmith.com/api/v1/swagger.yaml (downloaded and searched directly)
- https://www.flagsmith.com/pricing
- https://www.flagsmith.com/blog/code-references-announcement
- https://www.flagsmith.com/blog/2026-lisbon-offsite-and-hackathon (names three themes, not the features; little usable detail)
- https://flagsmith.com/blog/how-to-guide-flagsmith-github-integration
- https://github.com/Flagsmith and https://github.com/orgs/Flagsmith/repositories?type=all&sort=updated (pages 1 to 3)
- https://github.com/Flagsmith/flagsmith-cli and https://github.com/Flagsmith/flagsmith-cli/tree/main
- https://github.com/Flagsmith/flagsmith/tree/main/mcp
- https://github.com/Flagsmith/flagsmith-mcp
- https://github.com/Flagsmith/AGENTS.md
- https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+is%3Aopen+sort%3Areactions-%2B1-desc
- https://github.com/Flagsmith/flagsmith/issues?q=is%3Aissue+sort%3Acomments-desc
- https://github.com/Flagsmith/flagsmith/issues/184 , /542 , /8071 , /8865
- https://github.com/Flagsmith/flagsmith/discussions?discussions_q=sort%3Atop
- https://hn.algolia.com/api/v1/search?query=flagsmith&tags=comment&hitsPerPage=40 (Hacker News comments; individual items at `https://news.ycombinator.com/item?id=<id>` were not opened separately)
- https://www.wemakedevs.org/hackathons/flagsmith and https://www.wemakedevs.org/hackathons/flagsmith/resources

Could not open: https://www.g2.com/products/flagsmith/reviews (403), https://www.capterra.com/p/220220/Flagsmith/reviews/ (403), https://www.flagsmith.com/roadmap (404), https://github.com/Flagsmith/skills (404).
