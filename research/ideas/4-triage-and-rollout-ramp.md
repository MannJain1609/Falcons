# Ideas 4 and 5: incident triage and rollout ramp operator - deep dive

Written 2026-11-25 for Toggle Wars Track 02. Builds on notes 00, 01, 06 and 07 in the parent folder; it does not repeat them.

## How to read this

- **Source keys** such as `[spec]` or `[gl-6832]` point to the table in Appendix C, which has the full URL for each.
- **Verified** means I opened the page this session. Pages reach me through a fetch tool that returns a model-written summary, so re-check any wording before quoting it in a pitch. The one exception is the OpenAPI spec `[spec]`: the fetch tool saved the raw file and I searched it directly, so paths and field names from it are exact.
- **Round one** means the claim comes from an earlier note in this folder, where it was opened then. I did not re-open it.
- **Unverified** means search-result snippet only.
- **TEST ON DAY ONE** marks something the design depends on that no document settles. Section 5.6 collects all of them.
- Time estimates are mine unless a source is given.
- Budget used: 55 searches and fetches.

---

## 1. Verdict

**Build the rollout ramp operator, and build it on Flagsmith Experimentation. Do not build incident triage as a separate entry. Treat them as one product with one core loop, where the ramp is the main flow and triage is a small panel inside it plus an optional stretch mode.**

### How each idea looks after a close read

| | Shortlist said | After checking | Direction |
|---|---|---|---|
| **Ramp: demand** | GitLab's template, Firebase manual | Same. The chore is well documented, and three flag vendors sell the automation on paid plans. User complaints are still thin. | Same |
| **Ramp: feasibility** | "Credible statistics are the hard part"; release pipelines are Enterprise-only | Better. A Flagsmith experiment already has a rollout percentage you can change while it runs, guardrail directions on metrics, a Bayesian engine, and pause and complete endpoints. You need neither release pipelines nor your own statistics. | **Stronger** |
| **Ramp: novelty** | LaunchDarkly shipped guarded releases | Slightly worse. GrowthBook Safe Rollouts has the same shape, and Statsig has Safeguards. It is new for Flagsmith, and nobody found does it with a human approving each step. | Slightly weaker |
| **Triage: demand** | GitLab on-call matched a spike to a flag by eye | Weaker for this audience. In that incident, finding the flag took about three minutes. The other 30 minutes were alert lag. A tool that watches after a change would have saved far more than a tool that explains after an alert. | **Weaker** |
| **Triage: feasibility** | Audit logs not in MCP; free-tier access unconfirmed | Worse. Flagsmith's source code limits audit-log reads to zero days on the free plan and on open-source self-hosting, so the endpoint should return nothing there. You would have to record your own change journal from webhooks. It also needs an outside alert source. | **Weaker** |
| **Triage: novelty** | Exists only for LaunchDarkly, recommend-only | Weaker. Rootly has a read-only LaunchDarkly connector that does this correlation, and Datadog lets a person switch a LaunchDarkly flag off from its change timeline. Still new for Flagsmith. | Weaker |

### Why the ramp wins

1. **It is on theme.** The hackathon is about Flagsmith's Experimentation product. The ramp uses experiments as a safety mechanism: control group against treatment group, with a "must not increase" metric. Triage does not touch experiments at all.
2. **The evidence is better.** A ramp compares users who got the change with users who did not, at the same moment. Triage only has timing: "this flag changed five minutes before the alert". With five flags in a demo project, that ranking is a sort by timestamp, and a judge will see that.
3. **It fits the judging line by line.** Uses the CLI and API. Saves the waiting and watching (GitLab asks for at least 15 minutes per step `[gl-template]`). A human approves every increase in exposure. The output is one short brief per step.
4. **It works on the free tier and on open source**, as far as the docs say. Triage's main data source does not.

### One product or two

One. Both need the same four parts: a record of what changed in Flagsmith, a way to read a health signal, a rule that relates the two, and one approved flag write. They differ in how good the evidence is:

- **Ramp:** the suspect is known in advance (the flag being ramped) and there is a control group.
- **Triage:** the suspect is unknown and there is no control group.

So build the ramp. Put the useful fifth of triage inside it as an "other changes during this step" panel in every brief. Leave alert-driven triage as a stretch mode that reuses the same journal, the same approval step and the same write.

### Candid notes

- Neither idea is as fresh as the experiment referee (idea 1). The ramp shares most of its API surface with it, so if idea 1 is the main build, the ramp is roughly a second mode of the same tool.
- Some other entrants will attempt "auto-rollback for Flagsmith" with a simulated error feed and a fixed threshold. The ramp only stands out if it uses a concurrent control group, refuses to advance on thin data, and says what it could not have detected.
- The whole plan depends on a beta product. Section 5.6 lists what to test before writing any agent code, and section 6 gives a fallback that avoids experiments entirely.

### The pitch to a judge, in four sentences

Rolling a feature out to 1%, then 10%, then 50% means someone changes a number, waits fifteen minutes, stares at a dashboard and guesses whether the error rate looks normal, five or six times per feature. When nobody is watching, a bad flag can run for half an hour before an alert fires, which is what happened at GitLab in 2022. This agent runs the ramp as a Flagsmith experiment, compares errors for users who got the change against users who did not, and writes a short brief at each step. It never increases exposure without a person saying yes, and it tells that person how small a problem it could have seen.

---

## 2. The problem for a newcomer

### 2.1 Glossary

| Term | Plain meaning |
|---|---|
| **Feature flag** | A named switch read by your code at run time. Changing it changes behaviour without a deploy. |
| **Environment** | A separate copy of flag settings, usually Development, Staging and Production. |
| **Identity** | Flagsmith's word for a known user. Your app calls `identify("user_42")` so Flagsmith can give that user consistent values. |
| **Segment** | A rule that selects a group of identities, for example "plan is pro" or "30% of users". |
| **Segment override** | A flag value that applies only to identities in a segment, instead of the environment default. |
| **Percentage rollout** (staged rollout) | Turning a feature on for a share of users and raising the share over time. |
| **% Split** | Flagsmith's segment rule for a percentage. It hashes the identity so a user stays in or out consistently `[fs-pct]`. |
| **Ramp, ladder** | The sequence of percentages, for example 1, 10, 25, 50, 75, 100 `[gl-controls]`. |
| **Soak time** | How long you wait at one step before deciding. |
| **Canary** | The small first group that gets a change, named after the canary in a coal mine. Often used for deploys; the same idea applies to flags. |
| **Control and treatment** | Control gets the old behaviour, treatment gets the new one. Comparing them at the same time removes "it was just a busy hour" explanations. |
| **Guardrail metric** | A number you do not want to get worse, such as error rate. Different from a goal metric you hope to improve. |
| **Kill switch** | A flag whose job is to turn something off quickly. Also used as a verb: to kill a feature. |
| **Rollback** | Undoing the change. For a flag, setting it back to off or to 0%. |
| **Multivariate flag** | A flag with several named values (variants), each given a share of users. Flagsmith experiments run on these. |
| **Experiment** | In Flagsmith: a multivariate flag, plus events from your app, plus a statistics engine that compares variants `[fs-exp]`. |
| **Exposure** | The record that a user was shown a variant. |
| **Event** | Something your app reports, such as `checkout_error` or `purchase`. Metrics are built from events. |
| **Win probability, credible interval** | Bayesian outputs. "97% chance treatment is worse" and "the difference is between +1.6 and +7.2 points". |
| **Sample ratio mismatch** | The split between variants is not what was configured, which means the data is broken and should not be trusted. |
| **Audit log** | The record of who changed what and when. |
| **Webhook** | An HTTP call Flagsmith makes to your server when something happens. |
| **Alert, page** | An automatic warning from a monitoring tool. A page is an alert that wakes a person. |
| **On-call** | The engineer responsible for responding to pages during a shift. |
| **Incident, postmortem** | An incident is a production problem being worked on. A postmortem is the written account afterwards. |
| **DRI** | "Directly responsible individual". GitLab's name for the engineer who owns a rollout `[gl-template]`. |
| **Change request** | A flag change that needs a second person's approval before it applies. Paid plans only in Flagsmith (round one, note 01). |
| **Feature versioning (v2)** | A Flagsmith environment setting that stores every flag change as a version. Turning it on cannot be undone, and it changes which API endpoints accept writes `[fs-versioning]`. |

### 2.2 Today, by hand: the rollout ramp

**Role:** the engineer who built the feature. **Situation:** Priya has shipped a new checkout flow behind the flag `new_checkout`. The code is deployed and off. She wants it on for everyone by the end of the day without breaking payments.

This walk-through follows GitLab's documented process, because it is the most detailed public one `[gl-template]` `[gl-controls]`.

| # | Step | What she actually does | Time |
|---|---|---|---|
| 1 | Open the rollout issue | Fill in the template: flag name, owner, team channel, what could go wrong, which dashboards to watch | 10-20 min |
| 2 | Pre-checks | Confirm the code is deployed, no change-lock period applies, no severe incident is open, and tell the support channel if users will see the change. GitLab's chat command refuses to run during a severity 1 or 2 incident `[gl-controls]` | 5-10 min |
| 3 | Non-production first | `/chatops gitlab run feature set <flag> 50 --actors --dev --pre --staging --staging-ref`, then `true`; check Sentry for exceptions | 10-30 min |
| 4 | First production step | `/chatops gitlab run feature set <flag> 1 --actors` in `#production`, then paste the result into the team channel | 2 min |
| 5 | Wait and watch | The template says wait at least 15 minutes between steps and watch the dashboards. She keeps the error-rate graph and an exceptions search open | 15 min or more of attention |
| 6 | Repeat | Same again at 10, 25, 50 and 75. The docs say the wait can be minutes for some features and hours or days for others | 4 more rounds |
| 7 | Before 100% | Docs updated, breaking changes announced, change-management issue if needed | 10-30 min |
| 8 | Global | `/chatops gitlab run feature set <flag> true`. Later: a cleanup merge request and `feature delete` | 2 min, plus cleanup |

Rollback at any point is one command: `/chatops gitlab run feature set <flag> false`.

**Total:** six production steps at the 15-minute minimum is 90 minutes of waiting that needs attention, plus 30 to 60 minutes of paperwork. That is arithmetic on GitLab's stated minimum, not a measured figure. Round one counted roughly 26 to 30 checklist items in the template.

**The same chore in Flagsmith's own UI** is three documented steps: create a segment with a % Split rule, attach it to the flag as a segment override, then raise the % Split value gradually and remove the override if something goes wrong `[fs-pct]`. Flagsmith gives no help with the waiting or the watching.

**Where it goes wrong, with real cases**

- **Nobody is watching.** GitLab, 13 April 2022: a flag was enabled at 20:25 UTC, errors rose at 20:26, alerts fired about 30 minutes later, and the flag was disabled at 21:04. About 8% of one class of Git requests failed for 38 minutes. The corrective action was to watch a dashboard for at least 10 minutes after enabling any flag `[gl-6832]`.
- **The steps were taken but nothing was checked between them.** OpenAI, 16 March 2023: a flag went 1%, 50%, 100% and the failure was noticed only at 100% (round one, note 06).
- **A partial rollout that was not partial in effect.** GitHub, 15 September 2025: a partial flag rollout to a rate limiter blocked 100% of Copilot requests for 25 minutes. The fix was reverting the flag; the follow-up was traffic anomaly monitors `[gh-sep25]`.
- **Eyeballing has no control group.** Priya compares now with twenty minutes ago. If traffic changed in between, she cannot tell a regression from a busy period. None of the manual processes above include a comparison against users who did not get the change.
- **The first step proves less than it seems.** At 1% of traffic, few users have seen the feature, so only a severe problem is visible. I found no manual process that says how small a problem could have been missed.

### 2.3 Today, by hand: incident triage

**Role:** the on-call engineer. **Situation:** the GitLab incident above, seen from the other side `[gl-6832]`. All times UTC.

| # | Time | Step | What happened |
|---|---|---|---|
| 1 | 20:58 | Get paged | Several alerts fired together and flooded the channel. The on-call engineer declared a severity 1 incident |
| 2 | 21:00 | Check how bad it is | The site was responding, so this was not a full outage |
| 3 | 21:01 | Ask "what changed?" | Opened the triage dashboard. A feature-flag annotation on the graph lined up with the start of the errors. The write-up says the suspicion formed in under a minute |
| 4 | 21:01 | Find the person | Contacted the engineer who had enabled the flag |
| 5 | 21:04 | Flip it | Flag disabled |
| 6 | 21:06-21:12 | Confirm | Severity lowered, error rates back to normal, incident marked mitigated |
| 7 | Later | Write it up | Timeline, impact, corrective actions |

**What this case actually shows**

- Identification took three minutes because GitLab had already built the plumbing: every flag change is logged to an issue, written to a searchable log, and posted as an annotation on Grafana dashboards `[gl-controls]`.
- The expensive part was the 30 minutes before anyone was paged. A triage agent starts at the page, so it could have saved a few of the last six minutes. A watcher that started at the flag flip could have saved most of the first thirty.
- Flagsmith already ships the equivalent plumbing as integrations: flag changes go to Grafana as annotations, to Datadog's event stream, and to Sentry's change tracking (section 5.3).

**Where it goes wrong when the plumbing is missing**

- **The flag is not suspected at all.** GitLab delivery issue 2688: flag toggles broke QA tests, the team blamed a flaky test, and automatic deploys were blocked for much of a working day (round one, note 06).
- **There is no record.** In one academic survey only 60% of teams logged flag changes (round one, note 06).
- **Asking in chat.** "Did anyone flip anything?" is the common fallback (round one, note 06).

---

## 3. Sub-problems

### 3.1 Rollout ramp

| Sub-task | How often | Tedious? | Risk if skipped | Automatable? | Who already automates it |
|---|---|---|---|---|---|
| Write the plan: ladder, soak time, what to watch, how to roll back | Once per flag | Medium | Nobody knows what "bad" looks like | Draft: yes. Final say: human | LaunchDarkly release plans (round one); GrowthBook ramp schedule `[gb-safe]` |
| Pre-flight: code deployed, no freeze, no open incident, nothing else changing | Once per rollout | Low, easy to forget | High | Partly; needs other systems | GitLab's chat command blocks during severe incidents `[gl-controls]` |
| Change the percentage | Every step | Trivial | Wrong flag, wrong environment, 0 to 100 by typo | Fully | Everyone |
| Wait out the soak | Every step | High: 15 minutes or more of half-attention | The OpenAI case | Fully | LaunchDarkly, GrowthBook, Statsig, Argo Rollouts, Flagger |
| Decide whether the metric is worse | Every step | High, and it is guesswork without a control group | The GitLab case | Yes, if there is a control group and enough data | LaunchDarkly and GrowthBook with sequential tests; Argo and Flagger with fixed thresholds |
| Announce and record each step | Every step | Medium | Triage is harder later | Fully | GitLab chat-ops log; Flagsmith's Slack, Grafana and Datadog integrations |
| Decide advance, hold or roll back | Every step | Low | - | Should stay human for increases | Vendors mostly automate it |
| Roll back | Rare | Trivial to do, slow to decide | Very high when slow | Yes, as a pre-agreed brake | GrowthBook (automatic) `[gb-safe]`; LaunchDarkly (optional) `[ld-guarded]`; Statsig `[statsig-safeguards]` |
| Finish: ship to everyone, open the cleanup ticket | Once per flag | Low, often forgotten | Stale flags | Partly | LaunchDarkly Release Autopilot (round one) |

The two rows that cost the most and are least covered on Flagsmith are **waiting** and **deciding whether the metric is worse**.

### 3.2 Incident triage

| Sub-task | How often | Tedious? | Risk if skipped | Automatable? | Who already automates it |
|---|---|---|---|---|---|
| Notice something is wrong | Every incident | - | - | Outside this tool | Monitoring and alerting tools |
| Fix the time window: when did it start? | Every incident | Low | Wrong suspects | Yes | Any alert payload |
| Collect changes in the window: deploys, flag flips, config | Every incident | High across several tools | The flag is never suspected | Yes | Datadog Change Tracking `[dd-change]`; Rootly `[rootly-ld]`; Sentry; GitLab annotations; Flagsmith integrations push the events out |
| Rank suspects | Every incident | Judgment | Wrong flag flipped | Partly. Timing alone is weak | Rootly: timing against the audit log. AWS DevOps Agent: method not stated `[ld-aws]` |
| Reach the person who made the change | Every incident | Medium | Slower confirmation | Yes, if the record has an author | - |
| Decide, then flip the right flag in the right environment | Every incident | Low | Very high if wrong | The flip, yes. The decision stays human | Datadog toggle for LaunchDarkly flags `[dd-change]`; Unleash `kill_switch` tool (round one) |
| Confirm recovery, or undo and try the next suspect | Every incident | Medium | A wrong fix stays in place | Yes | - |
| Write the timeline | Every incident | High | Poor postmortem | Yes | Incident tools |

---

## 4. Evidence

Ratings: **Strong** = several independent first-hand sources. **Medium** = one detailed first-hand source or several weaker ones. **Thin** = single comments or vendor claims only.

### 4.1 Rollout ramp

**First-hand accounts**

| Source | What it shows | Status |
|---|---|---|
| GitLab rollout issue template, https://gitlab.com/gitlab-org/gitlab/-/raw/master/.gitlab/issue_templates/Feature%20Flag%20Roll%20Out.md | The steps, the exact commands, the 15-minute minimum wait | Verified |
| GitLab flag controls docs, https://docs.gitlab.com/development/feature_flags/controls/ | Ladder of 1, 10, 25, 50, 75, 100; waits from minutes to days; automatic logging and incident block | Verified |
| GitLab incident 6832, https://gitlab.com/gitlab-com/gl-infra/production/-/issues/6832 | Flag enabled, alerts 30 minutes late, corrective action "watch for 10 minutes" | Verified |
| GitHub availability report, September 2025, https://github.blog/news-insights/company-news/github-availability-report-september-2025/ | Partial flag rollout blocked all Copilot requests for 25 minutes; reverted; follow-up is anomaly monitors. Detection time not stated | Verified |
| OpenAI status, 16 March 2023, https://status.openai.com/incidents/ggd2rt03tpck | 1% to 50% to 100% with the failure seen only at the end | Round one |
| Hacker News comment 14420162 (2017), via https://hn.algolia.com/api/v1/search?query=percentage%20rollout%20dashboard&tags=comment&hitsPerPage=40 | A commenter's team runs automated rollouts that shift traffic gradually, compare error rates between versions, and reset to 0% on trouble. Argues monitoring should not depend on people watching dashboards | Verified, single commenter |
| Hacker News comment 50393827 (2026) | Automated rollback in an in-house setup saved the team several times | Round one, single commenter |

**Vendor material**

| Source | What it shows | Status |
|---|---|---|
| Flagsmith percentage rollout docs, https://docs.flagsmith.com/managing-flags/rollout/rollout-by-percentage | The ramp in Flagsmith is manual: raise the % Split value yourself | Verified |
| LaunchDarkly guarded rollouts, https://launchdarkly.com/docs/home/releases/guarded-rollouts.md | A vendor sells this on "certain plans" | Verified |
| GrowthBook Safe Rollouts, https://docs.growthbook.io/features/safe-rollouts | Same, on Pro and Enterprise | Verified |
| Statsig Safeguards, https://docs.statsig.com/feature-flags/safeguards-overview | Same, on Pro and Enterprise | Verified |
| Firebase Remote Config rollouts, https://firebase.google.com/docs/remote-config/rollouts | Ramp steps are developer decisions | Round one |
| Vercel flags post, https://vercel.com/blog/vercel-flags-platform-native-feature-flags | Vercel's own ladder: 5, 10, 25, 50% at six hours each | Round one |
| Flagsmith MCP launch blog, https://flagsmith.com/blog/flagsmith-mcp-server | Flagsmith itself lists "start a canary, schedule a ramp" as things to prompt for | Round one |

**Honest rating: Medium to Strong that the chore exists and is manual. Thin on users complaining about it.** I found no forum thread where someone says ramping is painful. Of three Hacker News searches that covered ramping, two returned nothing and one returned a single relevant comment. The demand evidence is the documented process, the incidents, and the fact that three vendors charge for the automation.

### 4.2 Incident triage

**First-hand accounts**

| Source | What it shows | Status |
|---|---|---|
| GitLab incident 6832 (URL above) | The on-call engineer found the flag from a dashboard annotation in about three minutes | Verified |
| GitLab delivery issue 2688, https://gitlab.com/gitlab-com/gl-infra/delivery/-/issues/2688 | Flag toggles misread as a flaky test; deploys blocked for much of a day | Round one |
| Hacker News comment 37480456 (2023), via https://hn.algolia.com/api/v1/search?query=feature%20flag%20outage%20flipped&tags=comment&hitsPerPage=40 | A commenter has seen outages resolved by switching off a flag that had been left in production for months. About mitigation, not about finding the cause | Verified, single commenter, partial match |
| Hacker News thread 30114856 | One commenter says about a third of incidents at a large company traced to flag misuse; another had timestamps but no record of who and why | Round one, single commenters |

**Vendor material**

| Source | What it shows | Status |
|---|---|---|
| Datadog Change Tracking, https://docs.datadoghq.com/change_tracking/feature_flags/ | Flag changes on service timelines; a person can switch a LaunchDarkly flag off from there | Verified |
| Rootly LaunchDarkly connector, https://docs.rootly.com/ai/connectors/launchdarkly.md | Correlates incident start with the flag audit log; read-only | Verified |
| LaunchDarkly and AWS DevOps Agent, https://launchdarkly.com/blog/feature-flags-aws-devops-agent/ | Agent recommends a flag to disable; a human does it; method not explained | Verified |
| Flagsmith Grafana, Datadog and Sentry integrations (URLs in Appendix C) | Flagsmith already pushes flag changes into these tools | Verified |

**Honest rating: Medium.** One detailed case (GitLab 6832), one supporting case (2688), and broad vendor activity. The detailed case cuts against the idea: the hard part was the alert delay, not the identification. Beyond GitLab I found no first-hand account of a team struggling to find which flag caused an incident. Reddit was not reachable, and that is where such accounts would most likely be.

---

## 5. Flagsmith feasibility, verified

### 5.1 Five facts that changed the design

1. **An experiment has its own rollout percentage, and it can be changed while the experiment runs.** The docs say "The rollout percentage can still be edited from the experiment page" `[fs-exp-create]`. The API call is `PATCH /api/v1/environments/{environment_api_key}/experiments/{experiment_id}/rollout/` with `rollout_percentage` `[spec]`.
2. **Guardrails are a built-in idea.** When a metric is attached to an experiment it takes an `expected_direction` of `increase`, `decrease`, `not_increase` or `not_decrease` `[spec]`. The statistics page says this sorts metrics into goals and guardrails `[fs-exp-stats]`.
3. **The audit log cannot be read on the free plan or on open-source self-hosting.** The view filters to the last `audit_log_visibility_days` days `[src-audit-views]`. That value defaults to `0` `[src-sub-meta]`, and the free-plan settings do not override it `[src-sub-const]`. The free plan and unlicensed self-hosted installs both use the free-plan settings `[src-org-models]`. Zero days means nothing is returned. This is read from source through a summarising tool, so **TEST ON DAY ONE**.
4. **The experiment results response is not what the spec says.** The spec lists the response of `GET .../experiments/{id}/results/` as the `Experiment` object `[spec]`. The serializer in source returns `as_of`, `last_error_at`, `refresh_requested_at`, `payload` and `is_final` `[src-exp-ser]`. The statistics are inside `payload`, whose shape is defined nowhere I could reach. **TEST ON DAY ONE.**
5. **Results refresh at most once every five minutes** `[fs-exp-analyse]`, and a variant shows "Collecting data" until it has 50 identities, plus 5 conversions for conversion-type metrics `[fs-exp-stats]`. No soak step can be shorter than that.

### 5.2 How a percentage rollout is done in Flagsmith: three ways

**Way A: % Split segment and a segment override. This is the documented way** `[fs-pct]`.

- Needs identities. A user who is not identified is never in the split.
- The split hashes the segment ID with the identity ID to a number between 0 and 1 and compares it with the percentage. Raising the percentage keeps existing users in.
- API calls, all from `[spec]`:

| Action | Call | Notes |
|---|---|---|
| Create the segment | `POST /api/v1/projects/{project_pk}/segments/` (MCP tool `create_project_segment`) | Body `Segment`: `name`, `rules[]`. A rule has `type` (`ALL`, `ANY`, `NONE`), nested `rules[]`, and `conditions[]`. A condition has `operator`, `property`, `value`. The operator for a split is `PERCENTAGE_SPLIT` |
| Attach it, environment without v2 versioning | `POST /api/v1/environments/{environment_api_key}/features/{feature_pk}/create-segment-override/` (MCP `create_segment_override`) | Body: `feature_state_value` (required; `type`, `string_value`, `integer_value`, `boolean_value`), `enabled`, `feature_segment` with `segment` and optional `priority` |
| Attach it, environment with v2 versioning | `POST /api/v1/environments/{environment_pk}/features/{feature_pk}/versions/` (MCP `create_environment_feature_version`) | Body: `feature_states_to_create` (segment overrides only), `publish_immediately`, optional `live_from` |
| Either kind, one call (experimental) | `PATCH /api/__future__/environments/{environment_key}/features/{feature_id}/` | Body: `environment_default` (`enabled`, `value`, `variants`) and `segment_overrides[]` (`segment.id`, `enabled`, `priority`, `value`, `variants`). Tagged `experimental`; not an MCP tool |
| **Change the percentage** | `GET` then `PUT /api/v1/projects/{project_pk}/segments/{id}/` (MCP `update_project_segment`) | Send the whole segment back with the `PERCENTAGE_SPLIT` condition's `value` changed. A `PATCH` also exists but is not an MCP tool |
| Roll back | `DELETE /api/v1/features/feature-segments/{id}/` (MCP `delete_feature_segment`, non-v2 only), or `DELETE /api/__future__/environments/{environment_key}/features/{feature_id}/segment-overrides/{segment_id}/`, or disable the flag | |

- **TEST ON DAY ONE:** the exact nesting of `rules` and `conditions` for a split, and whether a `PUT` without the existing condition `id` values recreates them. Create one in the UI, `GET` it, and copy the shape.
- A segment belongs to the project, not the environment. Editing its percentage changes every environment that uses it. Use one segment per flag and environment.

**Way B: multivariate weights.**

- A multivariate flag gives each variant a `percentage_allocation` (`MultivariateFeatureStateValue`: `multivariate_feature_option`, `percentage_allocation`) `[spec]`. The CLI's `flag update` sets variant weights (round one, note 01).
- Workable, but changing weights mid-flight moves the boundary between variants. The rollout docs do not mention it as a rollout method.

**Way C: an experiment's rollout. Recommended.**

- `PATCH /api/v1/environments/{environment_api_key}/experiments/{experiment_id}/rollout/` `[spec]`. Body `PatchedExperimentRollout`: `enabled`, `rollout_percentage` (0 to 100 `[src-exp-ser]`), `feature_state_value` (`type`, `value`), `multivariate_feature_state_values[]` (`multivariate_feature_option`, `percentage_allocation`), `audience` (`match`, `segment_ids`, at most one segment).
- The spec's description: it sets the percentage of eligible identities enrolled, the variant weights, and optionally the audience; the audience can only change before the experiment starts serving.
- "Identities outside the rollout keep the flag's normal behaviour" and are not counted `[fs-exp-create]`.
- Not an MCP tool. Neither are start, pause, complete or refresh. Use the REST API or `flagsmith api <path>`.
- Consequence: with one treatment variant at a 50/50 split, treatment reaches half of the enrolled share. At 100% enrolled, half of users have the feature. Shipping to everyone is the `complete` call. GrowthBook's Safe Rollouts work the same way: monitored steps split 50/50 and stop at 50% `[gb-safe]`.
- Consequence: the flag is locked while the experiment runs, and a flag can be in only one active experiment `[fs-exp-create]`.

### 5.3 Scheduling, Feature Health, audit log, webhooks, integrations

**`live_from` scheduling**

- The field exists and is writable on feature states (`FeatureStateSerializerBasic.live_from`), on new versions (`EnvironmentFeatureVersionCreate.live_from`), and on the publish call (`POST .../versions/{id}/publish/` with `live_from`) `[spec]`.
- Docs: "Scheduled flags are available only for our Scale-up and Enterprise plans" `[fs-sched]`. The pricing page lists Scheduled Flags under Start-Up `[fs-pricing]`. The two disagree.
- Whether the API rejects `live_from` on the free plan: not documented. **TEST ON DAY ONE**, though the design does not need it. The agent keeps its own timer.

**Feature Health**

- What it is: "Feature health enables you to monitor observability metrics within Flagsmith" `[fs-health]`. An outside tool tells Flagsmith a feature is unhealthy, and Flagsmith shows that status.
- Providers: `Webhook` and `Grafana` are the only two values in the spec `[spec]`. The Grafana provider also takes Prometheus Alertmanager alerts `[fs-health]`.
- It does not switch anything off. The page's only automatic use is "A Release Pipeline can use Feature Health as a kill switch" `[fs-health]`, and release pipelines are paid (round one).
- Calls `[spec]`:
  - Create a provider: `POST /api/v1/projects/{project_pk}/feature-health/providers/` with `{"name": "Webhook"}`. The response includes `webhook_url`.
  - Report status: `POST /api/v1/feature-health/{path}`. Webhook provider body `[fs-health]`: `feature` (required), `status` (`healthy` or `unhealthy`, required), `environment` (optional), `reason` with `text_blocks[]` (`text`, `title`) and `url_blocks[]` (`url`, `title`).
  - Grafana: add the label `flagsmith_feature` (required) and `flagsmith_environment` (optional) to the alert rule, and send it to the webhook contact point `[fs-grafana]`.
  - Read events: `GET /api/v1/projects/{project_pk}/feature-health/events/` (MCP `get_feature_health_events`). Fields: `id`, `created_at`, `environment`, `feature`, `provider_name`, `reason`, `type` (`UNHEALTHY`, `HEALTHY`).
- Plans: the page states none and ends "Need help or want to join the Beta?" `[fs-health]`. Whether it is switched on for a free cloud account or a default open-source install: **TEST ON DAY ONE**.

**Audit log API**

- Paths `[spec]`: `GET /api/v1/audit/`, `GET /api/v1/projects/{project_pk}/audit/`, `GET /api/v1/organisations/{organisation_pk}/audit/`, each with `/{id}/` for one entry.
- Filters: `environments` (list of IDs), `project`, `organisation`, `is_system_event`, `is_organisation_level`, `search` (3 to 256 characters, matched against the log text), `page`, `page_size`. **There is no date filter.**
- List fields: `id`, `created_date`, `log`, `author`, `organisation`, `environment`, `project`, `related_object_id`, `related_object_uuid`, `related_object_type`, `is_system_event`. The single-entry call adds `change_details[]` (`field`, `old`, `new`) and `change_type` (`CREATE`, `UPDATE`, `DELETE`, `UNKNOWN`).
- `related_object_type` values in the docs: `FEATURE`, `FEATURE_STATE`, `SEGMENT`, `ENVIRONMENT`, `CHANGE_REQUEST`, `EDGE_IDENTITY`, `IMPORT_REQUEST`, `EF_VERSION`, `FEATURE_HEALTH`, `RELEASE_PIPELINE` `[fs-audit]`.
- Recorded events include flag state changes, segment rule updates, segment override reordering and identity overrides `[fs-audit]`.
- Not in the MCP server: none of these operations carries the `mcp` tag `[spec]`.
- **Plan gating:** see fact 3 in section 5.1. Free cloud and unlicensed self-hosted should see nothing. Scale-Up is advertised as "Unlimited Audit Log History" `[fs-pricing]`. Start-Up takes its value from billing metadata I could not see. Result order is not set in the view `[src-audit-views]`.

**Webhooks**

| Kind | Configure | Fires on | Payload | Plan |
|---|---|---|---|---|
| Environment webhook | `POST /api/v1/environments/{environment_api_key}/webhooks/` with `url`, `enabled`, `secret` `[spec]` | `FLAG_UPDATED` when a feature is created, when its value or state changes in the environment, and when it is overridden for an identity or a segment `[fs-envsettings]`. On v2 environments also `NEW_VERSION_PUBLISHED`, once per published version `[fs-versioning]` | `event_type`, `data.changed_by`, `data.timestamp`, `data.new_state` and `data.previous_state` (`enabled`, `environment`, `feature`, `feature_segment`, `feature_state_value`, `identity`, `identity_identifier`, `multivariate_feature_state_values`) `[fs-envsettings]` | Not stated |
| Organisation (audit log) webhook | `POST /api/v1/organisations/{organisation_pk}/webhooks/` with `url`, `enabled`, `secret` `[spec]` | Each audit log entry as it is written `[fs-audit]` | `created_date`, `log`, `author`, `environment`, `project`, `related_object_id`, `related_object_uuid`, `related_object_type` `[fs-audit]`. A third-party guide says the code wraps it as `AUDIT_LOG_CREATED` `[hookdeck]` | Not stated |
| Identity webhook | An integration `[fs-identity-webhook]` | Every time an SDK fetches flags for an identity | Flags, traits, segments | Not stated |

- All three sign the body with HMAC-SHA256 in `X-Flagsmith-Signature` when a secret is set `[fs-envsettings]` `[fs-audit]`.
- Editing a segment's rules is not in the environment webhook's trigger list. So a ramp done by editing a % Split value would probably not produce a `FLAG_UPDATED` event. Inferred from the list; **TEST ON DAY ONE**.
- The pricing page shows "3rd Party Integrations" from Start-Up up, and the fetch could not read the marks for the free column `[fs-pricing]`. Whether environment and organisation webhooks deliver on the free plan: **TEST ON DAY ONE**. The organisation webhook matters most: if it delivers on free, it is an audit trail you can record yourself.

**Integrations that push flag changes outward**

| Tool | What Flagsmith does | Source |
|---|---|---|
| Grafana | Sends flag change events as organisation-level annotations tagged `flagsmith`, with project, environment and custom tags. Separately, acts as a Feature Health provider | `[fs-grafana]` |
| Datadog | Sends flag change events to the Datadog event stream. Set up with an API key and base URL. A second mode sends identity flag values to Datadog RUM through the JavaScript SDK | `[fs-datadog]` |
| Sentry | Change tracking: flag changes go to Sentry's generic feature-flag webhook, one environment at a time. Evaluation tracking: evaluated flags attached to Sentry events, only through the OpenFeature provider | `[fs-sentry]` |
| New Relic | Listed. Config fields `base_url`, `api_key`, `app_id` under `/api/v1/projects/{project_pk}/integrations/new-relic/` | `[fs-integrations]` `[spec]`; docs page not opened |
| Dynatrace | Listed. Config fields `base_url`, `api_key`, `entity_selector` under `/api/v1/environments/{environment_api_key}/integrations/dynatrace/` | Same; docs page not opened |
| Slack | Listed. Config `channel_id`, `enabled` under `/api/v1/environments/{environment_api_key}/integrations/slack/` | Same; docs page not opened |

What this means: Flagsmith already covers "show flag changes on my graphs", which is what made GitLab's triage fast. It has nothing that reads a signal back and proposes an action. Feature Health is the nearest thing, and it only records a status.

### 5.4 Experimentation as the source of truth

| Need | What exists | Source |
|---|---|---|
| Status | "Experimentation is in beta." | `[fs-exp]` |
| Send events | SDK option `enableEvents` (JavaScript) or `enable_events=True` (Python). `getExperimentFlag(name)` records the exposure. `trackEvent(name, {value})` records an event. Batches flush every 10 seconds; events still buffered at exit are dropped | `[fs-exp-run]` |
| Raw endpoint | `POST /api/v1/events/` with the environment key. Body `events[]`, each with `event` and `timestamp` (required), `feature_name`, `identifier`, `value`, `traits`, `metadata`. Returns 202 with `accepted` and `rejected` | `[spec]` |
| SDKs with events | JavaScript, React, Python, Java, Node.js, Go, Flutter | `[fs-exp]` |
| Create a metric | `POST /api/v1/environments/{environment_api_key}/experiment-metrics/` (MCP `create_metric`). `name`, `aggregation` (`count`, `sum`, `mean`, `occurrence`), `direction` (`up`, `down`, `informational`), `definition` (`version: 1`, `event`) | `[spec]` `[fs-exp-agent]` |
| Create an experiment | `POST /api/v1/environments/{environment_api_key}/experiments/` (MCP `create_experiment`). `feature`, `name`, `hypothesis`, `metrics[]` (`metric`, `expected_direction`), `experiment_rollout` (`enabled`, `rollout_percentage`, `feature_state_value`, `multivariate_feature_state_values[]`) | `[spec]` `[fs-exp-agent]` |
| Start, pause | `POST .../experiments/{id}/start/`, `POST .../experiments/{id}/pause/` | `[spec]` |
| Ramp | `PATCH .../experiments/{id}/rollout/` | `[spec]` |
| Read | `POST .../results/refresh/` then `GET .../results/` and `GET .../exposures/` (MCP `get_experiment_results`, `get_experiment_exposures`). Response: `as_of`, `last_error_at`, `refresh_requested_at`, `payload`, `is_final` | `[spec]` `[src-exp-ser]` |
| End | `POST .../experiments/{id}/complete/` with `rollout_decision` (`control`, `variant`, `disable`) and `rollout_variant` when the decision is `variant`. The rollout override is removed. Once ended it cannot be restarted | `[spec]` `[fs-exp-create]` |
| What results show | Per variation against control: exposures, the metric value, delta, a 95% credible interval, win probability | `[fs-exp-analyse]` |
| Built-in health checks | Sample ratio mismatch warning once there are 100 identities; "Collecting data" below 50 identities per arm; identities seen in two variants are excluded | `[fs-exp-stats]` |
| Peeking | The docs say checking early is safe: "peeking doesn't inflate your error rate" | `[fs-exp-stats]` |
| Open source | `EXPERIMENTATION_ENABLED=true` on the API. Works in open source "with no edition restriction". Events can be stored in Flagsmith's own Postgres database, labelled "For evaluating experimentation only". SDKs must be pointed at the local events URL | `[fs-exp-selfhost]` |
| Free cloud | The pricing page gives the free plan a quota of users in experiments (round one). It lists "A/B and MVT Testing" from Start-Up, with the free column unreadable `[fs-pricing]`. **TEST ON DAY ONE** |

### 5.5 Call table for the recommended agent

Base URL `https://api.flagsmith.com`, header `Authorization: Api-Key <key>` (round one, note 01). The CLI equivalent of any row is `flagsmith api <path>`, with `--input -` to send a JSON body `[fs-exp-agent]`. I did not verify the CLI's flag for choosing the HTTP method; run `flagsmith api --help`.

| # | Agent step | Call | Read or write | Status |
|---|---|---|---|---|
| 1 | Find the flag and its variants | `GET /api/v1/projects/{project_pk}/features/?search=<name>` (MCP `list_project_features`); `GET /api/v1/projects/{project_pk}/features/{feature_pk}/mv-options/` (MCP `list_feature_multivariate_options`) | Read | Verified in spec |
| 2 | Check the environment's write mode | `GET /api/v1/environments/{api_key}/`, field `use_v2_feature_versioning` | Read | Field verified in spec |
| 3 | Check the warehouse | `GET /api/v1/environments/{environment_api_key}/warehouse-connections/`; status is one of `created`, `pending_connection`, `connected`, `errored` | Read | Verified in spec and `[fs-exp-agent]` |
| 4 | Check no experiment is running on the flag | `GET /api/v1/environments/{environment_api_key}/experiments/?status=<status>&q=<flag>` (MCP `list_experiments`) | Read | Parameters verified in spec. The spec's filter description lists `DRAFT, RUNNING, PAUSED, COMPLETED` while the status field uses lower-case `created, running, paused, completed`; try both |
| 5 | Estimate traffic | `GET /api/v1/projects/{project_pk}/features/{id}/evaluation-data/?environment_id=<id>&period=7` (MCP `get_feature_evaluation_data`) | Read | Verified in spec. Whether counts are per identity or per request: **TEST ON DAY ONE** |
| 6 | Create the guardrail metric | `POST .../experiment-metrics/` with `{"name":"checkout_error","aggregation":"occurrence","direction":"down","definition":{"version":1,"event":"checkout_error"}}` | Write, after plan approval | Fields verified. An experiment whose only metric is a guardrail: **TEST ON DAY ONE** |
| 7 | Create the experiment at the first rung | `POST .../experiments/` with `metrics:[{"metric":<id>,"expected_direction":"not_increase"}]` and `experiment_rollout.rollout_percentage: 10` | Write, after plan approval | Fields verified |
| 8 | Start | `POST .../experiments/{id}/start/` | Write, after plan approval | Verified in spec and `[fs-exp-agent]` |
| 9 | Refresh and read | `POST .../results/refresh/`, `GET .../results/`, `GET .../exposures/` | Read | Paths verified. `payload` shape and the response to an early refresh: **TEST ON DAY ONE** |
| 10 | Raise the rung | `PATCH .../experiments/{id}/rollout/` with `{"rollout_percentage": 50}` | Write, after step approval | Path and field verified. Whether a body with only that field is accepted while running, and whether enrolled users stay enrolled: **TEST ON DAY ONE** |
| 11 | Brake | `POST .../experiments/{id}/pause/` | Write, pre-authorised or approved | Path verified. What paused serving does to enrolled users: **TEST ON DAY ONE** |
| 12 | Roll back | `POST .../experiments/{id}/complete/` with `{"rollout_decision":"control"}` | Write, after approval | Verified |
| 13 | Ship | `POST .../experiments/{id}/complete/` with `{"rollout_decision":"variant","rollout_variant":<option id>}` | Write, after approval | Verified |
| 14 | Show the verdict inside Flagsmith | `POST /api/v1/feature-health/{path}` with `feature`, `status`, `environment`, `reason` | Write, status only | Body verified. Availability: **TEST ON DAY ONE** |
| 15 | Record other flag changes | `POST /api/v1/environments/{environment_api_key}/webhooks/`, then receive `FLAG_UPDATED` | Setup write | Verified. Free-plan delivery: **TEST ON DAY ONE**. Fallback: poll flag states and diff |

**Missing from Flagsmith, so the tool supplies it:** the approval step (no change requests on free or open source), the timer, the decision rule, the brief, and any record of who approved what.

### 5.6 TEST ON DAY ONE

Do these before writing agent code. About three hours. Each has a fallback.

| # | Test | How | If it fails |
|---|---|---|---|
| 1 | Experiments work on your account | Free cloud: enable the managed warehouse and note how long it stays pending | Run Flagsmith in Docker with `EXPERIMENTATION_ENABLED=true` and the Flagsmith database option |
| 2 | Shape of `payload` | Run the official setup prompt's test traffic `[fs-exp-agent]`, then save the raw `results` and `exposures` responses | If per-arm counts are missing, count events yourself (section 6) |
| 3 | Ramp while running | `PATCH .../rollout/` from 10 to 50 on a running experiment; check enrolled users keep their variant and results stay coherent | Fall back to way A (% Split) |
| 4 | Latency | Time from `trackEvent` to a changed result after a refresh; note the response to a refresh inside five minutes | Lengthen the soak |
| 5 | Pause and complete | What do enrolled users get after `pause`? After `complete` with `control`? | Use `complete` as the only rollback |
| 6 | Locked flag | Try to disable the flag while its experiment runs | Document that the experiment endpoints are the only brake |
| 7 | Guardrail semantics | For a `not_increase` metric, does win probability mean "treatment is better" or "treatment is higher"? | Compute the probability yourself from counts |
| 8 | Audit API | Change a flag, then `GET /api/v1/projects/{id}/audit/` | Expected empty on free. Use webhooks |
| 9 | Environment webhook | Create one, change a flag, edit a segment rule, change an experiment rollout; see which produce events | Poll and diff |
| 10 | Organisation webhook | Create one on the free plan; see whether audit entries arrive | Environment webhook only |
| 11 | Feature Health | `POST .../feature-health/providers/` with `{"name":"Webhook"}` | Drop row 14; it is a nicety |
| 12 | Versioning mode | Read `use_v2_feature_versioning` on the new environment | Pick the matching write endpoints for way A |
| 13 | MCP tool list | Call `tools/list` with your key | Use REST for everything |
| 14 | Request quota | Count requests used by one simulated run against the free plan's 50,000 a month | Develop against Docker, record on cloud |
| 15 | Segment write shape (way A only) | Create a % Split segment in the UI, `GET` it, `PUT` it back with a new value | - |

---

## 5b. The metric source problem

Both ideas need a signal. Four options for a four-day build.

| Option | Setup cost | What it proves | Weakness |
|---|---|---|---|
| **A. Flagsmith Experimentation events and results** | Low if test 1 passes. The app sends `checkout_error` with `trackEvent`; Flagsmith does the comparison | The whole loop stays inside Flagsmith and uses the product the hackathon is about. Comparison is treatment against control at the same time | Beta. Five-minute refresh. Needs 50 identities per arm. `payload` shape unknown. Only works for flags run as experiments |
| **B. Prometheus and Grafana in Docker** | About half a day. The app exposes counters labelled by variant; the tool queries Prometheus | A real tool that teams use. Flagsmith has a Grafana annotation integration and a Grafana Feature Health provider | You write the statistics yourself. Two more containers to keep alive during the demo |
| **C. Sentry free tier** | About half a day. Flagsmith's change tracking plus error events | Realistic for small teams. Sentry events can carry evaluated flags through the OpenFeature provider `[fs-sentry]`, which would give triage a real signal | Another account, rate limits, and getting per-variant counts out through Sentry's API is the fiddly part |
| **D. Simulated feed** | An hour. The traffic script writes counts to a file or endpoint | Nothing beyond the logic | Simulated traffic into a simulated metric looks like a toy, even though simulated traffic is allowed |
| Datadog trial | A day or more | - | Heavy for four days. Skip |

**Recommendation: A, with a thin adapter so B or D can replace it.** Write one function, `read_guardrail(run) -> {control: {users, bad}, treatment: {users, bad}, as_of, healthy}`, and make everything else depend only on that.

### Is option A technically workable?

Yes on paper. Every piece is documented or in the spec: event ingestion, a metric with the `occurrence` aggregation, a `not_increase` direction, a rollout percentage that can change mid-run, per-arm results, and pause and complete calls. What is not documented is the shape of the results payload, how fast events reach results, and what pausing does. Those are tests 2, 4 and 5.

### What the statistics need for a credible "this regressed, pause" call

1. **A concurrent control group.** Compare users who got the change with users who did not, over the same minutes. Before-and-after comparisons confuse a regression with a busy period. An experiment gives this for free.
2. **Count users, not requests.** Users are what was randomly assigned. One user in a retry loop should count once. Use the `occurrence` aggregation: the share of users with at least one error.
3. **Decide the metric, direction and tolerance before starting.** They go in the plan the human approves.
4. **A minimum sample, and a statement of what could have been seen.** With about 60 users per side and a 1% base error rate, only a jump to roughly 12% is detectable. About 220 per side are needed to catch 1% becoming 5%, and about 600 to catch 1% becoming 3%. These come from the standard two-proportion sample-size formula at 5% one-sided significance and 80% power; they are my arithmetic, not from a source. The first rung of any ladder can only catch a fire. Say so in the brief.
5. **Control over repeated looks.** Checking the same data many times and stopping at the first bad reading raises false alarms. LaunchDarkly and GrowthBook use sequential tests for this reason `[ld-guarded]` `[gb-safe]`. Flagsmith's docs say peeking is safe with its Bayesian engine `[fs-exp-stats]`; many statisticians would add that a stop-on-first-crossing rule still raises false alarms.
6. **Data health first.** Do not decide on a broken split. Flagsmith's docs say of a sample ratio mismatch: "Don't act on the results" `[fs-exp-analyse]`.

### The minimum honest version

- Look **once per step**, at a time fixed in the plan. Three or four looks in total, not continuous monitoring.
- Use **Flagsmith's own numbers** for the guardrail metric if the payload has them. If not, compute them from the two pairs of counts with a Beta-Binomial model. That is about fifteen lines: draw from Beta(1 + bad, 1 + users - bad) for each side and count how often treatment is higher.
- Four verdicts, decided in code:
  - **Not enough data:** under 50 users on either side. Extend the soak. No write.
  - **Unhealthy data:** split mismatch, results older than the soak, or no exposures. Hold and tell the human.
  - **Regression:** probability that treatment is worse is 95% or more. Propose rollback.
  - **No harm seen:** anything else. Propose the next step, and state the smallest problem that could have been detected.
- The optional automatic brake uses a stricter bar: 99% and at least 100 users per side.
- Put the limits in the README: fixed looks rather than a sequential test, one metric, and no claim that "no harm seen" means "safe".

This is thinner than LaunchDarkly's or GrowthBook's method. It is defensible because it states what it does not control and because a person makes every increase.

---

## 6. Agent design

### 6.1 Recommended: the guarded ramp

**What it is.** A command-line tool, working name `ramp`, that runs one flag's rollout as a Flagsmith experiment and stops for a person at each step. A language model drafts the plan and writes the briefs. Code makes every numeric decision.

**Trigger.** A person runs `ramp start new_checkout --env production`, or asks a coding assistant to "roll out new_checkout carefully", which calls the same command.

**Inputs.**

- From the person: flag name, environment, and optionally the ladder, soak time and guardrail event name.
- From Flagsmith: the flag and its variants, warehouse status, running experiments, evaluation volume, experiment results and exposures.
- From its own journal: other flag changes in the environment, recorded from the environment webhook or by polling.

**Flow.** Approval points are marked **[APPROVAL]**.

1. **Pre-flight, read-only.** Rows 1 to 5 of the call table. Refuse to continue if the flag has no keyed variant, the warehouse is not connected, or another experiment is running on the flag.
2. **Draft the plan.** Ladder, soak, guardrail, the estimated time to reach 50 users per side at each rung, other recent changes, and the exact first call.
3. **[APPROVAL 1: the plan.]** The person approves, edits or cancels. Here they may also switch on the automatic brake. Approval covers creating the metric and experiment and starting at the first rung.
4. **Create and start.** Rows 6 to 8.
5. **Soak.** Wait the planned time. Refresh results, respecting the five-minute limit. Read results and exposures. If under 50 users per side, extend and say so. No write.
6. **Verdict in code.** One of the four from section 5b.
7. **Write the step brief.** Numbers, verdict, what could and could not have been detected, other changes during the step, and the exact next call.
8. **[APPROVAL 2 to n: each increase.]** Approve, hold longer, or roll back. No answer means hold.
9. **On a regression.** Mark the feature unhealthy in Feature Health. Propose `complete` with `control`. **[APPROVAL: rollback.]** If the brake was pre-authorised and the stricter bar is met, call `pause` first, then report and still ask about the rollback.
10. **At the top rung with no harm seen.** Propose `complete` with `variant`. **[APPROVAL: ship.]**
11. **Run report.** Timeline, numbers at each step, who approved what and when, and a reminder to remove the flag from code.

**The autonomy boundary**

| The agent does on its own | The agent stops and asks | The agent never does |
|---|---|---|
| Read anything | Start the rollout (plan approval) | Increase exposure without a recorded approval |
| Wait, refresh results, compute the verdict | Every increase in exposure | Advance on "not enough data" or "unhealthy data" |
| Extend a soak | Shipping to everyone | Touch a flag or environment that is not in the approved plan |
| Write and post briefs | Rolling back | Skip a rung |
| Mark the feature unhealthy in Feature Health (a status, not a flag change) | Overriding a regression verdict, with a typed reason | Let the language model compute or overrule the verdict |
| Pause the experiment, only if the brake was switched on at plan approval and the 99% bar is met | Anything after a failed write | Retry a failed write silently |
| | | Delete anything, or edit segments, the audience or variant weights |

The rule behind the table: **reducing exposure is the safe direction and can be pre-authorised; increasing exposure always needs a person, every time.** GrowthBook, Statsig and LaunchDarkly all offer automatic rollback `[gb-safe]` `[statsig-safeguards]` `[ld-guarded]`, which supports the first half. The second half is the choice that differs from them, and it matches the track's "a human approves changes" criterion.

**Where the human approves.** Minimum version: a terminal prompt. First stretch: one GitHub issue per rollout, where the agent posts each brief as a comment and the person replies `/approve`, `/hold` or `/rollback`. That mirrors GitLab's rollout issue and leaves a record. Every approval is written to a run log with the approver, the time and the exact call approved.

**Things to state plainly in the plan**

- The flag must be multivariate with a keyed treatment variant, and the app must read it with `getExperimentFlag`. A plain on/off flag has to be remodelled first.
- While the run is active the flag is locked in that environment.
- Users must be identified. Anonymous traffic is not enrolled.
- A Free-plan API key is full organisation admin (round one, note 01). The tool restricts itself: one flag, one environment, a fixed list of endpoints.

### 6.2 What the human reads

Numbers are illustrative.

**The plan**

```
GUARDED RAMP PLAN  -  new_checkout  -  Production                     run r-0142
Requested by priya, Tue 10:02

WHAT WILL HAPPEN
  Vehicle     Flagsmith experiment "ramp/new_checkout"
              control vs treatment, split 50/50 among enrolled users
  Ladder      10% -> 50% -> 100% of users enrolled, then ship to everyone
              (treatment reaches 5%, 25%, 50%, then 100% of users)
  Soak        at least 6 min per step; extended until each side has 50 users
  Guardrail   checkout_error  - share of users with at least one error
              must not increase
  Also shown  checkout_completed  - for information, not used to decide

CHECKS I RAN (read-only)
  ok    flag exists and has a variant "treatment" with a key
  ok    warehouse connected, last event 40 s ago
  ok    no other experiment running on this flag
  ok    about 160 identified users/min, so step 1 needs about 6 min
  note  other flags changed in Production in the last 24 h:
          search_v2      today 09:14      dev@
          promo_banner   yesterday 17:40  sam@
  note  while this runs, new_checkout is locked in Production.
        Change it from this thread, or end the experiment in Flagsmith.

WITHOUT ASKING I WILL
  wait, refresh results, work out the verdict, post a brief at each step,
  extend a soak, mark the feature unhealthy in Feature Health
I WILL ASK YOU BEFORE
  every increase in exposure, shipping to everyone, rolling back
OPTIONAL BRAKE (off unless you choose b)
  if P(treatment worse) >= 99% with 100+ users per side,
  pause the experiment first, then tell you

FIRST CALLS IF YOU APPROVE
  POST /api/v1/environments/<env>/experiment-metrics/     checkout_error
  POST /api/v1/environments/<env>/experiments/            rollout_percentage 10
  POST /api/v1/environments/<env>/experiments/<id>/start/

[a] approve   [b] approve with brake   [e] edit   [x] cancel
```

**A step with no harm seen**

```
STEP 1 of 3  -  new_checkout  -  Production  -  10% enrolled
10:11, soak 8 min (extended once: treatment had 46 users at 6 min)

VERDICT: NO HARM SEEN, WITH A LIMITED VIEW

               users   with error   rate
  control        61         1       1.6%
  treatment      58         2       3.4%

  P(treatment worse) = 71%.  I propose a rollback at 95%.
  Data as of 10:10:42.  Split 61 / 58, no mismatch.  0 users excluded.

WHAT THIS DOES AND DOES NOT TELL YOU
  With about 60 users per side I could only have caught an error rate
  above roughly 12%.  A smaller problem would not show yet.
  The next step gives about 300 per side in 6 min.

OTHER CHANGES IN PRODUCTION DURING THIS STEP
  none

PROPOSED NEXT CALL
  PATCH /api/v1/environments/<env>/experiments/418/rollout/
        {"rollout_percentage": 50}
  Effect: treatment goes from about 5% to about 25% of users.

[a] approve   [h] hold 10 more min   [r] roll back to control
```

**A step with a regression**

```
STEP 2 of 3  -  new_checkout  -  Production  -  50% enrolled
10:19, soak 6 min

VERDICT: REGRESSION.  I have not changed the flag.

               users   with error   rate
  control       304         3       1.0%
  treatment     297        16       5.4%

  Difference +4.4 points (95% interval +1.6 to +7.2).
  P(treatment worse) = 99.9%.  I propose a rollback at 95%.
  Data as of 10:18:55.  Split 304 / 297, no mismatch.
  2 users excluded because they saw both variants.

OTHER CHANGES IN PRODUCTION DURING THIS STEP
  10:15  promo_banner enabled for segment "beta_testers"   sam@
         This reaches control and treatment users alike,
         so it does not explain the gap between them.

DONE ALREADY (not a flag change)
  Marked new_checkout unhealthy in Flagsmith Feature Health.

PROPOSED CALL
  POST /api/v1/environments/<env>/experiments/418/complete/
       {"rollout_decision": "control"}
  Effect: every user gets the old checkout.
          The experiment ends and cannot be restarted.

[r] approve rollback   [h] hold and keep watching
[o] continue anyway (asks for a written reason)
```

**The run report**

```
RUN r-0142  -  new_checkout  -  Production  -  ROLLED BACK at step 2

10:02  plan drafted
10:03  plan approved by priya (brake off)
10:03  experiment 418 started at 10%
10:11  step 1: no harm seen (61 / 58 users, 1.6% vs 3.4%)
10:12  increase to 50% approved by priya
10:19  step 2: regression (304 / 297 users, 1.0% vs 5.4%, P worse 99.9%)
10:19  feature marked unhealthy
10:20  rollback approved by priya
10:20  experiment 418 completed with decision "control"

Users who received treatment: 297.  Users who hit an error in treatment: 16.
Waiting and watching done by the agent: 14 min.  Decisions made by a person: 3.
Next: fix, then run again.  The flag stays in code.
```

### 6.3 Sketch: triage mode (stretch)

Same journal, same approval step, same kind of write.

- **Trigger.** An alert webhook from Alertmanager or Sentry, or `ramp triage --since 30m`.
- **Inputs.** The alert's start time and service name. The change journal built from `FLAG_UPDATED` events. On paid plans, the audit API instead.
- **Flow.**
  1. Set the window: one hour before the alert started.
  2. List every recorded flag change in that window and environment.
  3. Score each: minutes before onset, whether the change increased exposure, how wide it was (environment default over segment override over identity override), and whether the flag's code references touch the failing service (`get_feature_code_references`, GitHub only, round one).
  4. Say what the journal cannot see, such as segment rule edits if test 9 shows they produce no event.
  5. Propose exactly one flip with the exact call. **[APPROVAL]**
  6. On approval, on a non-v2 environment: `PUT /api/v1/environments/{environment_api_key}/featurestates/{id}/` with `"enabled": false` and the required `feature` ID (MCP `update_environment_feature_state`) `[spec]`. On a v2 environment the legacy feature-state writes return 400 `[fs-versioning]`, so use the versions endpoint or the experimental `PATCH`.
  7. Watch the signal for a few minutes. If nothing improves, propose restoring the flag and move to the next suspect. **[APPROVAL]**
  8. Write the timeline.
- **Never:** flip more than one flag per approval, flip a flag with no recorded recent change, act in another environment, or disable several recent changes at once. Round one found an Unleash post warning against exactly that.

```
TRIAGE  -  alert "checkout 5xx above 2%" started 14:32  -  Production
Window examined: 13:32 to 14:32

SUSPECTS  (from flag changes recorded by webhook)
  1  new_checkout   14:27  default  off -> on        priya@   5 min before
  2  search_v2      13:50  override added, "beta"    dev@     42 min before
  3  promo_banner   13:35  value changed             sam@     57 min before

Evidence is timing only.  I have no control group for these changes.
Not visible to me: edits to segment rules.

PROPOSED CALL (one flag)
  PUT /api/v1/environments/<env>/featurestates/9912/
      {"feature": 311, "enabled": false}

[a] approve   [n] show next suspect   [x] none of these
```

The line "Evidence is timing only" is the honest difference from the ramp, and the reason this is a stretch rather than the entry.

---

## 7. Demo script (three minutes)

**Setup before recording**

- A small checkout service, or only a traffic script, using the Flagsmith Python or Node SDK with events on.
- The script creates about 160 fresh identities a minute. Each calls `getExperimentFlag("new_checkout")`, then sends `checkout_completed`, or `checkout_error` for 1% of users.
- **Staged regression:** in the treatment path, users with a discount code fail. That is about 5% of treatment users against 1% in control. At the 10% rung there are too few users to see it. At 50% it is clear. This is deliberate: it shows why the steps exist and why the brief states its limits.
- One unrelated flag change is scripted during step 2, to populate the "other changes" panel.
- The full run takes about 20 minutes of real time because of the five-minute refresh limit. Record it all, then cut, keeping a clock on screen. Do not hide the waiting: it is the time the tool saves.

| Time | On screen | Said |
|---|---|---|
| 0:00-0:20 | GitLab's rollout template scrolling; the timeline 20:25 enabled, 20:58 paged, 21:04 disabled | "Rolling out a flag means changing a number, waiting fifteen minutes and watching a graph, five times. When nobody watches, this happens." |
| 0:20-0:45 | Terminal: `ramp start new_checkout --env production`. The plan appears. Highlight the two lists: without asking, and ask first | "The agent checks the flag and drafts a plan. It says what it will do alone and where it stops. I approve the plan." |
| 0:45-1:15 | Clock jumps 8 minutes. Step 1 brief. Highlight "could only have caught above 12%" | "No harm seen, and it tells me how little that proves at this size. I approve 50%." Flagsmith's experiment page shows the rollout at 50% |
| 1:15-2:00 | Clock jumps 6 minutes. Step 2 brief: 1.0% against 5.4%. The other flag change appears with the note that it hits both groups. Flagsmith shows the feature as unhealthy | "It found a regression by comparing users who got the change with users who did not. It has not touched the flag. It proposes one call. I approve." Experiment ends; control is served; the error line drops |
| 2:00-2:30 | The run report. Then a second run with the fix, fast-forwarded: three approvals, shipped to everyone | "Fourteen minutes of watching done for me, three decisions made by me. With the fix, the same ramp goes to 100%." |
| 2:30-3:00 | One slide: the autonomy table. Then the calls used: CLI, experiments API, events, Feature Health | "Reducing exposure can be pre-authorised. Increasing it always needs a person. It runs on Flagsmith's free tier, on the experimentation engine." |

---

## 8. Four-day build plan for one developer

**Before day 1 (tonight, about 3 hours):** the tests in section 5.6. Decide cloud or Docker. Decide experiment route or % Split fallback.

| Day | Build | Done when |
|---|---|---|
| **1** | Environment, flag with a keyed treatment variant, traffic script with the staged bug, and plain scripts for each call: create metric, create experiment, start, patch rollout, refresh, read, complete | You can run a full ramp by hand with scripts and watch the numbers move |
| **2** | The loop: a state machine (plan, soak, verdict, wait for approval, act), the verdict function with unit tests on made-up counts, terminal approvals, a run log, a fixed-template brief | A staged regression is caught and rolled back from the terminal with no language model involved |
| **3** | Language model for the plan draft and the brief wording. Change journal from the environment webhook, or polling, feeding the "other changes" panel. Feature Health write. Optional brake | The three mock outputs above appear for real |
| **4** | Record the demo twice. README with the limits. Buffer | Video and repository submitted |

**Minimum version:** experiment route, one guardrail, three verdicts plus "unhealthy data", terminal approvals, a run report, fixed-template briefs.

**Stretch, in order:**

1. GitHub issue as the approval surface.
2. The "other changes" panel from the journal.
3. Language-model plan drafting from a one-line request.
4. Triage mode.
5. A second metric adapter (Prometheus) to show the idea is not tied to experiments.

**Where to cut, in order:** triage mode; Slack or GitHub approvals; the journal panel (replace with "not checked"); language-model drafting (use a template); the Feature Health write. Never cut the verdict tests or the "what this does not tell you" line.

**Top risks**

| Risk | Likelihood | What to do |
|---|---|---|
| Experiments are not usable on free cloud, or the warehouse stays pending for hours | Medium | Docker self-hosting with the Flagsmith database. Decide on day 0 |
| The results `payload` lacks per-arm counts | Medium | Count events in the traffic script as a second source, through the adapter |
| `PATCH .../rollout/` behaves badly mid-run | Low to medium | Switch to way A (% Split) with Prometheus counters and your own statistics. Costs about a day |
| Beta bugs, or the API differs from the spec (issue #7679, round one) | Medium | Save real responses on day 0 and code against those |
| A judge challenges the statistics | Medium | The README states fixed looks, minimum samples and what is not controlled. The brief already says what could not be detected |
| Free-plan request quota runs out during development | Medium | Develop on Docker; keep the demo to about 3,500 identities per run |
| Another entrant ships "auto-rollback for Flagsmith" | Likely | Lead with the control-group comparison, the per-step approval and the stated limits |
| Time lost on chat or GitHub integration | Medium | Terminal first. Integrations only on day 3 if day 2 finished on time |

---

## 9. How it differs

### 9.1 Prior art: what each does and where it stops

| Tool | What it does | How it detects a regression | Where it stops |
|---|---|---|---|
| **LaunchDarkly guarded rollouts** `[ld-guarded]` | Raises traffic to a new variation in stages while watching attached metrics | Sequential testing on the absolute difference between new and original variation. A regression is when the confidence interval lies entirely on the worse side. Each step needs a minimum number of contexts or the change is rolled back | "Certain plans" only. Progression is automatic. On regression it pauses and notifies, or rolls back if that is switched on. Investigation is left to people. The page does not use the name "Release Guardian"; that name and its add-on pricing are unverified |
| **LaunchDarkly Release Autopilot** (round one) | Classifies pull requests, wraps changes in flags with sign-off, runs release plans and guarded releases, opens cleanup pull requests. Announced 16 November 2026 | Uses guarded releases | LaunchDarkly only |
| **LaunchDarkly and AWS DevOps Agent** `[ld-aws]` | During an incident, queries LaunchDarkly's MCP server for relevant flags and recommends disabling one, then proposes phased re-enablement | Not explained. The post points to an AWS companion post | Recommend-only. A person makes the change |
| **GrowthBook Safe Rollouts** `[gb-safe]` | "A Safe Rollout is a Ramp Schedule with guardrail monitoring turned on." Default steps 1, 5, 10, 25, 50%, each split 50/50 with a control, then 100% | Frequentist sequential testing on the absolute change, with the failure threshold at zero. Also checks sample ratio mismatch and multiple exposures | Pro and Enterprise. Rolls back automatically on a guardrail failure. Steps advance on a schedule. At the end a person releases, reverts or keeps monitoring |
| **Statsig Safeguards** `[statsig-safeguards]` | Attach to a feature gate; pause, roll back or finish a rollout when an alert fires | Rollout Alerts compare the metric between users who pass and fail the gate; Topline Alerts watch absolute values. The method is not described. A search snippet says cloud Rollout Alerts are evaluated every 24 hours (unverified) | Pro and Enterprise. Automatic, with no approval step described |
| **Firebase Remote Config rollouts** (round one) | Percentage rollout with Crashlytics and Analytics shown alongside | A person reads the numbers | Each step and any rollback is a developer decision |
| **Argo Rollouts analysis** `[argo]` | Runs metric queries during a Kubernetes canary and promotes or aborts | Fixed conditions on a query result, such as `result[0] >= 0.95`, with a failure limit. Not a statistical comparison | Works on deployments, not flags. An inconclusive run pauses the rollout until a person resumes or aborts |
| **Flagger** `[flagger]` | Shifts traffic to a new Kubernetes workload in steps and rolls back on failure | Fixed threshold ranges checked on an interval; rolls back after a set number of failed checks | Kubernetes workloads, not flags. Manual gates through webhooks |
| **Datadog Change Tracking** `[dd-change]` | Shows flag changes on service timelines, dashboards and monitors. Supports Datadog's own flags, LaunchDarkly, and others through the Events API | None. It shows changes next to graphs | Does not suggest a rollback. A person can switch a LaunchDarkly flag off from the side panel, which needs Workflow Automation. Flagsmith is not named |
| **Rootly AI, LaunchDarkly connector** `[rootly-ld]` | Compares the incident's start time with LaunchDarkly's audit log and reports the flag, the change and the author | Timing | "Every query is read-only." LaunchDarkly only on that page |
| **Sentry with Flagsmith** `[fs-sentry]` | Flag changes on issues; evaluated flags on error events | None | Shows, does not act |
| **incident.io, PagerDuty** | One search found no product documentation for flag-change timelines. Could not confirm either way | - | - |

### 9.2 Against the nearest prior art

- **Against LaunchDarkly, GrowthBook and Statsig:** they advance automatically and act automatically, inside paid tiers of their own platforms. This asks a person before every increase, writes down why, and runs on Flagsmith's free and open-source tiers. Their statistics are stronger. This one is honest about being weaker and compensates with a human at each step and a stated detection limit.
- **Against Argo Rollouts and Flagger:** those gate deployments with fixed thresholds. This gates a flag with a comparison against a concurrent control group.
- **Against Datadog, Rootly and Sentry:** those show what changed after something broke. This watches from the moment of the change, which is where the GitLab incident lost its 30 minutes.
- **Against Flagsmith itself:** Flagsmith has the rollout percentage, the guardrail direction, the statistics and Feature Health as separate parts. Nothing joins them into a ramp, and the official agent prompt stops at reading results (round one, note 01).

### 9.3 Against what other entrants will likely submit

Likely common entries, from round one: experiment setup from a prompt (Flagsmith's official prompt already does it), "roll out the winner", stale-flag cleanup pull requests, "explain which flags a user sees", and environment diffs. A few will try automatic rollback with a simulated error number and a fixed threshold.

What makes this one different:

1. **It uses the experiment engine for safety, not for growth.** That is an unusual reading of the hackathon's theme and it makes Flagsmith central: without experiments there is no control group.
2. **It refuses to advance on thin data and says what it could not have seen.** Most entries will report a number. Few will report the limits of the number.
3. **The autonomy rule is one sentence** and matches the organizers' tip: down can be pre-authorised, up always asks.
4. **The output is a decision brief with the exact call**, not a chat transcript.

---

## Appendix A. Corrections to the first-round notes

These affect other ideas too.

1. **Experiment results fields (notes 00 and 01, and idea 1).** The fields `winner`, `recommendation`, `chance_to_win` and `sample_size_warning` belong to the schema of a different endpoint, `GET /api/v1/environments/{environment_api_key}/experiments/results/?feature=<name>`, which is described in terms of identity traits named `exp_{feature}_variant` `[spec]`. The per-experiment endpoint returns an undocumented `payload` `[src-exp-ser]`. Idea 1's day-one check 2 is now more important.
2. **Sample ratio mismatch (idea 1, day-one check 3).** Flagsmith already warns about it in the results page once there are 100 identities `[fs-exp-analyse]` `[fs-exp-stats]`. An experiment referee has to add something beyond detecting it.
3. **Audit log on free (notes 00 and 01).** "Unconfirmed" becomes "source code says zero days of history on free and on unlicensed self-hosted". Still to be tested live.
4. **Triage prior art (notes 00 and 07).** "Exists only for LaunchDarkly, recommend-only" is too narrow. Rootly has a read-only connector and Datadog offers a human-triggered toggle, both for LaunchDarkly.
5. **Feature Health providers (note 01).** The provider is named `Webhook` in the spec, alongside `Grafana`. There are no others.
6. **Experiment rollout endpoint (note 01).** The `/rollout/` path listed there is the ramp control described here: a percentage that can change while the experiment runs.

## Appendix B. Limits of this research

- Reddit was not reachable. Six Hacker News searches returned two usable comments; most multi-word queries returned nothing.
- Every page except the OpenAPI spec was read through a summarising fetch tool. Quotes are short and came from that tool's output; check them against the page before reuse.
- The audit-log finding rests on four source files, one of which the tool paraphrased instead of quoting.
- Not opened: Flagsmith's New Relic, Dynatrace and Slack docs pages; LaunchDarkly's regression-threshold and Release Guardian pages; Statsig's Rollout Alerts page; PagerDuty and incident.io product docs.
- Nothing here was run against a live Flagsmith account. Section 5.6 exists for that reason.
- Mock outputs use invented numbers. The sample-size figures are my own arithmetic.

## Appendix C. Sources

**Flagsmith: spec and source**

| Key | URL | Status |
|---|---|---|
| `[spec]` | https://api.flagsmith.com/api/v1/swagger.yaml | Raw file searched directly |
| `[src-audit-views]` | https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/audit/views.py | Verified |
| `[src-sub-meta]` | https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/organisations/subscriptions/metadata.py | Verified |
| `[src-sub-const]` | https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/organisations/subscriptions/constants.py | Verified |
| `[src-org-models]` | https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/organisations/models.py | Verified, paraphrased by the tool |
| `[src-ver-const]` | https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/features/versioning/constants.py | Verified. Version history default is 7 days |
| `[src-exp-ser]` | https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/experimentation/serializers.py | Verified |

**Flagsmith: docs and pricing**

| Key | URL | Status |
|---|---|---|
| `[fs-pct]` | https://docs.flagsmith.com/managing-flags/rollout/rollout-by-percentage | Verified |
| `[fs-sched]` | https://docs.flagsmith.com/managing-flags/scheduled-flags | Verified |
| `[fs-versioning]` | https://docs.flagsmith.com/managing-flags/feature-versioning | Verified |
| `[fs-health]` | https://docs.flagsmith.com/advanced-use/feature-health | Verified |
| `[fs-audit]` | https://docs.flagsmith.com/administration-and-security/governance-and-compliance/audit-logs | Verified |
| `[fs-envsettings]` | https://docs.flagsmith.com/administration-and-security/platform-configuration/environment-settings | Verified |
| `[fs-identity-webhook]` | https://docs.flagsmith.com/system-administration/webhooks | Verified. Serves the identity-webhook page |
| `[fs-integrations]` | https://docs.flagsmith.com/third-party-integrations | Verified, index only |
| `[fs-grafana]` | https://docs.flagsmith.com/third-party-integrations/observability-and-monitoring/grafana | Verified |
| `[fs-datadog]` | https://docs.flagsmith.com/third-party-integrations/observability-and-monitoring/datadog | Verified |
| `[fs-sentry]` | https://docs.flagsmith.com/third-party-integrations/observability-and-monitoring/sentry | Verified |
| `[fs-pricing]` | https://www.flagsmith.com/pricing | Verified; the feature matrix marks did not survive the fetch |
| `[fs-exp]` | https://docs.flagsmith.com/experimentation | Verified |
| `[fs-exp-create]` | https://docs.flagsmith.com/experimentation/create-an-experiment | Verified |
| `[fs-exp-run]` | https://docs.flagsmith.com/experimentation/run-an-experiment | Verified |
| `[fs-exp-analyse]` | https://docs.flagsmith.com/experimentation/analyse-an-experiment | Verified |
| `[fs-exp-stats]` | https://docs.flagsmith.com/experimentation/statistics | Verified |
| `[fs-exp-agent]` | https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent | Verified |
| `[fs-exp-selfhost]` | https://docs.flagsmith.com/experimentation/self-hosting | Verified |
| `[hookdeck]` | https://hookdeck.com/webhooks/platforms/guide-to-flagsmith-webhooks-features-and-best-practices.md | Verified; third party |

**First-hand accounts and postmortems**

| Key | URL | Status |
|---|---|---|
| `[gl-template]` | https://gitlab.com/gitlab-org/gitlab/-/raw/master/.gitlab/issue_templates/Feature%20Flag%20Roll%20Out.md | Verified |
| `[gl-controls]` | https://docs.gitlab.com/development/feature_flags/controls/ | Verified |
| `[gl-6832]` | https://gitlab.com/gitlab-com/gl-infra/production/-/issues/6832 | Verified |
| - | https://gitlab.com/gitlab-com/gl-infra/delivery/-/issues/2688 | Round one |
| `[gh-sep25]` | https://github.blog/news-insights/company-news/github-availability-report-september-2025/ | Verified |
| - | https://status.openai.com/incidents/ggd2rt03tpck | Round one |
| - | https://hn.algolia.com/api/v1/search?query=percentage%20rollout%20dashboard&tags=comment&hitsPerPage=40 (comment 14420162) | Verified |
| - | https://hn.algolia.com/api/v1/search?query=feature%20flag%20outage%20flipped&tags=comment&hitsPerPage=40 (comment 37480456) | Verified |
| - | https://hn.algolia.com/api/v1/items/30114856 ; https://news.ycombinator.com/item?id=50393827 | Round one |

**Prior art**

| Key | URL | Status |
|---|---|---|
| `[ld-guarded]` | https://launchdarkly.com/docs/home/releases/guarded-rollouts.md | Verified |
| - | https://launchdarkly.com/blog/release-autopilot-releases-that-run-themselves/ | Round one |
| `[ld-aws]` | https://launchdarkly.com/blog/feature-flags-aws-devops-agent/ | Verified |
| `[gb-safe]` | https://docs.growthbook.io/features/safe-rollouts | Verified |
| `[statsig-safeguards]` | https://docs.statsig.com/feature-flags/safeguards-overview | Verified |
| - | https://docs.statsig.com/metrics/rollout-alerts | Unverified, snippet only |
| - | https://firebase.google.com/docs/remote-config/rollouts | Round one |
| - | https://vercel.com/blog/vercel-flags-platform-native-feature-flags | Round one |
| `[argo]` | https://argo-rollouts.readthedocs.io/en/stable/features/analysis/ | Verified |
| `[flagger]` | https://docs.flagger.app/usage/how-it-works | Verified |
| `[dd-change]` | https://docs.datadoghq.com/change_tracking/feature_flags/ | Verified |
| `[rootly-ld]` | https://docs.rootly.com/ai/connectors/launchdarkly.md | Verified |
