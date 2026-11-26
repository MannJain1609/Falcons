# Idea 1 deep dive: the experiment referee

Written 2026-11-25, the day before Toggle Wars starts. Builds on notes 00, 01, 04 and 07 in the parent folder.

## How to read this

Every claim carries a label that says how it was checked.

| Label | Meaning |
|---|---|
| **[spec]** | Read directly in Flagsmith's OpenAPI file (https://api.flagsmith.com/api/v1/swagger.yaml). The fetch tool saved the raw file and I searched that copy. |
| **[docs]** | A Flagsmith docs page, opened through a fetch tool that returns a summary. Fine detail may be slightly off. |
| **[source]** | A file in `api/experimentation/` on the `main` branch of github.com/Flagsmith/flagsmith, opened through the same summarising tool. Flagsmith Cloud may run a different version. |
| **[paper]** | Read directly, page by page (the Fabijan KDD 2019 paper). |
| **[unverified]** | Search snippet only, or carried over from an earlier note without re-opening. |
| **TEST ON DAY ONE** | The design depends on it and I could not confirm it. Check before building on it. |

Quotes are short. Those labelled [paper] were read directly. Every other quote came through the summarising tool, whether or not it is marked "(via summary)": re-check the wording before using one in a pitch.

---

## 1. Verdict

**Weaker on novelty than the shortlist claimed, stronger on feasibility, unchanged on demand. Still worth building, but only after re-scoping.**

**Novelty: weaker.** The shortlist's middle step ("sample ratio mismatch, a variant with no events, too little data") is something Flagsmith already ships. Its results page has a sample ratio mismatch warning, a "Collecting data" state with fixed minimums, and exclusion of users seen in two variants [docs, source]. GrowthBook also ships an agent skill that reads results behind health gates, and a decision framework with a minimum run time. A referee whose headline is "detects SRM" would be claiming Flagsmith's own feature.

**Feasibility: stronger, with one correction.** Every lifecycle call the agent needs exists and is verified below. The experimentation code is open source, so thresholds and data shapes can be read instead of guessed. The correction: the fields the shortlist relied on (`winner`, `recommendation`, `sample_size_warning`, `evaluations`, `conversions`) belong to a different, trait-based endpoint, not to the beta Experimentation product [spec]. The beta results arrive as an undocumented JSON `payload`. That is a day-one check, not a blocker.

**Demand: unchanged, and still second-hand.** Papers and vendor docs support the problem strongly. I found no first-hand complaint from a Flagsmith user (the product is in beta), and three Hacker News searches returned no first-hand account of a broken experiment.

### What survives as new

1. **Pre-flight with scripted users before real traffic.** No vendor I checked does this: not Statsig, Eppo, PostHog, GrowthBook or Optimizely. Flagsmith's own agent prompt offers simulated traffic only after the experiment has started, into the live experiment [docs].
2. **A gate in front of `complete`.** Flagsmith shows a rollout recommendation once a variation reaches 95% and its docs say results are safe to check at any time [docs]. It has no minimum run time and no planned sample size. Completing is one irreversible API call with no approval step [spec, source].
3. **Diagnosis after detection.** Flagsmith's warning lists four generic causes [docs]. The referee can name the hour the split diverged, a metric event name that never arrived, or a doubled event.
4. **A possible blind spot in Flagsmith's own SRM check.** A source reading suggests the check compares traffic against the flag's environment-default weights, not the experiment's split, and that those defaults are set to zero when an experiment rollout is created [source, inferred from two summarised reads]. If that holds on Cloud, the built-in warning would not fire for a normal experiment. **TEST ON DAY ONE.** If confirmed it is the strongest demo moment and a bug report worth filing. If not, nothing in the design breaks.

### The re-scoped pitch

> Flagsmith tells you which variant is winning. The referee tells you whether to believe it, proves the plumbing works before any real user is enrolled, and will not call `complete` until a person has read a one-page brief and approved it.

Read Flagsmith's health signals and report them. Do not recompute them and call it a feature.

---

## 2. What Flagsmith already checks (do not claim these as new)

| Flagsmith already does | Detail | Source |
|---|---|---|
| Sample ratio mismatch warning | Chi-squared goodness-of-fit on per-variant identity counts. Docs: warns at a one-in-a-thousand imbalance or rarer, only with at least 100 identities. Advice: do not act on the results; look at crashes, redirects that bypass bucketing, flicker, dropped events. Code: `SRM_MIN_TOTAL_IDENTITIES = 100`; the result is stored as `srm_p_value`. | [docs] /experimentation/statistics, /analyse-an-experiment; [source] `stats.py`, `constants.py`, `dataclasses.py` |
| "Collecting data" floor | No inference until every variant has 50 identities, and 5 conversions for occurrence metrics. Code: `RESULTS_MIN_IDENTITIES_PER_VARIANT = 50`, `RESULTS_MIN_CONVERSIONS_PER_VARIANT = 5`. | [docs], [source] `constants.py` |
| Users seen in two variants | Excluded ("quarantined") from every variant and reported as one excluded count. Docs: a small number is normal, a growing one means users are switching. | [docs], [source] `results_query.py` |
| Exposure de-duplication | Each identity counts once, at its earliest exposure. | [docs], [source] |
| Verdict labels | Winning above 95% chance to win, Losing below 5%, Inconclusive otherwise. | [docs] /statistics |
| Recommendation banner | Appears when a variation reaches a 95% chance of beating control and suggests rolling it out. | [docs] /analyse-an-experiment |
| Lift, 95% credible interval, win probability | Per variation against control. | [docs] |
| Enrolment over time | Exposures panel charts enrolment per variation. A constant, `EXPOSURE_HOURLY_BUCKET_MAX_WINDOW` = 72 hours, suggests hourly buckets for experiments up to 72 hours old and coarser ones after. | [docs], [source] `constants.py` |
| Goal and guardrail metrics | The expected direction (`increase`, `decrease`, `not_increase`, `not_decrease`) sorts metrics into goals and guardrails. | [docs], [spec] `ExpectedDirectionEnum` |
| One active experiment per flag; flag locked while running | Database constraint plus a 409 on create. | [docs], [source] `models.py`, `views.py` |

### The possible blind spot in that SRM check

Three readings of the source, joined by me:

1. The expected split is read from the flag's environment-default weights. A TODO in the code says it should read the experiment's percentage-split override "once that's implemented" [source `services.py`].
2. When an experiment rollout is first applied, the environment-default weight of every variant is set to 0, leaving control at 100% [source `services.py`].
3. The chi-squared function returns no value when any expected share is zero or less [source `stats.py`].

If all three hold on the version you are using, `srm_p_value` is null for an experiment created the documented way and the warning never appears. I have not seen this happen; it is day-one test 3. Either outcome is fine for the build: the referee computes its own value against the experiment's configured split and reports Flagsmith's beside it.

### What Flagsmith does not do

- **No pre-launch check.** In the UI, "Create Experiment" starts the experiment immediately [docs]. The docs list a connected warehouse as a prerequisite, but the create serializer shows no check for one [source].
- **No stopping rule.** No minimum run time, no planned sample size, no sample size calculator. Guidance is "keep collecting" while inconclusive, and that peeking is safe [docs].
- **No root-cause help** beyond the four causes listed above.
- **No breakdown by browser, country or device.** The results query reads only `identifier`, `event`, `value`, `timestamp`, `environment_key` and `feature_name` [source].
- **No readout.** No written summary or decision record.
- **No approval step on completion.** Change requests are paid-only (note 01).
- **No de-duplication of metric events.** Docs: events are delivered at least once, so a retry can inflate Count, Sum and Mean metrics. Occurrence metrics are safe [docs /create-metrics].

### Answers to the specific questions

- **Is there an SRM check?** Yes, as above.
- **What triggers `sample_size_warning`, and what values can `recommendation` take?** Neither belongs to the beta product. Both sit on the `ExperimentStatistics` schema returned by `GET /api/v1/environments/{key}/experiments/results/?feature=<name>`, an endpoint that works from identity traits named `exp_{feature}_variant` and `exp_{feature}_converted` [spec]. The spec types `recommendation` as a plain string with no enum, and `sample_size_warning` as string or null with no description. I did not find what triggers it. The beta product's equivalents are the "Collecting data" floor and the 95% banner. This corrects notes 00 and 01.
- **Guidance on when to stop?** Only the 95% threshold and the floors. No duration guidance [docs]. Flagsmith's blog says shipping depends on risk tolerance and expected loss and gives no formal rule [blog, via summary].
- **Guardrail or secondary metrics?** Yes, through expected direction. An experiment can carry several metrics (`/experiments/{id}/metrics/`) [spec].
- **What the engine really is.** The docs call it Bayesian. The code computes a normal approximation with no prior: `chance_to_win = Φ(lift / standard_error)`, interval `lift ± 1.96 × SE` [source `stats.py`]. Numerically that is a one-sided z-test, so a 95% chance to win is close to a one-sided p of 0.05. This matters for the peeking argument in section 6.

---

## 3. The problem, for a newcomer

### Ten terms

| Term | Plain meaning | In Flagsmith |
|---|---|---|
| **Variant and control** | The versions being compared. Control is the current behaviour. | Control is the flag's own value; each variant is a multivariate option with a key. |
| **Identity** | One user, known by a stable identifier. | Everything is joined per identity, so flag requests and events must use the same identifier. |
| **Exposure** | The record that a user was shown a variant. Without it the user is not in the experiment. | An event named `$flag_exposure`, sent when the app calls `getExperimentFlag` or `useExperiment`. Ordinary flag calls record nothing [docs, source]. |
| **Conversion and metric** | The outcome you hope changes, counted per user. | An event sent with `trackEvent('<name>')`. A metric aggregates it: occurrence, count, sum or mean. |
| **Lift** | The relative change against control. 10.0% to 12.5% is a lift of +25%. | "Delta" or "Lift vs control". |
| **Credible interval** | The range the true lift most likely sits in. If it includes zero, there is no result yet. | 95% interval per variation. |
| **Win probability** | The chance the variant is truly better than control. | "Chance to win"; 95% triggers the recommendation. |
| **Sample ratio mismatch (SRM)** | You asked for a 50/50 split and got something else, by more than chance allows. It means users went missing unevenly, so the comparison is biased. | Built-in warning. |
| **Peeking** | Looking at results repeatedly and stopping at the first good-looking number. It turns noise into "winners". | Not guarded against. |
| **Guardrail metric** | Something that must not get worse while you chase the goal: errors, refunds, latency. | A metric with expected direction `not_increase` or `not_decrease`. |

Two more that appear below. An **A/A test** gives both groups the same experience; any "winner" it reports is a fault in the setup. **Quarantine** is Flagsmith's word for excluding users seen in more than one variant.

### Today, by hand

**Who:** Priya, the one product engineer at a 12-person online shop, and Dan, the PM. No analyst.
**Experiment:** Flagsmith's own worked example. Flag `paypal_button`, variant `show-paypal`, metric "Checkout Completion" on event `checkout_completed`, hypothesis that PayPal at checkout lifts completion by at least 10% within 30 days [docs /example-paypal-button].

Times are my estimates unless a source is given.

| # | Step | Who, how long | Where it goes wrong |
|---|---|---|---|
| 1 | Write the hypothesis, pick the metric. | Dan, 30 to 60 min | Nobody writes down how long to run or how many users are needed. PostHog's newsletter lists this as a classic mistake (note 04). |
| 2 | Create the flag with a keyed variation, the metric and the experiment. | Priya, 10 to 20 min. Flagsmith says setup takes about a minute [blog, via summary]. | A variation created through the API without a key records no exposures [docs]. In the UI, creating the experiment starts it at once. |
| 3 | Instrument the app: enable events, identify the user, call `useExperiment`, call `trackEvent` at order confirmation, flush before exit. | Priya, 1 to 3 hours | The step with the most silent failures (list below). Flagsmith said of its own first experiment that this part "wasn't as straightforward as we expected" (via summary). |
| 4 | Check it by hand: open the app as a test user, force each variant, click through, wait, look at the Exposures panel. | Priya, 30 to 90 min, mostly waiting. The first event into a new warehouse can take up to a few hours; results refresh at most once every 5 minutes [docs]. | Usually skipped. The cost appears days later as an empty or lopsided experiment. |
| 5 | Launch and watch. Is the split near 50/50? Are conversions arriving for both variants? | 5 to 10 min a day | Roughly 1 experiment in 20 has a sample ratio mismatch at mature companies. Flagsmith flags it; finding the cause is on Priya. |
| 6 | Look at the results every day. | Dan, 5 min a day | The banner appears at 95%. Dan asks to ship on day 3. |
| 7 | Decide, and write it up for the team. | Dan, 1 to 2 hours | Nothing checks that the numbers deserve trust before the write-up. |
| 8 | End the experiment, set the flag so everyone gets the winner, clean up later. | Priya, 15 to 30 min | Ending cannot be undone [docs]. The flag stays locked until someone ends it. |

**Silent failures in step 3**, all from Flagsmith's docs. The SDKs skip events silently rather than throwing.

- The environment has no connected warehouse: the ingestion service rejects events.
- The user is not identified before the experiment flag is requested: the exposure is skipped.
- A variation has no key: its exposures are not attributed.
- The event name differs from the metric's by one character or by case: silently ignored.
- The conversion uses a different identifier from the exposure: never joined.
- The process exits before buffered events are sent. SDKs batch every 10 seconds; Python drops anything still buffered at exit.
- A self-hosted SDK still points at Flagsmith Cloud.
- The code used an ordinary flag call (`getAllFlags`, `get_identity_flags`), which records no exposure.
- The conversion happened before the first exposure: not counted [source `results_query.py`].
- Event timestamps older than 10 days or more than 24 hours ahead are rejected; a batch over 2 MiB is rejected whole.

**What a real mismatch costs.** From the Fabijan paper, read directly:

- MSN showed 16 carousel cards instead of 12. The experiment reported a significant drop in engagement. An SRM warning had fired. The cause: the most engaged users in the new variant were being classified as bots and removed. Once fixed, the result flipped and the feature shipped [paper, sections 1 and 5.3].
- Skype's treatment logged 30% fewer sessions because a mid-call configuration refresh corrupted the variant ID [paper, 5.2].
- An A/A test on MSN showed a mismatch because the assignment service gave control one bucket too few: 49.9/50 [paper, 5.1].
- A search campaign linked straight to one variant of a Microsoft Store page [paper, 5.5].
- On time: "The time to diagnose an SRM can span from minutes to months" [paper, 4.3]. One analyst said of harder cases "it can take me months".

**The pitch to a judge, in three sentences.** A feature-flag experiment can look healthy and be wrong, because the SDK drops bad events without an error and the results page will still pick a winner. Today the only defence is an engineer clicking through the app and a PM resisting a green banner. The referee does the clicking with scripted users before launch, reads the health signals before anyone reads the result, and puts a person's approval between the result and the irreversible "ship it" call.

---

## 4. Sub-problems

| # | Sub-task | How often | Tedious? | Risk if skipped | Automatable? | Who automates it today |
|---|---|---|---|---|---|---|
| A | **Config check before launch**: warehouse connected, every variation keyed, metric event exists, split adds up | Every experiment | Low, but easy to forget | High: days of empty data | Fully, API reads only | PostHog rejects a metric whose event was never ingested. Statsig checks after launch. **Flagsmith: nothing.** |
| B | **Instrumentation check with scripted users**: each variant produces an exposure and a conversion end to end | Every experiment, and after any change near the flag | High: waiting on the pipeline | High | Mostly. Needs a way to drive the app. | **Nobody found.** Eppo documents no pre-launch check. GrowthBook's skill lists synthetic traffic as out of scope. PostHog and Statsig describe manual checks. |
| C | **Detect an unhealthy running experiment**: SRM, empty arm, too little data, users in two variants | Every experiment, daily | Low | High | Fully | **Flagsmith already**, and every vendor. |
| D | **Diagnose the cause** | About 1 in 20 experiments at mature companies; no figure for small teams | Very high: hours to months | Very high: a biased result ships, or a good one is thrown away | Partly. Time slices, event names, doubled events and config changes are computable. Per-browser or per-country slicing needs raw events, which the API does not expose. | Statsig (exposure stream, assignment reasons), Eppo (dimension highlights plus SQL). Optimizely, PostHog, Kameleoon hand over a manual checklist. **Flagsmith: four generic causes.** |
| E | **Decide when it is fair to stop** | Every experiment | Low effort, high temptation | High: false winners | Fully, from a policy file | GrowthBook's decision framework (paid plans): minimum run time, target effect size. **Flagsmith: banner at 95%, no minimum.** |
| F | **Check guardrails** | Every experiment with one attached | Low | Medium to high | Fully, when a guardrail metric exists | Statsig, Spotify, Datadog. **Flagsmith supports guardrail directions.** The referee adds "none attached" as a warning. |
| G | **Write the readout** | Every experiment | Medium: 1 to 2 hours | Low | Fully | Statsig, Optimizely, Amplitude, GrowthBook's skill (note 04). **Flagsmith: nothing.** Not novel alone. |
| H | **End the experiment and roll out, with sign-off** | Every experiment | Low: one call | High: wrong variant to every user, cannot reopen | Fully, which is why it needs a gate | PostHog's MCP ships a winner with no approval step described (note 07). GrowthBook has `experiment-stop`. **Flagsmith: API only, no gate, absent from the MCP server.** |

Build B, E and H as the core. Use A as the cheap opening. Do D as far as the API allows. Read C from Flagsmith. Treat G as the wrapper, not the product.

---

## 5. Evidence

### First-hand user accounts: weak

- Analysts interviewed for the Fabijan paper (14 interviews across Microsoft, Booking.com, Outreach.io and Online Dialogue): "I can recall hundreds of SRMs", and of a current case, "The analysis is completely untrustworthy." [paper, 4.2]. The closest thing to first-hand evidence, from large companies. https://exp-platform.com/Documents/2019_KDDFabijanGupchupFuptaOmhoverVermeerDmitriev.pdf
- A PostHog engineer's newsletter lists running an experiment without testing it first, and ending tests early, as mistakes he has seen (note 04). https://newsletter.posthog.com/p/ab-testing-mistakes-i-learned-the
- Flagsmith's own team found experiment instrumentation harder than expected on their first production experiment. The post gives no detail on what broke. https://www.flagsmith.com/blog/dogfooding-experimentation
- Hacker News: three searches ("sample ratio mismatch"; A/B test tracking bug; "A/A test" bug) returned no first-hand story. Nearest: one commenter floating an experiment audit panel as a product idea (item 43457836) and a general remark that tracking bugs invalidate tests (item 43270249). https://hn.algolia.com/api/v1/search?query=%22sample%20ratio%20mismatch%22&tags=comment&hitsPerPage=30
- Flagsmith users: none found. Reddit was not searched.

### Vendor material: strong for detection, moderate for the rest

- Flagsmith documents the silent failure list itself. https://docs.flagsmith.com/experimentation/run-an-experiment
- Statsig runs nine health checks after launch. https://docs.statsig.com/experiments/monitor
- Eppo runs seven diagnostics on a schedule and documents no pre-launch check. https://docs.geteppo.com/experiment-analysis/diagnostics/
- PostHog lists a five-item manual checklist for an SRM alert. https://posthog.com/docs/experiments/troubleshooting
- Optimizely tells users to pause at once and investigate; finding the cause is left to them. https://docs.optimizely.com/experimentation-strategy/docs/take-action-now-srm-detected-experiment-health
- GrowthBook ships ship, roll back and review recommendations with a 3-day default minimum run time, on paid plans. https://docs.growthbook.io/app/experiment-decisions
- Kameleoon reports 4.5% of its experiments test positive for SRM (note 04, not re-opened).
- Spotify: about 42% of experiments rolled back after guardrails flagged regressions, with the decision kept human (note 04, not re-opened).

Six vendors building detection shows demand for health checks. No vendor building pre-flight could mean an open gap or low demand; I cannot tell which from this evidence.

### Papers and engineering write-ups: strong for SRM, moderate for peeking

- Fabijan et al., KDD 2019 [paper]: "approximately 6% of experiments at Microsoft exhibit an SRM"; five stages, 25 causes, ten rules of thumb; cases above.
- Lukas Vermeer's SRM FAQ: about 10% of LinkedIn's triggered experiments; SRM checks still apply on Bayesian platforms; the retired browser extension used a threshold of 0.01. https://lukasvermeer.nl/srm/docs/faq/
- Alex Molas, simulation: stopping when P(B > A) passes 0.95 under a flat prior, peeking every 100 observations, gives a false positive rate near 80%. A blog post, not peer reviewed. https://www.alexmolas.com/2025/10/30/bayesian-ab-test-peeking.html
- Spotify engineering, September 2026: a flat prior with posterior-probability stopping "reproduces the false positive rate of frequentist peeking" (via summary). https://engineering.atspotify.com/2026/9/why-spotify-is-not-using-bayesian-a-b-testing/
- Booking.com: A/A pools, two pipelines compared, results hidden when a check fails (note 04, not re-opened). https://arxiv.org/pdf/1710.08217
- [unverified] An arXiv overview reports a 30.3% false positive rate for the same rule under continuous monitoring (arxiv.org/pdf/2608.12949). David Robinson's well-known post on the topic failed to load.

### Honest rating

| Sub-problem | Evidence | Note |
|---|---|---|
| C detect | Strong | Already solved in Flagsmith. |
| D diagnose | Strong at large companies | No evidence from small teams. |
| A, B pre-flight | Medium | Failure modes are documented by Flagsmith; demand for a tool is inferred. |
| E stopping | Medium | Simulations are clear. Flagsmith's docs take the opposite position. |
| G readout | Strong, crowded | |
| H gated close-out | Thin | The risk is plain from the API; nobody is recorded asking for the gate. |

---

## 6. The checklist the agent follows

Deterministic code computes every number. The model never does arithmetic.

### Before launch

| ID | Check | Test and threshold | Basis |
|---|---|---|---|
| P1 | Warehouse is live | Connection `status == "connected"`; `last_event_received_at` is recent | Flagsmith docs |
| P2 | Every variation has a key | No multivariate option with an empty key | Flagsmith docs |
| P3 | Metric event exists | Metric's event name is in the warehouse's list of event names, exact and case-sensitive. On a miss, offer the nearest name (case-insensitive match, or edit distance of 2 or less) | Flagsmith docs; PostHog does the equivalent on metric save |
| P4 | Split is sane | Allocations sum to 100 or less, control's remainder is above zero, rollout percentage is above zero | Flagsmith docs |
| P5 | Scripted users reconcile | Send at least 60 users per variant with at least 6 conversions each, 120 or more in total, so Flagsmith's 50, 5 and 100 floors are cleared. Flagsmith's exposures and conversions per variant must equal what was sent. Excluded identities must be 0 | Floors from Flagsmith source; comparing two independent counts follows Fabijan rule 10 and Booking |
| P6 | A/A sanity (stretch) | Same behaviour and same conversion rate in both arms. Expect win probability between 5% and 95% and SRM p above 0.001 | Fabijan rule 7 |
| P7 | Code scan (stretch) | Events enabled; experiment call used, not an ordinary flag call; identify precedes it; `trackEvent` name equals the metric's event; flush on exit; SDK at minimum version | Flagsmith docs |

### While running

| ID | Check | Test and threshold | Basis |
|---|---|---|---|
| H1 | Sample ratio mismatch | Chi-squared goodness-of-fit, observed identities per variant against the experiment's configured split. Block at p < 0.001. Skip below 100 identities; say "early" below 1,000. Read Flagsmith's `srm_p_value` first, then recompute against the rollout split as a cross-check | 0.001 at Flagsmith, Statsig (red alert), Eppo (which notes the test is "not sequentially valid"), Kameleoon. Vermeer's extension used 0.01. PostHog: a 55/45 split is normal under about 1,000 exposures |
| H2 | When did it start? | Variant share per time bucket (hourly while Flagsmith provides it); report the first bucket outside the expected band and whether the gap fades | Fabijan rule 3; an analyst there describes "looking at the chart of assignments to treatment and control over time" |
| H3 | Silent arm | A variant with exposures and zero conversions while control has 5 or more. Block if P(0 conversions, given its users and control's rate) < 0.001 | Fabijan rule 8 |
| H4 | Users in two variants | Excluded identities as a share of all. Warn above 0.1%, block above 1%, warn if rising between checks | Statsig flags above 0.1% and escalates above 1%; GrowthBook's skill treats about 1% as the line; Flagsmith docs on a growing number |
| H5 | Doubled events (Count, Sum, Mean metrics) | Per variant, sum of squares divided by sum. One event per converting user gives 1.0; a double-fire gives 2.0. Warn when arms differ by more than 0.3 | Flagsmith docs: metric events are not de-duplicated. The ratio and the 0.3 are my own heuristic. **TEST ON DAY ONE** that the payload exposes `sum` and `sum_squares` |
| H6 | Setup changed mid-run | Rollout percentage and split now, against the copy saved at start | Flagsmith docs warn that mid-run changes affect validity; Fabijan lists inconsistent ramping; Eppo lists allocation changes |
| H7 | Data is fresh | Results `as_of` under 24 hours old, no `last_error_at` newer than `as_of`, warehouse received an event in the last 24 hours | Statsig's no-exposures-in-24-hours check |
| H8 | Burst traffic (weak signal) | An hourly bucket above 5 times the median with a collapsed conversion rate. Warn only | My heuristic. Real bot detection needs raw events |

### Before closing out

| ID | Gate | Rule | Basis |
|---|---|---|---|
| D1 | Health | No blocking check failing | Fabijan 4.2: an SRM must be resolved before a decision |
| D2 | Minimum run time | 7 days by default, set in the policy file | GrowthBook defaults to 3 days and suggests 7 for day-of-week effects |
| D3 | Planned sample reached | Per-variant users at or above the number fixed at pre-flight from the baseline rate and the smallest lift worth detecting (two-proportion formula, 80% power, 5% two-sided) | PostHog newsletter; GrowthBook target effect and power |
| D4 | Evidence | Flagsmith's chance to win at 95% or above, and the 95% interval excludes zero. Mirror image for "keep control" | Flagsmith's own thresholds and its "crosses zero is inconclusive" rule |
| D5 | Stable (stretch) | Same verdict on the last 3 saved reads at least 24 hours apart | My heuristic |
| D6 | Guardrails | No guardrail metric with a 95% or higher chance of harm. Warn when none is attached | Spotify; Flagsmith guardrail directions |
| D7 | Size versus the hypothesis (advisory) | If the hypothesis names a minimum lift and the interval's low end is below it, say so. Do not block | GrowthBook's "ready for review" |

Verdicts: **SHIP `<variant>`**, **KEEP CONTROL**, **KEEP RUNNING (about N more days)**, **DO NOT TRUST (fix first)**.

### On peeking, since the host says it is safe

Flagsmith's docs say results can be checked at any time. That is true of reading them. It does not hold for a rule of "stop the first time it shows 95%", which is what a banner invites. The engine is a normal approximation with no prior [source], and both Molas and Spotify show that this setup under repeated looks behaves like repeated significance testing. Present D2 and D3 as a team policy layered on Flagsmith, the same gate GrowthBook (also Bayesian by default) ships on paid plans. Do not present it as a correction of Flagsmith.

### What needs raw events

| Computable from results and exposures | Needs raw events |
|---|---|
| H1 to H7, D1 to D7, P1 to P5 | Mismatch by browser, country, device or SDK |
| | Per-identity bot detection |
| | Events sent with no identifier (track before identify) |
| | Conversions that arrived before the exposure |
| | Exact duplicate counts |

**No endpoint returns raw events.** The only read is `GET .../warehouse-connections/{connection_id}/events/`, which returns distinct event names: `{"events": [...], "is_truncated": bool}` [spec]. `POST /api/v1/events/` is ingestion only [spec]. On self-hosted Flagsmith with events in Postgres or ClickHouse you can query the events table directly, a possible stretch for the right-hand column.

---

## 7. Flagsmith feasibility, verified

Base URL `https://api.flagsmith.com`. Admin auth: `Authorization: Api-Key <organisation key>` (note 01). Flagsmith's own agent prompt makes its experiment calls with `flagsmith api <path>`, reads a JSON body from stdin with `--input -`, and tells the agent not to use the MCP server [docs]. Do the same for every call below.

Path prefix for every row: `/api/v1/environments/{environment_api_key}`.

| Agent step | Call | In MCP? | Verified | Notes |
|---|---|---|---|---|
| Find the warehouse | `GET /warehouse-connections/` | No | [spec] | Fields `id`, `warehouse_type`, `status` (`created`, `pending_connection`, `connected`, `errored`), `status_detail`, `total_events_received`, `unique_events_count`, `last_event_received_at`. |
| List event names | `GET /warehouse-connections/{connection_id}/events/` | No | [spec, source] | 400 when unsupported for the warehouse type; 503 when unreachable. **TEST ON DAY ONE** on the managed warehouse. |
| Read metrics | `GET /experiment-metrics/`, `/experiment-metrics/{id}/` | `list_metrics`, `get_metric` | [spec] | `aggregation`: `count`, `sum`, `mean`, `occurrence`. `direction`: `up`, `down`, `informational`. `definition` is untyped; the official prompt sends `{"version": 1, "event": "<name>"}` [docs]. |
| Read the experiment | `GET /experiments/{experiment_id}/` | `get_experiment` | [spec, source] | `status` (`created`, `running`, `paused`, `completed`), `started_at`, `ended_at`, `feature.multivariate_options[]`, `metrics[]` with `expected_direction`, `experiment_rollout`, `rollout_decision`, `rollout_variant`. |
| Check variation keys | `flagsmith feature get <flag> --json` | `list_feature_multivariate_options` | [docs] | JSON field name for the key: **TEST ON DAY ONE**. |
| Create an experiment | `POST /experiments/` | `create_experiment` | [spec, docs] | Body: `feature` (id), `name`, `hypothesis`, `metrics[]` of `{metric, expected_direction}`, `experiment_rollout` of `{enabled, rollout_percentage, feature_state_value{type, value}, multivariate_feature_state_values[{multivariate_feature_option, percentage_allocation}]}`. 409 if the flag has an unfinished experiment [source]. Created this way it is not started. |
| Start | `POST /experiments/{id}/start/` | No | [spec, source] | Allowed from `created` or `paused`. The view reads no body; the spec says one is required. **TEST ON DAY ONE** whether `{}` is accepted. |
| Pause | `POST /experiments/{id}/pause/` | No | [spec, source] | Allowed from `running`. What pausing does to what users are served: **TEST ON DAY ONE**. |
| Ask for fresh numbers | `POST /experiments/{id}/results/refresh/`, `POST /experiments/{id}/exposures/refresh/` | No | [spec, source] | Returns 202 with no body. 429 inside 5 minutes. 400 before start or once final. Results are computed on request, so the agent must call this first. |
| Read results | `GET /experiments/{id}/results/` | `get_experiment_results` | [source]; spec is wrong | Returns `{"results": null}` or `{"results": {"as_of", "last_error_at", "refresh_requested_at", "payload", "is_final"}}`. The spec declares the `Experiment` schema. Likely `payload` keys, from the dataclasses: `srm_p_value`, `metrics[]` with `metric_id`, `variants{key: {n, sum, sum_squares}}`, `inference{key: {lift, ci_low, ci_high, chance_to_win} or null}`, `conversions_timeseries`; plus `exposures_timeseries`. **TEST ON DAY ONE: save a real response.** |
| Read exposures | `GET /experiments/{id}/exposures/` | `get_experiment_exposures` | [source]; spec is wrong | `{"exposures": null or {...}}`. Likely `payload`: `excluded_identities`, `timeseries{granularity, points[{bucket, new_identities{variant: n}}]}`. **TEST ON DAY ONE.** |
| Change the rollout | `PATCH /experiments/{id}/rollout/` | No | [spec] | The referee never calls this. It only detects that someone did. |
| Complete | `POST /experiments/{id}/complete/` | No | [spec, source] | Body `{"rollout_decision": "control" or "variant" or "disable", "rollout_variant": <multivariate option id>}`. `rollout_variant` is required only for `variant`. Allowed from `running` or `paused`. `completed` has no way back. Sets the flag's environment default and removes the rollout override. **TEST ON DAY ONE** that the flag then serves the variant to everyone (`flagsmith evaluate --identity <id>`). |
| Send events as a simulator | The SDK, or `POST /api/v1/events/` | n/a | [spec, source] | Body `{"events": [{"event", "feature_name", "identifier", "timestamp" (ms), "value", "traits", "metadata"}]}`. An exposure is `event: "$flag_exposure"` with `value` set to the variant key. This path answers only when events are stored in the Flagsmith database (self-hosted); it returns 404 otherwise. The Cloud ingestion URL and whether an SDK lets you set a timestamp: **TEST ON DAY ONE**. |

### Missing

- No raw event read and no dimension breakdown.
- No MCP tool for start, pause, complete, rollout, either refresh, or anything on warehouses. Each is tagged `Environments`, not `mcp` [spec].
- No CLI `experiment` command group; everything goes through `flagsmith api` (note 01).
- No way to restart a completed experiment.
- The OpenAPI response schemas for results and exposures are wrong (see also issue #7679 in note 01). Parse defensively and keep fixtures.

### Plan-gated

- Experimentation is in beta. The Free plan lists a quota of 100,000 users in experiments (note 01). Flagsmith's dogfooding post calls it a closed beta [via summary]. **TEST ON DAY ONE: does the Warehouse tab appear in your Cloud organisation, and can Free enable the managed warehouse?**
- Bringing your own ClickHouse, Databricks or Postgres on Cloud needs Scale-Up or Enterprise [docs].
- Self-hosted open source has no edition restriction: set `EXPERIMENTATION_ENABLED=true` and choose "Flagsmith database" storage (Postgres only, labelled for evaluation use). The repository's `docker-compose.yml` runs every experimentation service including a local ClickHouse [docs]. This is the fallback.
- Change requests are paid-only and Free has one seat (note 01), so approval lives in the referee.
- Audit logs are listed as a paid feature (note 01). The design avoids them by saving its own copy of the experiment at start.
- Free allows 50,000 requests a month (note 01). **TEST ON DAY ONE** whether events count.

### Day-one test list

1. Cloud Free: enable the managed warehouse, create and start an experiment. Time the "pending" state.
2. Capture real `results` and `exposures` responses; write down the `payload` keys. Note whether per-variant counts appear while a metric is still "Collecting data", and whether exposure buckets are hourly.
3. Skew an experiment (70/30 against a 50/50 split). Does Flagsmith's SRM warning appear? Is `srm_p_value` null?
4. Call `start` and `pause` with an empty body. Check what an enrolled user is served while paused.
5. Call `complete` with `variant`. Check what every user is served, that the flag unlocks, and whether results become final.
6. Call the event-names endpoint on your warehouse type.
7. Read the 429 from a second refresh: is there a `Retry-After` or wait value?
8. Check whether events count against the request quota.
9. Find the Cloud events URL and header, and whether the SDK accepts a timestamp.
10. Find the JSON field holding a variation's key.
11. Enable the warehouse on a second, scratch environment **immediately**. It can sit pending for hours.

Could not open: https://github.com/Flagsmith/experimentation-demo-app returned 404 on 2026-11-25. It may go public when the hackathon opens.

---

## 8. Agent design

### Shape

A small command-line tool, `referee`, with three commands and one policy file. Checks are plain code with unit tests. A language model is used for three things only: choosing the next diagnostic when a check fails, finding the offending line in the repository, and writing the report. The model's tools can read and propose. They cannot start, pause or complete anything; those calls live in a separate approval handler.

### Trigger and inputs

| Command | Trigger |
|---|---|
| `referee preflight <experiment-id>` | An engineer runs it after instrumenting and before starting. Stretch: CI runs it on the instrumentation PR. |
| `referee check <experiment-id>` | A schedule, every few hours, respecting the 5-minute refresh limit. Speaks only when a status changes. |
| `referee decide <experiment-id>` | A person asks "can we call it?", or `check` sees the planned sample reached. |

Inputs:

- Environment key and experiment id.
- `FLAGSMITH_API_KEY` from the environment, never printed.
- The repository path.
- `referee.yml`: scratch environment key, scripted journeys (which request causes an exposure, which a conversion), baseline rate, smallest lift worth detecting, minimum run time, thresholds.

State lives in `.referee/<experiment-id>/`: the experiment as it was at start, every results and exposures payload with a timestamp, each report. This is how H6 and D5 work without audit-log access.

### Flow

**Pre-flight**

1. Read the experiment, its metrics, the flag's variations and the warehouse connection. Run P1 to P4. On its own.
2. Compute the planned sample per variant from `referee.yml` and store it. On its own.
3. In the scratch environment, create a mirror of the experiment at 100% rollout and start it. The flag is shared across environments; the metric is not, so copy it first (metrics are defined per environment [docs]). On its own: the environment is disposable, and the tool refuses any environment whose name looks like production.
4. Drive scripted users through the app pointed at the scratch environment. Record which variant each user got and who converted.
5. Wait, request a refresh, read exposures and results. Compare sent against recorded (P5).
6. On a mismatch, follow the runbook: no exposures anywhere, exposures in one arm only, exposures but no conversions, conversions doubled. Check event names. Search the code. Name one most likely cause and a proposed fix. Never apply the fix.
7. Complete the mirror with `control` to tidy up. Print the report.
8. **[APPROVAL]** If everything passes, ask before starting the real experiment.

**In-flight**

1. Request refreshes, read results and exposures, save them.
2. Run H1 to H8. Read Flagsmith's own SRM value and report both.
3. If a blocking check fails: say which, since when (H2), and the likely cause. **[APPROVAL]** Propose a pause; never pause unasked.
4. Otherwise stay quiet, or post one line: day, sample against plan, estimated days left.

**Close-out**

1. Refresh and read. Run D1 to D7.
2. Write the decision brief with one of four verdicts.
3. For KEEP RUNNING or DO NOT TRUST, stop there. No call is offered.
4. **[APPROVAL]** For SHIP or KEEP CONTROL, show the exact request it will send and wait.
5. After approval: re-read the experiment. If its status or split has changed since the brief, abort and say so. Otherwise call `complete`, verify with `flagsmith evaluate`, and save the response beside the brief.

### Autonomy boundary

| Does on its own | Stops and asks | Never does |
|---|---|---|
| All reads | Start the real experiment | Call `complete` without a recorded approval for that experiment and that brief |
| Request refreshes, inside the rate limit | Pause a running experiment | Offer `complete` while a blocking check fails. There is no force flag; a person can still act in Flagsmith's UI |
| Create, start, feed and close the mirror experiment in the scratch environment | Complete: ship a variant, keep control, or disable | Send scripted traffic to a production environment |
| Run checks, save snapshots, write reports | Apply a code fix it proposed | Change the split, rollout or a metric definition |
| Open a pull request containing a brief | | Delete experiments, flags or metrics |
| | | Recompute or override Flagsmith's lift or win probability |
| | | Print or commit an API key |

Why the line sits there: reads and the scratch environment are reversible and affect no user. Starting changes what real users see. Completing cannot be undone and decides what every user gets. The Free-plan key is a full organisation admin (note 01), so the tool has to hold this line itself.

### Where the human approves

**Recommendation: a pull request.** The brief is committed as `experiments/<id>/decision.md` beside a three-line `decision.json`. Merging is the approval. A workflow on merge installs the CLI (`Flagsmith/setup-cli`, note 01) and runs the `complete` call.

- Free has one seat and no change requests. A PR lets a second person approve without a Flagsmith seat.
- It leaves a permanent record of who approved what and on which numbers, without paid audit logs.
- It shows clearly in a video.

Build the terminal version first: print the brief and require the experiment id to be typed. Put both behind one `approve()` function so the PR path is an upgrade, not a rewrite. I would skip Slack: an app to register, and less of a record.

### Mock: pre-flight report, failing

```
EXPERIMENT REFEREE - PRE-FLIGHT                         2026-11-27 10:42 UTC
Experiment : "PayPal button at checkout" (id 41, status: created)
Flag       : paypal_button    variants: control, show-paypal
Metric     : Checkout Completion (occurrence of "checkout_completed", expected: increase)
Ran in     : environment "scratch" (mirror experiment 57), 240 scripted users

CONFIG
  PASS  Warehouse is connected (last event 14 s ago)
  PASS  Every variation has a key
  PASS  Split adds up: control 50 / show-paypal 50
  FAIL  Event "checkout_completed" has never arrived in this warehouse
        Closest name that has arrived: "Checkout_Completed" (differs only by case)

SCRIPTED USERS         sent   recorded by Flagsmith
  control exposures     118       118    PASS
  show-paypal exposures 122       122    PASS
  control conversions    24         0    FAIL
  show-paypal conv.      31         0    FAIL
  users in two variants   0         0    PASS

MOST LIKELY CAUSE
  The app sends "Checkout_Completed". The metric listens for "checkout_completed".
  Flagsmith matches event names exactly, so every conversion is ignored, with no error.
    src/routes/checkout.ts:88    flagsmith.trackEvent('Checkout_Completed')

PROPOSED FIX (not applied)
  Change line 88 to trackEvent('checkout_completed'), then run: referee preflight 41

PLAN RECORDED
  Baseline 10%, smallest lift worth detecting 25%  ->  2,507 users per variant
  Minimum run time: 7 days

VERDICT: NOT READY. Experiment 41 has not been started. Nothing in production changed.
```

### Mock: decision brief, approving

```
EXPERIMENT REFEREE - DECISION BRIEF                     2026-11-29 09:15 UTC
Experiment : "PayPal button at checkout" (id 41)   running 2 d 3 h   results as of 09:12
Hypothesis : Showing PayPal at checkout raises checkout completion by at least 25%.

RECOMMENDATION: SHIP "show-paypal" to everyone.

RESULT (Flagsmith's numbers, not recomputed)
                  users   completed    rate
  control         2,612        261    9.99%
  show-paypal     2,588        324   12.52%
  Lift +25.3%   95% interval +6.0% to +44.5%   Chance to beat control 99.5%

CAN WE TRUST IT?  7 of 7 pass
  PASS  Split matches plan: 50.2 / 49.8 against 50 / 50 (p = 0.74; alarm below 0.001)
  PASS  Split steady hour by hour
  PASS  Users seen in two variants: 0 of 5,200 (alarm above 0.1%)
  PASS  Both variants are sending conversions
  PASS  Rollout and split unchanged since start
  PASS  Planned sample reached: 2,588 of 2,507 per variant
  PASS  Minimum run time reached: 2 d 3 h of 2 d (demo policy; default 7 d)

READ BEFORE APPROVING
  - The win is solid: the whole interval is above zero.
  - "At least 25%" is not proven. The true lift could be as low as +6%.
  - No guardrail metric is attached. I cannot say whether refunds or errors moved.

IF YOU APPROVE, I WILL SEND EXACTLY THIS
  POST /api/v1/environments/<env>/experiments/41/complete/
  {"rollout_decision": "variant", "rollout_variant": 1207}
  Effect : the experiment ends and cannot be restarted. Results freeze.
           Every user gets "show-paypal".
  Undo   : set the flag back by hand. The experiment cannot be reopened.

Approve by merging PR #12, or type the experiment id to confirm: _
```

### Mock: decision brief, refusing

```
RECOMMENDATION: DO NOT TRUST THIS RESULT. No rollout is offered.

Flagsmith shows show-banner "Winning" at 97.7% (lift +18.6%).
  BLOCK  Split is 55.9 / 44.1 against a planned 50 / 50.
         630 fewer users in show-banner than in control. Chance of that by luck: under 1 in a trillion.
  SINCE  The gap is present from the first hour, so it is not a late change or a ramp.
  CAUSE  Users are going missing from show-banner before their exposure is recorded.
         If the missing users convert less than average, the variant looks better than it is.
  NEXT   Check whether the banner code path flushes events before the page closes.
PROPOSED: pause experiment 44. Approve? [type id]
```

---

## 9. Staging each failure

Build one simulator with a fixed random seed and switches. Send scripted users through a small server-side demo app (Node or Python), so the app's own instrumentation is what gets tested.

| Failure | How to stage it | What catches it | Demo value |
|---|---|---|---|
| Event name typo | App sends `Checkout_Completed` | P3 names the near-miss; P5 shows zero conversions | **Best pre-flight failure.** Deterministic, one-line fix |
| Variation without a key | Add a variation through the API with no key | P2; P5 shows no exposures for it | Good |
| Track before identify | Request the experiment flag before identifying | P5: zero exposures | Good, but the cause comes from the code scan |
| No flush | Exit the simulator process without flushing | P5: recorded less than sent | Good |
| Dropped exposures in one variant | Skip the exposure for 70% of "mobile" users in the variant only; give mobile a lower conversion rate | H1 and H2. Flagsmith's own warning should fire too, unless the blind spot is real | **Best in-flight failure.** The true effect is zero, yet the variant "wins" |
| Doubled metric event | Variant fires the event twice; use a Count or Sum metric (Occurrence is immune) | H5 | Good stretch. Lift shows near +100% |
| Stopped too early | Run `decide` at about 15% of planned sample with a lucky early lead | D2 and D3 give KEEP RUNNING while the banner says ship | Cheap and makes the peeking point |
| Split changed mid-run | `PATCH .../rollout/` from 50/50 to 80/20 | H6 | Cheap |
| Bot burst | 800 new identities in ten minutes, none converting | H8, weakly | Skip |

Expected values for the dropped-exposures scenario, with 3,000 users assigned per arm, desktop 70% converting at 13%, mobile 30% at 3%, and no real difference between arms: control records 3,000 users and 300 conversions (10.0%); the variant records 2,370 and 281 (11.9%). Flagsmith's formula gives lift +18.6%, interval +0.4% to +36.8%, chance to win 97.7%. Chi-squared is 73.9, p about 8 × 10⁻¹⁸. A random run will wobble around these numbers; fix the seed and check before recording.

**Timing traps**

- Results only count events stamped after the experiment's `started_at` [source]. You cannot back-fill a week of history into an experiment started this morning. **Start the demo experiments on day 2** so they have a day or two of run time by recording.
- Refresh is limited to once per 5 minutes per experiment. Record in separate takes.
- With the Python SDK, set `max_buffer_items=1` so short scripts do not lose events [docs].

---

## 10. Demo script (three minutes)

Seeded before recording, in one project: a scratch environment and a production-like environment, both with a connected warehouse, and three flags.

| Flag | State at recording | Purpose |
|---|---|---|
| `pricing_cta` | Experiment created, not started; app has the event name typo | Pre-flight failure |
| `shipping_banner` | Running since day 2 with dropped exposures | In-flight refusal |
| `paypal_button` | Running since day 2, clean, planned sample reached | Approval |

| Time | On screen | Said |
|---|---|---|
| 0:00 to 0:20 | Flagsmith results page for `shipping_banner`: "Winning", 97.7% | "Flagsmith says ship. One API call makes it permanent. This result is wrong, and nothing here stops me." |
| 0:20 to 1:05 | `referee preflight` on `pricing_cta`. Report scrolls: three passes, then the typo and the file and line. Fix one line, re-run (cut), all pass. Type the id to start. | "Before any real user is enrolled, the referee sends 240 scripted users through the app and compares what it sent with what Flagsmith recorded. Conversions: zero. It found why." |
| 1:05 to 1:50 | `referee decide` on `shipping_banner`. The refusal brief. The hourly split. | "Same experiment as the opening. The split should be 50/50 and it is 56/44. Users are going missing from one side. The referee will not offer a rollout. It proposes a pause and waits for me." |
| 1:50 to 2:40 | `referee decide` on `paypal_button`. Brief, seven passes. PR opens. Merge. Action log shows the `complete` call. Flagsmith shows completed and the variant served to all. | "A clean one. Seven checks pass, and it still tells me what it cannot vouch for. It shows the exact request, I approve by merging, and only then does it call Flagsmith." |
| 2:40 to 3:00 | The autonomy table | "It reads and tests on its own. It asks before anything a user would notice. It never completes without sign-off." |

If the blind-spot test on day one comes back positive, add one line at 1:05: "Flagsmith's own mismatch warning did not fire here."

---

## 11. Four-day build plan

One developer with a coding assistant, Thursday 26 to Sunday 29 November.

| Day | Goal | Done when |
|---|---|---|
| **1, Thu** | Ground truth. Run the day-one test list. Stand up the demo app and simulator. Get one experiment with real data. Choose Cloud or local Docker by midday. Enable the scratch environment's warehouse first thing. | Saved JSON fixtures of real `results` and `exposures`. A sheet answering each day-one test. |
| **2, Fri** | The check library against fixtures, with unit tests. `preflight` end to end, terminal output. **Start the two long-running demo experiments by evening.** | `referee preflight` catches the typo and passes after the fix. |
| **3, Sat** | `decide`: gates, brief, typed approval, the `complete` call, verification. Then H1 cross-check and H2 time slice. Then the PR approval path. | A clean experiment completed through the tool. The staged one refused. |
| **4, Sun** | Fix, record in takes, README, submit. No new features after midday. | Video and repository submitted. |

**Minimum version**

- Demo app and seeded simulator.
- `preflight` with P1 to P5 and the event-name diagnosis.
- `decide` with H1, H3, H4, D1 to D4, the brief, typed terminal approval and `complete`.
- The autonomy boundary enforced in code: the model has no write tool.

**Stretch, in order of value for effort**

1. H1 cross-check against the experiment's split, plus H2. Cheap and the strongest in-flight moment.
2. Pull request as the approval surface.
3. Scheduled `check` with a pause proposal.
4. H5 doubled-event check.
5. Code scan that names the file and line.
6. A/A mode.
7. Reads through the MCP server.

**Where to cut**

- Cloud experimentation unavailable by midday on day 1: move to local Docker and stop trying.
- Payload lacks per-variant sums: drop H5.
- Creating the mirror through the API is flaky: create the scratch experiment by hand once and have `preflight` reuse it.
- PR path slips: ship the terminal approval.
- Model tool loop slips: one model call that turns the check results into the brief, with diagnosis as fixed rules.

**Top risks**

1. **Access.** Beta, possibly gated, and the managed warehouse can sit pending for hours. Mitigation: test first thing; Docker fallback.
2. **Undocumented response shape.** The spec is wrong for results and exposures. Mitigation: fixtures on day 1, defensive parsing.
3. **Judges know the product.** Flagsmith staff will spot a duplicated feature at once. Mitigation: say on screen what Flagsmith already does and what you add.
4. **Demo timing.** Refresh limits, pipeline lag, run time that cannot be faked. Mitigation: start experiments on day 2; record in takes.
5. **Statistics credibility.** A newcomer writing inference invites holes. Mitigation: one chi-squared test and one sample-size formula; every other number is Flagsmith's.
6. **Contradicting the host on peeking.** Mitigation: frame the stopping rule as team policy and cite GrowthBook.
7. **Request quota.** About 12,000 scripted users across the demo, more with re-runs. Mitigation: develop locally, record once on Cloud.
8. **Beta churn.** Endpoints may change during the week. Mitigation: keep every Flagsmith call in one module.

---

## 12. How it differs

### From the nearest prior art

| Prior art | What it does | Where it stops | The referee's difference |
|---|---|---|---|
| **Flagsmith's coding-agent prompt** | Creates flag, metric and experiment; instruments the app; starts it; offers simulated traffic; reads results | Starts first and simulates into the live experiment. Does not interpret, gate or complete | Tests before start, in a disposable environment. Covers everything after "read results" |
| **Flagsmith's results page** | SRM warning, floors, quarantine, verdict, banner | Detection only. No cause, no stopping rule, no brief, no approval | Reads those signals, adds cause, policy and a gate |
| **GrowthBook `experiment-analyze` skill** | Read-only readout behind checks: SRM, multiple exposures, minimum data, guardrails, power | Its own reference lists root-cause diagnosis and synthetic traffic as not done. GrowthBook only | **Closest in spirit.** The referee adds pre-flight and the gated write, on Flagsmith |
| **GrowthBook decision framework** | Ship, roll back, review, days left, unhealthy; minimum run time; target effect | Recommends only. Pro and Enterprise plans | Same idea as a policy file, for a platform without it |
| **Statsig health checks** | Nine checks after launch; exposure stream; assignment reasons | Investigation is manual; nothing before launch | Pre-flight; cause named in words |
| **Eppo diagnostics** | Seven diagnostics on a schedule; dimension highlights; the SQL behind each | No pre-launch check | Pre-flight. Eppo is ahead on dimension slicing, which Flagsmith's API cannot support |
| **PostHog** | SRM alert; event-existence check on metric save; MCP can end an experiment and ship a variant | Manual SRM checklist; no approval step described on the ship call | Approval is structural |
| **Optimizely** | Automatic SRM detection; "pause immediately"; AI results summary | Cause-finding is manual | Same |

### From likely hackathon entries

The organisers' starter list (note 01) points entrants at five things. Expect many of each.

| Likely entry | Why the referee stands apart |
|---|---|
| "Set up an experiment from a prompt" | Flagsmith ships this. The referee starts where it ends. |
| "Roll out the winner after approval" | Most will read the top number, ask yes or no, and call `complete`. The referee's value is the cases where it refuses, and the evidence it shows. |
| "AI summary of results" | A summary of a broken experiment is a confident wrong answer. The referee puts the health gate first. |
| Stale-flag cleanup PRs | Different problem; most crowded. |
| "Which flags does this user see" | Different problem; easiest, so common. |

The line to hold in the pitch: every other entry makes the experiment workflow faster, and this one makes it harder to ship a wrong answer.

---

## 13. Limits of this research

- 49 web calls. Flagsmith docs and source came through a summarising fetch tool. Only the OpenAPI file and the Fabijan paper were read directly.
- The source-code readings are of `main` on 2026-11-25. The SRM blind spot is an inference joining two summarised reads; treat it as a hypothesis until tested.
- The JSON shape of results and exposures payloads is inferred from dataclass names, not seen.
- No first-hand user evidence for Flagsmith. Reddit not searched. Three Hacker News searches found nothing first-hand.
- Not opened this round: Statsig's "Managing SRM" page, GrowthBook's SRM threshold page, Optimizely's causes page, LaunchDarkly's experiment health docs, Kameleoon, the Spotify guardrails post, the Booking.com paper. Claims about them are carried from note 04 and marked.
- Time estimates in the by-hand walk-through are mine.
- Failed: `Flagsmith/experimentation-demo-app` (404), varianceexplained.org (certificate error), two Optimizely URLs (moved; a third opened).

## 14. Sources opened this round

Flagsmith docs
- https://docs.flagsmith.com/experimentation
- https://docs.flagsmith.com/experimentation/statistics
- https://docs.flagsmith.com/experimentation/set-up-with-a-coding-agent
- https://docs.flagsmith.com/experimentation/example-paypal-button
- https://docs.flagsmith.com/experimentation/analyse-an-experiment
- https://docs.flagsmith.com/experimentation/run-an-experiment
- https://docs.flagsmith.com/experimentation/create-an-experiment
- https://docs.flagsmith.com/experimentation/create-metrics
- https://docs.flagsmith.com/experimentation/self-hosting
- https://docs.flagsmith.com/experimentation/connect-a-warehouse

Flagsmith API and source
- https://api.flagsmith.com/api/v1/swagger.yaml
- https://github.com/Flagsmith/flagsmith/tree/main/api and /api/experimentation
- https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/experimentation/ : `stats.py`, `views.py`, `dataclasses.py`, `constants.py`, `serializers.py`, `services.py`, `results_query.py`, `models.py`, `mappers.py`, `tasks.py`

Flagsmith blog
- https://www.flagsmith.com/blog/bayesian-a-b-testing
- https://www.flagsmith.com/blog/dogfooding-experimentation

Playbooks
- https://exp-platform.com/Documents/2019_KDDFabijanGupchupFuptaOmhoverVermeerDmitriev.pdf
- https://lukasvermeer.nl/srm/docs/faq/
- https://www.alexmolas.com/2025/10/30/bayesian-ab-test-peeking.html
- https://engineering.atspotify.com/2026/9/why-spotify-is-not-using-bayesian-a-b-testing/

Other vendors
- https://docs.statsig.com/experiments/monitor
- https://docs.geteppo.com/experiment-analysis/diagnostics/
- https://docs.growthbook.io/app/experiment-decisions
- https://github.com/growthbook/skills
- https://raw.githubusercontent.com/growthbook/skills/main/skills/experiments/references/experiment-analyze.md
- https://posthog.com/docs/experiments/troubleshooting
- https://docs.optimizely.com/experimentation-strategy/docs/take-action-now-srm-detected-experiment-health

Hacker News (via Algolia)
- https://hn.algolia.com/api/v1/search?query=%22sample%20ratio%20mismatch%22&tags=comment&hitsPerPage=30
- https://hn.algolia.com/api/v1/search?query=A%2FB%20test%20tracking%20bug%20invalidated%20results&tags=comment&hitsPerPage=40
- https://hn.algolia.com/api/v1/search?query=%22A%2FA%20test%22%20bug%20experiment&tags=comment&hitsPerPage=40
