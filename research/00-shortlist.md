# Track 02 shortlist: what to build (revised)

Revised 2026-11-25 after a second research round. This replaces the first version, which contained two errors (listed at the end).

- Round 1 notes: `01` to `07` in this folder (pain points by vendor group, Flagsmith's capabilities, prior art).
- Round 2 notes: `ideas/1` to `ideas/4` (one deep dive per idea: today's manual workflow, sub-problems, verified API calls, agent flow, output mock, demo script, four-day plan) and `08-first-hand-voices.md`.

Each claim below traces to one of those files; they carry the source URLs and mark what is unverified. Nothing here has been run against a live Flagsmith account.

## Where things stand

Three ideas survive, each narrower than first sketched. Two are dropped.

| Idea | Status | Novelty | Platform risk | First-hand accounts with specifics (08) |
|---|---|---|---|---|
| 1. Experiment pre-flight and close-out | Recommended, re-scoped | Pre-flight not found at any vendor | High: beta API, undocumented payload | 14 |
| 5. Rollout ramp on Experimentation | Viable; natural stretch for idea 1 | Exists at GrowthBook, Statsig, LaunchDarkly (paid) | High: same beta API | 5 |
| 3. Removal-impact check | Fallback | Fallback-aware check not found elsewhere; the area is crowded | Low: stable APIs | 12 |
| 2. Environment drift | Dropped | Flagsmith's dashboard already compares environments | Medium | 3 |
| 4. Incident triage | Dropped as a standalone entry | Rootly and Datadog cover it for LaunchDarkly | Audit log empty on Free | 7 |

## 1. Experiment pre-flight and close-out (recommended)

Detail: `ideas/1-experiment-referee.md`.

**What Flagsmith already does - do not claim as new**
- Sample ratio mismatch warning (chi-squared, warns at 1 in 1,000, needs 100+ identities).
- Holds results until each variant has 50 identities and 5 conversions.
- Excludes users seen in two variants; de-duplicates exposures.
- Winning/Losing labels at 95% / 5%, and a rollout recommendation banner at 95%.
- Guardrail directions on metrics; an enrolment-over-time chart.

**What it does not do**
- Any check before launch that events will arrive.
- Root-cause help when the split warning fires.
- A written readout.
- A stopping rule (the docs say peeking is safe).
- An approval step on completing an experiment, which is irreversible.

**Today, by hand**
1. PM writes the hypothesis and picks a metric. Nobody fixes a duration.
2. Engineer creates the flag with a keyed variation, the metric and the experiment. The UI starts it immediately.
3. Engineer instruments: enable events, identify, `useExperiment`, `trackEvent`, flush. The SDK drops bad events silently (wrong-case event name, no identity, no flush, unkeyed variation).
4. Engineer checks by hand: force each variant, click through, wait on the warehouse (hours the first time; refresh once per 5 minutes). Usually skipped.
5. Launch, then watch split and conversions daily.
6. PM peeks daily; the banner appears at 95%.
7. PM decides and writes it up.
8. Engineer ends the experiment (irreversible) and sets the flag to the winner.

**Agent flow**
1. Config checks: warehouse connected, variations keyed, metric event name present in the warehouse's event list, split sane. Autonomous.
2. Mirror the experiment in a scratch environment, drive scripted users through the app, compare events sent against events recorded, name the cause of any mismatch. Autonomous.
3. APPROVAL: start the real experiment.
4. On a schedule: refresh, read Flagsmith's own health signals, cross-check the split, look for doubled events and config changes. Autonomous.
5. APPROVAL: pause when a blocking check fails.
6. Close-out gates (health, minimum run time, planned sample, evidence, guardrails) produce a brief with one of four verdicts. Autonomous.
7. APPROVAL: complete. Then re-read state, call `complete`, verify.

Never: complete without approval, offer completion while a blocking check fails, send scripted traffic to production, change the split or metrics, recompute Flagsmith's win probability.

**Verified API facts**
- Under `/api/v1/environments/{key}/experiments/{id}/`: `start/`, `pause/`, `complete/`, `rollout/`, `results/`, `results/refresh/`, `exposures/`, `exposures/refresh/`. None of the lifecycle or refresh calls are MCP tools.
- `complete` body: `rollout_decision` is `control`, `variant` or `disable`; `rollout_variant` is required only for `variant`. Completed is terminal.
- Refresh returns 202, and 429 inside 5 minutes. Results are computed only on request.
- The only event read is `warehouse-connections/{id}/events/`, which returns distinct event names. No raw events.
- Open-source self-hosting supports experimentation.

**Evidence** (08)
- A review team found most "surprising" results were implementation errors.
- A caching bug skewed a 50/50 split to 70/30 and went unnoticed for months.
- A data scientist whose team owns experimentation reviews under 10% of experiments.
- Counter-evidence: this bites at companies with many teams experimenting. Small teams mostly shrug, and some say A/B rigour costs more than it returns.

**Risks**
- Beta access and warehouse delay on Free Cloud.
- Undocumented results payload; the spec declares the wrong schema.
- Flagsmith judges will spot duplicated checks.
- Results only count events after start, so demo experiments must be running by day 2.

## 5. Rollout ramp on Flagsmith Experimentation

Detail: `ideas/4-triage-and-rollout-ramp.md`.

The agent steps a rollout up a ladder (1%, 10%, 50%, 100%), using a Flagsmith experiment as the guardrail so no outside monitoring tool is needed.

**Today, by hand** (GitLab's rollout template; about 90 minutes of attended waiting at the documented minimum)
1. Open a rollout issue: owner, risks, dashboards.
2. Pre-checks: code deployed, no change lock, no open incident, warn support.
3. Enable in staging; check Sentry.
4. Set 1% in production by chat command; cross-post.
5. Wait at least 15 minutes watching error graphs.
6. Repeat at 10, 25, 50, 75.
7. Pre-100% checklist, then enable globally.

**Agent flow**
1. Read-only pre-flight: flag has a keyed variant, warehouse connected, no running experiment, traffic estimate.
2. Draft plan: ladder, soak time, guardrail. APPROVAL: plan.
3. Create the metric (`not_increase`) and the experiment at the first rung; start.
4. Soak; refresh and read results; extend if under 50 users per side.
5. Code computes the verdict: not enough data, unhealthy data, regression, or no harm seen. The brief states the smallest problem it could have detected.
6. APPROVAL: every exposure increase, then `PATCH .../experiments/{id}/rollout/`.
7. On regression: propose `complete` with `control`. APPROVAL: rollback.
8. Clean top rung: `complete` with `variant`. APPROVAL: ship.

**Why it is second**
- Same beta API and the same unknowns as idea 1.
- The statistics are weak at demo scale: about 60 users per side only catches error rates near 12%.
- GrowthBook Safe Rollouts and Statsig Safeguards have the same shape.
- First-hand voice is thin (5 accounts with specifics), and SREs in the sample prefer canary deploys to flag rollouts.

It shares most of idea 1's API client, so it is the natural stretch goal if idea 1 is finished early.

## 3. Removal-impact check

Detail: `ideas/3-removal-readiness.md`.

For each place the code reads a flag, show what it does today and what it would do with the flag gone. Verdict per flag: safe, caution or blocked. PR only for safe flags. The agent never deletes a flag.

**Why narrower than first sketched**
- Flagsmith's codebase already has a Lifecycle feature with "To Monitor" and "To Remove" stages; its docs PR was opened 24 Nov 2026.
- LaunchDarkly's removal-readiness tool returns the same three verdicts.
- Flagsmith has said its next step is an LLM-written removal PR.

**What is left that nobody was found doing:** making the code's fallback value part of the removal decision. It catches two cases where the nearest tools go wrong: a kill switch tagged stale, and an "off" flag whose removal switches a feature on.

**Today, by hand** (1 to 2.5 hours of attention over 1 to 3 weeks, agent's estimate; DoorDash estimates 1 to 2 hours per flag)
1. Remember the flag exists (Free has no Stale tag).
2. Check its state and overrides in each environment.
3. Check the Usage tab, which is empty if SDK analytics were never enabled.
4. Decide whether it is a finished rollout or a kill switch; ask around.
5. Find every read site. Constants and wrappers hide keys.
6. Keep the right branch, delete the other, fix tests.
7. PR, review, deploy.
8. Wait, confirm evaluations stopped, then delete in Flagsmith (irreversible).

**Agent flow**
1. Collect per flag: state per environment, overrides, tags, evaluations, code references, dependencies, experiments.
2. Check the evidence itself: are analytics arriving, when was the last scan.
3. Scan the repo: each read site, its fallback, what the SDK returns if the flag is missing.
4. Classify (release, experiment, ops, permission), apply coded rules, output the verdict plus a "delete hold" line.
5. APPROVAL 1: a human picks flags and confirms the surviving value, taken from Flagsmith and never from code.
6. Edit on a branch, run tests, open the PR. APPROVAL 2: a human merges.
7. Follow up: re-read evaluations, comment HOLD or READY. APPROVAL 3: a human confirms the archive.
8. Delete: never. It prints the command.

**Evidence** (08): the most first-hand accounts of any pain. Shopify mandated 2 to 4 week flag lifetimes; at Block, mobile clients fetch every flag so usage metrics show everything as used; a flag left at a tiny percentage for two years after its owner left caused a bug.

**Counter-evidence** (08): some call stale flags an annoyance, not a top-five problem. One person who built stale-flag detection judged automatic removal PRs not worth the effort.

**Why it is the fallback:** it uses stable, non-beta APIs (most reads are MCP tools), so it is the safest build. It is also the most crowded area, and the demo has to lead with the refusal or judges will file it as another cleanup bot.

## Dropped

- **Environment drift (idea 2).** Flagsmith's dashboard already has Compare Environments. LaunchDarkly, ConfigCat and FeatBit ship compare plus copy. The 2021 request was filed by a Flagsmith team member and has two thumbs-up. Another entrant posted a mockup on that issue on 10 Nov. Only 3 first-hand accounts were directly on point. Detail: `ideas/2-environment-drift.md`.
- **Incident triage (idea 4).** In the GitLab incident, finding the flag took about 3 minutes; the 30 lost minutes were alert lag. The audit log returns zero days of history on Free and unlicensed self-hosted. The pain is real where teams have no flag-change annotations (an ex-Shopify account describes it happening several times), but Flagsmith already pushes flag changes to Grafana, Datadog and Sentry.

## Pains found outside the list (08, not researched in depth)

- Kill switches that are slow, stuck or unfamiliar when needed. Nobody described drilling them.
- Flags that become permanent config, entitlements or data stores.
- Tracking every kind of production change in one place.
- Conflicting flags and overlapping experiments.

## Day-one go / no-go for idea 1

By midday on day one, confirm on Free Cloud or Docker self-hosting:
1. An experiment can be created, started and read through the API.
2. The real shape of the `results` and `exposures` payloads.
3. How long events take to appear in results.
4. Whether Flagsmith's split warning fires for an experiment rollout. Source code suggests it may not; this is inferred, not observed.
5. Whether `complete` really serves the chosen variant to everyone.

If 1 to 3 fail, switch to idea 3.

## Constraints that apply to any build (01)

- Free Cloud: 1 seat, 1 project, 50,000 requests a month. Simulated traffic may count against that.
- No native change requests on Free or open source. The approval step has to live in the tool.
- A Free-plan API key is full organisation admin. The tool has to gate its own writes.
- The audit log is probably empty on Free.

## Corrections to the first version of this file

- It said no vendor tool was found for environment drift. Flagsmith's own dashboard has one.
- It said the experiment results endpoint returns `winner`, `recommendation` and `sample_size_warning`. Those belong to a separate, older trait-based endpoint. The beta product returns an undocumented payload.

## Limits of this research

- Reddit blocks the tools used here, as do G2, Stack Exchange, Lobsters and Medium. First-hand voice is almost entirely Hacker News.
- Quotes and some page contents came through a summarising fetch tool. Re-check wording before reusing any in a pitch.
- Time estimates in the "today, by hand" lists are the research agents' own unless a source is named.
