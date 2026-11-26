# 06 - Practitioner pain points: living with feature flags day to day

Research date: 2026-11-25. Scope: vendor-neutral, practitioner-reported pain across all flag tools, including homegrown systems. Purpose: find the feature-flag equivalent of "the chore every team did by hand until a bot took it over", for Toggle Wars Track 02.

## How to read this

- **Verified** means I opened the URL and read the page through the fetch tool. **Unverified** means I only saw a search-result snippet, or the page refused the fetch.
- Quoted phrases are short and came back from the fetch tool's extraction of the page. Check them against the page before reusing them publicly.
- Single-commenter Hacker News anecdotes are first-hand but uncorroborated. I label them as such.
- "On starter list" refers to the organizers' five ideas: (a) feature request to flagged rollout, (b) PR reviewer that wraps risky code in flags, (c) agent that opens PRs to remove stale flags, (d) roll out the winning experiment variant after approval, (e) bot that explains which flags a user sees.

## Coverage gaps (read before trusting the ranking)

- **Reddit was not reachable.** The search tool rejects reddit.com outright and general searches did not surface Reddit threads. Nothing below comes from Reddit. Hacker News stands in for the practitioner-forum view.
- **Ministry of Testing article** (the best QA first-hand account I found) returned HTTP 403 on both URLs. Its content is cited from a search snippet only.
- **DoorDash engineering blog** returned HTTP 403. I verified the DoorDash numbers from the arXiv abstract instead.
- **Support and customer-success evidence is thin.** I found vendor claims and a few general statements, and almost no first-hand support-agent accounts.
- **Compliance evidence is vendor-only** apart from GitLab's own process docs.
- **Companies with no post found in my budget:** Lyft, Spotify, Atlassian, Shopify, Etsy, Airbnb, Meta. That means "not found in about 45 lookups", not "does not exist". Slack, Dropbox, Facebook and Chrome appear only second-hand through an academic paper.

---

## Ranked summary

Ranked by strength of evidence multiplied by how often the chore recurs.

| # | Pain point | On starter list? | Evidence | Recurs |
|---|---|---|---|---|
| 1 | Removing stale flags and their dead code | Yes (c) | Very strong | Every flag, once |
| 2 | Running the rollout ramp: step, wait, watch, announce, record | Partly (a) | Strong | Every flag, many steps |
| 3 | "What changed?" - flag flips as invisible production changes during triage | **No** | Strong | Every alert and failed pipeline |
| 4 | Testing both paths, flag combinations, flag-induced CI/QA failures | **No** | Strong | Every PR touching flagged code |
| 5 | Environment drift: which flags are on where | **No** | Medium | Every release and test cycle |
| 6 | Wrong fallbacks and defaults: code default vs. platform value, and unsafe deletion | **No** | Medium-strong | Latent; bites on outage or deletion |
| 7 | Ownership, naming, type and expiry metadata; name reuse | **No** | Medium-strong | Every flag creation, every reorg |
| 8 | Big-bang config changes and never-exercised kill switches | **No** | Strong postmortems | Rare, very severe |
| 9 | Non-engineers and flags: per-customer overrides, support toggling, explaining a user's state | Yes (e) | Thin | Per ticket |
| 10 | Unflagged risky changes | Yes (b) | One strong postmortem, little daily evidence | Per PR |
| 11 | Compliance and audit evidence for flag flips | **No** | Thin, vendor-led | Per audit period |
| 12 | Shipping the winning experiment variant | Yes (d) | Thinnest | Per experiment |

---

## 1. Removing stale flags and their dead code

**On starter list: yes (c).** Two sub-problems inside it are not on the list and are where the remaining difficulty sits: deciding whether a flag is really dead, and removing it without changing behaviour (see also pain point 6).

**The chore.** Once a flag hits 100% (or an experiment ends), someone has to delete the flag check, the losing branch, helper code that only the losing branch used, and the tests for the dead path, then delete the flag from the platform. Five steps per Google: find references, delete them, simplify conditionals, remove newly dead code, update tests.

**Who and how often.** The engineer who created the flag, once per flag, usually weeks later when they have moved on. In practice it is deferred indefinitely.

**Evidence (verified).**
- Uber, Piranha post, 2020: removal is time-consuming and developers do not prioritise it. About 2,000 stale flags removed. Pipeline runs weekly, a diff takes under 3 minutes to generate. https://www.uber.com/blog/piranha/
- Uber, AutoClean post, 20 Oct 2026: over 16,000 flags and over 1,000,000 lines cleaned "over the past few years". Rule-based Piranha handles boolean simplification; agents handle "propagation decisions" such as unused parameters, config fields and whether to delete or rewrite a test. https://www.uber.com/blog/ai-code-cleanup/
- DoorDash, arXiv 2610.31351 (ICSME 2026 industry track): over 56,000 flags across 623 repositories; 1,659 stale as of May 2026; internal estimate of one to two hours of manual work per flag. Their multi-agent system got engineer-approved PRs for 45 of 50 flags, averaging $4.79 and 13.8 minutes each. https://arxiv.org/abs/2610.31351
- Google, arXiv 2501.06972: the experimentation engine can list stale flags (value unchanged for a long time), but developers cleaned up by hand until an LLM workflow was added. No numbers given. Test cleanup is the hardest part: "The most challenging part is cleaning up the right tests." https://arxiv.org/html/2501.06972
- GitHub, April 2021: cleanup was manual; they wrote a script (git grep plus rubocop-ast) that opens a PR. Tests for the disabled path are flagged for manual update. https://github.blog/engineering/infrastructure/ship-code-faster-safer-feature-flags/
- Academic survey (Mahdavi-Hezaveh, Dremann, Williams): clean-up was the least-used category of practice - about 3% of published company artifacts and 39% in the survey of 20 respondents. https://ar5iv.labs.arxiv.org/html/1907.06157
- Hacker News, "Does your team use feature flags?" (2022): removal PRs go to the bottom of the queue (pkaeding); cleanup tickets vanished when a reorg dissolved the owning team (bschne); one startup had hundreds of flags, some years old (ruh-roh). https://hn.algolia.com/api/v1/items/30114856
- Hacker News, "Feature Flags: Theory vs. Reality" (2023): features always beat cleanup and tooling cannot fix that without leadership backing (sb8244); a Bloomberg commenter claims over 10k flags added per month with removal left to team discipline (scrubs, single commenter). https://hn.algolia.com/api/v1/items/36667469
- Fowler/Hodgson: teams must be proactive about removal; some set expiry dates or cap the number of flags. https://martinfowler.com/articles/feature-toggles.html

**Sub-problem 1a: is it actually stale, and who owns it? (not on starter list)**
- Uber: a flag at 100% may be a deliberate kill switch, so full rollout alone does not prove staleness. Their heuristic is "unmodified for N weeks" (8 is the example), and the author may have changed teams or left. https://www.uber.com/blog/piranha/
- Uber AutoClean: after all mechanical checks pass, the human reviewer's job is the business judgment of whether the flag should be removed now. https://www.uber.com/blog/ai-code-cleanup/

**How people cope today.** Cleanup tickets created at rollout time; quarterly "flag review" sessions (HN brightball); Slack notice when a flag hits 100% (HN hakfoo); expiry dates with reminders; a few use "time bombs" that fail the build. Time bombs draw backlash: commenters describe them blocking unrelated good code and teams neutering the failing check (HN mvdtnz, deathanatos). Survey: time bombs 5%, automatic reminders 20%, cards/tasks 45%.

**Agent fit.**
- Needs: flag platform API (state per environment, last-modified, evaluation counts, flag type/tags), repo access, CI, ticket tracker.
- Safe to automate: detect candidates, find all references, draft the removal PR, run CI, open or update the cleanup ticket, nudge the owner.
- Needs human approval: "yes this flag is dead, not a kill switch"; merging the PR; deleting the flag from the platform (do this last, after code is deployed).
- Honest caveat for the hackathon: this is the best-evidenced pain and also the most crowded. Uber, DoorDash and Google have published systems, GitHub scripted it in 2021, and search results show several vendors shipping stale-flag detection, including a Flagsmith docs page titled "Stale Flags" (unverified, snippet only: https://docs.flagsmith.com/managing-flags/stale-flags). A plain "open a removal PR" agent will not stand out. The less-solved parts are 1a (staleness and ownership triage) and pain point 6 (removal safety).

---

## 2. Running the rollout ramp

**On starter list: partly (a).** The organizers' idea covers creating the flagged rollout. The evidence says the larger chore is operating it afterwards.

**The chore.** For each flag: fill in rollout metadata, enable in non-production, step production percentages, wait between steps, watch dashboards at each step, announce in chat, cross-post results, check nothing blocks the change (active incidents, change freeze), update docs and changelog, then schedule cleanup.

**Who and how often.** The feature engineer (GitLab calls this person the DRI), for every flagged change, across several steps that can span minutes to days.

**Evidence (verified).**
- GitLab's internal "Feature Flag Roll Out" issue template has roughly 26 to 30 manual checklist steps: about 7 setup, 4 pre-rollout, 2 non-production, 6 production, 4 before global rollout, 4 cleanup, 3 rollback. It asks for a wait of at least 15 minutes between production steps. https://gitlab.com/gitlab-org/gitlab/-/raw/master/.gitlab/issue_templates/Feature%20Flag%20Roll%20Out.md
- GitLab's flag controls doc: suggested ramp of 1, 10, 25, 50, 75, 100% when impact is unknown; pick the starting percentage from how often the flag is checked and what breaks; notify the support channel first so support can disable it; confirm no change-lock applies. https://docs.gitlab.com/development/feature_flags/controls/
- GitLab incident 2022-04-13: an engineer enabled a flag, errors rose about a minute later, alerts did not fire for about 30 minutes. Corrective action: watch the triage dashboard for at least 10 minutes after enabling any flag and keep the enabling engineer reachable. https://gitlab.com/gitlab-com/gl-infra/production/-/issues/6832
- OpenAI incident 2023-03-16: a flag was rolled out 1%, then 50%, then 100%, and the failure was not noticed until critical systems went offline. https://status.openai.com/incidents/ggd2rt03tpck
- GitHub: staff-ship first, post an internal announcement, open an internal issue for feedback, then percentage rollout. https://github.blog/engineering/infrastructure/ship-code-faster-safer-feature-flags/

**How people cope today.** Checklists in issue templates, chat-ops commands, a human staring at a dashboard, calendar reminders for the next step.

**Agent fit.**
- Needs: flag platform API (write), observability (error rate, latency for affected services), chat, ticket tracker, incident tracker.
- Safe to automate: draft the rollout plan from the PR and flag type; pre-flight checks (code deployed? active incident? freeze window?); watch metrics during the soak window; post status; fill in the ticket; propose the next step.
- Needs human approval: each production percentage increase, or at least the first production step and the step to 100%. Automatic rollback on a health-gate breach is the one write that practitioners seem to accept without approval, but that is my inference, not something a source states.
- This is where "saves real time" and "a human approves changes" both show clearly: the agent does the waiting and watching, the human clicks approve.

---

## 3. "What changed?" - flag flips as invisible production changes

**On starter list: no.**

**The chore.** When an alert fires or a pipeline goes red, someone has to work out whether a flag was flipped recently, by whom, in which environment, and whether the timing lines up. Flag flips do not go through deploys, so they are missing from the usual "what shipped?" view.

**Who and how often.** On-call SRE or engineer at every incident; release managers and QA at every unexplained pipeline failure.

**Evidence (verified).**
- GitLab incident 2022-04-13: the on-call engineer spotted on the triage dashboard that the error rise matched a flag enablement; disabling it fixed things. About 38 minutes of impact, roughly 8% of upload-pack requests failing by one estimate. https://gitlab.com/gitlab-com/gl-infra/production/-/issues/6832
- GitLab delivery issue 2688: flag toggles broke QA tests, the team blamed a flaky test, and Auto-Deploy was blocked for a large part of the Americas working day. Checking flag toggles first would have found at least two responsible flags. https://gitlab.com/gitlab-com/gl-infra/delivery/-/issues/2688
- GitLab built the plumbing by hand: every chat-ops flag change is logged to an issue in a dedicated flag-log project, posted as a Grafana annotation, and written to a searchable log. Flag-enabling commands are blocked while a severity 1 or 2 incident is open. https://docs.gitlab.com/development/feature_flags/controls/
- Academic survey: only 60% of respondents log flag changes. https://ar5iv.labs.arxiv.org/html/1907.06157
- HN: one commenter says about a third of incidents at a company with hundreds of developers on one monolith traced to flag misuse (CSDude, single commenter). Another had last-changed timestamps but logging of "who and why" was still on the to-do list (gameswithgo). https://hn.algolia.com/api/v1/items/30114856
- HN: flags give 2^n system states to reason about during an incident (danzdance). Same thread.
- InfoQ "Feature Flags Gone Wrong": teams need to know who toggled a flag, person or script. Author Edith Harbaugh is known as a LaunchDarkly co-founder, which the page does not state - treat as vendor-affiliated. https://www.infoq.com/articles/feature-flags-gone-wrong/
- Unverified (snippets): observability vendors now sell flag-change overlays on graphs, which suggests the need is real, but that is marketing rather than practitioner testimony.

**How people cope today.** Ask in chat "did anyone flip anything?"; scroll the flag tool's audit log; homegrown annotations on dashboards.

**Agent fit.**
- Needs: flag platform audit log (read), deploy history, alert/incident start time, optionally observability and CI results.
- Safe to automate: on alert or red pipeline, pull every flag change in the preceding window, rank by timing and by whether the flag guards the failing service, and post a short timeline. Read-only, so low risk.
- Needs human approval: flipping the suspect flag off.
- Strong fit for the judging criteria: clear output, obvious time saved, an approval gate on the only write.

---

## 4. Testing both paths, flag combinations, and flag-induced test failures

**On starter list: no.**

**The chore.** Write and maintain tests for flag-on and flag-off; decide which combinations matter; make sure the combination production actually runs was tested; keep test fixtures' flag state deterministic; work out whether a red test is a real regression or a flag someone toggled.

**Who and how often.** Engineers on every PR that touches flagged code; QA on every test cycle.

**Evidence (verified).**
- Fowler/Hodgson: multiple toggles create a "combinatoric explosion of possible toggle states"; test the states you expect to release, not every combination. https://martinfowler.com/articles/feature-toggles.html
- GitHub: CI runs two builds, one with all flags off and one with all flags on, to cover most paths. https://github.blog/engineering/infrastructure/ship-code-faster-safer-feature-flags/
- HN: teams unit-test a flag but never integration-test the combinations production runs (jhhh); ten flags is about 1,000 states (danzdance); interacting flags cause cross-scope bugs, and long-lived flags throw null errors when removed (citrusx). https://hn.algolia.com/api/v1/items/30114856
- Kästner (CMU): many teams change flag configurations live without having tested that specific configuration; pairwise testing covers 1,000 boolean options in about 18 configurations. https://www.cs.cmu.edu/~ckaestne/featureflags/
- GitLab delivery issue 2688: flag toggles caused QA failures that were misread as flakiness and blocked deploys; triggering QA after a toggle raised its own problems (results not visible to developers, unbounded pipelines). https://gitlab.com/gitlab-com/gl-infra/delivery/-/issues/2688
- Google: updating tests is the hardest part even of flag removal, especially tests covering several flags. https://arxiv.org/html/2501.06972
- Unverified (403): a Ministry of Testing account reportedly found suites checked happy paths in one flag state only, and that tracking flag state made testing more predictable. https://www.ministryoftesting.com/articles/testing-with-feature-flags-what-we-expected-and-what-actually-happened

**How people cope today.** All-on/all-off CI builds; hand-picked combinations; hard-coded flag fixtures; hoping.

**Agent fit.**
- Needs: repo, CI, flag platform API (current production and staging values).
- Safe to automate: on a PR, list the flags the diff touches, report whether tests exercise both branches, and compare the tested combination against the combination production currently has. Draft missing tests. Read-only checks plus a PR comment.
- Needs human approval: merging generated tests; changing CI matrices.
- Thinner on "flaky tests from flag state" specifically: one GitLab issue verified, the rest snippet-only.

---

## 5. Environment drift: which flags are on where

**On starter list: no.**

**The chore.** Before a release or a test run, check which flags are on in dev, staging and production, and whether the differences are intended. After a production flip, remember to mirror it (or not) in lower environments.

**Who and how often.** Release managers and QA before every release; engineers when a bug reproduces in one environment only.

**Evidence.**
- Verified, HN: one startup's staging, production and UAT had wildly different flag sets across hundreds of flags, including one that hid the buy button (ruh-roh, single commenter). Dev environments need flag state too and developers must watch for flag changes affecting their work (notreallyserio). Bulk-syncing production flag state into a repo every few hours made breakages hard to isolate (dpark). https://hn.algolia.com/api/v1/items/30114856
- Verified, Fowler/Hodgson: operators need a way to discover current toggle configuration; environment-specific overrides undermine the idea of one artifact through the pipeline. https://martinfowler.com/articles/feature-toggles.html
- Verified, InfoQ (vendor-affiliated author): a team tested against another team's code and released, then the other team's migration flag broke it. https://www.infoq.com/articles/feature-flags-gone-wrong/
- Verified, GitLab: the rollout template has explicit separate steps for dev, pre, staging, staging-ref, then production, and rollback must be done in each. https://gitlab.com/gitlab-org/gitlab/-/raw/master/.gitlab/issue_templates/Feature%20Flag%20Roll%20Out.md
- Unverified (403): Ministry of Testing article reportedly describes environments drifting because flags were toggled differently in staging and production.

**How people cope today.** Eyeballing two dashboard tabs; spreadsheets; tribal knowledge.

**Agent fit.**
- Needs: flag platform API (read across environments), optionally the release ticket.
- Safe to automate: a diff report across environments, classified as "expected (still ramping)" versus "unexplained", posted before each release or on a schedule.
- Needs human approval: any sync that changes a flag value.
- Easy to build and demo; evidence is medium because the best first-hand source could not be opened.

---

## 6. Wrong fallbacks and defaults; unsafe flag deletion

**On starter list: no.** Related to (c) but it is the safety check that removal agents need, not the removal itself.

**The chore (mostly not done, which is the problem).** Every flag read in code has a fallback value used when the flag service is unreachable or the flag no longer exists. That value is chosen on day one and rarely revisited. Checks needed: does the in-code default still match what production serves, and before deleting a flag from the platform, what will each read site do when it is gone?

**Who and how often.** Nobody routinely. It surfaces during a flag-service outage or straight after a cleanup.

**Evidence (verified).**
- GreenPlaces engineering manager, dev.to: the team deleted a flag that had been off for over a year. Code still read it with a fallback of true, so a dormant feature turned on and broke production. A user reported it; debugging was slow because the deleted flag left no trail. "Deleting a feature flag doesn't remove a decision." Note the post ends with a plug for the author's own tool. https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m
- HN: after a flag-service outage left clients defaulting to off, one team capped rollouts at 95% and required code removal for full launch (yojo). https://hn.algolia.com/api/v1/items/30114856
- HN: a flag service outage can set the user experience back a year or two because launch-time defaults are wrong later (malfist). https://hn.algolia.com/api/v1/items/36667469
- HN: a new feature froze a live app and the developer had already removed the remote flag that day, delaying the fix (Narciss, single commenter). https://hn.algolia.com/api/v1/items/42899778
- Uber: dead code behind stale flags may still execute if the flag backend errors. https://www.uber.com/blog/piranha/
- PostHog postmortem 2025-09-29: flag service down 1h48m, about 78% of US-region flag evaluation requests returned 504. The write-up does not say what customers' apps did, which is exactly the fallback question. https://posthog.com/handbook/company/post-mortems/2025-09-29-flags-is-down.md
- GitLab: before removing a flag that guards writes, cache keys or state transitions, use expand-and-contract across three milestones because mixed-version nodes may still see the flag disabled. https://docs.gitlab.com/development/feature_flags/controls/
- Ben Papillon: once release flags are reused for entitlements, the flag service becomes load-bearing and its outage is your outage. https://bpapillon.com/post/feature-flags-theory-vs-reality/

**How people cope today.** They mostly do not. Some remove code before deleting the flag; some keep flags below 100%.

**Agent fit.**
- Needs: repo (static scan of flag read sites and default arguments), flag platform API (current value per environment).
- Safe to automate: a report of every flag whose code default disagrees with its production value; a pre-deletion check that blocks or warns when live read sites remain. Open a PR that updates defaults.
- Needs human approval: merging the default change; deleting the flag.
- Mechanical, checkable, and not something I saw anyone publish a tool for. Lower on the list only because it is latent risk rather than a visible daily chore.

---

## 7. Ownership, naming, type and expiry metadata; name reuse

**On starter list: no** (implied inside (a) at creation time).

**The chore.** Give each flag a clear name, an owner, a type (release, experiment, ops, permission), an expected lifetime and a linked ticket; keep the owner current when people move; make sure a name is never reused for something else.

**Who and how often.** Flag creator at creation; a tech lead or platform team at each reorg or audit.

**Evidence (verified).**
- Academic survey: naming convention 70% in survey but 13% of company artifacts; documenting metadata 35%; any expiry practice 70%. https://ar5iv.labs.arxiv.org/html/1907.06157
- Fowler/Hodgson: lifetimes differ by type - release toggles a week or two, permission toggles possibly years - so type determines whether "old" means "stale". https://martinfowler.com/articles/feature-toggles.html
- HN: ownership unclear; suggestions were to tag the author or the product owner (the_gipsy, Graffur). https://hn.algolia.com/api/v1/items/30114856
- Uber: the author may have left or changed teams. https://www.uber.com/blog/piranha/
- Knight Capital 2012: a flag was repurposed for new code while old code it used to trigger still existed on one server (see incidents). https://www.jrvarma.in/blog/Y2013/Knight-Capital.html
- InfoQ (vendor-affiliated author): a flag called "user_control" was used by a front-end and a back-end team who flipped it back and forth. https://www.infoq.com/articles/feature-flags-gone-wrong/
- Ben Papillon: flags are opaque keys such as "widgets_v2"; "ghost flags" stay in the UI after the code is gone and people toggle them to no effect. https://bpapillon.com/post/feature-flags-theory-vs-reality/
- Second-hand via the academic paper (primary sources not opened): Chrome kept flag metadata in a spreadsheet; Slack used expiry alerts; Dropbox had a static analyser called Stormcrow.

**How people cope today.** Prefixes like "temp-"; a spreadsheet; conventions in a wiki; nothing.

**Agent fit.**
- Needs: flag platform API (read and write tags/description), repo (git blame, CODEOWNERS), org directory for leavers.
- Safe to automate: lint at flag creation or in the PR (name pattern, owner, type, expiry, ticket link); detect a new flag whose name matches a current or previously deleted flag; detect flags whose owner has left and propose a new owner from recent committers.
- Needs human approval: reassigning ownership; renaming.

---

## 8. Big-bang config changes and never-exercised kill switches

**On starter list: no.**

**The danger.** Flag and config systems can change behaviour everywhere in seconds, skipping the staged rollout that code gets. Kill switches are assumed to work but may never have been used on the thing being killed.

**Who and how often.** Rare, but these are the largest incidents in the set.

**Evidence (verified).**
- Cloudflare, 5 Dec 2025: a change sent through the global configuration system (fleet-wide in seconds, no gradual rollout), combined with a killswitch applied to a rule type it had never been used on, hit a years-old nil bug. About 25 minutes, about 28% of HTTP traffic. Remediation: staged rollout and health validation for configuration, fail-open handling. https://blog.cloudflare.com/5-december-2025-outage/
- Google Cloud, 12 Jun 2025: new code was not flag-protected and bad policy data replicated globally within seconds. "If this had been flag protected, the issue would have been caught in staging." The red-button rollout completed within about 40 minutes; full recovery took up to about 2h40m in one region. https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW
- OpenAI, 16 Mar 2023: staged flag rollout still took down all API endpoints for 7 minutes because the failure was not seen until 100%. https://status.openai.com/incidents/ggd2rt03tpck
- HN: turning off an old flag years later can crash the system (rcktmrtn). https://hn.algolia.com/api/v1/items/36667469

**Agent fit.**
- Needs: flag platform API, change-request workflow if the platform has one.
- Safe to automate: a guard on proposed flag changes ("this goes from 0 to 100% in production for all segments in one step; here is a staged plan"); a periodic list of kill switches that have never been exercised.
- Needs human approval: everything that writes. A kill-switch drill in production must be human-run.
- Compelling story for a demo, but low frequency, so weaker on "saves real time".

---

## 9. Non-engineers and flags: overrides, support toggling, explaining a user's state

**On starter list: yes (e)** for the "explain which flags a user sees" part.

**The chore.** Support, sales, customer success and PMs need features turned on for specific customers, need to know what a customer currently has, and need to explain behaviour differences. Release flags quietly become long-lived entitlements.

**Evidence.**
- Verified, Ben Papillon: flag users extend to product, marketing, ops, customer success and sales; half-finished rollouts come back as support tickets; release flags get reused for plan entitlements. https://bpapillon.com/post/feature-flags-theory-vs-reality/
- Verified, HN: a PM says post-rollout work such as packaging and per-customer allow-listing is poorly handled (jasdeepg1987). https://hn.algolia.com/api/v1/items/36667469
- Verified, HN: per-customer override lists can grow to thousands per flag (foobazgt, a general description, not a war story); product and support teams toggle database flags directly (thraxil). https://hn.algolia.com/api/v1/items/42899778
- Verified, HN: a fix is shipped disabled and enabled only for the reporting customer (dboreham); with per-request random assignment it is hard to know which combination a user saw (upbeat_general). https://hn.algolia.com/api/v1/items/30114856
- Verified, GitLab: engineers must notify the support channel before enabling so support can disable the flag; support requests to toggle flags for specific groups follow a set workflow. https://docs.gitlab.com/development/feature_flags/controls/
- Verified, Fowler/Hodgson: recommends exposing current toggle configuration so state is discoverable. https://martinfowler.com/articles/feature-toggles.html
- Unverified (snippets): several vendors advertise "why does this user get this value" tooling, which suggests demand but is marketing.

**Honest read.** I found no first-hand support-agent account of "I could not tell why this customer saw X". The need is plausible and vendors build for it, but in the sources I could reach it is asserted more than reported. Reddit and support-community forums, which I could not reach, are where this would show up if it is real.

**Agent fit.**
- Needs: flag platform API (identity/segment evaluation, overrides), chat or helpdesk integration.
- Safe to automate: read-only explanation of a user's evaluated flags and which rule produced each value; a list of all overrides for a customer.
- Needs human approval: adding or removing a per-customer override.

---

## 10. Unflagged risky changes

**On starter list: yes (b).**

**Evidence (verified).**
- Google Cloud, June 2025: the postmortem names the missing flag as the gap and commits to flag-protecting all critical binary changes, disabled by default. https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW
- GitHub: risky changes ship behind flags so a problem can be fixed in seconds by disabling one. https://github.blog/engineering/infrastructure/ship-code-faster-safer-feature-flags/
- GitLab: do not enable a flag before its code is deployed; keep rollout and deploy separate. https://docs.gitlab.com/development/feature_flags/controls/

**Honest read.** One very strong postmortem, but no practitioner complaints that "deciding what to flag" is a recurring chore. The opposite complaint (too many flags, flags as debt, management wanting everything behind a flag) is far more common in the HN threads. An agent that adds flags also adds to pain point 1 unless it creates the cleanup plan at the same time.

**Agent fit.** Needs repo and PR access plus flag platform write. Safe: PR comment suggesting a flag, with a draft diff. Human approves: creating the flag and merging.

---

## 11. Compliance and audit evidence for flag flips

**On starter list: no.**

**Evidence.**
- Verified, GitLab: flag changes must respect change-lock periods and the change-management process; every change is logged with user, time, environment and flag. https://docs.gitlab.com/development/feature_flags/controls/
- Verified, academic survey: 60% log changes; 70% restrict access. https://ar5iv.labs.arxiv.org/html/1907.06157
- Verified, HN: auditing "who changed which flags and why" is listed as a scale requirement (foobazgt). https://hn.algolia.com/api/v1/items/42899778
- Unverified (snippets, all vendor blogs): claims that auditors treat flag toggles as production changes under SOC 2 change-management controls and sample them for evidence.

**Honest read.** Thin. No practitioner account of an audit finding caused by flag flips. I would not build on this alone, though an audit-evidence export falls out almost for free from pain point 3.

---

## 12. Shipping the winning experiment variant

**On starter list: yes (d).**

**Evidence.** I found nothing describing the act of rolling out a winner as painful. What sources do describe is the end of an experiment being neglected in both directions: Uber lists failed experiments alongside 100% rollouts as cleanup triggers; Google's whole cleanup section is about ended experiments; HN commenters describe experiments that double a code path and are never removed, and a Guardian practice where expired experiment flags blocked builds (benpapillon, second-hand). https://hn.algolia.com/api/v1/items/36667469

**Honest read.** The supported version of this idea is "close out the experiment" - ship the winner, remove the loser's code, archive the flag - which merges it into pain points 1 and 2.

---

## Incidents and postmortems

| Incident | What happened | Manual check that would have caught it | Source | Status |
|---|---|---|---|---|
| Knight Capital, 1 Aug 2012 | A flag that used to trigger old "Power Peg" code (unused since 2003, never deleted) was repurposed for new code. A technician did not copy the new code to one of eight servers; no second person reviewed the deploy. The eighth server ran the old code. Loss reported as about $460M. | Never reuse a flag name; confirm the old code path is gone on every server before repurposing; second-person deploy review. | https://www.jrvarma.in/blog/Y2013/Knight-Capital.html (quotes SEC order paras 13-16) | Mechanism verified. Loss figure from InfoQ article and search snippets; an academic paper says "nearly $400 million". |
| GreenPlaces (date not given) | Deleted a flag that had been off for over a year; code fallback was true; dormant feature turned on and broke production; found by a user. | Find every read site and its fallback before deleting; remove code before the flag. | https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m | Verified. Author promotes own tool. |
| GitLab.com, 13 Apr 2022 | Flag enabled; Git operations failed intermittently for about 38 minutes; alerts lagged about 30 minutes; on-call correlated it by eye. | Watch the dashboard for 10 minutes after enabling; ramp by percentage; enabling engineer stays reachable. | https://gitlab.com/gitlab-com/gl-infra/production/-/issues/6832 | Verified. |
| GitLab delivery issue 2688 | Flag toggles broke QA tests; blamed on a flaky test; Auto-Deploy blocked for much of the Americas day. | Check recent flag toggles first when QA goes red. | https://gitlab.com/gitlab-com/gl-infra/delivery/-/issues/2688 | Verified. |
| OpenAI, 16 Mar 2023 | Flag rolled 1% to 50% to 100%; failure in a critical service not seen until fully out; all API endpoints down 7 minutes. | Health gate on dependent services between steps, with a soak period. | https://status.openai.com/incidents/ggd2rt03tpck | Verified. |
| Google Cloud, 12 Jun 2025 | Unflagged new code path plus policy data replicated globally in seconds; crash loop in every region; hours to full recovery. | Gate critical changes behind a default-off flag; propagate data in stages. | https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW | Verified. |
| Cloudflare, 5 Dec 2025 | Change pushed through global config (no gradual rollout) and a killswitch applied to an untested rule type hit a nil bug; about 25 minutes, about 28% of HTTP traffic. | Stage config and kill-switch changes like code; exercise the kill switch on that rule type first. | https://blog.cloudflare.com/5-december-2025-outage/ | Verified. |
| PostHog, 29 Sep 2025 | Flag service down 1h48m; about 78% of US flag evaluation requests returned 504. | For consumers: know your in-code fallbacks and whether they are still right. | https://posthog.com/handbook/company/post-mortems/2025-09-29-flags-is-down.md | Verified. Customer-side effect not described. |
| HN anecdote (sb8244) | Redis network saturation traced to fully launched flags still loaded per team, some with thousands of IDs. | Remove or archive flags at 100%. | https://hn.algolia.com/api/v1/items/36667469 | Single commenter. |
| HN anecdote (yojo) | Flag-service outage; clients defaulted to off. | Audit fallbacks; remove code for fully launched flags. | https://hn.algolia.com/api/v1/items/30114856 | Single commenter. |
| HN anecdote (Narciss) | New feature froze the app; the remote flag had been removed that day. | Keep the kill switch until the feature has soaked. | https://hn.algolia.com/api/v1/items/42899778 | Single commenter. |
| LinkedIn "all flags on" release | Reportedly released with every flag on, making the site unusable. | - | https://www.infoq.com/articles/feature-flags-gone-wrong/ | Second-hand, vendor-affiliated author, no primary source found. |
| LaunchDarkly, 20 Oct 2025 | Reported disruption to flag management and delivery during a cloud-region outage. | - | https://launchdarkly.com/blog/what-happened-what-we-learned-and-how-were-improving/ | Unverified, snippet only. |

Pattern across the verified incidents: three involve a flag or config change reaching everyone before anyone looked (GitLab, OpenAI, Cloudflare), three involve stale or reused flag state (Knight, GreenPlaces, sb8244), and in two the slow part was working out that a flag was the cause (both GitLab cases).

---

## Company tooling: what was automated and what stayed human

| Company | Numbers cited | Automated | Kept human | Source |
|---|---|---|---|---|
| Uber, Piranha (2020) | About 2,000 stale flags removed; weekly run; under 3 minutes per diff | Flag system lists candidates; AST refactor; diff plus tracker task assigned to the author; reminder bot | Author accepts, edits or rejects and marks "not stale" | https://www.uber.com/blog/piranha/ (verified) |
| Uber, AutoClean (Oct 2026) | Over 16,000 flags; over 1M lines | Detect, rewrite, fix CI, four automated property checks, route to owning team | Business decision to remove now; final review | https://www.uber.com/blog/ai-code-cleanup/ (verified) |
| DoorDash (2026) | 56,000+ flags; 623 repos; 1,659 stale; 1-2 hours manual each; 45 of 50 PRs approved; $4.79 and 13.8 minutes each | Reads live rollout data, processes Jira tickets, opens PRs | Engineers approve PRs | https://arxiv.org/abs/2610.31351 (abstract verified; blog 403) |
| Google (2025 paper) | None for this use case | Engine lists stale flags; LLM finds test flags, edits code and tests; build and test validation | Normal code review; hard multi-flag tests | https://arxiv.org/html/2501.06972 (verified) |
| GitHub (2021) | None | Script finds usages, edits Ruby, opens PR; CI runs all-on and all-off builds | Updating tests for the removed path | https://github.blog/engineering/infrastructure/ship-code-faster-safer-feature-flags/ (verified) |
| GitLab (current docs) | About 26-30 checklist steps per rollout; ramp 1/10/25/50/75/100 | Chat-ops commands; automatic change log, dashboard annotations; block during incidents | Every step decision, monitoring, announcements, cleanup MR | https://docs.gitlab.com/development/feature_flags/controls/ (verified) |
| Slack, Dropbox, Facebook, Chrome | - | Expiry alerts, static analyser, gatekeeper system, metadata spreadsheet respectively | - | Second-hand via https://ar5iv.labs.arxiv.org/html/1907.06157; primaries not opened |
| The Guardian, Bloomberg | Bloomberg: 10k+ flags added per month (claim) | Guardian: expired flags break builds | - | HN comments only: https://hn.algolia.com/api/v1/items/36667469 |

Common shape: every published system keeps a human approving the merge, and every one says tests and "is it really safe to remove now" are the hard residue.

---

## How the organizers' starter ideas rank against each other

1. **Stale flag removal PRs (c).** Overwhelmingly the best evidenced. Also the most already-built: three large companies have published systems and vendors ship detection. Needs a differentiator.
2. **Feature request to flagged rollout (a).** Supported, but the evidence backs the operating half (ramp, watch, record, clean up) much more than the creation half.
3. **Explain which flags a user sees (e).** Plausible; evidence I could reach is mostly indirect or vendor-sourced.
4. **PR reviewer that wraps risky code (b).** One major postmortem supports it; day-to-day complaints run the other way (too many flags).
5. **Roll out the winning variant (d).** No direct evidence of pain in that step. The supported version is closing out the whole experiment.

## Pains outside the starter list, best first

1. **Flag-aware triage: "what changed?"** (pain point 3). Two verified GitLab cases, a hand-built logging pipeline at GitLab, and only 60% of surveyed teams logging changes. Read-only agent with one approval-gated write.
2. **Rollout ramp operator with health gates** (pain point 2). Adjacent to starter idea (a) but a different product: it watches and waits, a human approves each step.
3. **Fallback and default audit, and pre-deletion safety check** (pain point 6). Mechanical, verifiable, no published tool found, one clean incident to demo against.
4. **Flag-combination test coverage on PRs** (pain point 4).
5. **Environment drift report** (pain point 5).
6. **Flag metadata lint and name-reuse guard** (pain point 7), with Knight Capital as the cautionary tale.

## Source list (all opened unless marked)

- https://martinfowler.com/articles/feature-toggles.html
- https://www.uber.com/blog/piranha/
- https://www.uber.com/blog/ai-code-cleanup/
- https://arxiv.org/abs/2610.31351
- https://arxiv.org/html/2501.06972
- https://github.blog/engineering/infrastructure/ship-code-faster-safer-feature-flags/
- https://gitlab.com/gitlab-org/gitlab/-/raw/master/.gitlab/issue_templates/Feature%20Flag%20Roll%20Out.md
- https://docs.gitlab.com/development/feature_flags/controls/
- https://gitlab.com/gitlab-com/gl-infra/production/-/issues/6832
- https://gitlab.com/gitlab-com/gl-infra/delivery/-/issues/2688
- https://status.openai.com/incidents/ggd2rt03tpck
- https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW
- https://blog.cloudflare.com/5-december-2025-outage/
- https://posthog.com/handbook/company/post-mortems/2025-09-29-flags-is-down.md
- https://www.jrvarma.in/blog/Y2013/Knight-Capital.html
- https://dev.to/pixel-wraith/the-stale-feature-flag-we-deleted-that-turned-a-feature-back-on-529m
- https://bpapillon.com/post/feature-flags-theory-vs-reality/
- https://ar5iv.labs.arxiv.org/html/1907.06157
- https://www.cs.cmu.edu/~ckaestne/featureflags/
- https://www.infoq.com/articles/feature-flags-gone-wrong/ (vendor-affiliated author)
- https://hn.algolia.com/api/v1/items/30114856 (Ask HN: Does your team use feature flags?, 2022)
- https://hn.algolia.com/api/v1/items/36667469 (Feature Flags: Theory vs. Reality, 2023)
- https://hn.algolia.com/api/v1/items/42899778 (It's OK to hardcode feature flags, 2025)
- https://www.bennadel.com/books/feature-flags/7-of-outages-and-incidents.htm (opened; nothing usable on incident practice)
- Not opened: https://www.ministryoftesting.com/articles/testing-with-feature-flags-what-we-expected-and-what-actually-happened (403); https://careersatdoordash.com/?p=16824 (403); https://link.springer.com/article/10.1007/s10664-020-09902-y (login redirect; a snippet says 75% of toggle components in studied Python projects were removed within 49 weeks); reddit.com (blocked).
