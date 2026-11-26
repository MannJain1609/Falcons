# 04 - Pain points on flag-based experimentation platforms

Research slice: the experiment workflow on Statsig, PostHog, Optimizely Feature Experimentation, Eppo (now Datadog Experiments), Amplitude Experiment, VWO, Kameleoon and AB Tasty.
Date of research: 2026-11-25. Method: WebSearch and WebFetch only, 41 calls.

## How to read this

- **Verified** means I opened the page and the claim comes from its content. **Unverified** means I only saw a search snippet, or the page refused the fetch.
- Short quotes were relayed by the fetch tool's summariser, except the Booking.com paper, which I read directly. Re-check any quote against its source before reusing it in a pitch.
- I did not check what Flagsmith's own Experimentation product already does. Every "gap" below is a gap at other vendors or in general practice, and needs checking against Flagsmith before you build.
- The "agent fit" and "hackathon demo" notes are my inference from the evidence, not something a source states.

## Summary

The strongest finding is a split between detection and diagnosis. Every platform I checked detects a broken experiment (sample ratio mismatch, missing exposures) automatically, then hands the user a manual runbook to find the cause. That runbook is long, mechanical and data-driven, which is the shape of work an agent does well.

The second finding is that vendors have already shipped AI for three chores: writing the results readout, opening a cleanup PR after the experiment, and critiquing the hypothesis. That validates demand, and it also means those three are no longer novel on their own.

Evidence was weakest where I expected it to be strongest: I found no first-hand practitioner threads on Reddit, and G2 cons came through only as aggregate tallies. Most evidence here is vendor documentation, vendor changelogs, public GitHub issues and published engineering papers.

## Ranked pain points

Ranked by strength of evidence multiplied by how often the chore recurs.

| # | Pain point | Recurs | Evidence | Vendors automate it? |
|---|---|---|---|---|
| 1 | Diagnosing an unhealthy experiment (SRM, missing or wrong exposures) | Every experiment | Strong | Detection yes, diagnosis no |
| 2 | Closing out: ship the winner, remove losing code and the flag, in the right order | Every experiment | Strong | Yes (PostHog, Statsig) |
| 3 | Interpreting results and writing the readout | Every experiment | Strong, mostly vendor-side | Yes (Statsig, Optimizely, Amplitude) |
| 4 | Pre-launch QA of flag, exposure and metric events | Every experiment | Medium | Partly |
| 5 | Design: hypothesis, metrics, sample size and duration | Every experiment | Medium | Partly (Statsig, Optimizely) |
| 6 | Watching guardrails and deciding stop or continue | Every experiment | Medium | Alerts yes, decision no |
| 7 | Recording learnings and finding past experiments | Every experiment (write), occasional (search) | Medium | Partly (Statsig) |
| 8 | Overlapping experiments and mutual exclusion | Only with several concurrent tests | Medium | Mature vendors yes, PostHog no |
| 9 | Launch-channel status questions and manual ramping | Every rollout | Thin (one vendor post) | Amplitude |

---

## 1. Diagnosing an unhealthy experiment

**The chore.** A health check fires: the split is not the configured ratio, exposures have stopped, or users appear in two variants. Someone then has to find out why before any result can be trusted.

**Who and how often.** Engineer or analyst. The check should be read after launch and again before reading results, on every experiment. A real SRM shows up in roughly 1 in 20 experiments on the published figures below.

**Evidence (verified).**
- Lukas Vermeer's SRM FAQ cites the Microsoft KDD'19 paper: "approximately 6% of experiments at Microsoft exhibit an SRM", and LinkedIn's paper at about 10% of triggered experiments. It says root-causing "may require significant debugging" and that results cannot be analysed as usual once an SRM exists. https://lukasvermeer.nl/srm/docs/faq/
- Kameleoon's docs: "On average, 4.5% of experiments launched on Kameleoon test positive for SRM." The prescribed fix is manual: pause, add a breakdown audience, apply it to every goal, then try device, browser, OS and custom data one at a time until the imbalance appears. https://docs.kameleoon.com/user-manual/experiment-analytics/statistical-methods/sample-ratio-mismatch
- PostHog's experiment troubleshooting page lists 19 distinct problems, each with hand checks. For an SRM alert: check bot traffic, read the flag's activity log for mid-test edits, review the `identify()` flow for split identities, check SDK cache overflow, and wait if under about 1,000 exposures. For unexpected exposure counts it tells the user to search the codebase for every use of the flag key and confirm the call is `getFeatureFlag()`, because `getAllFlags()` records no exposure. https://posthog.com/docs/experiments/troubleshooting
- The Booking.com paper describes platform-level checks for selective attrition that hide the comparative statistics when triggered, so that no owner can ignore the problem. https://arxiv.org/pdf/1710.08217

**Evidence (unverified).**
- Statsig docs describe a health-check banner (exposure balance, SRM by chi-squared, crossover users above 0.1%, no exposures in 24 hours) and automatic breakdown by SDK type, browser, OS and region to suggest the SRM driver. Search snippet of https://docs.statsig.com/experiments/monitor
- PostHog publishes an agent skill named "diagnosing experiment results". The page returned 403. https://mcpservers.org/agent-skills/posthog/skills/diagnosing-experiment-results

**How people cope.** They follow the vendor runbook by hand, slice the data by dimension until something looks uneven, and usually restart the experiment.

**Do vendors automate it?** Detection, yes, everywhere. Diagnosis is partial: Statsig's dimension breakdown is the furthest along (unverified), and PostHog appears to be packaging the runbook as an agent skill (unverified).

**Agent fit.** High.
- Needs: read access to exposure and metric events (direct SQL if the team uses its own ClickHouse or Databricks), the flag's audit log, and the repository to find where the flag is evaluated.
- Safe to automate: running the chi-squared check, slicing by dimension, reading the audit log for mid-test changes, finding flag call sites, writing a ranked list of likely causes.
- Needs human approval: pausing or restarting the experiment, excluding a segment from analysis, any code fix.

**Hackathon demo.** Yes, and it demos well. Script users so one variant loses events on one browser, or change the split mid-test, then have the agent find the cause and name it.

---

## 2. Closing out: ship the winner, remove the losing code and the flag

**The chore.** After a decision, set the winning variant to 100%, hardcode it in the application, delete the losing branch and the exposure code, then archive or delete the flag. The order matters.

**Who and how often.** Engineer, once per experiment. It is often deferred, which is how flag debt builds up.

**Evidence (verified).**
- PostHog's lifecycle docs list the steps and the ordering rule: only disable or delete the flag once "the winning variant is hardcoded in your application" and the check is gone from code. With the GitHub integration PostHog opens a draft PR removing flag checks, which the user must review. Ending without shipping leaves a frozen flag behind. https://posthog.com/docs/experiments/managing-lifecycle
- PostHog's blog (2026-03-27) lists removing the flag wrapper and dead variant code as a workflow step it calls "soon automated". It also reports that 18% of experiments in the prior week were created through its MCP server. https://posthog.com/blog/ai-is-killing-no-code-experiments
- Statsig's AI features post (2026-01-21): stale gate cleanup detects stale gates and generates a pull request in one click from the console, using its GitHub integration. https://statsig.com/blog/statsig-ai-features
- Statsig's MCP docs use stale gate cleanup as their one worked example: list gates of type STALE, find usages in the codebase, remove the check. https://docs.statsig.com/integrations/mcp
- PostHog GitHub issues show the clutter left behind: #38891 "Hide feature flags tied to archived experiments" (open, 6 reactions) and #33069, where a soft-deleted experiment blocked deleting its flag. Listed via https://api.github.com/search/issues?q=repo:PostHog/posthog+experiment+in:title+is:issue&sort=reactions&order=desc&per_page=40

**Evidence (unverified).** PostHog's internal handbook sets a cleanup target of one sprint after a test ends; PostHog's VS Code extension has a "Clean Up Stale Flag" command.

**How people cope.** A manual ticket after each test, or periodic flag clean-up days.

**Do vendors automate it?** Yes. PostHog and Statsig both open cleanup PRs. This overlaps the organisers' starter ideas (stale-flag PRs, roll out the winner), so expect other entrants here.

**Agent fit.** High.
- Needs: flag API write access, repository access, experiment results.
- Safe to automate: drafting the PR that keeps the winning branch, drafting the flag change, checking that no code still references the flag.
- Needs human approval: the rollout to 100%, merging the PR, deleting the flag. The agent should enforce the order (code first, flag last).

**Hackathon demo.** Yes. A sample app with one flagged branch is enough.

---

## 3. Interpreting results and writing the readout

**The chore.** Turn a results table into a decision and a document: what was tested, what moved, how confident, ship or not, what to try next. Then explain it to people who do not read statistics.

**Who and how often.** PM or analyst, once per experiment, plus follow-up questions from stakeholders.

**Evidence (verified).**
- Statsig shipped AI experiment summaries that explain the purpose, make a ship recommendation and highlight metric observations. https://statsig.com/blog/statsig-ai-features
- Statsig then shipped AI-Powered Experiment Reports (2026-10-16, early access): a Report tab with a generated draft, AI analysis and metric cards, editable and exportable to PDF. Statsig describes the work it replaces as assembling the numbers and writing the narrative. https://statsig.com/updates/update/ai-powered-experiment-reports
- Optimizely's "Summarize Results" button produces the experiment name, dates, audience, variations, key metric impacts, next steps and subgroup patterns. The docs tell users to check the full results before critical decisions. The page I opened names the assistant "Mark"; search results call it Opal. https://docs.optimizely.com/experimentation-strategy/docs/summarize-results
- Amplitude's agents post experiment results and a recommendation into a Slack launch channel (2026-05-11). https://amplitude.com/blog/agents-feature-launch-channel
- The Booking.com paper says decentralised decision-making requires nearly everyone to understand hypothesis testing and metrics, and that this takes considerable training time and in-person support. https://arxiv.org/pdf/1710.08217

**Evidence (unverified).** G2 tallies for AB Tasty show reviewers citing a difficult learning curve around advanced features and statistical data (about 20 reviews). VWO's "Copilot Learnings" summarises completed or paused tests.

**How people cope.** A readout template in a doc or slide deck, filled in by hand, and an analyst who answers questions.

**Do vendors automate it?** Yes, and several have. A plain "AI summary of results" is now table stakes at the large vendors.

**Agent fit.** High, with one caution: a summary is only useful if the experiment was healthy, so it should depend on the checks in pain point 1.
- Needs: results (win probability, intervals, exposure counts), the experiment's hypothesis and metric definitions.
- Safe to automate: the draft readout, plain-language explanation, segment breakdowns, stakeholder Q&A.
- Needs human approval: the ship, iterate or kill decision.

**Hackathon demo.** Yes. Easy to show, hard to make stand out unless tied to health checks and to the rollout action.

---

## 4. Pre-launch QA of the flag, exposure and metric events

**The chore.** Before real traffic arrives, confirm that each variant renders, the exposure event fires in the right place, the success event exists and is named correctly, and the split looks right.

**Who and how often.** Engineer, every experiment. Skipped often, and the cost appears days later as an invalid test.

**Evidence (verified).**
- PostHog's newsletter (Lior Neu-ner, 2024-08-06) lists "running an experiment without testing it first" as a mistake. The recommended check is a small phased rollout for a few days to confirm logging works, errors do not rise, and the split matches the expected ratio. It also covers a placement bug: evaluating the flag before filtering out ineligible users dilutes the result. https://newsletter.posthog.com/p/ab-testing-mistakes-i-learned-the
- PostHog troubleshooting covers the failures this QA would catch: "Event(s) not found" when saving a metric because the event was never sent, events firing before flags load, and flags evaluated before `identify()`. https://posthog.com/docs/experiments/troubleshooting
- PostHog issue #8436, "People seem scared to create new experiments(?)": users opened the creation screen and did not save. Listed via https://api.github.com/search/issues?q=repo:PostHog/posthog+is:issue+experiment+notification+OR+slack+OR+%22sample+size%22+OR+%22running+time%22+OR+summary+in:title&sort=comments&order=desc&per_page=20
- PostHog issue #11638 (closed, 7 reactions): teams with dev, staging and production projects recreate experiment configuration in each. Same listing as pain point 2.

**How people cope.** Manual overrides to force each variant, a short ramp at low traffic, an A/A test.

**Do vendors automate it?** Partly. PostHog's MCP lets a coding agent create the experiment, the code change and the wiring together (verified, blog above). I found no vendor feature that runs an automated pre-flight check before launch.

**Agent fit.** High, and less crowded than pain points 2 and 3.
- Needs: flag API, event stream read access, repository access.
- Safe to automate: sending synthetic users through each variant, confirming exposure and metric events arrive with the right properties, checking the split, checking flag call placement in code.
- Needs human approval: starting the experiment on real traffic.

**Hackathon demo.** Yes. The rules allow scripted users, and a pre-flight report with pass and fail lines is clear output.

---

## 5. Design: hypothesis, metrics, sample size and duration

**The chore.** Write a testable hypothesis, choose a primary metric and guardrails, estimate how long the test must run given the baseline rate and the smallest effect worth detecting.

**Who and how often.** PM with an analyst, every experiment.

**Evidence (verified).**
- PostHog's newsletter lists an unclear hypothesis as mistake one, and for duration says to calculate it up front from the current conversion rate, minimum detectable effect and confidence level. https://newsletter.posthog.com/p/ab-testing-mistakes-i-learned-the
- Booking.com enforces pre-registration: owners must state which behaviour they want to change, which metrics support the hypothesis and how they should move. https://arxiv.org/pdf/1710.08217
- Statsig's "experiment hypothesis advisor" gives feedback on a hypothesis while it is being written, against team-configurable criteria. https://statsig.com/blog/statsig-ai-features
- Convert's audit of 14 tools (vendor sites audited June 2026) reports that Optimizely has an agent that reviews experiment configuration for statistical viability, and others that draft hypotheses and variations. Convert is a competitor, so treat it as a third-party summary. https://www.convert.com/blog/ai/ai-ab-testing-tools-audit
- Hacker News: a 2010 comment on the Optimizely launch thread says "Nobody can predict how long a test will take", and a 2018 comment from a competing vendor's CEO says small sites rarely reach significance. Read via https://hn.algolia.com/api/v1/search?query=A%2FB%20testing%20peeking%20experiments&tags=comment&hitsPerPage=30 (comment IDs 1790509 and 16356822)
- PostHog issue #20307 (open): users want reusable templates for experiment goals and secondary metrics. Same listing as pain point 4.

**How people cope.** Online sample-size calculators, a brief template, asking a data scientist.

**Do vendors automate it?** Partly. Hypothesis critique exists at Statsig; configuration review exists at Optimizely. I did not find an agent that reads a team's real baseline traffic and proposes duration and split.

**Agent fit.** Medium to high.
- Needs: historical event volume and baseline conversion for the chosen metric, the list of existing metrics.
- Safe to automate: the draft brief, duration estimate, a warning that the test cannot reach a conclusion at current traffic, suggested guardrails.
- Needs human approval: the hypothesis itself, metric choice, audience.

**Hackathon demo.** Yes, if you seed some baseline event history.

---

## 6. Watching guardrails and deciding stop or continue

**The chore.** While a test runs, watch for harm to metrics other than the target, resist stopping on an early blip, and decide when enough is enough.

**Who and how often.** Experiment owner, daily while each test runs.

**Evidence (verified).**
- Spotify's Confidence blog (updated 2026-08-03) says about 42% of Spotify experiments are rolled back after guardrails flag regressions. Guardrails "force the conversation" but "don't automate the decision": a person still judges size, persistence and relevance. Vendor blog. https://confidence.spotify.com/blog/42-percent-rolled-back
- Booking.com: "we could easily automate such stops", but the company chose not to, because judging harm against learning value is left to the owner. https://arxiv.org/pdf/1710.08217
- PostHog's newsletter lists neglected counter metrics and ending tests early as mistakes. https://newsletter.posthog.com/p/ab-testing-mistakes-i-learned-the
- Hacker News comments describe peeking as a discipline problem that a Bayesian dashboard alone does not solve (comment 28096175, 2021), and the false-positive cost of shipping many winners while watching a dozen KPIs (comment 44342175, 2025). Same Algolia URL as pain point 5.
- Datadog Experiments (2026-04-02, built on Eppo) leads its pitch with real-time observability guardrails. https://www.datadoghq.com/newsroom/press-releases/datadog-experiments-launches/
- PostHog issue #25727, multi-armed bandits (open, 37 reactions): users want traffic moved to the better variant automatically. Listing as in pain point 2.

**Evidence (unverified).** Uber and DoorDash engineering posts on autonomous and metric-aware rollouts; Spotify's glossary advising auto-rollback only for metrics with an unambiguous meaning.

**What I did not find.** Direct evidence for tests left running for months, or for novelty effects as a day-to-day chore. Both are widely asserted; I opened no source that documents them.

**Agent fit.** Medium. Two independent sources (Spotify, Booking) say the decision should stay human, which matches the hackathon's approval criterion.
- Safe to automate: a daily digest, a flag when a guardrail moves, a "this test has reached its planned duration" nudge, a proposed action.
- Needs human approval: stopping, rolling back, extending.

**Hackathon demo.** Yes. Script a guardrail regression in one variant and show the agent proposing a rollback.

---

## 7. Recording learnings and finding past experiments

**The chore.** Write down what was learned, tag it so it can be found, and check before a new test whether it has been run before.

**Who and how often.** PM or analyst. Writing is per experiment; searching is occasional.

**Evidence (verified).**
- Booking.com keeps every experiment since the first in a searchable repository, and still cannot answer topic questions across it without tags. On tagging: "this approach is proving not sustainable", because tags need normalising and upkeep. https://arxiv.org/pdf/1710.08217
- Statsig's natural-language experiment search (beta, warehouse-native customers) answers questions such as which experiments most affected retention and returns the three best matches. https://statsig.com/blog/statsig-ai-features
- PostHog's lifecycle docs tell users to document conclusions in the experiment description by hand. https://posthog.com/docs/experiments/managing-lifecycle

**Evidence (unverified).** Statsig Knowledge Base, AB Tasty Learnings Library, Kameleoon Learnings menu, VWO Copilot Learnings. Four vendors building the same thing is a demand signal, but I opened none of those pages.

**Agent fit.** High for a language model: this is retrieval over free text, the exact problem Booking says tags fail at.
- Safe to automate: writing the learning record at close-out, answering "have we tested this?", warning at design time that a similar test exists.
- Needs human approval: little. Low risk, since it is read-mostly.

**Hackathon demo.** Possible, but needs a seeded history of past experiments to be convincing, and the payoff is less visible in a short demo.

---

## 8. Overlapping experiments and mutual exclusion

**The chore.** Work out whether two concurrent tests touch the same users and the same surface, and keep them apart if so.

**Who and how often.** Whoever coordinates experiments. Only matters once a team runs several at once.

**Evidence (verified).**
- PostHog issue #106344, "Mutually exclusive experiment layers" (opened 2026-09-24, open). Holdouts are the only workaround; a cross-experiment exposure view shows overlap without preventing it. Two PostHog contributors added demand notes, one reading "+1 from a customer call" and one citing a support ticket. https://github.com/PostHog/posthog/issues/106344
- Spotify's engineering blog (2021) describes the same-user-in-two-experiments problem at hundreds of concurrent tests, and tooling that shows bucket history and overlap with past experiments. https://engineering.atspotify.com/2021/03/spotifys-new-experimentation-coordination-strategy/

**What I did not find.** Any source describing an experiment calendar or spreadsheet kept by hand. The Spotify post does not describe the manual process it replaced.

**Agent fit.** Medium. Detection is easy (which flags share segments, which code paths share files); enforcing exclusion depends on what the platform supports.

**Hackathon demo.** Moderate. It needs two or more simulated experiments and is harder to make visually clear.

---

## 9. Launch-channel status questions and manual ramping

**The chore.** Answer "how is the rollout going?" in Slack, paste charts, and ask an engineer to raise the percentage.

**Evidence (verified, single vendor source).** Amplitude's post (2026-05-11) lists checking flag performance by hand, screenshotting charts into Slack and messaging an engineer to ramp. Its agents answer data questions in thread, post alerts and snapshots, and ramp or switch off a flag on command. The post describes no formal approval step. https://amplitude.com/blog/agents-feature-launch-channel

**Agent fit.** High, but evidence is one marketing post. The missing approval step is a point where a hackathon entry can do better than the vendor.

**Hackathon demo.** Yes, as a Slack or chat surface on top of any of the above.

---

## What teams built internally

- **Booking.com** (verified, https://arxiv.org/pdf/1710.08217): a central searchable repository of every experiment; two independent metric pipelines compared against each other with alerts on discrepancies; a pool of A/A experiments to validate the statistics; selective-attrition checks that hide results; enforced pre-registration.
- **Spotify** (verified, engineering blog above): bucket-based coordination with exclusivity programmes and overlap history. Mandatory global and local guardrails (verified, Confidence blog).
- **Microsoft and LinkedIn** (verified through the Vermeer FAQ): SRM detection as a gate before analysis, plus a published taxonomy of causes and ten rules of thumb for diagnosis.
- **Uber, DoorDash** (unverified): autonomous or metric-aware rollouts that detect regressions and act.

I found no public description of a home-built Slack digest bot or notebook template, though the vendor features in the next section imply teams were doing this by hand.

## AI and agent features the vendors have shipped

| Vendor | Feature | What it does | Status |
|---|---|---|---|
| Statsig | MCP server (v3, Oct 2026) | 18 default tools: read, create and update gates, experiments, configs, metrics, logs. Update and destructive tools require a `confirmation`; project review policies still apply | Verified (docs); v3 date from snippet |
| Statsig | Stale gate cleanup | Detects stale gates, opens a PR removing the branch | Verified |
| Statsig | Hypothesis advisor | Live feedback on a hypothesis against team criteria | Verified |
| Statsig | AI experiment summary | Purpose, ship recommendation, metric observations | Verified |
| Statsig | AI experiment reports | Editable generated readout, PDF export, early access | Verified |
| Statsig | Natural-language experiment search | Plain-language queries over past experiments, beta | Verified |
| PostHog | MCP and CLI for experiments | Agent creates the experiment, the variant code and the wiring; 18% of experiments in one week came through MCP | Verified |
| PostHog | Flag cleanup PR on experiment end | Draft PR removing flag checks, keeps the shipped path | Verified |
| PostHog | End-of-experiment notification | In-app notice to the creator with the primary metric outcome | Verified |
| PostHog | "Self-driving" issue pickup | A bot comment on issue #106344 says the issue was picked up and research done | Verified as a comment; product behaviour not checked |
| PostHog | Diagnosing-experiment-results agent skill | Appears to package the troubleshooting runbook for agents | Unverified (403) |
| Optimizely | Summarize Results | One-click plain-language summary with next steps and subgroup findings | Verified |
| Optimizely | Configuration review, hypothesis and variation drafting agents | Reviews statistical viability; drafts ideas | Verified via Convert audit only |
| Optimizely | Experimentation Program Overview agent | Velocity, win rate, top experiments over a period | Unverified |
| Amplitude | Agents in Slack launch channel | Answer metric questions, post alerts, summarise results, ramp or kill flags on command | Verified |
| Amplitude | MCP tools for experiments and flags | `use_amp_experiments`, `use_amp_flags` | Unverified |
| Datadog (Eppo) | Datadog Experiments | Warehouse-native analysis tied to RUM, APM and logs, with real-time guardrails. The release names no AI or MCP feature | Verified |
| VWO | Copilot | Prompts produce variants, metric tracking and segments; summarises recordings | Verified via Convert audit; VWO pages unverified |
| Kameleoon | PBX, prompt-based experimentation | Builds a working test from a description | Verified via Convert audit |
| Kameleoon | SRM alerting | In-app flag at p below 0.001 on the Health tab | Verified |
| AB Tasty | EmotionsAI | Segments visitors into ten emotional-needs cohorts | Verified via Convert audit |

Convert's audit classes 58% of the AI features it reviewed as a chat layer over existing actions and 5% as fully agentic. https://www.convert.com/blog/ai/ai-ab-testing-tools-audit

## Where the open space is

My reading of the evidence, for the hackathon:

1. **Health diagnosis (pain point 1) is the best-evidenced gap.** Vendors detect; humans diagnose. The runbook is documented in public, so an agent has a specification to follow.
2. **Pre-flight QA (pain point 4) is under-served.** No vendor feature I found checks an experiment with synthetic users before launch, and the hackathon rules permit scripted traffic.
3. **Readout and cleanup (pain points 2 and 3) are validated but crowded.** They match the organisers' starter ideas and existing vendor features. They work better as the final step of a larger flow than as the whole entry.
4. **A chained flow is stronger than any single step.** Health check, then readout, then a rollout proposal for approval, then a cleanup PR. Each step has verified vendor demand, and the two approval points (rollout, PR merge) fit the judging criterion directly.

## Gaps and limits of this research

- **Reddit:** no thread opened. One search returned nothing usable, and I did not spend more budget there.
- **G2, Capterra, TrustRadius:** search snippets only. Learning curve was the recurring complaint; I found no reviewer-level text on QA or readouts.
- **Pages that failed:** the Microsoft ISE post on agents setting up experiments (404), Optimizely's automated-analysis recipe (404), the PostHog agent skill page (403), the PostHog blog version of the A/B mistakes post (body missing; the newsletter version worked).
- **Not opened:** Airbnb's guardrails post, the Uber and DoorDash rollout posts, the Statsig monitoring docs, and the vendor pages for VWO, AB Tasty and Kameleoon learnings features.
- **Eppo:** nothing found on Eppo-specific pain points. Only the Datadog launch release.
- **Bias:** most sources are vendors describing problems their product solves. The independent sources are the Booking.com paper, the Vermeer FAQ, Hacker News comments and PostHog's public GitHub issues.
