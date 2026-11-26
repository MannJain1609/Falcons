# S8: plugin, integration and developer-tooling matrix

Round 3, slice S8. Compiled 2026-11-25. Companion to `S8-plugins-integrations.json` (the problem statements).

Scope: everything built on or around the core flag platform except the AI and agent surfaces (MCP servers, agent skills, in-product AI), which slice S7 covers. Where a capability is delivered only through an AI agent (for example LaunchDarkly Vega opening cleanup PRs) the cell says so and leaves the detail to S7.

## How to read the cells

- **yes** - the vendor ships it; the linked source shows it.
- **partial** - ships something narrower; the note in the last column or the row label says what.
- **no** - not present in the vendor's integrations page, docs index or public repo list that I read. This is "not found in the sources read", not proof of absence.
- **?** - not checked.
- **native** - the vendor is itself the analytics or experimentation product, so no integration is needed; not separately verified.
- **n/a** - the capability does not apply to that product's model (for example a file-based tool has no dashboard to scan into).
- Sources are primary: vendor docs, docs indexes (`llms.txt`), marketplace repos and READMEs read through `gh`. Nothing here was tested against a live account.

Columns: FS Flagsmith, LD LaunchDarkly, PH PostHog, GB GrowthBook, ST Statsig, UN Unleash, FL Flipt, FB FeatBit, GO GO Feature Flag, CC ConfigCat, DC DevCycle, RF Reflag, TG Tggl, OF OpenFeature (CLI, flagd, operator).

## 1. Source control and CI

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Code-reference scanner that uploads references to the dashboard (GitHub) | yes [F6] | yes [L3] | no [P3] | yes [G3] | yes [S3] | no [U1] | no [FL1] | no [FB1] | no [GO1] | yes [C1] | yes [D1] | yes [R3] | no [T1] | no | No |
| Code references from GitLab, Bitbucket, CircleCI or any CI | no [F6] | yes [L1] | no | partial [G3] | no | no | no | no | no | yes [C1] | yes [D1] | no [R3] | no | no | **Yes** - docs say GitHub only, others "coming soon" |
| Scanner resolves aliases, wrappers, constants, camelCased keys | no [F32] | yes [L3] | no | ? | ? | no | no | no | no | ? | yes [D2] | ? | no | no | **Yes** - regex on the flag name only |
| PR / MR comment listing flags added or removed by the diff | no [F1] | yes [L2] | no | no | no | no | no | no | no | no | yes [D3] | no | no | no | **Yes** |
| Flag linked to a PR or issue, with a comment when the flag changes | yes [F1] [F2] | yes [L2] | no | no | no | ? | no | no | no | no | no | no | no | no | Partial - the link is made by hand in the flag's Links tab |
| PR / MR state change updates the flag (tags) | partial [F2] | ? | no | no | no | no | no | no | no | no | no | no | no | no | No (GitLab documented; GitHub not documented) |
| Stale-flag removal PR opened for you | no [F21] | yes, via Vega (S7) [L1] | no | no | yes [S3] | no | no | no | no | no | partial [D2] | yes, beta [R3] | no | no | Yes - already-known area; Flagsmith creates a cleanup issue only |
| Evaluate flags inside a CI job to gate steps | yes [F8] [F24] | yes [L10] | no | ? | ? | yes [U3] | yes [FL1] | yes [FB2] | yes [GO1] | yes [C1] | ? | ? | no | no | No |
| Validate flag definitions, or flag keys used in code, in CI | no | ? | no | no | partial [S2] | no | yes [FL1] | no | yes [GO2] | no | no | no | no | yes [O2] | **Yes** |
| Preview / ephemeral environment integration | partial [F8] | yes [L1] | no | no | no | no | partial [FL1] | no | no | no | no | no | no | no | Partial - CLI can clone an environment; nothing automates it per PR |
| Bitbucket or Azure DevOps app / pipe / extension | no [F23] | yes [L1] | no | no | no | no | no | yes [FB4] | no | yes [C1] | no | no | no | no | **Yes** |

Notes: DevCycle's PR insights exist for GitHub and GitLab [D1]. DevCycle's CLI also has `dvc diff` (flag usage diff between two code versions), `dvc usages` and `dvc cleanup` (replace a variable with a static value, JavaScript only) [D2]. Statsig's `github-code-references` action "will generate PRs that replace stale gates"; the repo was last updated 2025-05 [S3].

## 2. IDE and editor

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| VS Code extension: flag list, hover details, find usages | no [F23] | yes [L4] | no | partial [G5] | yes [S2] | no [U1] | no | no | no | yes [C2] | yes [D4] | no | no | no | **Yes** |
| Flag-key autocomplete in the editor | partial [F15] | yes [L4] | no | yes, via generated types [G1] | ? | no | no | no | partial [GO1] | ? | yes, via generated types [D2] | yes, via generated types [R4] | yes, via generated types [T2] | yes, via generated accessors [O1] | **Yes** - only hand-written TypeScript generics |
| Toggle a flag or edit targeting from the editor | no | yes [L4] | no | no | no | no | no | no | no | yes [C2] | ? | no | no | no | **Yes** |
| Create a flag from the editor | no | yes [L4] | no | no | no | no | no | no | no | yes [C2] | ? | partial, Cursor via MCP [R1] | no | no | **Yes** (MCP route is S7's) |
| JetBrains / IntelliJ plugin | no | partial, archived [L12] | no | no | no | no | no | no | no | yes [C4] | no | no | no | no | **Yes** |
| Editor diagnostics on flag strings | no | ? | no | no | yes [S2] | no | no | no | no | ? | ? | no | no | no | **Yes** |

Notes: GrowthBook's VS Code extension repo was last updated 2023-02 [G5]. Unleash, Reflag and Flagsmith reach editors only through MCP servers (S7).

## 3. CLI and local development

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Management CLI (create, list, toggle flags) | yes [F8] | yes [L5] | no | yes [G1] | yes [S5] | no | partial [FL1] | yes [FB2] | partial [GO1] | yes [C3] | yes [D2] | yes [R4] | no [T2] | partial [O1] | No |
| Local dev server or proxy that serves flags with local overrides | no [F8] | yes [L5] | no | no | no | no | yes, local files [FL1] | no | yes, file retriever [GO1] | no | partial, `dvc overrides` [D2] | no | no | ? | **Yes** - `flagsmith proxy` is an open spike |
| In-app dev toolbar or browser extension to override flags | partial [F22] [F17] | yes [L6] | yes [P1] | yes [G2] | partial [S7] | yes [U2] | no | no | no | no | no | yes [R1] | no | no | **Yes** - own toolbar requested in 2024, still open; works today only through the Vercel Flags SDK adapter |
| Shareable URL that forces a flag value | no | partial, labs example [L11] | partial [P1] | ? | ? | no | no | no | no | no | no | no | no | no | **Yes** |
| Offline / local-file evaluation | yes [F16] [F8] | ? | ? | ? | ? | ? | yes [FL1] | ? | yes [GO1] | ? | ? | ? | ? | ? | No |
| Test helpers: mock provider or test data source | partial [F16] | yes [L1] | no [P1] | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | yes [O4] | Partial - offline handler and `defaultFlags` only; a unit-testing docs page is an open request |
| Typed client or types generated from flag definitions | no [F15] | no | no | yes [G1] | ? | no | no | no | partial [GO1] | no | yes [D2] | yes [R4] | yes [T2] | yes [O1] | **Yes** |
| Flag-key ESLint plugin from the vendor | no | no | no | no | no | no | no | no | no | no | no | no | no | no | No vendor ships one; a third-party plugin exists [X1] |

Notes: PostHog's docs say toolbar overrides "affect only your browser, not backend evaluation" [P1]. Flagsmith's CLI has `flagsmith evaluate --js` (writes the state a frontend SDK hydrates from) and `flagsmith environment document` (local-evaluation JSON) [F8].

## 4. Chat and notifications

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Slack notification when a flag changes | yes [F4] | yes [L1] | partial [P2] | yes [G4] | yes [S1] | yes [U1] | no | yes [FB1] | yes [GO1] | yes [C1] | yes [D1] | yes [R1] | ? | no | No |
| Notification shows before and after, and covers identity, segment and project-level events | partial [F36] | ? | ? | ? | ? | ? | no | ? | ? | ? | ? | ? | ? | no | **Yes** - four open issues |
| Microsoft Teams | no [F29] | yes [L1] | no | no | yes [S1] | yes [U1] | no | no | yes [GO1] | no | no | no | no | no | **Yes** - closed as not planned |
| Discord, Google Chat or Mattermost | no [F30] | yes, Mattermost [L1] | no | yes, Discord [G4] | yes, Discord [S1] | no | no | no | yes, Discord [GO1] | no | no | no | no | no | **Yes** |
| Approve or decline a change request from chat | no [F18] | yes [L7] | no | no | ? | partial [U1] | no | no | no | no | no | no | no | no | **Yes** - change requests notify by email only |
| Toggle a flag from chat | no | yes [L1] | no | no | no | no | no | no | no | no | no | no | no | no | **Yes** |
| Stale-flag reminder or digest pushed to chat | no [F21] | ? | no [P6] | no [G9] | ? | partial [U6] | no | no | no | no | no | partial [R1] | no | no | **Yes** |
| Experiment status or result notifications | no | ? | ? | yes [G7] | ? | no | no | no | no | no | no | no | no | no | **Yes** |

Notes: LaunchDarkly's Slack approvals let a reviewer approve and apply, approve only, decline or comment [L7]; the same exists for Teams [L1]. Unleash's Slack app posts change requests but the index does not describe approving in Slack [U1]. PostHog closed its 28-thumbs-up flag-webhook request in August 2026 by pointing to activity-log events that CDP destinations can subscribe to [P2].

## 5. Tickets and planning

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Jira: link a flag to an issue and see its state there | yes, SaaS only [F3] | yes [L8] | no | yes [G4] | yes [S1] | yes [U1] | no [FL2] | no | no | yes [C1] | yes [D1] | no | no | no | Partial - not for self-hosted Flagsmith or Jira on-prem |
| Create a flag from the ticket | no [F3] | yes [L8] | no | ? | ? | yes [U1] | no | no | no | ? | ? | yes, Linear [R2] | no | no | **Yes** |
| Ticket shows rollout status or experiment results | partial [F3] | yes [L8] | no | ? | yes [S1] | ? | no | no | no | ? | ? | partial [R2] | no | no | Partial |
| Toggle the flag from the ticket | no | no [L8] | no | no | no | no | no | no | no | yes [C1] | no | yes, Linear [R2] | no | no | **Yes** |
| Linear | no | no | no | no | no | no | no | no | no | no | no | yes [R2] | no | no | **Yes** |
| Trello, monday.com or Asana | no | yes, Trello [L1] | no | no | no | no | no | no | no | yes, Trello and monday [C1] | no | no | no | no | **Yes** |
| Azure DevOps | no | yes [L1] | no | no | no | no | no | yes [FB4] | no | no | no | no | no | no | **Yes** |
| ServiceNow change approvals | no [F5] | yes [L1] | no | no | no | yes [U1] | no | no | no | no | no | no | no | no | Yes (enterprise checkbox) |
| Cleanup ticket created automatically when a flag is done | partial [F33] | ? | no | no [G9] | ? | no | no [FL3] | no | no | no | no | ? | no | no | **Yes** - Jira automation cannot read the Flagsmith fields |

Notes: Reflag's Linear integration takes `@reflag` mentions to create a flag for an issue, change access and stage, and broadcast changes to the linked issue or project [R2]. LaunchDarkly's Jira app cannot toggle; it links, creates and shows status, with updates delayed "up to 20 minutes" [L8].

## 6. Infrastructure as code and GitOps

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Terraform provider that manages flags | yes [F7] | yes [L9] | partial [P4] | partial, community [G8] | yes [S4] | partial, no flag resource [U4] | no | yes [FB3] | n/a | yes [C1] | yes [D1] | no | no | n/a | No (but see drift problems in the JSON) |
| Pulumi | no [F34] | ? | no [P7] | no [G8] | yes [S4] | no | no | no | n/a | ? | ? | no | no | n/a | Yes (minor) |
| Kubernetes operator or CRDs for flags | no | yes, Crossplane [L1] | no | no | no | no | no | no | partial, ConfigMap [GO1] | no | no | no | no | yes [O3] | Yes (minor) |
| Declarative flag file in Git as the source of truth, with plan / diff | no [F28] | no | no | partial [G6] | no | no | yes [FL1] | no | yes [GO1] | no | no | no | no | yes [O1] [O2] | **Yes** |
| Export / import flags between instances | yes [F35] | ? | no | no [G10] | ? | yes [U1] | yes [FL1] | yes [FB1] | n/a | ? | ? | ? | ? | yes [O1] | No |
| Compare and copy a flag between environments or instances | partial | yes [L13] | no [P8] | ? | ? | partial [U7] | yes, branches [FL1] | yes [FB1] | n/a | ? | ? | ? | ? | partial [O1] | Partial - already-known area; compare exists, apply does not |

Notes: Flagsmith's provider has resources for project, environment, feature, feature_state, mv_feature_option, segment and tag [F7]. Unleash's provider deliberately omits a feature-flag resource; the request has 6 thumbs-up [U4]. `gbsync` covers fact tables, metrics and environments, not flags [G6].

## 7. Observability and incident tools

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Flag-change events or annotations in Datadog, New Relic, Dynatrace, Grafana | yes [F27] [F23] | yes [L1] | ? | yes, Datadog [G4] | yes, Datadog [S1] | yes, Datadog [U1] | ? | yes [FB1] | no | yes, Datadog [C1] | yes, Dynatrace [D1] | yes, Datadog [R1] | ? | n/a | No |
| Sentry change tracking | yes [F11] | yes [L1] | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | n/a | No |
| Flag values attached to errors or RUM sessions | partial [F11] [F15] | yes [L1] | native | ? | ? | ? | ? | ? | yes, OTel exporter [GO1] | ? | yes, Rollbar [D1] | ? | ? | ? | Partial - Sentry evaluation tracking only through the OpenFeature provider |
| Alert or external signal changes a flag (trigger) | partial [F12] | yes [L1] | no [P9] | ? | ? | yes, beta [U1] | no | yes [FB1] | no | no | no | no | no | n/a | **Yes** - feature health marks a flag unhealthy but does not act |
| PagerDuty or incident-tool integration | no | yes [L1] | ? | ? | yes [S1] | no | no | no | no | no | no | no | no | n/a | Yes |
| Developer portal (Backstage and similar) | yes [F10] | yes [L1] | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | n/a | No |

## 8. Analytics and data

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Flag exposure sent to Segment, Amplitude, Mixpanel and similar | yes [F23] | yes [L1] | native | ? | yes [S1] | partial [U1] | ? | ? | yes, exporters [GO1] | yes [C1] | ? | partial [R1] | ? | n/a | No |
| Raw evaluation export to a warehouse, stream or webhook | yes [F26] | yes [L1] | native | native | yes [S1] | ? | ? | partial [FB1] | yes [GO1] | ? | yes, Snowflake [D1] | yes, S3 [R1] | ? | n/a | No |
| Cohort or audience import (Amplitude cohorts, Segment audiences, CSV) | yes [F23] | yes [L1] | native | ? | ? | ? | ? | ? | ? | ? | ? | ? | ? | n/a | No |

## 9. Workflow automation

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Outbound webhook on flag change | yes [F9] [F26] | yes [L1] | partial [P2] | yes [G12] | yes [S1] | yes [U1] | yes [FL1] | yes [FB1] | yes [GO1] | yes [C1] | yes [D1] | no [R1] | yes [T1] | n/a | Partial - payload does not say which action happened [F31] |
| Zapier, Make or Zoho Flow | no [F23] | yes, Zapier [L1] | ? | no [G4] | ? | no | no | no | no | yes [C1] | no [D1] | no | no | n/a | Yes (minor; an n8n node exists) |
| n8n node | yes [F14] | ? | ? | ? | ? | yes [U5] | no | no | no | ? | ? | yes [R5] | no | n/a | No |
| Scheduled flag changes | yes, paid [F19] | yes [L1] | ? | yes [G12] | ? | partial [U1] | no [FL4] | yes [FB1] | yes [GO1] | ? | ? | ? | ? | n/a | Partial - Scale-up and Enterprise only |
| Release pipelines or templates | partial, closed beta [F20] | yes [L1] | no | ? | ? | yes [U1] | no | no | partial [GO1] | no | ? | partial, stages [R2] | no | n/a | Partial |
| Approval workflow for flag changes | yes, paid [F18] | yes [L1] | ? | yes [G12] | ? | yes [U1] | yes, merge proposals [FL1] | ? | n/a | ? | ? | ? | ? | n/a | Partial - Scale-Up and Enterprise only |
| Pre-change validation hook or custom approval service | no | yes [L1] | no | ? | yes [S5] | no | no | no | no | no | no | no | no | n/a | **Yes** |
| Flag templates or defaults applied at creation | no [F31] | yes [L1] | no | ? | ? | ? | no | no | no | no | ? | ? | no | n/a | **Yes** |

## 10. Migration tools

| Capability | FS | LD | PH | GB | ST | UN | FL | FB | GO | CC | DC | RF | TG | OF | Flagsmith gap? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Importer from LaunchDarkly | yes [F13] | n/a | no | ? | yes [S6] | partial, guide [U1] | no | no | no | ? | yes [D5] | yes [R1] | no | no | No |
| Importer from other vendors or a homegrown system | no [F13] | yes [L1] | no | ? | yes, Optimizely [S6] | partial, guide [U1] | no | no | no | ? | ? | no | no | no | **Yes** |
| Tooling to migrate SDK call sites in code | no | yes, labs agent [L14] | no | yes, Claude subagent [G11] | ? | no | no | no | no | no | partial [D5] | no | no | no | **Yes** |
| Parity check after import (same answers before and after) | no [F13] | ? | no | ? | ? | no | no | no | no | ? | ? | ? | no | no | **Yes** - nobody found doing it; Flagsmith's docs say to check the result by hand |

## The largest Flagsmith gaps

Ranked by how many competitors ship the capability and how much first-hand evidence the plugin trackers hold (details and URLs in the JSON).

1. **Local development loop.** No in-app toolbar, no local dev server with overrides, no shareable override link, no test harness. LaunchDarkly, Unleash, GrowthBook, PostHog and Reflag ship a toolbar; Flagsmith's own request is open since June 2024 [F17]. (JSON: S8-08, S8-09, S8-10, S8-32.)
2. **Types and editor.** No generated typed client and no editor extension. GrowthBook, DevCycle, Reflag, Tggl and OpenFeature generate types; LaunchDarkly, ConfigCat, DevCycle and Statsig ship VS Code extensions. (S8-05, S8-06, S8-07.)
3. **Pull-request awareness.** Flagsmith comments only on PRs someone linked by hand, scans by regex, and only on GitHub. LaunchDarkly and DevCycle comment on every PR with the flags its diff touches. (S8-01, S8-02, S8-03.)
4. **Chat as a workflow surface.** Slack is notify-only, without before-and-after, with missing event types; no Teams, Discord or Google Chat; no approvals, no stale reminders. (S8-15 to S8-19.)
5. **Flags as code and moving config around.** Terraform is the only declarative route and users report drift against the dashboard; no manifest with plan and apply; per-flag copy between instances is manual; the only importer is LaunchDarkly's and it has open correctness bugs. (S8-11 to S8-14, S8-26.)

Smaller gaps: ticket automation beyond Jira SaaS (S8-20, S8-21), triggers that act on alerts (S8-24), creation-time policy and typed webhook events (S8-22, S8-23).

## Sources

[F1]: https://docs.flagsmith.com/third-party-integrations/project-management/github
[F2]: https://docs.flagsmith.com/third-party-integrations/project-management/gitlab
[F3]: https://docs.flagsmith.com/third-party-integrations/project-management/jira
[F4]: https://docs.flagsmith.com/third-party-integrations/project-management/slack
[F5]: https://docs.flagsmith.com/third-party-integrations/project-management/servicenow
[F6]: https://docs.flagsmith.com/managing-flags/code-references
[F7]: https://github.com/Flagsmith/terraform-provider-flagsmith
[F8]: https://github.com/Flagsmith/flagsmith-cli
[F9]: https://docs.flagsmith.com/administration-and-security/governance-and-compliance/audit-logs
[F10]: https://docs.flagsmith.com/third-party-integrations/backstage
[F11]: https://docs.flagsmith.com/third-party-integrations/observability-and-monitoring/sentry
[F12]: https://docs.flagsmith.com/managing-flags/feature-health-metrics
[F13]: https://docs.flagsmith.com/administration-and-security/data-management/import-from-launchdarkly
[F14]: https://github.com/Flagsmith/n8n-nodes-flagsmith
[F15]: https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/javascript
[F16]: https://docs.flagsmith.com/integrating-with-flagsmith/sdks/server-side
[F17]: https://github.com/Flagsmith/flagsmith-js-client/issues/233
[F18]: https://docs.flagsmith.com/administration-and-security/governance-and-compliance/change-requests
[F19]: https://docs.flagsmith.com/managing-flags/scheduled-flags
[F20]: https://docs.flagsmith.com/managing-flags/release-pipeline
[F21]: https://docs.flagsmith.com/managing-flags/stale-flags
[F22]: https://github.com/vercel/flags/tree/main/packages
[F23]: https://docs.flagsmith.com/third-party-integrations/
[F24]: https://github.com/Flagsmith/setup-cli
[F25]: https://github.com/Flagsmith/ci
[F26]: https://docs.flagsmith.com/third-party-integrations/webhook
[F27]: https://docs.flagsmith.com/third-party-integrations/observability-and-monitoring/datadog
[F28]: https://github.com/Flagsmith/flagsmith/discussions/3983
[F29]: https://github.com/Flagsmith/flagsmith/issues/1866
[F30]: https://github.com/Flagsmith/flagsmith/discussions/5032
[F31]: https://github.com/Flagsmith/flagsmith/issues/7849
[F32]: https://github.com/Flagsmith/ci/issues/9
[F33]: https://github.com/Flagsmith/flagsmith-jira-integration/issues/37
[F34]: https://github.com/Flagsmith/flagsmith/issues/1664
[F35]: https://docs.flagsmith.com/administration-and-security/data-management/import-and-export
[F36]: https://github.com/Flagsmith/flagsmith/issues/687
[L1]: https://launchdarkly.com/docs/llms.txt
[L2]: https://github.com/launchdarkly/find-code-references-in-pull-request
[L3]: https://github.com/launchdarkly/ld-find-code-refs
[L4]: https://github.com/launchdarkly/ld-vscode
[L5]: https://github.com/launchdarkly/ldcli
[L6]: https://github.com/launchdarkly/launchdarkly-toolbar
[L7]: https://launchdarkly.com/docs/integrations/slack/approvals
[L8]: https://launchdarkly.com/docs/integrations/jira
[L9]: https://github.com/launchdarkly/terraform-provider-launchdarkly
[L10]: https://github.com/launchdarkly/gha-flags
[L11]: https://github.com/launchdarkly-labs/example-launchdarkly-toolbar-url-overrides
[L12]: https://github.com/launchdarkly/ld-intellij
[L13]: https://github.com/launchdarkly-labs/sync-ld-flags
[L14]: https://github.com/launchdarkly-labs/statsig-to-ld-agent
[P1]: https://posthog.com/docs/feature-flags/testing
[P2]: https://github.com/PostHog/posthog/issues/17361
[P3]: https://github.com/PostHog/posthog/issues/13845
[P4]: https://github.com/PostHog/terraform-provider-posthog
[P6]: https://github.com/PostHog/posthog/issues/32163
[P7]: https://github.com/PostHog/posthog/issues/28484
[P8]: https://github.com/PostHog/posthog/issues/34877
[P9]: https://github.com/PostHog/posthog/issues/22883
[G1]: https://docs.growthbook.io/tools/cli
[G2]: https://github.com/growthbook/devtools
[G3]: https://github.com/growthbook/coderefs-action
[G4]: https://docs.growthbook.io/integrations
[G5]: https://github.com/growthbook/growthbook-vsce
[G6]: https://github.com/growthbook/gbsync
[G7]: https://github.com/growthbook/growthbook/discussions/7085
[G8]: https://github.com/growthbook/growthbook/issues/3326
[G9]: https://github.com/growthbook/growthbook/issues/2051
[G10]: https://github.com/growthbook/growthbook/issues/443
[G11]: https://github.com/growthbook/claude-statsig-to-growthbook-sdk-migrator
[G12]: https://docs.growthbook.io/llms.txt
[S1]: https://docs.statsig.com/integrations/introduction
[S2]: https://github.com/statsig-io/statsig-code
[S3]: https://github.com/statsig-io/github-code-references
[S4]: https://github.com/statsig-io/terraform-provider-statsig
[S5]: https://docs.statsig.com/llms.txt
[S6]: https://github.com/statsig-io/migrations
[S7]: https://github.com/statsig-io/statsig-sdk-debugger-chrome-extension
[U1]: https://docs.getunleash.io/llms.txt
[U2]: https://github.com/Unleash/toolbar
[U3]: https://github.com/Unleash/unleash-action
[U4]: https://github.com/Unleash/terraform-provider-unleash/issues/126
[U5]: https://github.com/Unleash/n8n-nodes-unleash
[U6]: https://github.com/Unleash/unleash/issues/3898
[U7]: https://github.com/Unleash/unleash/issues/12765
[FL1]: https://docs.flipt.io/llms.txt
[FL2]: https://github.com/flipt-io/flipt/issues/3498
[FL3]: https://github.com/orgs/flipt-io/discussions/3042
[FL4]: https://github.com/flipt-io/flipt/issues/2203
[FB1]: https://docs.featbit.co/llms.txt
[FB2]: https://github.com/featbit/featbit-cli
[FB3]: https://github.com/featbit/terraform-provider-featbit
[FB4]: https://github.com/featbit/featbit-azure-devops-extension
[GO1]: https://gofeatureflag.org/llms.txt
[GO2]: https://github.com/go-feature-flag/gofeatureflag-lint-action
[C1]: https://configcat.com/docs/integrations/overview/
[C2]: https://github.com/configcat/vscode-extension-configcat
[C3]: https://github.com/configcat/cli
[C4]: https://github.com/configcat/intellij-plugin
[D1]: https://docs.devcycle.com/integrations/
[D2]: https://github.com/DevCycleHQ/cli
[D3]: https://github.com/DevCycleHQ/feature-flag-pr-insights-action
[D4]: https://github.com/DevCycleHQ/vscode-extension
[D5]: https://github.com/DevCycleHQ/feature-importer
[R1]: https://docs.reflag.com/llms.txt
[R2]: https://docs.reflag.com/integrations/linear.md
[R3]: https://docs.reflag.com/integrations/github.md
[R4]: https://github.com/reflagcom/javascript/tree/main/packages/cli
[R5]: https://github.com/reflagcom/n8n-nodes-reflag
[T1]: https://tggl.io/developers
[T2]: https://github.com/Tggl/tggl-cli
[O1]: https://github.com/open-feature/cli
[O2]: https://github.com/open-feature/action
[O3]: https://github.com/open-feature/open-feature-operator
[O4]: https://github.com/open-feature/js-sdk/blob/main/packages/react/README.md
[X1]: https://github.com/arnaud-zg/eslint-plugin-feature-flags

## Limits

- Cells for Tggl, Flipt, FeatBit and GO Feature Flag rest mostly on one docs index each. Cells marked "?" were not checked; several ConfigCat, DevCycle and Statsig cells are "?" because their overview pages name an integration without describing it.
- LaunchDarkly's `/docs/integrations` page listed nothing when fetched; its `llms.txt` index was used instead. `docs.getunleash.io/reference/integrations` returned 404; the Unleash `llms.txt` index was used. `flags-sdk.dev/providers` named no providers; the `vercel/flags` repo's package list was used.
- Repos that were looked for and do not exist: `featbit/featbit-vscode`, `flipt-io/flipt-vscode`, a GO Feature Flag JetBrains plugin, `PostHog/posthog-cli`.
- A "yes" says the capability exists, not that it is on a free plan. Reflag's GitHub integration is Pro and Enterprise only; Flagsmith's change requests and scheduling are Scale-Up and Enterprise only.
