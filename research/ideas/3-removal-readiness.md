# Idea 3 deep dive: removal-readiness check, then the cleanup PR

Written 2026-11-25 for Toggle Wars Track 02. Builds on the first-round notes in this folder's parent (`00` to `07`).

## How to read this file

Every claim carries a label saying how far it was checked.

| Label | Meaning |
|---|---|
| **[spec]** | Read directly in Flagsmith's OpenAPI file, https://api.flagsmith.com/api/v1/swagger.yaml, which I saved and searched this session (840 KB, 31,013 lines). Paths and field names are copied from it. |
| **[source]** | Read in Flagsmith's open-source code on GitHub this session. The file URL is given. |
| **[docs]** | Read on a Flagsmith docs or blog page this session. |
| **[opened]** | A non-Flagsmith page I fetched this session. |
| **[notes 0X]** | Taken from the first-round note of that number. That round opened the URL; I did not re-open it. |
| **[unverified]** | Seen only in a search-result snippet. |
| **TEST ON DAY ONE** | The design depends on it and I could not confirm it. Section 5.4 collects all of these. |

Two cautions about the evidence:

- Pages reach me through a fetch tool that summarises. The OpenAPI file is the exception: I searched the raw text. Short quotes below are as the tool returned them. Re-check the wording against the live page before using any quote in a pitch.
- The spec describes what the API should do. An open Flagsmith issue (#7679) says live responses do not always match it [notes 01]. Log real responses before building on them.

I used 48 searches and fetches.

---

## 1. Verdict

**The idea as sketched is weaker than the shortlist claimed, on novelty. It is about as strong on demand and somewhat stronger on feasibility. One narrow slice of it is stronger than the shortlist knew.**

| | Shortlist said | After the deep dive |
|---|---|---|
| **Demand** | Strongest problem overall | Unchanged in general: the best-evidenced chore in every first-round note. Weaker for the hackathon's likely user. The big numbers come from DoorDash and Uber. A small team with 20 flags feels this as a nuisance, and Flagsmith-specific evidence is mostly Flagsmith's own voice. |
| **Feasibility** | Data is in the MCP server; staleness must be self-computed | Stronger. Every read the agent needs is a documented endpoint with no plan restriction that I could find, and the spec shows archiving as a writable field on the MCP tool `update_feature`. Two real limits: evaluation counts exist only if the app's SDK has analytics switched on (it is off by default), and Flagsmith's code scanner is a narrow pattern match. |
| **Novelty** | "LaunchDarkly already has a removal-readiness tool" | Weaker. The closer competitor is Flagsmith itself. Its codebase already has a Lifecycle feature with six stages, two of which are "removed from code but still evaluated, wait" and "no longer evaluated, safe to delete". The docs for it were opened as a pull request on 24 November 2026, the day before this research. The safe / caution / blocked verdict and the "code first, archive later" ordering are also already written down by LaunchDarkly and PostHog. |

**What changed my mind in each direction**

Three findings cut against the idea:

1. Flagsmith's Lifecycle feature classifies every flag as New, Live, Stale, Permanent, To Monitor or To Remove, using code references, evaluation data and the Stale tag [source: https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/features/feature_lifecycle/services.py ; docs PR https://github.com/Flagsmith/flagsmith/pull/9098]. "Hold the delete until evaluations stop" is therefore already Flagsmith's own model.
2. Flagsmith already has a button that opens a GitHub cleanup issue listing every reference [source: https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/integrations/github/views.py], and its blog calls an LLM-written removal PR "a reasonable next step once the data layer is solid" [docs: https://www.flagsmith.com/blog/code-references-announcement].
3. A plain "find stale flags, let an LLM delete them, open a PR" entry will be submitted many times. It is a starter idea, and a community skill that names Flagsmith already does it on paper [opened: https://clawhub.ai/charlie-morrison/feature-flag-cleanup].

Five findings open a gap that none of the above fills:

1. **Flagsmith's three useful stages need a paid plan.** Stale, To Monitor and To Remove all require the Stale tag, which is Scale-Up and Enterprise only and needs feature versioning [source, docs]. On Free, by my reading of the code, every flag is New, Live or Permanent forever. TEST ON DAY ONE.
2. **Flagsmith's cleanup issue never says which branch to keep.** Its body tells the reader to delete the check "so that the code path is no longer guarded by the feature flag" [source: https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/integrations/github/constants.py]. For a flag that is off in production, following that turns the feature on. It is the documented incident, written into a template.
3. **Nobody on the Flagsmith side compares the code's fallback with what Flagsmith serves.** I found no check of this in the lifecycle code, the docs or the MCP tool list.
4. **"No evaluations" is trusted even when it means "no data".** SDK analytics are off by default [docs: https://docs.flagsmith.com/managing-flags/flag-analytics]. A flag whose app never switched analytics on has no usage rows, and the lifecycle code reads that as not in use. On a paid plan, a stale-tagged flag that the scanner also fails to see would be shown as "To Remove", safe to delete, while it may be evaluated thousands of times a day.
5. **The official scanner looks likely to miss common Flagsmith idioms.** Its pattern needs a function whose name contains "feature" or "flag", immediately followed by a quoted flag name [source: https://raw.githubusercontent.com/Flagsmith/ci/main/src/code_references/cli/scan_code_references.py]. By my reading that misses `flagsmith.getValue('x')` and `useFlags(['x'])`, plus every constant, enum and wrapper. TEST ON DAY ONE, because the differentiation leans on it.

**Bottom line.** Do not build "an agent that opens PRs to remove stale flags". Build the check that sits in front of removal and answers one question per flag: *what does each place that reads this flag do today, and what will it do once the flag is gone?* Section 9 names the slice and argues for it. If the developer does not want a code-centric project, nothing here raises this idea above the shortlist's first choice.

---

## 2. The problem, for a newcomer

### 2.1 Glossary

| Term | Plain meaning |
|---|---|
| **Feature flag** | A named switch stored in a service such as Flagsmith. Code asks "is `new_checkout_flow` on?" and takes one of two paths. The switch can be flipped without deploying code. |
| **Flag key / flag name** | The string the code uses to ask, for example `"new_checkout_flow"`. In Flagsmith this is the feature's `name`. |
| **Environment** | A separate copy of every flag's state: development, staging, production. A flag can be on in one and off in another. |
| **Value flag (remote config)** | A flag that carries a value as well as on/off, such as `max_upload_mb = 50`. |
| **Read site** | A place in code that reads a flag. Fowler's article calls it a toggle point. |
| **Evaluation** | One read of a flag by running code. Flagsmith counts these per flag, per environment, per day, if the SDK is told to report them. |
| **Fallback / default** | The answer the code uses when Flagsmith cannot give one: the service is unreachable, or the flag does not exist. It is chosen when the flag is first written and rarely looked at again. |
| **Default flag handler** | Flagsmith's server-side mechanism for the fallback: a function you supply that returns a flag when the real one is missing. |
| **Segment override** | A rule giving one group of users a different state: "on for the `beta` segment, off for everyone else". |
| **Identity override** | The same for one named user. |
| **Release flag** | Hides unfinished work until launch. Meant to live days or weeks. |
| **Experiment flag** | Splits users between variants for an A/B test. Meant to live until the test ends. |
| **Ops flag / kill switch** | Lets an operator turn something off in an emergency. Often permanent. It may never be flipped, and that is fine. |
| **Permission flag** | Gives a feature to some users only (paid plans, beta testers). Can live for years. |
| **Stale flag** | A flag whose job is done but which is still in the code and the dashboard. |
| **Flag debt** | The pile of stale flags: dead branches, extra test cases, and uncertainty about what is safe to touch. |
| **Code reference** | A recorded location (file and line) where a flag name appears. Flagsmith fills these in from a GitHub Actions scan. |
| **Surviving branch / forward value** | When a flag is removed, the one path that stays. It must be the path production runs today. |
| **Dead code** | The other path, plus anything only that path used. |
| **Archive** | In Flagsmith, a label that hides a flag in the dashboard. The flag is still served to apps. Reversible. |
| **Delete** | Removes the flag from every environment. Apps now get "no such flag". Permanent. |
| **Permanent tag** | A Flagsmith tag with `is_permanent` set. It exempts a flag from stale detection and guards against deletion. |
| **Lifecycle stage** | Flagsmith's classification of a flag: New, Live, Stale, Permanent, To Monitor, To Remove. |

### 2.2 Today, by hand

**Who:** Priya, a backend engineer on a five-person team. In August she shipped a new checkout behind `new_checkout_flow`. It has been on for everyone since. It is now late November and she has a quiet afternoon.

**What she has to do**, using the six-step lifecycle Flagsmith's own docs describe (create, add to code, toggle, remove from code, deploy, remove from Flagsmith) [docs: https://docs.flagsmith.com/best-practices/flag-lifecycle] and the four-step cleanup on the stale-flags page (filter by Stale, open Code References, remove from code, delete) [docs: https://docs.flagsmith.com/managing-flags/stale-flags].

Times are my estimates. The only published figure I found is DoorDash's internal estimate of one to two hours of manual work per flag [opened: https://arxiv.org/html/2610.31351].

| # | Step | Active time | Where it goes wrong |
|---|---|---|---|
| 1 | **Remember the flag exists.** On a paid plan, filter the Features list by the Stale tag. On Free there is no tag, so she scrolls the list. | 0 to 5 min, or never | It never happens. Removal work sinks to the bottom of the queue, and cleanup tickets vanish in reorgs [notes 06: https://hn.algolia.com/api/v1/items/30114856]. |
| 2 | **Check what it serves.** Open the flag in each environment. Is it on in all three? Any segment or identity overrides? | 5 to 10 min | On in production, off in staging, and nobody knows why. An override for one customer is easy to miss. |
| 3 | **Check whether anything still reads it.** Open the Usage tab for evaluation counts. | 5 min | The counts are empty because the app never enabled analytics. Empty looks like unused. |
| 4 | **Decide whether it is the removable kind.** Is this a finished rollout, or a kill switch someone wants kept? Ask in chat. | 5 min of work, hours of waiting | Nobody answers, or the author has left. Uber notes a flag at 100% may be a deliberate kill switch [notes 06: https://www.uber.com/blog/piranha/]. |
| 5 | **Find every read site.** Code References tab if the scan is installed, then `git grep` in each repository. | 10 to 30 min | The key sits in a constant or a wrapper, and the search for the string finds one line when there are nine uses. LaunchDarkly's scanner has open issues for exactly this [notes 02]. |
| 6 | **Edit each site.** Keep the right branch, delete the other, then delete helpers, styles and strings only the dead branch used. | 20 to 60 min | The wrong branch is kept. Or the edit stops one step short and leaves an unused parameter three files away. That was every one of DoorDash's five failures [opened]. |
| 7 | **Fix the tests.** Delete tests for the dead path, remove flag fixtures from the rest. | 10 to 40 min | Google's team calls this the hardest part [notes 06: https://arxiv.org/html/2501.06972]. |
| 8 | **PR, review, CI, merge, deploy.** | 10 to 20 min active, hours to days elapsed | Reviewers treat it as a chore PR and skim it. |
| 9 | **Wait, then confirm nothing reads the flag.** Usage tab again, every environment, after the deploy has reached everyone. Mobile apps take weeks. | 5 min, days or weeks later | Forgotten. Or skipped because step 10 feels like the real finish. |
| 10 | **Delete the flag in Flagsmith.** Three-dots menu, Remove feature, type the name. The docs warn this cannot be undone and say to check the code first [docs: https://docs.flagsmith.com/managing-flags/core-management]. | 1 min | Done first instead of last. See below. |

Total: roughly one to two and a half hours of attention spread over one to three weeks, for a flag that guards 40 lines.

### 2.3 How it fails in practice

**Deleting an "off" flag switched a feature on.** An engineering manager wrote up the case [opened: https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m]. The flag had been off for over a year and looked like the safest thing in the config to delete. Code still read it. With the flag gone, the read fell back to the code's default, which was `true`. A dormant feature came on, collided with another feature and broke it. A user reported it. Diagnosis was slow for two reasons: the flag no longer existed, so there was no change to point at, and the old flag had targeted a subset of users, so the team could not reproduce the bug until they worked out who was affected. The author's summary: "Knowing your fallback is the whole job." The post does not name the platform, and it ends with a plug for the author's own product, so treat it as one credible account.

**The same failure in Flagsmith's terms**, from Flagsmith's own SDK code:

- JavaScript client: `hasFeature('x')` returns `false` for a flag that is not in the response, unless the call passes `{ fallback: ... }`, in which case it returns that. `getValue('x')` returns `null`, or the `fallback` option [source: https://raw.githubusercontent.com/Flagsmith/flagsmith-js-client/main/flagsmith-core.ts].
- Python server SDK: a missing flag goes to `default_flag_handler` if one is set. If none is set, the SDK raises `FlagsmithFeatureDoesNotExistError` [source: https://raw.githubusercontent.com/Flagsmith/flagsmith-python-client/main/flagsmith/models.py].

So in Flagsmith there are three ways an early delete changes behaviour, and the published incident is only the first:

| Flagsmith serves | Code does when the flag is missing | What an early delete does |
|---|---|---|
| Off | Fallback or handler says on | Dormant feature switches on (the dev.to incident) |
| On | JavaScript default for a missing flag is `false` | A finished, launched feature switches off for every client still on old code |
| Either | Python with no default handler | A quiet flag check becomes an exception |

The second row is the ordinary case, not an edge case. Every flag that is on has it.

**Other documented ways removal goes wrong**

- An engineer deleted a flag in production instead of development during cleanup and locked clinicians out for about 15 minutes; nothing alerted on the missing flag [notes 02: https://www.pearlhealth.com/blog/the-high-seas-of-feature-flags-a-tale-of-blunder-plunder-and-waffles]. Different flag library, same shape.
- Knight Capital, 2012: a flag name was reused for new code while old code it used to trigger still existed on one server [notes 06: https://www.jrvarma.in/blog/Y2013/Knight-Capital.html].
- A developer removed a remote flag the same day a new feature froze the app, which delayed the fix [notes 06: https://hn.algolia.com/api/v1/items/42899778, single commenter].
- LaunchDarkly's own guide warns that archiving a flag whose fallback is the old behaviour can silently revert behaviour [notes 02: https://launchdarkly.com/docs/guides/flags/technical-debt.md].

---

## 3. Sub-problems

The chore splits into ten tasks. "Risk if skipped" means what happens when a person or an agent jumps over it.

| # | Sub-task | How often | Tedium | Risk if skipped | Automatable? | Who already automates it |
|---|---|---|---|---|---|---|
| A | Notice that a flag is finished | Every flag, once | Low, but nobody is prompted | Debt accumulates | Fully | Most vendors. Flagsmith: Stale tag, paid plans, based on "not changed" |
| B | Decide whether it is the removable kind (release or finished experiment, as opposed to kill switch or permission) | Every candidate | Medium: needs context that is often in someone's head | High: a kill switch is removed | Partly. Signals narrow it; a person confirms | LaunchDarkly (flags marked temporary or permanent), PostHog skill (exclusion list), Flagsmith (permanent tag, applied by hand) |
| C | Find every read site, including hidden ones | Every candidate | High | High: half-removed flag, or false "not in code" | Mostly. Literal keys are easy; constants, wrappers and dynamic keys need code reading | Scanners everywhere (Flagsmith, LaunchDarkly, GrowthBook, ConfigCat). All are text or pattern matches |
| D | Decide which branch survives | Every candidate | Low | Very high: behaviour changes on merge | Fully, if the answer comes from the platform and environments agree | LaunchDarkly cleanup skill, DoorDash (with a human checkpoint), PostHog skill. **Not Flagsmith's cleanup issue** |
| E | Check what each read site does when the flag is missing | Rarely done at all | Medium | High, and latent: bites on early delete or on an outage | Fully for literal fallbacks | LaunchDarkly has a separate `flag-drift` skill [notes 07]. Nobody for Flagsmith |
| F | Make the code change, including dead code and tests | Every removal | High | Medium: CI catches most | Mostly. The known weak spots are long call chains and tests | Vega, Reflag, Statsig, DoorDash, Uber, Atlassian, any coding agent |
| G | Review, merge, deploy | Every removal | Low active, long elapsed | Low | No. This is the human gate | n/a |
| H | Confirm nothing evaluates the flag any more, in every environment and every client version | Every removal | Low, but delayed by days | High: this is the gate for step I | Fully, if evaluation data exists | Flagsmith Lifecycle (To Monitor to To Remove, paid). Unleash recommends it [notes 03] |
| I | Archive, then delete, in the platform | Every removal | Trivial | Ghost flags if never done; outage if done early | The archive yes. The delete should stay with a person | LaunchDarkly auto-archival (beta), Reflag |
| J | Find an owner and get the work prioritised | Every candidate | High socially | Nothing happens | Partly: a digest and a ready-made PR lower the cost | Statsig nudges [unverified, notes 07], ConfigCat emailed report [notes 05], DoorDash Jira tickets |

**Where the difficulty really is.** F is the visible work and the most automated. B, D, E and H are where removals turn into incidents, and they are also the cheapest to compute. A crowd of hackathon entries will go for F.

---

## 4. Evidence

Ratings: **strong** means several independent sources or a measured figure; **medium** means one good source or several vendor ones; **weak** means a single anecdote or an inference.

### 4.1 First-hand accounts from practitioners

| Sub-problem | Evidence | Rating |
|---|---|---|
| A, J: nobody gets to it | Removal PRs go to the bottom of the queue; tickets lost in a reorg; a startup with hundreds of flags, some years old [notes 06: https://hn.algolia.com/api/v1/items/30114856]. Even when tools show a flag is unused, getting a team to prioritise cleanup is hard [notes 02: https://news.ycombinator.com/item?id=36669622]. | Strong for "it is neglected". Several independent commenters. |
| E, I: deleting changed behaviour | The dev.to incident above [opened]. Pearl Health's wrong-environment delete [notes 02]. One HN commenter whose removed flag delayed a fix [notes 06]. | Medium. One detailed account, by an author promoting a product, plus two anecdotes. |
| E: fallbacks are wrong after time passes | After an outage left clients defaulting to off, a team capped rollouts at 95% and required code removal for launch; a second commenter says an outage can set the experience back a year because launch-day defaults are stale [notes 06: https://hn.algolia.com/api/v1/items/30114856 , https://hn.algolia.com/api/v1/items/36667469]. | Medium. Two single commenters. |
| C: scanners miss references | Issues on LaunchDarkly's scanner: flags in constants, React camelCased keys, C# constants, zero references reported across 313 flags [notes 02: https://api.github.com/search/issues?q=repo:launchdarkly/ld-find-code-refs+is:issue&sort=comments&order=desc&per_page=40]. | Strong for LaunchDarkly. For Flagsmith it is an inference from the scanner's code. |
| Flagsmith users specifically | Thin. The original stale-flags request was open from 2021 to 2024 with a priority-customer label [notes 01: https://github.com/Flagsmith/flagsmith/issues/184]. I found no Flagsmith user complaining about unsafe deletion. | Weak. |

### 4.2 Vendor material

| Sub-problem | Evidence | Rating |
|---|---|---|
| Whole chore is manual on Flagsmith | Docs list a four-step manual cleanup [docs]. The blog describes teams losing track of which flags are still evaluated [docs]. | Strong that it is manual. Vendor-voiced on how much it hurts. |
| H: wait for evaluations to stop | Flagsmith's Lifecycle docs: To Monitor means removed from code but still evaluated, "for example by an older release" [source: PR 9098]. PostHog's skill: "merged is not enough" [opened: https://tessl.io/registry/skills/github/PostHog/posthog/cleaning-up-stale-feature-flags]. | Strong. Three vendors state the same order. |
| D: forward value must come from the platform | LaunchDarkly's skill: "always query LaunchDarkly" [opened: https://tessl.io/registry/skills/github/launchdarkly/ai-tooling/launchdarkly-flag-cleanup]. | Medium. |
| B: staleness is a candidate, not a verdict | PostHog's skill: "stale means cleanup candidate, never proof that removal is safe" [opened]. FeatBit argues age alone is a poor signal [notes 03]. | Medium. |
| F: LLM edits are uneven | Unleash tested six coding assistants: results varied run to run, sometimes clean, sometimes a large unjustified diff [notes 03: https://getunleash.io/blog/ai-flag-cleanup]. Reflag needed the TypeScript compiler to find dead code, and general dead-code tools removed too much [notes 05: https://reflag.com/blog/building-ai-flag-cleanup]. | Medium. Vendor blogs, but candid. |

### 4.3 Papers and engineering posts

| Sub-problem | Evidence | Rating |
|---|---|---|
| Scale and cost | DoorDash: more than 56,000 flags across about 623 repositories, 1,659 stale as of May 2026, about 2,300 new per month, one to two hours manual per flag (their estimate, not measured) [opened: https://arxiv.org/html/2610.31351]. Uber: more than 16,000 flags and a million lines cleaned over several years [notes 06: https://www.uber.com/blog/ai-code-cleanup/]. | Strong for large companies. Says little about a five-person team. |
| F: what an LLM agent gets right and wrong | DoorDash's 50-flag evaluation, detailed in section 7 [opened]. | Strong, with limits: one company, Kotlin only, each flag run once. |
| D: a human should confirm the surviving value | DoorDash puts an engineer checkpoint between analysis and edits [opened]. Atlassian's pipeline stops and asks when the surviving branch is unclear [notes 02]. | Strong. |
| B: flag type decides whether "old" means "stale" | Hodgson: release toggles live days to a couple of weeks, permission toggles possibly years [opened: https://martinfowler.com/articles/feature-toggles.html]. | Strong as a framework. |
| F: tests are the hard part | Google [notes 06]. DoorDash: 12 of 14 revisions were about tests or coverage [opened]. | Strong. |

### 4.4 Honest summary

- The chore is real, neglected, and well measured at large companies.
- The specific danger this idea targets, wrong fallback at delete time, rests on one detailed incident and several vendor warnings. It is plausible and mechanically certain given how the SDKs behave. It is not shown to be frequent.
- I found no evidence from Flagsmith users in particular. The Flagsmith-specific case here is built from Flagsmith's source code, not from complaints.

---

## 5. Flagsmith feasibility, verified

### 5.1 What Flagsmith already does in this area

**Stale detection** [docs: https://docs.flagsmith.com/managing-flags/stale-flags]
- A feature is stale when nothing about it has changed in any environment for longer than the project threshold. The default is 30 days. The project field is `stale_flags_limit_days`, described in the spec as "Number of days without modification in any environment before a flag is considered stale" [spec].
- It applies a system tag named Stale. Tag objects have `is_system_tag` and a `type` of `NONE`, `STALE`, `GITHUB`, `UNHEALTHY` or `GITLAB` [spec].
- Scale-Up and Enterprise plans only. It needs feature versioning on at least one environment, because it reads version history.
- Staleness is change-based. It does not use evaluations or code references. Note that the announcement blog, as my fetch tool summarised it, describes detection in terms of features "not queried"; the docs and the spec field both say "not modified", and I trust those.
- How the tag comes off is in flux. The docs page I fetched says a change in any environment removes it. A docs PR merged on 24 November 2026 (https://github.com/Flagsmith/flagsmith/pull/9027) appears to say that updating a feature does not remove the tag and that a manually removed tag is re-applied on the next detection run. I could not tell old text from new in the diff. TEST ON DAY ONE if you depend on it.

**Permanent and protected tags**
- A tag created with "Is permanent?" on (`is_permanent` in the spec) excludes its features from stale detection and protects them from deletion [docs, spec].
- The tagging page also lists three tag names, `protected`, `donotdelete` and `permanent`, that stop deletion "via the dashboard" [docs: https://docs.flagsmith.com/managing-flags/tagging]. Whether the API refuses too is not stated. TEST ON DAY ONE.

**Code references** [docs: https://docs.flagsmith.com/managing-flags/code-references ; source: https://github.com/Flagsmith/ci]
- Populated by a GitHub Actions workflow you add to each repository. The simple form calls the reusable workflow `Flagsmith/ci/.github/workflows/collect-code-references.yml@v1.0.0` on push to `main`. It needs an Actions variable `FLAGSMITH_PROJECT_ID` and a secret `FLAGSMITH_CODE_REFERENCES_API_KEY`.
- Three steps, also available as separate actions: `fetch-feature-names`, `scan-code-references`, `upload-code-references`.
- GitHub only. The docs say: "We currently only offer integrating with GitHub." The spec's `VcsProviderEnum` has the single value `github`. The blog says GitLab is next.
- Only file paths and line numbers leave the CI runner. No source code is uploaded.
- Stored per reference: `file_path`, `line_number`, `scanned_at`, `vcs_provider`, `repository_url`, `revision` (the commit SHA), `permalink` [spec].
- Not language-specific. The scanner walks every file from `git ls-files`, skipping empty files, files over 1 MiB and files that look binary [source].
- **How it matches** [source: scan_code_references.py]. For each line and each flag name it first needs the name as a case-sensitive substring of the line. Then it searches the current and previous line with this pattern: a function-like name containing `feature` or `flag`, an opening bracket, optional whitespace, a quote, the flag name, the same quote.

  By my reading:

  | Code | Found? |
  |---|---|
  | `flagsmith.hasFeature('x')` | Yes |
  | `flags.is_feature_enabled("x")`, `flags.get_feature_value("x")` | Yes |
  | `flags.isFeatureEnabled("x")`, `flags.getFeatureValue("x")`, Go `IsFeatureEnabled("x")` | Yes |
  | Flutter `hasFeatureFlag("x")`, `isFeatureFlagEnabled("x")`, `getFeatureFlagValue("x")` | Yes |
  | `flagsmith.getValue('x')` | **No.** `getValue` contains neither word, and `flagsmith` is followed by a dot, not a bracket |
  | `useFlags(['x'])` | **No.** A square bracket sits between the round bracket and the quote |
  | `flags.x.enabled` (React property access) | No |
  | `isOn(FLAGS.X)`, any constant, enum or differently named wrapper | No |
  | A key built at run time | No |
  | A flag listed in a `defaultFlags` object or a JSON state file | No |

  This is an inference from the pattern as the fetch tool reproduced it. TEST ON DAY ONE by running the workflow on the seeded repository.
- The repository is small and new: 7 commits, version 1.0.0 [source].
- Available to all customers per the announcement; self-hosted "likely" [docs].

**Lifecycle stages** [source: feature_lifecycle/services.py ; docs PR 9098]

The function `annotate_feature_queryset_with_lifecycle_stage(queryset, environment)` computes the stage from four yes/no facts: does the latest project scan contain the flag, was it evaluated in this environment within `stale_flags_limit_days`, does it carry a permanent tag, does it carry the Stale tag.

| Stage | Rule in the code | Docs wording (paraphrased) |
|---|---|---|
| `new` | No code references, not permanent, no Stale tag | Created but not yet in code |
| `live` | Code references, not permanent, no Stale tag | In code, still rolling out |
| `stale` | Code references, not permanent, Stale tag | In code but untouched for a while; remove from code |
| `permanent` | Permanent tag | Meant to stay; never flagged |
| `needs_monitoring` | No code references, Stale tag, evaluated recently | Removed from code but still evaluated; wait |
| `to_remove` | No code references, Stale tag, not evaluated recently | Safe to delete from Flagsmith |

Things that follow from that table:

- Without the Stale tag, only `new`, `live` and `permanent` are reachable. The Stale tag is paid. The docs PR says the same: Stale, To Monitor and To Remove need Stale Flag Detection.
- "Not in code" means "not in the scanner's last upload", with the blind spots above.
- "Not evaluated" is read from one environment, the one in the request.
- If the server has no analytics store configured, usage is unknown and a stale-tagged flag with no references matches no stage. Self-hosted needs `USE_POSTGRES_FOR_ANALYTICS` or `INFLUXDB_TOKEN` [source: https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/app_analytics/services.py].
- There is no input for the code's fallback, for which branch survives, for overrides, for experiments or for dependencies.

The docs PR was still open on 24 November 2026 and its title says the documentation was missing, so the feature predates its docs. Whether the Lifecycle tab is visible on a Free project is unknown. TEST ON DAY ONE.

**The cleanup issue** [source: integrations/github/views.py and constants.py]
- `POST /api/v1/organisations/{organisation_pk}/github/create-cleanup-issue/`. The spec lists it with no body [spec]. The code reads one field, `feature_id`.
- It returns 400 if the server setting `FEATURE_LIFECYCLE_GITHUB_PAT` is unset, 404 if the feature is not in the organisation, 400 if the feature has no code references, and 204 on success.
- Title: `Remove stale feature flag: %s`. Body: a short paragraph saying the goal is to delete references to the feature and to delete the check "so that the code path is no longer guarded by the feature flag", followed by a bullet list of file, line and permalink for each reference.
- It records the issue on the flag as an external resource of type `GITHUB_ISSUE`.
- **I did not find a "cleanup prompt".** The first-round note said an open issue mentions one. Issue #8865 does not contain it; it is two sentences proposing a pre-filled new-issue link and was closed as a duplicate of #8071 [opened: https://github.com/Flagsmith/flagsmith/issues/8865 , https://github.com/Flagsmith/flagsmith/issues/8071]. The body text above is the nearest thing, and it does read like an instruction to a coding agent.
- The body does not say what the flag serves, which branch to keep, or anything about fallbacks.
- On SaaS this depends on a server-side token the user does not control. Do not build on it.

**Archive and delete**
- Archive: `is_archived` on the feature. The docs say an archived flag "will still be returned by the endpoint as before" [docs: core-management]. It is a filter label, not a way to stop serving a flag. Since it is a writable boolean it can be reversed through the API [spec].
- Delete: `DELETE /api/v1/projects/{project_pk}/features/{id}/`, returns 204. It returns 400 with `FeatureDeletionRefusedDetail` in two cases: another feature depends on it (`DependencyConflictDetail`) or a segment condition names it (`FeatureIsReferencedDetail`) [spec]. Nothing in the spec refuses a delete because of code references or recent evaluations.

**What this means for the idea as sketched.** The sketch says "the flag is archived only after evaluations reach zero". In Flagsmith, archiving changes nothing an app sees, so it is safe at any time. The step that needs the hold is the delete.

**What Flagsmith says it will build next** [docs: blog]
- GitLab support for code references, described as next on the roadmap.
- Lifecycle tooling that guides stale-flag cleanup. The blog says of the prototype, "That's not in production yet". The repository now contains the lifecycle code and the cleanup-issue endpoint, so things have moved on since the post.
- A generated removal PR, as a possible later step.

### 5.2 Evaluation data

| Fact | Detail | Status |
|---|---|---|
| Endpoint | `GET /api/v1/projects/{project_pk}/features/{id}/evaluation-data/`, MCP tool `get_feature_evaluation_data` | [spec] |
| Parameters | `environment_id` (required, integer), `period` (days, default 30), optional filters `client_application_name`, `client_application_version`, `user_agent` | [spec] |
| Response item | `day`, `count`, `labels` (with `client_application_name`, `client_application_version`, `user_agent`) | [spec] |
| Granularity | Per feature, per environment, per day | [spec] |
| Retention and maximum `period` | Not in the spec or the docs page | TEST ON DAY ONE |
| What is counted | SDK flag reads in your code, for example each `hasFeature` call. Not API requests | [docs: flag-analytics] |
| Off by default | Analytics must be switched on when the SDK is initialised: `enableAnalytics: true` (JavaScript, Node), `enable_analytics=True` (Python), `.withEnableAnalytics(true)` (Java), `flagsmith.WithAnalytics(ctx)` (Go) | [docs: flag-analytics, server-side SDK page] |
| Delay | The JavaScript SDK sends counts every 10 seconds. Data appears in the dashboard 30 to 60 minutes later | [docs] |
| Missing flags | The JavaScript client counts a read even when the flag is absent. The Python SDK does not count reads answered by the default handler | [source] |
| How SDKs report | `POST /api/v2/analytics/flags/` with an environment key. Body: `evaluations`, a list of `feature_name`, `count`, `enabled_when_evaluated`, optional `identity_identifier` | [spec] |
| Whether labels are filled in by current SDKs | Unknown | TEST ON DAY ONE |
| Organisation-level usage | `GET /api/v1/organisations/{organisation_pk}/usage-data/` | [spec]; not needed |

The consequence for the design: a zero count proves nothing by itself. The agent must first establish that analytics are arriving from that environment at all, for example by checking that other flags in the same environment have counts.

### 5.3 Step by step: what the agent calls

"MCP" means the operation carries the `mcp` tag in the spec and so is an MCP tool of the same name. "REST only" means it has to be called directly, for which the CLI offers `flagsmith api <path>` with `--json` and `--jq` [notes 01; exact flags TEST ON DAY ONE].

| # | Agent step | Call | Fields used | Plan | Status |
|---|---|---|---|---|---|
| 1 | Find the project and its environments | MCP `list_projects_in_organization`, `list_project_environments` | Environment id and API key; project `stale_flags_limit_days` | Any | [spec] for names; live shape TEST ON DAY ONE |
| 2 | List flags with production state | MCP `list_project_features` = `GET /api/v1/projects/{project_pk}/features/?environment={id}&is_archived=false` | `id`, `name`, `type`, `created_date`, `description`, `tags`, `owners`, `group_owners`, `is_archived`, `is_server_key_only`, `environment_feature_state.enabled`, `environment_feature_state.feature_state_value`, `num_segment_overrides`, `num_identity_overrides`, `last_modified_in_any_environment`, `code_references_counts`, `lifecycle_stage` | Any | [spec] |
| 3 | Repeat step 2 for each other environment | Same call, different `environment` | Same | Any | [spec] |
| 4 | Read what the flag serves in one call (alternative) | REST only: `GET /api/__future__/environments/{environment_key}/features/{feature_id}/` | `environment_default.enabled`, `.value`, `.variants`, `segment_overrides` | Any | [spec]; tagged experimental |
| 5 | Segment overrides | MCP `list_feature_segments` = `GET /api/v1/features/feature-segments/?environment={id}&feature={id}` | Presence and count | Any | [spec]; non-versioned environments may differ, TEST ON DAY ONE |
| 6 | Evaluations per environment | MCP `get_feature_evaluation_data` | `day`, `count`, `labels` | Any; self-hosted needs an analytics store | [spec] |
| 7 | Flagsmith's code references | MCP `get_feature_code_references` = `GET /api/v1/projects/{project_pk}/features/{feature_pk}/code-references/` | `repository_url`, `revision`, `last_successful_repository_scanned_at`, `last_feature_found_at`, `code_references[].file_path`, `.line_number`, `.permalink` | All customers per the blog | [spec] |
| 8 | Its own scan of the repository | Local: `git grep` plus a code read | Read sites, fallbacks, constants, wrappers | n/a | Tool's own work |
| 9 | Tags and what they mean | REST only: `GET /api/v1/projects/{project_pk}/tags/` | `id`, `label`, `is_permanent`, `is_system_tag`, `type` | Any | [spec] |
| 10 | Dependencies | REST only: `GET /api/v1/environments/{environment_api_key}/features/{feature_id}/dependencies/` and `/dependents/` | `results[].feature`, `.prerequisite`, `.segment` | Unknown | [spec]; TEST ON DAY ONE |
| 11 | Running experiment on the flag | MCP `list_experiments` = `GET /api/v1/environments/{environment_api_key}/experiments/?status=...` | `feature`, `status` | Beta | [spec] |
| 12 | Existing cleanup issue or PR | MCP `get_feature_external_resources` | `url`, `type` (`GITHUB_ISSUE`, `GITHUB_PR`, `GITLAB_ISSUE`, `GITLAB_MR`) | Any | [spec] |
| 13 | Health | MCP `get_feature_health_events` | Unhealthy flag means do not touch | Not stated | [notes 01] |
| 14 | Lifecycle counts, for comparison | MCP `get_feature_lifecycle_counts` = `GET /api/v1/environments/{environment_pk}/feature-lifecycle-counts/` | `new`, `live`, `stale`, `permanent`, `needs_monitoring`, `to_remove` | Last three need paid stale detection | [spec, source] |
| 15 | Open the PR | `gh pr create`, outside Flagsmith | n/a | n/a | n/a |
| 16 | Link the PR to the flag | REST only: `POST /api/v1/projects/{project_pk}/features/{feature_pk}/feature-external-resources/` | `url`, `type: GITHUB_PR`, `feature` | May need the GitHub integration | [spec]; TEST ON DAY ONE |
| 17 | Tag a kill switch as permanent, after approval | MCP `update_feature` = `PUT /api/v1/projects/{project_pk}/features/{id}/` | `tags` (list of tag ids) | Any | [spec]; a PUT replaces the object, so read first then write. TEST ON DAY ONE |
| 18 | Archive, after approval | MCP `update_feature` with `is_archived: true`, or REST `PATCH` on the same path | `is_archived` | Any | [spec]; TEST ON DAY ONE |
| 19 | Delete | `DELETE /api/v1/projects/{project_pk}/features/{id}/` | n/a | Any | [spec]. **The agent never calls this.** It prints the command |
| 20 | Upload better code references (stretch) | REST only: `POST /api/v1/projects/{project_pk}/code-references/` | `repository_url`, `revision`, `vcs_provider`, `code_references[]` of `feature_name`, `file_path`, `line_number` | Any | [spec]. Lifecycle reads the latest scan, so this may replace the official scan's results. TEST ON DAY ONE |

**What is missing from Flagsmith for this design**

- No flag type field. Flagsmith has no "temporary" or "kill switch" marker other than tags. The agent must infer the kind and ask.
- No record of the code's fallback anywhere.
- No evaluation-based staleness on any plan.
- No delete-feature tool in the MCP server, which suits a design that never deletes.
- `num_identity_overrides` is null on Edge-enabled projects [spec]. On SaaS the agent may have to report identity overrides as unknown. TEST ON DAY ONE.
- No scheduling or audit data without paid features; the audit endpoints exist [spec] but the pricing page lists audit logs as paid [notes 01].

**What is plan-gated**

| Capability | Free Cloud | Paid | Open-source self-hosted |
|---|---|---|---|
| All reads in the table above | Yes, as far as I can tell | Yes | Yes; evaluation data needs an analytics store |
| Stale tag and the three stages that depend on it | No | Scale-Up, Enterprise | Could not confirm |
| Code references | Yes per the blog | Yes | "Likely" per the blog |
| Cleanup issue button | Depends on a server-side token | Same | You would set the token yourself |
| Change requests as the approval step | No | Scale-Up, Enterprise | No [notes 01] |

A Free API key is full organisation admin [notes 01]. The tool has to limit itself.

### 5.4 TEST ON DAY ONE, collected

Ordered by how much the design or the demo depends on each.

1. **Evaluation data end to end on Free.** Switch on analytics in a test app, read some flags, call `evaluation-data`. Measure the delay. Find the largest `period` accepted and how far back data goes.
2. **Seeding evaluations.** Can `POST /api/v2/analytics/flags/` with the environment key create counts without a real app? Can a day be backdated? I expect not. If not, the demo cannot show "90 days of history" on SaaS and needs short thresholds or a self-hosted instance with seeded rows.
3. **Backdating age.** `created_date` and `last_modified_in_any_environment` are read-only [spec]. A flag created on Thursday cannot look 14 months old on SaaS. Same remedy as item 2.
4. **The scanner's blind spots.** Run `Flagsmith/ci` on the seeded repository. Does it find `getValue('x')`, `useFlags(['x'])`, a constant, a wrapper?
5. **`lifecycle_stage` on Free.** Does the field return anything other than `new`, `live`, `permanent`? Is the Lifecycle tab visible?
6. **What each demo SDK does when a flag is deleted.** Use a throwaway flag. JavaScript should give `false` or `null`; Python should raise unless a handler is set. Node, Java, Go and Flutter are unverified.
7. **Archived flags are still served.** One call after setting `is_archived`.
8. **`update_feature` through MCP.** Does a PUT need every writable field resent? Does setting `tags` or `is_archived` work on Free? Is archive reversible?
9. **Permanent tags.** Create one with `is_permanent` on Free. Does the API refuse a delete of a tagged flag, or only the dashboard?
10. **`dependencies` and `dependents`** respond on Free.
11. **Identity overrides** on an Edge project: null count, and is there another way to see them.
12. **Evaluation labels** (`client_application_name`, `client_application_version`): do current SDKs fill them in? They would let the report say which app version still reads a flag.
13. **Linking a PR** through `feature-external-resources` without the GitHub App installed.
14. **Uploading code references** from the tool: accepted, and does it overwrite the official scan?
15. **The live MCP tool list** (`tools/list`) against the docs.
16. **Stale tag removal behaviour**, only if using a paid trial.
17. **CLI syntax** for `flagsmith api`, `--json`, `--jq`, and `feature update`.

---

## 6. How flags appear in code

### 6.1 Call patterns in Flagsmith's SDKs

| SDK | Is it on? | Get the value | Fallback mechanism | Status |
|---|---|---|---|---|
| JavaScript (browser) | `flagsmith.hasFeature('my_cool_feature')` | `flagsmith.getValue('banner_size')`, `flagsmith.getValue("font_size", { fallback: 12 })` | `defaultFlags` at init; per-call `fallback` option on both calls; cached flags; a JSON `state` file | [docs: https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/javascript ; source] |
| React | `const flags = useFlags(['font_size'])`, then `flags.font_size.value` (the page says enabled state is returned too) | Same hook | Provider options or `serverState` | [docs: https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/react] |
| Python | `flags.is_feature_enabled("secret_button")` | `flags.get_feature_value("secret_button")` | `default_flag_handler=` on the client | [docs: https://docs.flagsmith.com/integrating-with-flagsmith/sdks/server-side ; source] |
| Java | `flags.isFeatureEnabled(featureName)` | `flags.getFeatureValue(featureName)` | `.setDefaultFlagValueFunction(...)` on the builder | [docs] |
| Node.js | `flags.isFeatureEnabled('secret_button')` | `flags.getFeatureValue('secret_button')` | `defaultFlagHandler:` in the constructor | [docs] |
| Go | `flags.IsFeatureEnabled("secret_button")` | `flags.GetFeatureValue("secret_button")` | `flagsmith.WithDefaultHandler(DefaultFlagHandler)` | [docs] |
| Flutter | `await flagsmithClient.isFeatureFlagEnabled("my_test_feature")`; `hasFeatureFlag(...)` checks existence | `await flagsmithClient.getFeatureFlagValue("my_test_feature")` | `seeds:` list of `Flag.seed('feature', enabled: true)`; caches | [docs: https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/flutter] |

In every server SDK the flags object comes first: `get_environment_flags()` or `get_identity_flags(identifier, traits)` and their camel-case equivalents [docs].

Two things matter for a removal tool:

- **The fallback is often not at the read site.** In server SDKs one handler function decides the default for every flag. The agent has to find that function and work out what it returns for this flag name.
- **JavaScript normalises the key.** `getValue` lower-cases the key and replaces spaces with underscores before the lookup [source]. A search for the exact string can miss a differently cased use.

### 6.2 Ways a key hides from a text search

| Hiding place | Example | A search for the flag name finds |
|---|---|---|
| Constant | `const CHECKOUT = 'new_checkout_flow'` then `hasFeature(CHECKOUT)` | The definition only |
| Enum or generated type | `Flags.NEW_CHECKOUT_FLOW` | The definition, or nothing if the names differ |
| Wrapper | `isOn('new_checkout_flow')` in a team helper | The call, but an SDK-pattern scanner does not |
| Decision object (Hodgson's recommended style) | `features.useNewCheckout()` hides the key inside one method [opened: Fowler article] | One site; the real uses are callers of the method |
| React property access | `flags.new_checkout_flow.enabled` | Yes for text search, no for call-pattern scanners |
| Dynamic key | `` hasFeature(`promo_${region}`) `` | Nothing |
| Passed along | The flag is read once and the boolean travels through four function parameters | The read, not the code it controls. This was DoorDash's failure mode |
| Config and data | `defaultFlags` objects, `flagsmith.json` state files, YAML, seed scripts, test fixtures, docs, dashboards | Yes for text search |
| Another repository | The mobile app, a worker, an infrastructure repo | Nothing, unless scanned |

A plain text search for the key is still the best first pass, because it catches config files and property access that pattern scanners miss. The code read comes second, to chase constants and wrappers outward from each hit.

---

## 7. Decision logic

### 7.1 Which kinds of flag must never be auto-removed

Hodgson's four categories [opened: https://martinfowler.com/articles/feature-toggles.html], with Flagsmith's own two-way split beside them [docs: flag-lifecycle]:

| Category | Expected life | Flagsmith's docs call it | Rule for the agent |
|---|---|---|---|
| **Release** | Days to a couple of weeks | Short-lived: feature roll-outs | The only kind eligible for a removal PR |
| **Experiment** | Hours to weeks, until results are in | Short-lived: experimentation | Eligible only after the experiment is completed and one variant serves everyone. Blocked while an experiment exists in any unfinished state |
| **Ops** | Mostly short, but kill switches stay for a long time | Long-lived: kill switches | **Never auto-removed.** Being unchanged for a year is what a healthy kill switch looks like |
| **Permission** | Can be years | Long-lived: feature management flags | **Never auto-removed.** |

Flagsmith stores no category. The agent infers one and shows its reasons:

| Clue | Points to |
|---|---|
| Carries a tag with `is_permanent`, or a tag named `protected`, `donotdelete`, `permanent` | Long-lived. Blocked outright |
| Has segment or identity overrides | Permission, or a rollout that is not finished |
| Name or description contains kill, disable, maintenance, circuit, limit, throttle | Ops |
| Name starts with `can_`, `plan_`, `tier_`, `beta_`, `enable_for_` | Permission |
| Multivariate with more than one non-zero weight, or an experiment record | Experiment |
| Value flag holding JSON or a number | Remote config. Usually long-lived; never auto-removed |
| Read at the top of a request handler or in a retry or fallback path | Ops |
| Boolean, no overrides, same state everywhere, changed last when it was switched on | Release |

When the clues are thin, the answer is caution and a question to the owner, never a guess. Approved answers are written back as tags, so the next run does not ask again.

### 7.2 Every signal: what it proves and what it does not

| Signal | Source | Proves | Does not prove |
|---|---|---|---|
| Same enabled state in every environment | Step 2, 3 | There is one forward value | That it is permanent. A kill switch also looks like this |
| No segment overrides | Step 2, 5 | Nobody gets a different answer by segment | Nothing about identity overrides |
| Identity override count | Step 2 | Individual exceptions exist, when the count is a number | Anything when the count is null |
| Unchanged for N days | `last_modified_in_any_environment` | Nobody has needed to flip it lately | That nobody will. Needs versioning to be populated |
| Evaluations above zero | Step 6 | Running code still reads it in that environment | Which code. Labels may say |
| Evaluations zero **and** other flags in that environment have counts | Step 6 | No analytics-enabled app read it in the window | That nothing reads it. An app without analytics, a monthly batch job, or a seasonal path could |
| Evaluations zero and no flag in the environment has counts | Step 6 | Nothing. Analytics are not arriving | n/a |
| Flagsmith lists code references | Step 7 | The scanner's pattern matched at that commit | That the list is complete |
| Flagsmith lists none | Step 7 | The pattern matched nothing in scanned repositories | That the code is clean. Check `last_successful_repository_scanned_at`: was there a scan at all |
| The tool's own search finds sites | Step 8 | Those sites exist in this checkout | That other repositories are clean |
| Fallback at each site | Step 8 | What that site does with no flag | What old deployed versions do |
| Permanent tag | Step 9 | A person said keep it | n/a |
| No permanent tag | Step 9 | Nothing. Tagging is manual and often skipped | n/a |
| Dependents | Step 10 | Another flag needs this one | n/a |
| Experiment record | Step 11 | The flag is in use for a test | n/a |
| Open cleanup issue or PR | Step 12 | Someone is already on it | n/a |
| Flagsmith's `lifecycle_stage` | Step 2 | Flagsmith's own conclusion from scan, usage and tags | See the limits in 5.1 |

### 7.3 When signals disagree

| Disagreement | Most likely explanations | Verdict |
|---|---|---|
| Evaluations zero, references present | Analytics off; dead code path; code that runs rarely | Caution. Say which, using the analytics control |
| Evaluations high, no references | Scanner blind spot; another repository; old client versions | Caution. The tool's own search usually settles it |
| Flagsmith says no references, the tool finds some | Scanner pattern | Report both counts. Offer to upload the fuller list |
| Stale by Flagsmith's rule, evaluations high, never toggled | A long-lived flag doing its job | Blocked, with a proposal to tag it permanent |
| On in production, off in staging | Rollout paused; staging forgotten; deliberate | Blocked. No single forward value. LaunchDarkly's skill treats this as not safe [opened] |
| On everywhere, with overrides | Permission flag or an unfinished rollout | Blocked |
| Off everywhere for a long time | Abandoned feature; dormant seasonal feature; a switch that guards something dangerous | Caution at best. The surviving branch is the off branch, so the PR deletes a feature. A person must agree |
| Served value differs from the code fallback | Normal for any flag that is on in JavaScript; a hazard when the flag is off and the fallback is on; a silent revert for value flags | Not a blocker for the code PR. A hard hold on deletion, stated in the report |
| Changed in the last few days | Someone is working with it | Blocked |

### 7.4 The verdict rules

Rules are code, not model judgement. The model supplies two inputs only: the inferred category with reasons, and the read sites with fallbacks where a parser cannot extract them.

**Blocked** if any of:
- permanent or protected tag
- category inferred as ops or permission
- an experiment exists that is not completed, or more than one variant has weight
- segment or identity overrides exist
- environments disagree on enabled state or value
- another feature depends on it
- changed within the last 14 days
- marked unhealthy
- a dynamic key that could resolve to this flag is present

**Caution** if not blocked and any of:
- the flag is off (the PR would delete a feature)
- it is a value flag
- evaluation data cannot be trusted for the environment
- the tool's reference list and Flagsmith's disagree and the tool cannot explain why
- a read site's key arrives through a constant or wrapper the tool could not fully trace
- identity overrides are unknown
- references exist in a repository the tool was not given
- a served value disagrees with a code fallback in the dangerous direction (off served, on fallback; or a value that differs)

**Safe** otherwise: a boolean flag, on in every environment, no overrides, unchanged for at least the threshold, every read site a literal key in a repository the tool can see.

Separately, every flag gets a **delete hold** line that says what would happen at each read site if the flag vanished now. The hold lifts only when the PR is merged, the fuller reference search is clean, and evaluations have been zero in every environment for a set number of days with analytics shown to be arriving.

### 7.5 The correct order of operations, for Flagsmith

1. Decide the flag is removable and fix the forward value from Flagsmith. Never from the code.
2. Remove it from code. Merge.
3. Deploy everywhere, including the slow clients.
4. Watch evaluations until they stop in every environment. Flagsmith's docs name the reason: an older release may still be evaluating [source: PR 9098].
5. Archive. In Flagsmith this is cosmetic and reversible, so it can also be done earlier as a "pending removal" marker.
6. Delete, by a person, later. This is the only irreversible step and the one that changes what apps receive.

Flagsmith's docs give the same order in fewer words: remove from the codebase, deploy so no code references the flag, remove from Flagsmith [docs: flag-lifecycle].

---

## 8. The code change itself

### 8.1 What has to happen

- **Pick the branch.** On means keep the enabled path. Off means keep the disabled path and delete the gated feature. For a value flag, inline the value Flagsmith serves in production, which is often not the fallback literal sitting in the code.
- **Simplify what is left.** `if (hasFeature('x') && user.isAdmin)` becomes `if (user.isAdmin)`. `if (!hasFeature('x')) return;` disappears when the flag is on and makes the rest of the function unreachable when it is off. Ternaries, `else if` chains and early returns each need the same care.
- **Follow the value.** If the flag is read once and passed down as a parameter, stored in a context or a config object, each hop needs cleaning.
- **Delete what only the dead branch used.** Components, helpers, styles, translation strings, routes, feature-specific API endpoints.
- **Tests and fixtures.** Delete tests of the dead path. Remove flag setup from the rest. Keep coverage.
- **Config and data.** `defaultFlags` entries, JSON state files, seed scripts, environment files, docs.
- **Other repositories.** One PR per repository. The flag is not done until all are merged.
- **Old mobile versions.** They keep reading the flag for as long as users keep the old app. The code PR is safe; the delete is not, until evaluations from those versions stop.
- **Flags that guard data changes.** GitLab asks for an expand-and-contract sequence across releases when a flag guards writes or state transitions, because mixed-version nodes may still see it disabled [notes 06: https://docs.gitlab.com/development/feature_flags/controls/]. The agent should treat a flag near a migration or a write path as caution.

### 8.2 What an LLM coding agent gets right and wrong

The best data is DoorDash's evaluation of 50 flags [opened: https://arxiv.org/html/2610.31351]. Their set was 41 boolean, 6 string and 3 integer flags; they labelled 6 simple, 18 medium, 26 complex.

| Outcome | Count |
|---|---|
| Accepted first time | 31 (62%) |
| Accepted after revision | 14 (28%) |
| Needed an engineer to finish | 5 (10%) |
| Usable PR overall | 45 of 50 |
| Passed CI first time | 44 of 50 |
| Average cost and time | $4.79 and 13.8 minutes per flag |

- **Why 45 were approved.** The surviving value was confirmed by an engineer before any edit. Each agent worked in its own git worktree. Build, tests, a 95% patch-coverage gate and a linter had to pass before a PR was opened. The paper reports no bugs or regressions in the 50, judged by PR review and not by production monitoring.
- **Why 5 were not.** All five were incomplete removals. The agent took out most of the dead code and missed one or two links in a call chain that crossed files and interfaces. Four of the five were in the complex group. The authors put it as a limit of "completeness, not correctness".
- **Why 14 needed revision.** Six had wrong test changes, six fell short on coverage, two left unused variables.
- **Also noted.** Variable names that no longer made sense after the flag went. The agent's own claim about coverage was sometimes wrong; CI caught it.
- **Limits of the study.** One company, Kotlin, one wrapper pattern, each flag run once, complexity labelled afterwards.

Other sources agree on the shape:

| Gets right | Gets wrong |
|---|---|
| Replacing a literal read with a constant and folding the conditional | Stopping one hop short on a threaded parameter [DoorDash] |
| Finding references in one repository | Finding them across a monorepo or several repositories [notes 03, Unleash on Copilot] |
| Following a wrapper when told it exists | Guessing the surviving branch from the code. Every careful design takes it from the platform [LaunchDarkly skill, DoorDash] |
| Deleting an obviously dead `else` | Tests: which to delete, which to rewrite [Google, DoorDash] |
| Writing a clear PR description | Consistency. The same prompt gives different diffs on different runs, sometimes a large unjustified one [notes 03, Unleash] |
| | Deciding how far dead-code removal should go. General dead-code tools removed too much for Reflag [notes 05] |

One further hypothesis, which I did not find measured anywhere: asked simply to "remove the flag", a model will tend to inline the fallback literal it can see in the code, not the value the platform serves. It is cheap to test in the demo, and it is the reason the forward value is passed in explicitly.

**Design consequences**

- Pass the model the forward value and the list of read sites. Do not ask it to work either out.
- Run the project's tests and linter before opening a PR. If they fail twice, stop and report.
- After the edit, search again for the key. Any hit left is listed in the PR.
- Start with boolean flags with literal keys. Report-only for everything else.

---

## 9. Prior art, and the slice to build

### 9.1 What each existing thing does and where it stops

| Tool | What it does | Signals it uses | Where it stops |
|---|---|---|---|
| **Flagsmith Lifecycle** [source, PR 9098] | Six stages per flag per environment; a Lifecycle tab; counts through `get_feature_lifecycle_counts` | Latest code scan, recent evaluations in one environment, permanent tag, Stale tag | Paid for the useful stages. No fallback, no surviving branch, no overrides or experiments. Trusts an empty usage table and a narrow scan |
| **Flagsmith cleanup issue** [source] | Opens a GitHub issue listing every reference | Code references | An issue, not a PR. Does not say which branch to keep. Needs a server-side token |
| **LaunchDarkly `get-removal-readiness`** [opened: https://tessl.io/registry/skills/github/launchdarkly/ai-tooling/launchdarkly-flag-cleanup] | One MCP call that returns a verdict. Safe: no blockers or warnings. Caution: warnings such as references in other repositories, scheduled expiring targets, or a flag marked permanent; the user decides. Blocked: dependent flags, the flag still receiving requests, or targeting on with active rules | Flag configuration and targeting, status across environments, dependent flags, expiring targets, code-reference statistics | Platform-side only. Does not read the code's fallbacks |
| **LaunchDarkly flag-cleanup skill** [opened] | Explore code, run readiness, fix the forward value per critical environment, present a plan and wait, edit, open a PR, verify | As above, plus the code | Archive only after merge and deploy, with a second confirmation. "Always archive first." A fallback that differs from the dashboard is noted in the PR description, nothing more |
| **LaunchDarkly `flag-drift` skill** [notes 07] | Fixes a mismatch between in-code fallback values and the dashboard default | Code and flag config | A separate skill, not part of the removal decision |
| **LaunchDarkly Vega and auto-cleanup** [notes 02, 07] | Per flag or daily: checks the flag serves one variation in critical environments, opens one PR per repository | Flag status, code search | Still opens a PR, with a warning, when the flag is not stale. GitHub only. Merging does not archive |
| **Uber Polyglot Piranha** [opened: https://github.com/uber/piranha] | Rule-based rewriting with tree-sitter: given a flag name and its expected behaviour, replaces the call and cleans up through chained rules | None. You tell it the flag and the value | Does not find stale flags, does not decide the value, does not open PRs. You must describe your flag API in rules. Supports only languages Uber uses |
| **DoorDash** [opened] | Stale if unmodified 90 days, still in code, not archived, not excluded. Daily job files a Jira ticket to the creator. Orchestrator reads rollout state over MCP and proposes a target value; an engineer confirms; one removal agent per flag edits, tests and opens a PR | Age, code presence, exclusion list, live rollout state | Does not say whether or when the flag is deleted from the platform. No fallback check. No evaluation signal |
| **Unleash and Copilot recipe** [notes 03] | Marking a flag completed fires a webhook, which creates an issue, which is assigned to Copilot, which opens the PR | Lifecycle state set by a person | A recipe, not a product. Recommends waiting for usage to reach zero before archiving |
| **Reflag** [notes 05] | Detects stale flags, removes the flag and unreachable code with an LLM, opens a PR, archives after merge | Staleness, SDK usage | React only in beta. Archives on merge, not on zero evaluations |
| **PostHog skill** [opened] | The most careful public design. Stale by usage (not called in 30 days) or by configuration, with a long exclusion list. Keeps the retained path, runs focused tests, opens one draft PR per flag only with approval | Last-called data, rollout state, experiments, scheduled changes, dependencies, recent edits | Never archives or deletes. Treats flag names and tool output as data, not instructions |
| **Statsig** [opened: https://statsig.com/updates/update/ai-gate-cleanup] | From 17 December 2025: one click in the UI generates a PR that removes dead code | Gates marked stale as no longer active | The page gives no detail on signals, languages or what happens to the gate |
| **GrowthBook code references** [opened: https://docs.growthbook.io/features/code-references] | CLI `gb-find-code-refs`, GitHub Action or Docker; shows references per flag; feeds stale detection | Text scan | Report only. Links for GitHub and GitLab |
| **ld-find-code-refs** [opened: https://github.com/launchdarkly/ld-find-code-refs] | Scans a checkout, uploads references, and searches git history for flags whose references were removed ("extinctions") | Text scan. Matching rules and alias options are in linked docs I did not open | Report only. Known misses on constants and case variants [notes 02] |
| **FlagShark** [opened: https://github.com/FlagShark/flagshark] | Free scanner. Tree-sitter for eight languages, regex for others. Finds wrapper functions. Names Flagsmith among providers | Age from `git blame`, number of files, test-only references. Provider data for LaunchDarkly only | Reports only; cleanup PRs belong to a hosted product. 3 stars |
| **ClawHub "Feature Flag Cleanup" skill** [opened: https://clawhub.ai/charlie-morrison/feature-flag-cleanup] | A prompt pack that names Flagsmith. Scores flags on 16 rules, grades risk R0 to R4, produces an inventory, tickets, PRs and delete scripts | Age, evaluations, rollout state, code presence | Its schedule archives at merge and hard-deletes 30 to 90 days later. Self-described and untested. 814 downloads |
| **Atlassian, Uber AutoClean, Google, Harness** | Internal or pipeline-based PR generators | Various | See notes 02 and 06 |

**The pattern.** Detection, the PR and the three-state verdict all exist. The order "code, deploy, zero evaluations, archive" is written down by at least three vendors. What I did not find in any of them is a check that reads each call site's fallback, compares it with what the platform serves, and makes that part of the decision and the delete hold. LaunchDarkly comes closest, split across two skills.

### 9.2 The candidate slices

| Slice | For | Against |
|---|---|---|
| The readiness verdict alone | Clear output; easy to demo | LaunchDarkly has it by name. Flagsmith's lifecycle stages are a five-state version of it |
| **The fallback-mismatch audit** | Nobody does it for Flagsmith. A documented incident. Mechanically checkable. Can be proven live by deleting a throwaway flag. Needs no paid feature | Read-only by itself, so "a human approves changes" has nothing to approve unless a PR follows |
| Safe ordering with a hold on archiving | Correct, and sounds responsible | Flagsmith's To Monitor and To Remove stages are this. And in Flagsmith archiving is harmless, so the hold belongs on delete |
| Usage-based staleness for Free and open-source users | A real gap, confirmed in the code | A judge from Flagsmith may see it as rebuilding a paid feature. It is also the least visible in a video |
| Owner-facing digest | Addresses the reason cleanup stalls | Mostly a notification. Thin on judgement |

### 9.3 The slice I would build

**A removal-impact check: for each flag, show what every read site does now and what it would do with the flag gone, take the surviving value from Flagsmith, and only then offer the PR.** In the terms above it is the fallback audit as the core, the three-state verdict as the output, a PR for safe flags as the approved change, and the delete hold as the ending.

The argument:

1. **It is the only slice where the nearest tools are wrong or silent, and that can be shown.** Flagsmith's cleanup issue would have a coding agent un-guard a feature that is off. Flagsmith's stale rule would tag a kill switch. Those are two concrete on-screen moments.
2. **It makes Flagsmith core in a way a generic "remove flag X" agent does not.** The verdict needs five Flagsmith reads, and the surviving value comes only from Flagsmith.
3. **The organisers' tip is about where the agent stops.** This design has four visible stops with reasons, and one thing it never does.
4. **It survives Flagsmith shipping more next month.** If Lifecycle reaches Free, the impact check still sits in front of To Remove as a second opinion.
5. **It is the cheap part.** The check is API reads and a code scan. It works even if the PR half goes badly.

What to fold in from the other slices, cheaply: compute staleness from evaluations so the tool works on Free (one comparison per flag), and print the owner next to each verdict.

**Is the whole area too crowded to win?** For a PR-opening bot, yes. For this slice, no, with one condition: the video has to show the tool disagreeing with a naive removal within the first minute. If it looks like another cleanup bot for the first sixty seconds, a judge with hundreds of entries will file it there.

**Framing with Flagsmith judges.** Present the findings about the scanner and the cleanup issue as "what a second pair of eyes catches", and file them as issues on the Flagsmith repositories during the hackathon. Do not present them as defects on screen until day-one tests confirm them.

---

## 10. Agent design

### 10.1 Form

A small command-line tool that also runs in GitHub Actions. Working name: `flagcheck`.

- A deterministic core gathers signals and applies the rules in 7.4.
- A model is used for three bounded jobs: inferring the flag's category with reasons, extracting read sites and fallbacks where a parser cannot, and writing the code change.
- Flagsmith access: the MCP tools where they exist, for the interactive mode inside a coding agent; the same operations over REST through `flagsmith api <path>` for the scripted mode. The MCP tools are the tagged subset of the REST API [notes 01], so both routes hit identical endpoints.
- Writes to Flagsmith are limited to three operations, each behind a prompt: set tags, set `is_archived`, link a PR. Default mode is read-only.

### 10.2 Trigger and inputs

| | |
|---|---|
| **Triggers** | On demand: `flagcheck report`. Weekly, from a scheduled workflow, posting the report as a GitHub issue. After a merge: `flagcheck followup`. |
| **Inputs** | Flagsmith project id and an API key; the repository checkout; the list of environments, with one marked production; thresholds (days unchanged, days of zero evaluations); optional list of other repositories; `gh` credentials. |
| **Outputs** | A readiness report (text and JSON); for approved flags, a PR; follow-up comments on the PR; optionally a tag or an archive in Flagsmith. |

### 10.3 Flow

| # | Step | Who acts |
|---|---|---|
| 1 | **Collect.** For every unarchived flag: state in each environment, overrides, tags, owners, evaluations per environment, Flagsmith's code references, dependencies, experiments, linked issues or PRs. | Agent, alone. Read-only |
| 2 | **Check the evidence.** Per environment: are analytics arriving at all? Per repository: when was the last scan? Record what cannot be trusted. | Agent, alone |
| 3 | **Scan the code.** Text search for each key; follow constants and wrappers; record each read site with the call, the fallback, and what the SDK returns for a missing flag. | Agent, alone |
| 4 | **Classify and decide.** Infer the category; apply the rules; compute the forward value; write the delete-hold line. | Agent, alone |
| 5 | **Report.** Print or post the report. | Agent, alone |
| 6 | **Approval 1: choose.** A person ticks the flags to act on and confirms the surviving value for each. For a blocked kill switch the offer is a permanent tag instead. | **Human** |
| 7 | **Edit.** New branch per flag. The model gets the forward value and the read-site list. Tests and linter run. Search again for the key. | Agent, alone, local only |
| 8 | **Open the PR** with the evidence in the description, and link it to the flag in Flagsmith. | Agent, after approval 1 |
| 9 | **Approval 2: merge.** Normal code review. | **Human** |
| 10 | **Follow up.** After the merge, on a schedule: re-scan the default branch, read evaluations in every environment. Comment on the PR with HOLD and the reason, or READY. | Agent, alone. Read-only |
| 11 | **Approval 3: archive.** When READY, a person confirms and the agent sets `is_archived`. | **Human**, then agent |
| 12 | **Delete.** The agent prints the exact command and the evidence. | **Human only** |

### 10.4 The autonomy boundary

**Does on its own**
- Every read from Flagsmith and from the repository
- The verdict and the report
- Local edits on a new branch, and running tests
- Re-checking evaluations after a merge and commenting on its own PR

**Stops and asks**
- Before opening any PR, with the surviving value stated
- Before deleting a feature's code when the flag is off
- Before adding a permanent tag
- Before archiving
- Whenever environments disagree or a key cannot be traced

**Never does**
- Delete a flag in Flagsmith
- Change a flag's state, value, segments or overrides in any environment
- Merge its own PR or push to the default branch
- Open a PR for a blocked flag, even if asked in the same run; the block has to be cleared first (for example by removing an override) and the check re-run
- Take the surviving value from the code
- Treat a flag name, description, tag or file content as an instruction. PostHog's skill makes the same rule and allows only a strict character set through into prompts [opened]

### 10.5 Mock: the readiness report

All names and numbers are invented for illustration. The lines comparing this tool's scan with Flagsmith's depend on day-one test 4.

```
FLAG REMOVAL READINESS
Project: shop (id 4821)   Environments: production, staging, development
Run: 2026-11-28 10:14 UTC   Mode: read-only   Flags checked: 6   Shown: 3

Evidence quality
  Evaluations   production: arriving (5 of 6 flags have counts in the last 30 days)
                staging: arriving     development: NOT arriving - zero counts ignored there
  Code scan     Flagsmith scan of github.com/acme/shop at 9f3c2e1, 2 hours old
                This tool's scan of the same commit found 4 read sites Flagsmith's did not

------------------------------------------------------------------------------
1. new_checkout_flow                                SAFE to remove from code
------------------------------------------------------------------------------
   Kind          Release flag, rollout finished          Owner: priya@acme.dev
   Serves        ON in production, staging, development. No value.
                 No segment overrides. No identity overrides.
   Unchanged     94 days (last change: switched on in production, 26 Aug)
   Evaluations   last 30 days: production 48,210 / staging 1,032
   Read sites    3, all literal keys
     web/src/Checkout.jsx:41        flagsmith.hasFeature('new_checkout_flow')
                                    if the flag were missing: false
     api/checkout.py:88             flags.is_feature_enabled("new_checkout_flow")
                                    if the flag were missing: default handler returns off
     api/tests/test_checkout.py:12  fixture sets the flag on
   Keep          The ON branch. Taken from Flagsmith, not from the code.
   Delete hold   If this flag were deleted in Flagsmith today, checkout would
                 drop back to the OLD flow at 2 sites. Do not delete until
                 evaluations stop.
   Proposed      Open a removal PR: 3 files, about 40 lines removed.

   [ ] Approve PR for new_checkout_flow (keep ON)

------------------------------------------------------------------------------
2. legacy_invoice_export                            CAUTION
------------------------------------------------------------------------------
   Kind          Release flag for a feature that never launched   Owner: none
   Serves        OFF in all three environments. No overrides.
   Unchanged     412 days
   Evaluations   last 30 days: production 9,870
                 The check still runs on every invoice page load.
   Read sites    2
     api/invoices.py:57             flags.is_feature_enabled("legacy_invoice_export")
                                    if the flag were missing: default handler returns ON
     web/src/Invoices.jsx:19        flagsmith.hasFeature('legacy_invoice_export',
                                                         { fallback: true })
                                    if the flag were missing: true
   Why caution
     - Flagsmith serves OFF. Both read sites fall back to ON.
       Deleting this flag, or a Flagsmith outage, switches the export on
       for everyone.
     - "Remove the flag check" is ambiguous here. The path production runs
       is the OFF path, so removal means deleting the export feature:
       web/src/ExportButton.jsx and api/export_legacy.py, 212 lines.
     - No owner is set. Someone has to confirm the feature is abandoned.
   Flagsmith     Lists 2 code references. Its cleanup issue would say to
                 un-guard the code, which would turn the export ON.
   Proposed      One of:

   [ ] Approve PR that deletes the dormant export (keep OFF)
   [ ] Keep the feature; open a PR that changes both fallbacks to off

------------------------------------------------------------------------------
3. payments_kill_switch                             BLOCKED - do not remove
------------------------------------------------------------------------------
   Kind          Ops flag (kill switch)                  Owner: sam@acme.dev
                 Evidence: the name; the description "switch off to stop card
                 payments"; read at api/payments.py:23 before every charge.
   Serves        ON everywhere. No overrides.
   Unchanged     431 days. For a kill switch that is normal.
   Evaluations   last 30 days: production 131,400
   Why blocked   Kill switches are never removed automatically. Nothing has
                 been removed and no PR will be offered.
   Note          This flag has no permanent tag, so Flagsmith's stale
                 detection would mark it Stale (unchanged for more than 30 days).
   Proposed      Add the tag "permanent" so stale detection skips it.

   [ ] Approve tagging payments_kill_switch as permanent

Not shown: beta_reports (BLOCKED: segment override for "beta-testers"),
max_upload_mb (CAUTION: value flag; Flagsmith serves 50, code fallback is 10),
promo_banner (BLOCKED: changed 3 days ago).

Nothing has been changed in Flagsmith or in the repository.
```

### 10.6 Mock: the PR description

```
Remove feature flag new_checkout_flow (keep ON)

What this does
  Removes every read of the Flagsmith flag new_checkout_flow and keeps the
  behaviour production has today: the new checkout.

Why it is safe to merge
  - Flagsmith serves ON in production, staging and development, with no
    segment or identity overrides, unchanged for 94 days.
  - The surviving branch was taken from Flagsmith and confirmed by
    priya@acme.dev before this PR was opened.
  - Kind: release flag. Not a kill switch, not a permission flag, no experiment.

What changed
  web/src/Checkout.jsx        removed the flag check; kept <NewCheckout />;
                              deleted the import of <OldCheckout />
  web/src/OldCheckout.jsx     deleted (only the removed branch used it)
  api/checkout.py             removed the flag check; kept create_order_v2()
  api/tests/test_checkout.py  removed the flag fixture; deleted the test of
                              the old path
  Not touched: anything outside those files.

Checks run
  pytest: 84 passed.   npm test: 212 passed.   eslint, ruff: clean.
  Search for "new_checkout_flow" after the change: 0 results in this repository.

Not covered by this PR
  - Other repositories were not scanned. If the mobile app reads this flag,
    it needs its own PR.

DO NOT delete the flag in Flagsmith yet
  Old clients still read it. With the flag gone they would get "off" and fall
  back to the old checkout. This tool will comment here when evaluations have
  been zero in every environment for 7 days, and will then ask before
  archiving. Deleting stays a manual step.

Flag: https://app.flagsmith.com/project/4821/...   Report: run 2026-11-28 10:14 UTC
```

### 10.7 Mock: the follow-up comment

```
Follow-up for new_checkout_flow, 5 days after merge

  Code      0 read sites on main (commit 41ab77c)
  Evaluations, last 5 days
            production 1,904    staging 0    development (no data)
  Status    HOLD. Something in production still reads this flag.
            Likely cause: clients running a build from before the merge.
  Next      Checking again tomorrow. Nothing has been changed in Flagsmith.
```

---

## 11. Demo script (three minutes)

### 11.1 What to seed

**Repository:** a small shop with a Python API and a JavaScript front end, with tests that pass. Install the `Flagsmith/ci` code-references workflow.

**Flagsmith project:** three environments and six flags.

| Flag | State | Purpose in the demo |
|---|---|---|
| `new_checkout_flow` | On everywhere, no overrides | The safe one. Gets a PR |
| `legacy_invoice_export` | Off everywhere; both read sites fall back to on | The incident, replayed |
| `payments_kill_switch` | On everywhere, never changed, read constantly, no permanent tag | **Looks stale, must not be removed** |
| `beta_reports` | On for a segment | Permission flag. Blocked |
| `max_upload_mb` | Value 50; code reads it with `getValue` and a fallback of 10 | Value flag; shows the scanner gap if the day-one test confirms it |
| `promo_banner` | Changed recently | Blocked for being active |

**Two constraints to plan around**

- Evaluation counts take 30 to 60 minutes to appear [docs]. Generate traffic the day before recording.
- On SaaS a flag made this week cannot be made to look a year old. Either run Flagsmith self-hosted in Docker and seed dates and usage rows directly, or set the tool's thresholds to minutes and say so in a caption. Decide on day one.

### 11.2 Shot list

| Time | On screen | Said |
|---|---|---|
| 0:00 to 0:20 | The dev.to headline, then one line of code: a flag read with a fallback of true | "A team deleted a flag that had been off for a year. The code's fallback was true. A dead feature came back to life in production. Removing a flag is a change, and nobody checks it." |
| 0:20 to 0:40 | The Flagsmith project. Six flags. The kill switch, unchanged for a year | "Six flags. Which are safe to remove? The oldest, quietest one here is the payments kill switch." |
| 0:40 to 1:25 | Run `flagcheck report`. Scroll the three verdicts. Pause on the kill switch, then on the delete-hold line of the invoice flag | "It reads state, evaluations and code references from Flagsmith, reads every call site in the repository, and says what each one does today and what it would do with the flag gone. Safe. Caution: delete this and the export turns on. Blocked: this is a kill switch." |
| 1:25 to 1:40 | Split screen: a throwaway environment where the invoice flag is deleted and the export button appears | "We tried it. That is exactly what happens." |
| 1:40 to 2:15 | Approve the safe flag. The PR opens. Show the diff, the description, green checks | "I approve one. It keeps the branch Flagsmith is serving, not the one it guessed from the code. Tests pass. I review and merge like any PR." |
| 2:15 to 2:35 | Approve the tag on the kill switch. Flagsmith shows the permanent tag | "For the kill switch it offers the opposite of removal: a permanent tag, so nothing flags it again." |
| 2:35 to 2:50 | The follow-up comment: HOLD, then READY, then the archive prompt | "After the merge it keeps watching. Old clients still read the flag, so it holds. When evaluations stop, it asks before archiving." |
| 2:50 to 3:00 | The list from 10.4: does alone, asks, never | "It reads on its own. It asks before every change. It never deletes a flag." |

---

## 12. Four-day build plan (one developer)

### Day 1, Thursday 26 November: find out what is true

- Morning: the tests in 5.4, items 1 to 9. Write down each real response.
- Decide SaaS or self-hosted for the demo, based on items 2 and 3.
- Seed the repository and the Flagsmith project. Switch on SDK analytics and start a traffic script so counts exist by Friday.
- Afternoon: a collector that, for one flag, prints one JSON object with every signal from the table in 5.3.

Done when: `flagcheck collect new_checkout_flow` prints real data.

### Day 2, Friday: the check

- Read-site finder for JavaScript and Python only: text search, then a pass that extracts the call, the fallback and the missing-flag result. Hand-written rules for the patterns in 6.1; a model call for anything else.
- The evidence-quality check and the rules in 7.4, as plain code with unit tests built from the six seeded flags.
- The report renderer.

Done when: the report in 10.5 comes out for the seeded project with the right three verdicts.

### Day 3, Saturday: the change

- Approval prompt in the terminal.
- Removal for safe boolean flags: branch, constrained model edit, tests, re-search, `gh pr create` with the description from 10.6.
- The permanent-tag write and the archive write, each behind a prompt.
- `flagcheck followup`: re-scan, read evaluations, post HOLD or READY.

Done when: one PR opens end to end, and the kill switch gets its tag.

### Day 4, Sunday: the video

- Record the incident replay first; it is the shot most likely to need retakes.
- Record the rest. Write the README with the does / asks / never list at the top.
- File what day one confirmed as issues on the Flagsmith repositories, and link them.

### Minimum version

Report for JavaScript and Python, three verdicts with the delete-hold line, one PR for a safe boolean flag, terminal approval. If only this exists, the entry still has its main point.

### Stretch, in order

1. Weekly GitHub issue with tick-box approval in place of the terminal prompt
2. Upload the fuller reference list to Flagsmith's code-references endpoint
3. A PR that corrects a dangerous fallback without removing the flag
4. A per-owner digest
5. More SDKs

### Where to cut, in order

1. Automated follow-up: make it a manual command
2. PRs for off flags and value flags: report only
3. Model-based category inference: use names and tags
4. The archive write: print the command
5. The PR itself, if day 3 goes badly: hand the plan to the user's own coding agent as a prompt file, and say so plainly

### Top risks

| Risk | Likelihood | What to do |
|---|---|---|
| Evaluation data is delayed, sparse or cannot be seeded, so the "zero evaluations" story cannot be shown live | High | Start traffic on day 1. Pre-record. Self-host if needed |
| The scanner finds more than I inferred, removing one talking point | Medium | Test on day 1. The fallback check does not depend on it |
| The model's edit is flaky on camera | Medium | Small seeded repository, boolean flag, literal keys, tests as the gate. Record the PR segment once it works |
| Judges file it as another cleanup bot | High | Lead with the refusal and the incident, not with the PR |
| Flagsmith ships more of Lifecycle during the week | Low to medium | Position as the check in front of To Remove |
| Free plan limits: one project, 50,000 requests a month, one seat [notes 01] | Medium | Keep traffic scripts small. Watch the usage page |
| Live API differs from the spec | Medium | Day 1 logging; code defensively around nulls |
| Time lost on GitHub automation | Medium | Terminal approval first; the issue flow is a stretch |

---

## 13. How it differs

### From the nearest prior art

| Nearest thing | Difference |
|---|---|
| Flagsmith Lifecycle and the cleanup issue | Works on Free and open source. Tests whether the evidence can be trusted before using it. Reads every call site's fallback. States the surviving branch. Ends in a PR, not an issue |
| LaunchDarkly `get-removal-readiness` and cleanup skill | Same verdict words, chosen on purpose so the idea is familiar. LaunchDarkly's readiness is platform-side; this one adds the code's fallback to the decision and to the delete hold. And it is for Flagsmith, where no equivalent exists |
| PostHog's skill | Same caution about staleness and the same refusal to archive early. This adds the per-site "what happens when the flag is gone" table and a follow-up that watches evaluations |
| DoorDash, Uber, Piranha | Those are about producing the diff at scale. This is about whether to produce it, and what must not happen afterwards |
| FlagShark and the scanners | Those report where flags are. This joins that with what the platform serves |

### From the other entries

Most entries on this starter idea will list flags that look old, ask a model to delete the checks, and open a PR. Compared with that, this entry:

- **refuses on camera.** It blocks a flag that Flagsmith's own stale rule would tag, and explains why.
- **takes the surviving branch from Flagsmith** and has a person confirm it, which is the step the published systems agree on and a quick build skips.
- **predicts the incident and then reproduces it** in a throwaway environment.
- **does not treat a merge as the end.** It holds, watches evaluations, and asks again.
- **never deletes.** The one irreversible step stays with a person, and the tool says so in its output.
- **reports its own blind spots:** which environments have no usage data, which repositories it did not see.

---

## 14. Sources

### Opened this session

Flagsmith docs and blog
- https://docs.flagsmith.com/managing-flags/stale-flags
- https://docs.flagsmith.com/managing-flags/code-references
- https://www.flagsmith.com/blog/code-references-announcement
- https://docs.flagsmith.com/best-practices/flag-lifecycle
- https://docs.flagsmith.com/managing-flags/flag-analytics
- https://docs.flagsmith.com/managing-flags/tagging
- https://docs.flagsmith.com/managing-flags/core-management
- https://docs.flagsmith.com/integrating-with-flagsmith/sdks/server-side
- https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/javascript
- https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/react
- https://docs.flagsmith.com/integrating-with-flagsmith/sdks/client-side-sdks/flutter

Flagsmith spec and source
- https://api.flagsmith.com/api/v1/swagger.yaml (saved and searched directly)
- https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/features/feature_lifecycle/services.py
- https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/integrations/github/views.py
- https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/integrations/github/constants.py
- https://raw.githubusercontent.com/Flagsmith/flagsmith/main/api/app_analytics/services.py
- https://raw.githubusercontent.com/Flagsmith/flagsmith/main/docs/docs/managing-flags/stale-flags.md
- https://raw.githubusercontent.com/Flagsmith/flagsmith/refs/pull/9098/head/docs/docs/managing-flags/feature-lifecycle.md
- https://raw.githubusercontent.com/Flagsmith/ci/main/src/code_references/cli/scan_code_references.py
- https://raw.githubusercontent.com/Flagsmith/flagsmith-python-client/main/flagsmith/models.py
- https://raw.githubusercontent.com/Flagsmith/flagsmith-js-client/main/flagsmith-core.ts
- https://github.com/Flagsmith/ci , and its `src/code_references` and `cli` directory listings
- https://github.com/Flagsmith/flagsmith/tree/main/api/features and `/feature_lifecycle`
- https://github.com/Flagsmith/flagsmith/pull/9098/files and https://github.com/Flagsmith/flagsmith/pull/9027/files
- https://github.com/Flagsmith/flagsmith/issues/8071 and https://github.com/Flagsmith/flagsmith/issues/8865
- Flagsmith pull-request and issue search listings for lifecycle, cleanup and stale

Decision logic and incident
- https://martinfowler.com/articles/feature-toggles.html
- https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m

Prior art
- https://arxiv.org/html/2610.31351
- https://tessl.io/registry/skills/github/launchdarkly/ai-tooling/launchdarkly-flag-cleanup
- https://skills.sh/launchdarkly/ai-tooling/launchdarkly-flag-cleanup
- https://tessl.io/registry/skills/github/PostHog/posthog/cleaning-up-stale-feature-flags
- https://github.com/uber/piranha
- https://statsig.com/updates/update/ai-gate-cleanup
- https://docs.growthbook.io/features/code-references
- https://github.com/FlagShark/flagshark
- https://github.com/launchdarkly/ld-find-code-refs
- https://clawhub.ai/charlie-morrison/feature-flag-cleanup

### Could not open
- https://mcpservers.org/agent-skills/launchdarkly/ai-tooling/launchdarkly-flag-cleanup (HTTP 403; the same skill was read on tessl.io)

### Not re-opened; taken from first-round notes
LaunchDarkly Vega and auto-cleanup docs, the LaunchDarkly technical-debt guide, the `ld-find-code-refs` issue list, the Unleash, Reflag, Atlassian, Uber, Google, GitLab and Pearl Health posts, and the Hacker News threads. URLs are inline above and in notes 02, 03, 05, 06 and 07.

### Things I looked for and did not find
- A "cleanup prompt" in Flagsmith's repository or issues, beyond the cleanup issue body.
- Retention or maximum period for Flagsmith evaluation data.
- Any Flagsmith document describing what SDKs receive after a flag is deleted. The behaviour above comes from the JavaScript and Python SDK source only.
- Any tool, for any vendor, that makes the code's fallback part of the removal verdict.
- Any public hackathon entry on this idea. One search; absence means little.
- A definition of safe, caution and blocked on an official LaunchDarkly docs page. The definitions here come from LaunchDarkly's skill as mirrored on tessl.io.
