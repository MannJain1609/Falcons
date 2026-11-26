# Idea 2 deep dive: environment drift and promotion

Written 2026-11-25, the day before the hackathon opens. Builds on notes 00 to 07 in the parent folder.

## How to read this file

Each claim carries one of four labels.

- **(opened)**: I opened the URL in this session.
- **(spec)**: read directly from a local copy of https://api.flagsmith.com/api/v1/swagger.yaml fetched in this session (31,013 lines). Field names and descriptions marked this way are exact.
- **(round one)**: opened by the first research round and recorded in notes 01 to 07. I did not re-open it.
- **(unverified)**: search-result snippet or page title only.

Web pages other than the spec came through a fetch tool that returns a model-written summary. Quotes are short and came through that tool, so re-check wording before putting any quote in a pitch. Time estimates in the walk-through are mine, not sourced.

---

## 1. Verdict

**Weaker than the shortlist claimed, mainly on novelty. Stronger on feasibility. About the same on demand, with thinner first-hand evidence than the shortlist implied.**

| | Shortlist said | What I found |
|---|---|---|
| Novelty | "No vendor tool found" | Wrong. Flagsmith's own dashboard has a Compare Environments page, redesigned in July 2026, that already lists changed and unchanged flags with an expandable diff. LaunchDarkly, ConfigCat and FeatBit each ship compare plus copy between environments. An OpenFeature GitHub Action does drift detection on flag manifests. |
| Demand | Five reports, issue #542 open since 2021 | #542 was filed by a Flagsmith team member, has 2 thumbs-up and one outside user comment (2022). The other user requests have 2 votes each. Four vendors building compare-and-copy is the strongest signal that the need is real. I found no public post-mortem whose root cause was a flag promoted wrongly or forgotten. |
| Feasibility | Core tools, free tier, compute the diff yourself | Better than that. An experimental endpoint returns a flag's whole per-environment state (default, variant weights, segment overrides) in one object, and accepts the same object as a write. Promotion can be one read and one write per flag. |

What is still open, and where the value has to come from:

1. **Deciding which differences matter.** Nobody found, vendor or open source, separates an intended difference (a per-environment API URL) from accidental drift (a segment override someone forgot to add in production).
2. **Applying the change in Flagsmith.** #542 asks for exactly this and is still open. The dashboard's Compare page has an Edit button per environment and no copy action.
3. **Doing it outside the dashboard**, in the terminal, the PR or CI where a release actually happens. There is no compare or copy in Flagsmith's API, CLI or MCP server.
4. **An approval step for Free and open-source users**, who have no change requests.

If the build is "a diff with an AI summary", it duplicates the dashboard and should not be entered. If it is "a promotion reviewer that explains each difference, refuses the dangerous ones, and applies an approved plan", it is defensible. Section 6 answers the agent-or-script question directly.

---

## 2. The problem for a newcomer

### Glossary

| Term | Meaning in Flagsmith | Level |
|---|---|---|
| Organisation | The account. Holds projects and members. | top |
| Project | One application. Holds environments and one shared set of features. | organisation |
| Environment | A separate copy of flag settings, such as Development, Staging, Production. Each has its own SDK key. | project |
| Feature (flag) | A named switch that can be on or off and can carry a value. Created once per project and exists in every environment. | project |
| Environment default (feature state) | What the flag serves in one environment when no override matches: `enabled` plus an optional value. | environment |
| Remote config value | The value part of a flag: a string, number, boolean or JSON text. | environment |
| Multivariate flag | A flag with several named variant values. The list of variants is shared; the percentage weight of each is set per environment. | variants: project. weights: environment |
| Segment | A rule that groups users by traits ("plan = pro", "10% of users"). | project |
| Segment override | "For users in this segment, serve this instead of the default." Has its own enabled state, value, weights and a priority order. | environment |
| Identity | One user as Flagsmith knows them. Each environment has its own identities. | environment |
| Identity override | "For this one user, serve this." | environment |
| Trait | A key-value fact about an identity, used by segment rules. | identity |
| Feature versioning v2 | An opt-in setting per environment. Every change becomes a numbered version you can browse and roll back. Cannot be switched off once on. | environment |
| Change request | Flagsmith's approval workflow: one person proposes a change, another approves. Paid plans only. | environment |
| Promotion | Making a flag's settings in a later environment (production) match an earlier one (staging) once the feature is ready. Not a Flagsmith term; Flagsmith has no promote action. | - |
| Drift | A difference between environments that nobody chose. | - |
| Intended difference | A difference that is meant to be there: a per-environment URL, a feature mid-release. | - |
| Kill switch | A flag kept so that a feature can be turned off quickly in production. | - |

Sources: data model page (opened) https://docs.flagsmith.com/flagsmith-concepts/data-model ; glossary (opened) https://docs.flagsmith.com/getting-started/glossary ; versioning (opened) https://docs.flagsmith.com/managing-flags/feature-versioning ; a maintainer's answer that segments are project-level and do not change between environments (opened) https://github.com/Flagsmith/flagsmith/discussions/1033 .

Order of precedence when a flag is evaluated is identity override, then segment override, then environment default. The data model page I opened does not state the full order, so treat this as **unverified** and confirm it in the docs.

### What can actually differ between two environments

Shared, so it cannot differ: the flag's existence, name, type, description, tags, owners, archived status; the list of multivariate variants; every segment and its rules.

Per environment, so it can differ. These are the seven things a comparison has to look at for each flag:

1. `enabled` on the environment default.
2. The value on the environment default.
3. Multivariate weights on the environment default.
4. A segment override that exists in one environment and not the other.
5. A segment override that exists in both with a different enabled state, value or weights.
6. The priority order of segment overrides.
7. A change that is scheduled but not yet live (`live_from` in the future).

Also per environment, but not comparable: identity overrides (identities are separate per environment), version history, running experiments, and environment settings such as `use_v2_feature_versioning` and `minimum_change_request_approvals` (spec).

One creation-time detail that causes surprise: when a flag is created with a default enabled state and value, those apply to every environment at once, unless the project setting `prevent_flag_defaults` is on. Its spec description: "Prevent defaults from being set in all environments when creating a feature." (spec; and core-management page, opened, https://raw.githubusercontent.com/Flagsmith/flagsmith/main/docs/docs/managing-flags/core-management.md).

### Today, by hand

**Who:** Priya, the engineer on release duty at a 12-person SaaS company. One Flagsmith project, three environments, about 60 flags. Thursday's release, "checkout v2", touches four of them. The team is on the Free plan or self-hosting the open-source build, so there are no change requests.

| # | Step | Time (my estimate) | Where it goes wrong |
|---|---|---|---|
| 1 | Work out which flags belong to this release, from PR descriptions, the ticket and memory. | 5 to 10 min | Nothing in Flagsmith ties a flag to a release. One flag gets missed. |
| 2 | Open the dashboard's Compare page, pick Staging and Production. Read the "Changed features" table. | 2 min | The list mixes the 4 flags she cares about with every per-environment config value and every half-finished feature. The page code marks a flag as changed whenever either side has any segment override, even an identical one (see section 5), so the list is longer than the real differences. |
| 3 | For each changed row, expand the diff and decide: meant to differ, or not? | 1 to 3 min per flag, 20 to 40 min in total | The answer lives in people's heads. The author is on holiday. The audit log would help and is not visible on the Free plan (section 5). Last week's decisions are not recorded anywhere, so she repeats them. |
| 4 | For each flag to promote, click Edit under Production, retype the value, flip the toggle, re-create each segment override, set variant weights, save. | 2 to 5 min per flag | Typo in a JSON value. Wrong environment selected. A segment override forgotten or added in the wrong order. |
| 5 | Check production: reload Compare, or click through the app. | 5 min | Skipped when the release is late. |
| 6 | Tell the team in chat what was changed. | 2 min | The only record on a plan with no audit log. |
| 7 | Weeks later, nobody mirrors production-only changes (a kill switch flipped during an incident) back to staging. | never done | QA signs off a configuration that production does not run. |

Total: roughly 45 to 90 minutes per release for a project this size, most of it in step 3. I found no source that times this, so do not quote the number as evidence.

Documented cases behind the "goes wrong" column:

- **Staging tested something production did not run.** A GitLab delivery issue says a flag enabled on staging for testing hid a bug in the same widget; QA then failed on canary and an incident was declared (2021-02-18, deploy pipeline blocked). The issue's summary line: staging use "led to us missing problems". (opened) https://gitlab.com/gitlab-com/gl-infra/delivery/-/issues/1563 and https://gitlab.com/gitlab-com/gl-infra/production/-/issues/3647 . The incident page itself does not mention the flag; the link is made in the delivery issue.
- **A deploy reset live kill switches.** A team's Firebase deploy replaced the live config with the git file on every merge, reverting console-edited kill switches, and they restored them by hand after every release. (round one) https://github.com/pedrazamiguez/split-trip/issues/2099
- **Wrong environment.** A Pearl Health engineer deleted a flag in production instead of dev and locked clinicians out for about 15 minutes. (round one) https://www.pearlhealth.com/blog/the-high-seas-of-feature-flags-a-tale-of-blunder-plunder-and-waffles
- **Environments nobody could reconcile.** A Hacker News commenter describes staging, production and UAT with widely different flag sets across hundreds of flags, one of which hid the buy button. (round one) https://hn.algolia.com/api/v1/items/30114856
- **Re-creating overrides by hand.** A Flagsmith user asks for a way to copy a segment override to every other environment because it is manual today. (opened) https://api.github.com/repos/Flagsmith/flagsmith/issues/1472

---

## 3. Sub-problems

| | Sub-task | How often | How tedious | Risk when skipped | Automatable | Who already automates it |
|---|---|---|---|---|---|---|
| A | See what differs | Every release | Low now | Medium | Fully | Flagsmith dashboard (UI only), LaunchDarkly, ConfigCat, FeatBit. Not in Flagsmith's API, CLI or MCP. |
| B | Decide which differences are intended | Every time A is done | High; needs knowledge | High. Promote a staging URL and production breaks; ignore real drift and you ship an untested combination. | Partly: rules plus evidence plus a human answer | Nobody found. |
| C | Apply the promotion: value, weights, overrides | Per flag per release | High; error-prone | Typos, wrong environment, missing override | Fully, through the API | LaunchDarkly (select plans), ConfigCat, FeatBit, Terraform for teams with flags in code. For Flagsmith: nobody. #542 is open. |
| D | Get approval and leave a record | Per promotion | Low | High in production | Yes | Flagsmith change requests, Scale-Up and above only. Nothing on Free or open source. |
| E | Verify afterwards; be able to undo | Per promotion | Low, usually skipped | Medium | Fully | v2 versioning gives rollback in the UI. Nothing checks the result. |
| F | Notice when production moved and staging did not | Weekly at best | Not done | Medium to high (the GitLab case) | Detection yes; the fix needs a person | Nobody found. |
| G | Remember which differences were declared intended | Ongoing | Not done | Low directly; it is why B is slow every time | Yes, with a policy file | Terraform does it implicitly. Otherwise nobody. |
| H | Set up a new environment as a copy | Once per environment | Low | Low | Solved | Flagsmith clone endpoint and `environment clone`. Not this idea's problem. |

B, F and G are the unserved rows. C and D are unserved for Flagsmith specifically. A is solved in the dashboard.

---

## 4. Evidence

### Flagsmith issue #542 in full

(opened) https://api.github.com/repos/Flagsmith/flagsmith/issues/542 and `/comments`

- Title: "Compare environments: Apply feature(s) from 1 environment to another". Opened 2021-12-04 by kyle-ssg (association MEMBER). Open. Label `api`. 2 thumbs-up. 11 comments.
- Body: when comparing environments, let the user apply one or more features' state from one environment to the other, covering the value, the multivariate configuration and segment overrides.
- 2021-12-09, kyle-ssg: let users choose which aspects to apply (value, enabled, multivariate, segment overrides) with checkboxes.
- 2022-07-11, Jaribeau (not a member): supports it; says it would cut manual work and user error in deployment and launch workflows. This is the only outside user voice on the thread.
- 2022-07-11, dabeeeenster: a one-line joke that it probably needs an API.
- 2026-11-10, shreesha345 (not a member), six comments in two hours: asks to work on it; says they are in a hackathon looking for a problem, possibly as a plugin; posts a Figma mockup titled "Flagsmith #542 - Apply features between environments" and a screenshot; asks for sign-off.
- 2026-11-10, matthewelwell: the issue needs UX/UI research first; asks for mockups before any development; offers to assign it.
- No maintainer reply to the mockup in the comments I received. No workaround is described anywhere on the thread.

**What the other entrant is proposing:** an apply-between-environments screen inside the Flagsmith dashboard, as a contribution or plugin. It is a UI feature, not an agent, and it is waiting on Flagsmith's UX sign-off. Their public GitHub repositories showed nothing Flagsmith-related when I looked (opened) https://github.com/shreesha345?tab=repositories . Round one said they had posted a demo; I found a mockup and an image only.

Related Flagsmith items (opened, listing) https://api.github.com/search/issues?q=repo:Flagsmith/flagsmith+compare+environments+in:title : #543 highlight flags with different multivariate or segment overrides (closed); #2196 and #2616 compare identities (shipped 2023); #3567 show overrides in compare views (merged 2024); #3751 compare features across projects (open, 1 thumbs-up); #1301 "Toggling a feature in Compare page affects the wrong feature" (closed bug, 2022, title only).

### By sub-problem

**A. Seeing what differs**

- Vendor: Flagsmith merged "compare feature states across environments and segments" in June 2026 and a full redesign of Compare Environments in July 2026 (opened) https://github.com/Flagsmith/flagsmith/pull/7806 , https://github.com/Flagsmith/flagsmith/pull/7965 . Flagsmith keeps spending effort here, which says they see use.
- Vendor: a GitLab product issue asks to compare flag settings per environment, with a QA engineer confirming QA and production match before approving a build (opened) https://gitlab.com/gitlab-org/gitlab/-/issues/240404 .
- First-hand: a 2022 user asks whether segments can be compared across environments (opened) https://github.com/Flagsmith/flagsmith/discussions/1033 .
- Rating: solved for dashboard users. Weak as a reason to build.

**B. Deciding what is intended**

- Engineering: Fowler and Hodgson say operators need a way to discover current toggle configuration and that per-environment overrides undermine one artifact moving through the pipeline (round one) https://martinfowler.com/articles/feature-toggles.html .
- Round one's prior-art survey: "much drift is intentional; the agent needs a way to learn that, or it becomes noise" (note 07).
- First-hand: none found that names this step. It is inferred from the workflow.
- Rating: logically the hard part, with no direct user quote. Be honest about that in a pitch.

**C. Applying the promotion**

- First-hand: Jaribeau on #542; turgaygulmez on #1472 (2 thumbs-up, open since 2022) (both opened).
- First-hand: a Harness user request, 2 votes, under review, says "there is no way to do this" (opened) https://ideas.harness.io/feature-request/p/synchronize-feature-flags-across-envionments .
- First-hand: an AWS Marketplace review of LaunchDarkly, November 2026, says moving flags between environments is still manual (round one) https://aws.amazon.com/marketplace/reviews/reviews-list/B08PMS1MB8?page=15 .
- Vendor: LaunchDarkly, ConfigCat and FeatBit all ship a copy action (section 9).
- First-hand: GrowthBook #443, export and import with a confirmation diff, 6 thumbs-up, open since 2022 (round one) https://github.com/growthbook/growthbook/issues/443 .
- Rating: moderate. Real, recurring, low intensity. Every reaction count is in single digits.

**D. Approval** - Flagsmith's change requests are Scale-Up and Enterprise only (round one) https://docs.flagsmith.com/administration-and-security/governance-and-compliance/change-requests . Rating: a fact about the product, not a complaint.

**F. Production ahead of staging** - the GitLab staging case and the Firebase kill-switch case in section 2. Rating: two detailed first-hand cases, neither on Flagsmith.

**What I looked for and did not find**

- A post-mortem caused by a forgotten or wrong flag promotion. Three Hacker News searches through the Algolia API returned no relevant comments (opened) https://hn.algolia.com/api/v1/search?query=feature%20flags%20staging%20production%20different%20flag%20state&tags=comment&hitsPerPage=40 .
- A dev.to post titled as a LaunchDarkly misconfiguration post-mortem appeared in search results (unverified, not opened; treat with suspicion).
- Any Flagsmith user describing a pre-release flag checklist.

**Overall rating:** moderate demand, validated mostly by what vendors built, with thin first-hand voice and no severe incident tied to it.

---

## 5. Flagsmith feasibility, verified

### What Flagsmith already ships in this area

| Feature | What it does | What it does not do | Source |
|---|---|---|---|
| **Compare Environments** (dashboard) | Two environment pickers. Tables of "Changed features" and "Unchanged features" with search, tag, owner and sort filters. Each row expands to a diff. An Edit button per environment opens the normal edit dialog, which handles change requests where required. | No copy, apply or promote. No classification. No memory. I saw no plan check in the page component; I did not check navigation-level gating. Not documented: I found no docs page for it. | (opened) PR #7965; source files `CompareEnvironments.tsx`, `useEnvironmentComparison.ts`, `ExpandedRow.tsx` under https://github.com/Flagsmith/flagsmith/tree/main/frontend/web/components/CompareEnvironments |
| Compare inside a flag | Diffs enabled state and value between one flag's environment defaults and segment overrides. | Same limits. | (opened) PR #7806 |
| Compare identities | Shipped 2023. | Not relevant to promotion. | (opened, listing) #2616 |
| Clone environment | `POST /api/v1/environments/{api_key}/clone/` with `name` and optional `clone_feature_states_async`. CLI: `flagsmith environment clone`. | One-time copy into a new environment. Nothing keeps them aligned. | (spec); CLI README (opened) https://raw.githubusercontent.com/Flagsmith/flagsmith-cli/main/README.md |
| Bulk export and import | Per environment, optionally filtered by tag. Exports flags, states and multivariate weights. Import strategies: Skip, or Overwrite Destructive. Endpoints `POST /api/v1/features/create-feature-export/` (`environment_id`, `tag_ids`) and `POST /api/v1/features/feature-import/{environment_id}` (`file`, `strategy`). | Export excludes segment overrides, feature-based segments, custom fields, schedules, tags and owners. Exports expire after two weeks. No per-flag selection, no diff, no approval. Overwrite Destructive replaces the target's overrides. Not a promotion tool. | (opened) https://docs.flagsmith.com/administration-and-security/data-management/bulk-import-and-export ; (spec) |
| Terraform provider | Resources `flagsmith_project`, `flagsmith_environment`, `flagsmith_feature`, `flagsmith_segment`, `flagsmith_feature_state` (takes an `environment_key`). Plan on PR, apply on merge, per Flagsmith's own blog. | Only for teams that keep flags in code. The blog says nothing about what happens to dashboard edits. Provider repo has 6 stars. I could not confirm the full resource list or v2 versioning support. | (opened) https://www.flagsmith.com/blog/gitops-for-feature-flags-terraform-terrateam , https://github.com/Flagsmith/terraform-provider-flagsmith |
| Other config-as-code | None found. A "pure GitOps workflow" request sits in Discussions. | | (round one) |
| Change requests, scheduled flags | Approve or schedule a change inside one environment. | Neither copies from another environment. Paid plans. | (round one) |
| Release pipelines | Staged rollout; a feature can be added to a pipeline. The closest paid feature to promotion. | Paid, Enterprise for self-hosted. I did not verify what a stage does. | (round one) |
| Feature versioning v2 | Per-environment history and rollback. | Per environment; no cross-environment view. | (opened) |

**How the dashboard decides a flag is "changed"** (opened, source on `main`). It compares `enabled`, `feature_state_value` and multivariate values between the two environments, and it also sets the flag as changed when `num_segment_overrides` is non-zero on either side. So a flag with identical overrides in both environments still lands in the changed list, and the reader has to expand it to find out. A tool that compares overrides properly gives a shorter and truer list. **TEST ON DAY ONE** in the real dashboard before saying this in a demo.

The page gets its data from the same two list endpoints an outside tool would use: project features for each environment, and all feature states for each environment. There is no server-side compare.

### Every step the agent takes

All paths below are exact (spec). "MCP" means the operation carries the `mcp` tag in the spec, so it is one of the 54 MCP tools under that name.

| Step | Call | Fields that matter | MCP tool |
|---|---|---|---|
| List environments | `GET /api/v1/projects/{id}/environments/` or `GET /api/v1/environments/?project={id}` | `id`, `name`, `api_key`, `use_v2_feature_versioning`, `minimum_change_request_approvals`, `is_creating` | `list_project_environments`, `list_environments` |
| All flags with their state in one environment | `GET /api/v1/projects/{project_pk}/features/?environment={env_id}&page_size=N` (once per environment). Spec: "Works for both v1 and v2 versioned environments." | `id`, `name`, `type` (STANDARD or MULTIVARIATE), `tags` (ids), `is_archived`, `created_date`, `multivariate_options[]`, `environment_feature_state{id, enabled, feature_state_value}`, `num_segment_overrides`, `num_identity_overrides`, `last_modified_in_current_environment` (v2 only), `code_references_counts`, `lifecycle_stage` | `list_project_features` |
| Full state of one flag in one environment | `GET /api/__future__/environments/{environment_key}/features/{feature_id}/` Spec: "Read what the flag serves in the environment." | `environment_default{enabled, value{type, value} or null, variants[{id, weight}]}`, `segment_overrides[{segment{id}, priority, enabled, value, variants}]`. `type` is `string`, `integer` or `boolean`. | none (tag `experimental`) |
| Same, without the experimental endpoint | `GET /api/v1/features/feature-segments/?environment={id}&feature={id}` then `GET /api/v1/features/featurestates/?environment={id}&feature={id}` | feature segment: `id`, `segment`, `segment_name`, `priority`, `is_system_segment`, `segment_managed_by`. feature state: `enabled`, `feature_state_value`, `feature_segment`, `multivariate_feature_state_values[{multivariate_feature_option, percentage_allocation}]`, `updated_at`, `live_from` | `list_feature_segments` (the second call is not an MCP tool) |
| Same, v2 environments | `GET /api/v1/environments/{environment_pk}/features/{feature_pk}/versions/` and `.../versions/{environment_feature_version_pk}/featurestates/` | version: `uuid`, `is_live`, `live_from`, `published_by`, `created_at`, `description` | `get_environment_feature_versions`, `get_environment_feature_version_states` |
| Segment names | `GET /api/v1/projects/{project_pk}/segments/` | `id`, `name` | `list_project_segments` |
| Tag labels | `GET /api/v1/projects/{project_pk}/tags/` | `id`, `label`, `is_permanent`, `type` | none |
| Is the flag evaluated in this environment | `GET /api/v1/projects/{project_pk}/features/{id}/evaluation-data/?environment_id={id}&period=30` | list of `{day, count, labels}` | `get_feature_evaluation_data` |
| Code references | `GET /api/v1/projects/{project_pk}/features/{feature_pk}/code-references/` | per repository | `get_feature_code_references` |
| Linked PRs and issues | `GET /api/v1/projects/{project_pk}/features/{feature_pk}/feature-external-resources/` | `url`, `type`, `metadata` | `get_feature_external_resources` |
| Running experiments | `GET /api/v1/environments/{environment_api_key}/experiments/` | `feature`, `status`, `started_at`, `ended_at` | `list_experiments` |
| Prerequisite flags | `GET /api/v1/environments/{environment_api_key}/features/{feature_id}/dependencies/` | `results` | none |
| **Write one flag's state** | `PATCH /api/__future__/environments/{environment_key}/features/{feature_id}/` Spec: "Update the properties given, leaving the rest as they are." `PUT` on the same path: "Replace the properties given, resetting what they omit." | body: `environment_default{enabled, value{type, value}, variants[{id, weight}]}`, `segment_overrides[{segment{id}, enabled, priority, value, variants}]` | none |
| Remove one segment override | `DELETE /api/__future__/environments/{environment_key}/features/{feature_id}/segment-overrides/{segment_id}/` | | none |
| Write, v1 fallback | `PUT /api/v1/environments/{environment_api_key}/featurestates/{id}/`; `POST /api/v1/environments/{environment_api_key}/features/{feature_pk}/create-segment-override/`; `DELETE /api/v1/features/feature-segments/{id}/`; `POST /api/v1/features/feature-segments/update-priorities/` (`id`, `priority`) | `enabled`, `feature_state_value`, `multivariate_feature_state_values` | `update_environment_feature_state`, `create_segment_override`, `delete_feature_segment` (non-v2 environments only) |
| Write, v2 fallback | `POST /api/v1/environments/{environment_pk}/features/{feature_pk}/versions/` | `feature_states_to_update`, `feature_states_to_create` ("can only include segment overrides"), `segment_ids_to_delete_overrides`, `publish_immediately` | `create_environment_feature_version` |
| Verify | Repeat the read and compare with the plan. Optionally `flagsmith evaluate` against the target environment. | | |
| Raise a change request (paid) | `POST /api/v1/environments/{environment_api_key}/create-change-request/` | | `create_environment_feature_change_request` (Enterprise tool) |

Why the experimental endpoint matters: the read and the write use the same shape, so promoting a flag is "read from staging, send the approved parts to production". Segments and variant ids are project-level, so the ids in the object should mean the same thing in both environments. The versioning docs name this endpoint as a supported way to change flags in a v2 environment, where it "publishes a new version per call", and say the legacy `/environments/{api_key}/featurestates/` writes return 400 there (opened) https://docs.flagsmith.com/managing-flags/feature-versioning .

**CLI.** `flagsmith flag update <feature>` takes `--enable` or `--disable`, `--value`, `--type`, `--weight <key|id>=<percentage>`, `--segment <id>`, `--identifier <id>`. `flagsmith flag get <feature>` takes `--segment` or `--identifier`. `flagsmith api <path>` calls any endpoint with the CLI's credentials. `--json` and `--jq` exist. Flag writes need Flagsmith 2.263.0 or newer. There is no compare, diff, sync or promote command, and no dry-run flag. (opened) CLI README. The README does not show how a flag command selects an environment other than the current one, or any example of `flagsmith api` with a JSON body.

### What is missing

- No compare or diff endpoint, and no copy or apply endpoint.
- No flag purpose field. A flag is STANDARD or MULTIVARIATE and nothing says "release toggle", "config" or "kill switch". Purpose has to come from tags, names, values or a policy file.
- The experimental read and write are not MCP tools. Reads through MCP need the two-call fallback per flag.
- `num_identity_overrides` "will return null for Edge enabled projects" (spec).
- Segment overrides managed by another feature (`segment_managed_by` is `cohort`, `dependency`, `experiment` or `release_pipeline`): "System segment overrides can't be changed directly." (spec). The tool must skip them.

### What is plan-gated

| Capability | Free Cloud / open source without a licence | Source |
|---|---|---|
| All reads and writes in the table above | Nothing in the spec or docs indicates a plan limit | (spec) |
| **Audit log** (`GET /api/v1/projects/{project_pk}/audit/`) | The endpoint exists, but the view filters results to the last `audit_log_visibility_days`. That value defaults to 0, and the Free plan metadata does not set it, so the filter becomes "created now or later" and returns nothing. Self-hosted without an enterprise licence gets the same Free metadata. | (opened) https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/audit/views.py , `.../api/organisations/subscriptions/metadata.py` , `.../subscriptions/constants.py` , `.../organisations/models.py` |
| Version history (v2) | Limited by `feature_history_visibility_days`; I could not find the number | same files |
| Change requests, scheduled flags, release pipelines | Not available | (round one) |
| API key scope | A Free-plan key is full organisation admin | (round one) |

So the audit log answer to "is it readable on Free or open source?" is: by my reading of the source, no. **TEST ON DAY ONE.**

### TEST ON DAY ONE

Do these before writing any agent code. Each is a single API call or two.

1. The experimental `GET` and `PATCH` work on Free Cloud with an organisation API key, and the live response matches the spec. Issue #7679 says the schema does not always match live responses (round one).
2. They work on an environment **without** v2 versioning as well as with it. The docs only describe the v2 case.
3. `PATCH` with a `segment_overrides` list: does it merge per segment or replace the whole list? Does `PUT` with an empty list delete every override?
4. `variants[].id` are the project-level multivariate option ids, so they are the same in both environments.
5. How an empty value, a JSON value and a number round-trip through `value{type, value}`.
6. `updated_at` on a feature state changes when the flag is edited. This is the cheapest "when did this last change" signal on Free.
7. The project audit endpoint on Free: empty, as the source suggests?
8. `evaluation-data` returns counts on Free, and what the SDK must have enabled for counts to appear.
9. Maximum `page_size` on the features list.
10. A write to an environment with change requests on: 409 on the experimental endpoint too? (Only testable on a paid plan; otherwise note it as untested.)
11. Whether system-managed segment overrides appear in the experimental read.
12. CLI: how `flag get` and `flag update` choose the environment; whether `flagsmith api` can send a nested JSON `PATCH`.
13. The hosted MCP server exposes the core tools to a Free account with an API key.
14. The dashboard Compare page is available on Free and behaves as the source suggests for identical overrides.
15. Whether Admin API calls count against the Free plan's 50,000 requests a month. I assumed they do not; unverified.

If 1 or 2 fails, use the v1 and v2 fallback rows. That costs about half a day and doubles the write code.

---

## 6. Agent design

### Agent or script?

The comparison is a script, about a hundred lines, and Flagsmith's dashboard already runs an equivalent. A one-way "make production equal staging" is also a script, and a harmful one: it would switch a kill switch back on in production and overwrite production's API URLs with staging's.

What a script cannot do, and what would have to be built for the word agent to be fair:

1. **Investigate each difference separately.** Which evidence is worth fetching depends on the difference: evaluation counts for a toggle, the value's shape for a config, the linked PR for a release flag, the experiment list for changed weights. That is a branching, tool-using loop.
2. **Say why, with a confidence, and say "I do not know".** The output is a reasoned classification a person can disagree with, not a list.
3. **Remember.** When the human says "this difference is intended", the agent writes a rule into the policy file, through the same approval. The next run asks fewer questions. A diff script gives the same noise every week.
4. **Refuse.** Fixed rules about what it will not put in a plan, shown in the output.
5. **Plan, wait, apply exactly what was approved, verify, and offer the undo.**

Items 1 and 2 on their own are a script with a narrator. Items 3 and 4 are what score on creativity, and item 3 is the one I would build the demo around. A candid judge can still say "this is terraform plan for flags with a classifier on top". That is a fair description, and it is also something Flagsmith users who click in the dashboard do not have.

### Telling intended differences from drift: which signals are practical

| Signal | What it tells you | Where from | Four-day verdict |
|---|---|---|---|
| Declared policy file | Ground truth for flags someone has ruled on | A YAML file in the repo | Build first. Deterministic and easy to demo. |
| Tags | The same, set in the dashboard | `tags` on the feature plus the tags endpoint | Yes. Half a day including seeding. |
| Naming conventions | A weak prior (`cfg_`, `kill_`) | Flag name | Trivial. Never sufficient alone. |
| Value shape | A URL, a hostname or the environment's own name in the value means per-environment config | The values | Yes. A regex catches most; the model handles the rest. |
| Direction: which side changed last | Staging newer means a release in flight; production newer means production is ahead and this is not a promotion | `updated_at` on both feature states, or versions on v2 | Yes, and it is what makes the kill-switch guard work. TEST item 6. |
| Age of the difference | Days old means in flight; months old means forgotten or abandoned | Same, plus the agent's own saved snapshots | Yes. Snapshots only know ages from the first run onward. |
| Evaluation counts per environment | Whether production code calls the flag at all | `evaluation-data` | Partly. Tells you the flag is exercised, not which code version is deployed. TEST item 8. |
| Running experiment, system-managed override | Another feature owns this difference | Experiments list, `segment_managed_by` | Yes. A simple exclusion. |
| Linked PR state | Whether the release work is merged | `feature-external-resources` plus GitHub | Stretch. Needs the GitHub integration set up. |
| Audit log: who changed it and why | The best explanation | Audit endpoint | No. Not visible on Free by my reading. Do not depend on it. |
| Whether the flag's code is deployed to that environment | Whether promoting does anything | No direct source. Code references cover the default branch only. | No. Use evaluation counts as a stand-in and say so. |
| Flag type: release or config | - | Flagsmith has no such field | Infer from tags and values; the policy file overrides. |

### Shape of the build

Three parts, kept separate on purpose.

- **Deterministic core** (a small CLI): snapshot, compare, apply, verify, rollback. No model involved. The apply step executes the approved plan file and nothing else.
- **Reviewer** (the model, with read-only tools): classifies the differences the policy file does not cover, gathers evidence, writes the report, drafts new policy rules.
- **Packaging:** a skill or command so the whole thing runs from Claude Code or another coding agent, using the Flagsmith MCP server for reads and `flagsmith api` or plain HTTP for the experimental endpoint.

### Trigger and inputs

- Trigger for the minimum version: a command, for example `flagdrift review staging production` (placeholder name).
- Trigger for the stretch version: a GitHub Action on the release PR.
- Inputs: project id, source and target environment, the policy file, an organisation API key, and optionally a list of flag names for this release.

### Flow

1. **Snapshot** (alone). Read both environments. Save a normalised JSON snapshot. This file is also the rollback point.
2. **Compare** (alone). Work out the seven kinds of difference per flag, comparing segment overrides by content and order.
3. **Apply the policy** (alone). Each difference becomes declared-intended, pinned, or unknown.
4. **Investigate the unknowns** (alone, read-only). Pull the signals above as needed. Classify each as ready to promote, probably intended, production is ahead, stale, or blocked.
5. **Draft** (alone). Write the drift report and an ordered promotion plan with before and after values. Propose a policy rule for anything it believes is intended.
6. **STOP 1: human approval.** The person reads the report and the plan, removes lines, answers the open questions, accepts or rejects the proposed rules.
7. **Apply** (alone, after approval). For each line: re-read the target; if it no longer matches the plan's "from" value, skip the line and report it; otherwise send one write; re-read and confirm.
8. **STOP 2: only if something was unexpected.** A skipped line, an API error, a verification mismatch. It reports and asks. It does not retry with force.
9. **Report** (alone). What was applied, what was skipped, and the rollback command.

### Autonomy boundary

**Does on its own:** every read; snapshots; the comparison; classification; drafting the plan and the policy rules; opening the PR or printing the report; verification after applying.

**Stops and asks:** before any write to any environment; before adding a rule to the policy file; when the target changed between plan and apply; when its evidence is thin (it lists these under "needs a decision" and keeps them out of the plan).

**Never does:**

- Create or delete a feature or a segment, or edit a segment's rules.
- Touch identity overrides. It reports counts at most.
- Put a pinned flag (kill switch) in a plan.
- Promote in the "wrong" direction as part of a promotion. When production is newer, it says so and offers a separate, separately approved plan to bring staging in line.
- Change a flag with a running experiment or a system-managed override.
- Delete a segment override unless that deletion is its own approved line.
- Apply a plan whose content differs from what was approved.
- Write to an environment that requires change requests, unless it can raise one.

A possible stretch for the organisers' "what does it do on its own" question: let the policy file pre-authorise one low-risk lane, such as copying production's state down to Development without asking. Off by default.

### Where the human approves

**Recommendation: a pull request**, with a terminal prompt as the first thing built.

- The plan is a file. The PR shows it as a diff, the reviewer can delete lines and comment, and merging is the approval. A GitHub Action then applies that exact file.
- On Free there is one seat and no change requests. The PR supplies a named approver and a permanent record outside Flagsmith.
- The policy file lives in the same repository, so "mark as intended" is a second small change in the same PR.
- Build the terminal prompt on day two, because it uses the same plan object and is the fallback if the PR flow is not finished. Skip Slack: it needs an app, and a chat message is a poor place to review a list of values.

### The policy file

```yaml
# flag-policy.yaml
direction: staging -> production
rules:
  - match: { tag: env-config }
    expect: different          # API URLs, hosts, log levels
  - match: { name: "log_*" }
    expect: different
  - match: { tag: kill-switch }
    pinned: true               # never changed by a promotion
  - match: { name: "checkout_*" }
    promote: together
defaults:
  stale_after_days: 30
  auto_apply: none
```

### What the human reads

```
FLAG PROMOTION REVIEW    Acme Shop    Staging -> Production
Run 2026-11-28 10:14 UTC    snapshot 3f9a    policy: flag-policy.yaml (4 rules)
42 flags compared.  33 identical.  9 differ.

READY TO PROMOTE (3)  - in the plan below
 1 checkout_v2          on/off          staging ON, production OFF
     Staging switched on 3 days ago. Production evaluated this flag 6,380 times
     in 30 days, so the code that reads it is live there. Confidence: high.
 2 checkout_v2_copy     value           staging {"cta":"Pay now"}, production {"cta":"Continue"}
     Changed in staging in the same hour as checkout_v2.
     Rule "checkout_*: promote together".
 3 beta_dashboard       segment override "beta_testers" (ON) is in staging, missing in production
     Defaults are identical. Override added in staging 2 days ago. Confidence: medium.

LEFT ALONE: DECLARED INTENDED (2)
 4 payments_api_url     value differs   rule: tag env-config => expect different
 5 log_level            value differs   rule: name log_* => expect different

LEFT ALONE: PRODUCTION IS AHEAD (1)  - this is not a promotion
 6 kill_recommendations staging ON, production OFF
     Production was switched OFF 26 hours ago. Staging has not changed in 12 days.
     Tag kill-switch => pinned. Copying staging would switch it back ON in production.
     Not in the plan. Bring staging in line with production instead? (separate plan)

NEEDS YOUR DECISION (2)  - not in the plan until you answer
 7 max_upload_mb        value           staging 50, production 25
     No rule. Changed in staging 2 days ago. A numeric limit; could be per-environment.
     -> promote / mark intended (adds a rule) / skip
 8 search_ranking       variant weights staging 50/50, production 100/0
     -> promote / mark intended / skip

BLOCKED (1)
 9 onboarding_tour      experiment "tour-copy-test" is running in production. Flag is locked.

NOT COUNTED AS DIFFERENT
   internal_tools       both environments have the same "staff" override
   Identity overrides   staging 4, production 11. Per-user. Never promoted.
```

```
PROMOTION PLAN  plan-2026-11-28-3f9a    target: Production    3 changes, 0 deletions

 #1 checkout_v2_copy   default value    {"cta":"Continue"}  ->  {"cta":"Pay now"}
 #2 checkout_v2        default enabled  false  ->  true
 #3 beta_dashboard     add segment override: beta_testers, priority 0, enabled true, no value

Order: copy text before the switch.
Before each write: production must still match the left-hand value, or the line is skipped.
Undo:    flagdrift rollback plan-2026-11-28-3f9a
Approve: merge this PR. To drop a change, delete its line. Nothing is written before merge.
```

The ages in this mock are illustrative. A project seeded on day one cannot show a 143-day-old difference; see the risks in section 8.

---

## 7. Demo script (three minutes)

**Seeded project:** "Acme Shop", environments Development, Staging, Production, about 12 flags created by a seed script. The nine differing flags in the mock above, plus identical ones. Seed it on day one so the differences have real ages by recording day, and send some SDK traffic to Staging and Production so evaluation counts exist.

| Time | On screen | Say |
|---|---|---|
| 0:00 to 0:25 | Flagsmith's Compare page, Staging against Production. A long "Changed features" list. Issue #542, open since 2021. | "Before a release, someone reads this list and decides which rows matter. Then they retype the values into production. Flagsmith shows the differences. It does not say which are mistakes, and it cannot apply them." |
| 0:25 to 0:40 | The policy file, six lines. One command. | "The team writes down what is supposed to differ. The agent does the rest of the reading." |
| 0:40 to 1:30 | The drift report. Pause on three rows. | Intended difference left alone: "`payments_api_url` differs and should. It is not in the plan." Drift flagged: "`beta_dashboard` has an override in staging that nobody added in production." The kill switch: "Production turned this off yesterday. A sync script would turn it back on. The agent refuses and says why." |
| 1:30 to 2:10 | The pull request. Delete nothing. Answer the open question on `max_upload_mb` with "mark intended"; a new rule appears in the policy file in the same PR. Merge. | "Approval is a merge. The answer I just gave is now a rule, so it will not ask again." |
| 2:10 to 2:40 | The Action log: three writes, three verifications. Flagsmith dashboard: production updated. Run the review again: 0 ready, 1 fewer question. | "It applied exactly the three approved lines, checked each one, and left an undo command." |
| 2:40 to 3:00 | The "never does" list. | "It reads through Flagsmith's MCP server and writes through the API. It never touches kill switches, experiments, identities or segments. One approval instead of forty minutes of clicking." Only say the last sentence if you have timed the manual version yourself. |

---

## 8. Four-day build plan (one developer)

**Day 1, Thu 26 Nov. Prove the API, then read.**
- Morning: the TEST ON DAY ONE list. Decide: experimental endpoint, or fallbacks. Decide whether to switch v2 versioning on in the demo project (it gives history and cannot be undone).
- Afternoon: seed script. Snapshot and comparison in the core CLI.
- End of day: a correct list of differences between two environments, as JSON.

**Day 2, Fri 27 Nov. Judge and apply.**
- Policy file matching. Direction and age from `updated_at`. Evaluation counts.
- The reviewer: model classifies unknowns and writes the report.
- Terminal approval, apply, verify, rollback file.
- End of day: the minimum version works end to end in a terminal.

**Day 3, Sat 28 Nov. Approval surface and memory.**
- PR flow: plan as a file, Action applies on merge.
- "Mark intended" writes a rule.
- Refusal rules: kill switch, experiment, system-managed override, changed-since-plan.
- Package as a skill or command for a coding agent. README.

**Day 4, Sun 29 Nov. Record and submit.**
- No new features after midday. Tidy the output. Record the video. Buffer.

**Minimum version:** two environments; on/off, value and segment overrides; policy file plus direction, age and evaluation counts; terminal approval; apply, verify, rollback.

**Stretch, in order:** PR approval; model-proposed policy rules; variant weights; release scope (only the flags named in the release PR); a pre-authorised lane to Development; a weekly scheduled report; raising a change request on paid plans.

**Where to cut first:** variant weights; the PR flow (fall back to the terminal); v2-specific history; a third environment. Never cut the refusal rules or the verification step; they are the safety story.

**Top risks**

1. **The experimental endpoint.** It may behave differently from the spec, be missing on v1 environments, or change. Mitigation: day-one tests and the fallback rows.
2. **It looks like a diff tool.** The dashboard already has one. Mitigation: open the video on the dashboard's list, then show what it cannot do: the kill-switch refusal and the rule being remembered.
3. **Overlap with the #542 entrant and with Flagsmith's own roadmap.** Flagsmith redesigned Compare four months ago and has an open issue for the apply step. Mitigation: stay outside the dashboard, in the terminal and the PR.
4. **Thin evidence on a seeded project.** No audit log on Free, no long history, evaluation counts only if you generate traffic. Mitigation: seed on day one, generate traffic, set `stale_after_days` low for the demo and say so.
5. **A wrong classification.** Bounded, because nothing is written without approval, but a confident wrong label in the demo is embarrassing. Mitigation: keep "needs your decision" as a real category and use it.
6. **The Free-plan key is organisation admin.** The tool is the only gate on its own writes. State this in the README; keep the key out of the reviewer's tools, so only the core's apply step can use it.
7. **v1 and v2 environments need different writes** if the experimental endpoint does not cover both.

---

## 9. How it differs

### From the nearest prior art

| Tool | What it does | Where it stops | Source |
|---|---|---|---|
| **Flagsmith Compare Environments** | Changed and unchanged tables, expandable diff, Edit button | No apply, no judgement, no memory, UI only, over-reports flags that have overrides | (opened) section 5 |
| **LaunchDarkly compare and copy** | Pick source and target environment; a list of flags with differences; per flag, tick what to copy (targeting on/off, rules, individual targets, default rule, off variation, prerequisites); copy or request approval | UI, one flag at a time, "select plans". The human decides everything. Rules that reference a segment missing in the target cannot be copied. | (opened) https://launchdarkly.com/docs/home/flags/compare-copy |
| LaunchDarkly `launchdarkly-flag-drift` skill | Reconciles the in-code SDK fallback with the dashboard default rule | Code against dashboard. Not environment against environment. | (opened) https://raw.githubusercontent.com/launchdarkly/ai-tooling/main/README.md |
| LaunchDarkly copy-flag API, Ansible `launchdarkly_feature_flag_sync`, `ldsync` | Scripted copy between environments | (unverified, snippets only) | |
| **ConfigCat** | Copy flag values between environments including targeting and percentage rules (2022); copy rules for a whole config or chosen flags (2025); a side-by-side diff across environments, also used to preview a copy (May 2026) | Human picks what to copy. No classification. | (opened) https://configcat.com/docs/news |
| **FeatBit** | Compare one flag, or a table of all flags by environment; copy chosen settings with a preview; append or overwrite | UI. Cannot copy rules that use environment-specific segments. | (opened) https://docs.featbit.co/feature-flags/organizing-flags/compare-and-copy-settings |
| Unleash | Clone environment (Enterprise). After cloning, environments "do not stay in sync". Import/export needs manual pre-work. | No compare view described. | (opened) https://docs.getunleash.io/concepts/environments ; import/export (round one) |
| Harness | A user request to synchronise flags across environments, under review. API examples titled "Copy and overwrite feature flag definitions between environments". | (opened) the request; the examples page returned 404 (unverified) | |
| GrowthBook #443 | Request for export and import with a confirmation diff; a 2026 triage note suggests closing it in favour of the API, MCP and Git | Not built | (round one) |
| **Terraform plan and apply** | Desired state in code; plan shows the change; merge applies | Only for teams that manage flags in code. Flagsmith's blog does not cover dashboard edits. | (opened) Flagsmith blog |
| **OpenFeature GitHub Action** | Compares flag manifests, branch against branch or remote against remote, and comments on the PR. Lists drift detection as a use. | Compare and report only. Marked work in progress, 4 stars. Needs flags expressed as OpenFeature manifests. | (opened) https://github.com/open-feature/action |

In one line: everyone who has built this built a **compare screen with a copy button, operated by a person who already knows which differences matter**. Nobody found decides that for them, remembers the answer, or refuses the unsafe copy. For Flagsmith, the copy button does not exist yet either.

### From what other entrants are likely to submit

- **The #542 entrant:** an apply screen inside the dashboard. Same pain, different surface, no judgement. If they ship, the two are complementary; say so if asked.
- **Chat-with-your-flags wrappers over the MCP server.** These can already answer "what differs between staging and production" ad hoc. They have no policy, no plan file and no refusal rules.
- **Stale-flag cleanup agents and experiment set-up agents**, which are the track's headline examples and round one's most crowded areas.
- **A naive "sync environments" script.** Likely from at least one team. It is the thing the kill-switch moment in the demo is designed to be compared against.

---

## Limits of this research

- About 51 searches and fetches, at the top of the budget.
- I found no Flagsmith docs page for the Compare feature. What I say about it comes from two merged PRs and three source files on `main`, read through a summarising tool. Check it in the real dashboard.
- Audit-log visibility on Free is my reading of four source files, not a test.
- Not re-opened this session and cited from the round-one notes: GrowthBook #443, the Firebase, Pearl Health and Hacker News cases, the AWS Marketplace review, Flagsmith's change-request, pricing and MCP pages.
- Not opened at all: LaunchDarkly's copy-flag API reference, the Ansible module, the Harness examples, the Unleash sync guide, Flagsmith's release-pipeline docs.
- Hacker News searches for first-hand drift stories returned nothing new. Reddit was not attempted.
