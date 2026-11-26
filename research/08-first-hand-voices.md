# 08 - First-hand voices: what practitioners say about flags and experiments (non-Reddit)

Research date: 2026-11-25. Purpose: test the five shortlisted pains in `00-shortlist.md` against accounts from people describing their own team's experience, and look for pains outside the list and for contrarian evidence.

## How to read this

- **Tags.** `[FH]` first-hand account with specifics. `[FH-thin]` first-hand but short on detail, or describes a practice without stating a pain. `[GO]` general opinion or advice. `[C-FH]` contrarian, from own experience. `[C-GO]` contrarian opinion.
- **(V) / (S).** (V) means I read the comment twice: once in a broad query, then again in a targeted second fetch that returned a close paraphrase. (S) means a single pass.
- **Quotes** are under 15 words and came back from the fetch tool's extraction of the page, which is a summarising model. Check the wording at the permalink before reusing any quote in a pitch. Paraphrases are mine, written from the tool's close paraphrase.
- **Hacker News links.** I opened every comment through the HN Algolia API (`hn.algolia.com/api/v1/search?tags=comment,story_<id>` and keyword searches). The `news.ycombinator.com/item?id=` permalinks are built from the comment IDs and were not opened themselves. Where the tool returned an ambiguous comment ID I link the thread instead and say so.
- **Not re-collected.** Anything already in `06-practitioner-pain-points.md` (HN threads 30114856, 36667469, 42899778) or cited in `02-launchdarkly-harness-split.md` is left out or marked "already in 02/06" and not counted.
- **Counting.** Counts are distinct speakers per pain, not comments. One person with four comments in a thread counts once.

## Coverage: what I could and could not reach

Reached:
- Hacker News via Algolia: 47 API calls covering 30+ threads and keyword searches, 2010 to Nov 2026. Total budget used: about 70 searches and fetches.
- dev.to: three posts opened. One Substack post (a product leader's first-hand A/B anecdotes). One arXiv abstract (eBay).

Blocked or empty (nothing below comes from these):
- **Stack Exchange.** `api.stackexchange.com` and `softwareengineering.stackexchange.com` both refused the fetch tool; the search tool rejects `stackoverflow.com` and returned nothing for the other Stack Exchange sites.
- **Lobsters.** Search page returned an Anubis bot-check page.
- **Lemmy (programming.dev).** API returned HTTP 403.
- **Medium.** Three practitioner posts returned HTTP 403 (listed under "Leads not opened").
- **DoorDash engineering blog.** HTTP 403 again.
- **Podcast and conference transcripts.** One search returned only blog posts and vendor guides. No transcript found.
- **GitHub Discussions.** Not attempted; earlier notes already mined GitHub issues.

Consequence: this is overwhelmingly a Hacker News sample. It skews to engineers and SREs. PM, analyst, QA and support voices are thin, and I found no first-hand support-agent account at all.

---

## Pain 1 - Experiments that are broken or unhealthy and nobody notices

**Read: real, and the best-evidenced of the five in first-hand terms, but it lives at companies with an experimentation platform and many teams running tests. Small teams mostly say they lack the traffic and do not feel it.**

### First-hand accounts

1. `[FH]` **withinboredom**, 2023-06-16/17, built an internal A/B platform with a team of 3 to 5, "hundreds of millions" of participants (V). Four separate incidents from the same person:
   - While removing old code the team found a couple of experiments that had been running for nearly half a decade; reanalysis showed no difference between variants. "we found a couple of experiments that had been running" https://news.ycombinator.com/item?id=36358044
   - UI experiments had two activation points (assignment, then component visible). The most common mistake by a wide margin was engineers forgetting to fire the second one for control. It was usually caught within hours by an alert on a skewed split. "people forgetting to fire the secondary for the control." https://news.ycombinator.com/item?id=36361614
   - In an older framework the client decided eligibility while the API assigned variants, so the UI showed one thing while the framework recorded another. Geofenced experiments leaked when users left the region. https://news.ycombinator.com/item?id=36357818
   - A sister team reviewed implementations and results on request. Most of the surprising results they reviewed turned out to be implemented incorrectly and had to be redone. Other companies he worked at had no such team and "blindly trusted the results without hunting for biases". https://news.ycombinator.com/item?id=36355992
2. `[FH]` **rockostrich**, 2023-06-16, team migrating off an internal flag tool (V). The tool made no distinction between flags and experiments, flags could change mid-session, and experiments stayed "running" for months and in some cases years. They are building a "golden path" for experiments. "no distinction between feature flags and experiments" https://news.ycombinator.com/item?id=36356738
3. `[FH]` **bonniemuffin**, 2023-06-16, data scientist at a "blue chip company" whose team owns experimentation (V). Engineers and PMs run most experiments on DS-built tooling; the DS team reviews under 10% of them. "We probably only look at <10% of experiments" https://news.ycombinator.com/item?id=36361806
4. `[FH]` **dbroockman**, 2023-06-16 (V). Every self-built A/B framework he has seen failed an A/A test. Causes: over-complicated randomisation, and load-time differences between arms. "it fails an AA test" https://news.ycombinator.com/item?id=36356884
5. `[FH]` **xp84**, 2023-06-16, worked for self-described data-driven business leaders (V). They required A/B tests for every change, accepted insignificant results that fit their agenda, and otherwise kept the test running until it flipped. "they would run the test longer until it happend to flop the other way" https://news.ycombinator.com/item?id=36356562
6. `[FH]` **ravenstine**, 2023-06-16, former employer with a large content site (V). A homepage redesign was A/B tested for a short time; an analyst reported higher "engagement" with no explanation; his objections were dismissed; later focus groups were lukewarm to negative. "anything that made a number increase made it into the final design." https://news.ycombinator.com/item?id=36358832
7. `[FH]` **Aakash Gupta**, product leader ("15 years as a VP of Product"), newsletter post 2024-08-09 (S). Four incidents from his own companies:
   - thredUP: a caching issue skewed a 50/50 split to about 70/30 and the team only realised after the test had run for months. "a caching issue had skewed our 50/50 split to 70/30"
   - A team launched a major feature on an early 20% lift seen by peeking; the long-term effect was a 5% drop and the launch was rolled back.
   - A "successful" test where 3 of 20 metrics moved; later recognised as about what chance gives.
   - An associate PM lowered the confidence threshold to 90% to get a win; nearly shipped before it was caught.
   https://www.news.aakashg.com/p/become-an-ab-testing-expert-advanced (paywalled beyond the first sections)
8. `[FH]` **gojkoa**, 2026-08-30, two-person team, 1 to 2 million monthly active users (V). Assignment by CloudFront cookie, logging to CloudWatch/Timestream, manual queries, no automated decisions. Tests take about a week and cannot run in parallel. They tried A/A tests and holdouts and dropped them because they blocked other experiments. They have rolled changes back "more than a few times" after follow-up monitoring. https://news.ycombinator.com/item?id=49499015
9. `[FH]` **Jasber**, 2013-01-03, client site, JavaScript A/B tool (V). An A/A test of the same page gave results that differed by a wide margin; he stopped trusting the tool's data. "they were off by a wide margin." https://news.ycombinator.com/item?id=5004206
10. `[FH]` **slotrans**, 2022-07-13, first employer (V). Colleagues doubted reported results, so the company ran an A/A test: the metric swung widely for days and settled to equal after about two weeks. "It takes 2 weeks." https://news.ycombinator.com/item?id=32090269
11. `[FH]` **efficax**, 2026-11-06, built an in-house flag system for a service with millions of daily users (V). They picked the wrong bucketing hash and found out from stair-step patterns in bucket sizes. "We did choose the wrong hash for bucketing in the beginning" https://news.ycombinator.com/item?id=50396633
12. `[FH]` **paulddraper**, 2016-01-10, developer (V). Pushed to report an uncertainty range instead of one number; executives resisted because two numbers are harder to remember, and business staff judged significance by "experience and gut feel". https://news.ycombinator.com/item?id=10874001
13. `[FH]` **anarchitect**, 2016-01-10 (V). Team runs tests over whole one-week business cycles with sample size set up front, uses Optimizely for direction only, and takes final numbers from Google Analytics or their own database. https://news.ycombinator.com/item?id=10874919
14. `[FH]` **wmichelin**, 2026-11-06, company with a dedicated experimentation-platform team (V). Readouts comparing control and variant across core metrics are generated automatically every hour and every day; the platform exposes an MCP server that agents use for analysis. "automatically generated readouts that run hourly and daily" https://news.ycombinator.com/item?id=50392388
15. `[FH-thin]` **scuba_man_spiff**, 2016-01-10 (S). Has seen setup errors in A/B tools such as automated Akamai traffic all landing in the default control. https://news.ycombinator.com/item?id=10873705
16. `[FH-thin]` **RyJones**, 2014-02-23, Microsoft ExP (S). The team always ran an A/A test before experiments and an A/A/B test to confirm the experiment itself was working. https://news.ycombinator.com/item?id=7288312
17. `[FH-thin]` **eBay experimentation team** (Nie, Zhang, Xu, Yuan), arXiv, Aug 2022 (S, abstract only). The platform runs hundreds of tests a day; they built automated randomisation validation and sequential sample-ratio-mismatch detection, with an explicit goal of fewer false alarms to experimenters. The abstract gives no frequency or cost numbers. https://arxiv.org/abs/2208.07766

Positive counterpart (experiments catching bugs), not counted above: **tbranyen**, 2022-07-12 (V), says A/B tests have repeatedly surfaced real production bugs too small for review or testing to catch https://news.ycombinator.com/item?id=32070729 ; **cle**, 2016-01-09 (V), says the same https://news.ycombinator.com/item?id=10873174

### General opinions

1. `[GO]` **Palmik**, 2025-06-22 (V): at FAANG-scale companies launch criteria are often undefined until the launch meeting and decided on a stakeholder's whim. Presented as industry observation, not explicitly his own team. https://news.ycombinator.com/item?id=44344749
2. `[GO]` **bobbruno**, 2025-06-22, former data scientist (V): inconclusive results get reframed to justify more redesigns because of pressure to show work. https://news.ycombinator.com/item?id=44346157
3. `[GO]` **syntacticsalt**, 2025-06-22 (V): in industry, too-small samples are a common failure and produce "flaky tests" that developers hate. https://news.ycombinator.com/item?id=44344451
4. `[GO]` **jaggederest**, 2022-07-12, consultant (V): tells clients always to run A/A tests; a significant A/A result means the pipeline is broken. https://news.ycombinator.com/item?id=32070424
5. `[GO]` **travisjungroth**, 2023-06-28, Netflix experimentation platform engineer (S): most of the time teams bend the test to fit what they wanted. https://news.ycombinator.com/item?id=36506556
6. `[GO]` **cantSpellSober**, 2023-06-16 (V, marginal): at enterprise scale too many teams test at once to track overlaps in a spreadsheet. "too many teams testing too much" https://news.ycombinator.com/item?id=36358305
7. `[GO]` **horticulturist**, 2026-11-06 (S): results go to a data science team that decides, which is a heavy process for a simple test. https://news.ycombinator.com/item?id=50392230
8. `[GO]` **throwaway202351**, 2023-06-16 (S): business stakeholders slice results until they find a win; tools need to block that. https://news.ycombinator.com/item?id=36359474
9. `[GO]` **mlthoughts2018**, 2018-05-25 (S): describes the PM who stops the test as soon as it looks significant; says "nobody cares" about the peeking objection. https://news.ycombinator.com/item?id=17154473
10. `[GO]` **dairgram**, 2015-01-22 (S): has seen statistically significant differences in A/A tests. https://news.ycombinator.com/item?id=8931558
11. `[GO]` **pmiller2**, 2014-09-29 (S): showing live results invites stopping at "significance". https://news.ycombinator.com/item?id=8385795
12. `[GO]` **londons_explore**, 2023-06-16 (S, a wish): wants a framework that shifts traffic to winners and retires dead variants by itself. Thread: https://news.ycombinator.com/item?id=36354280

### Who feels it and when

Platform engineers and data scientists at companies with many teams experimenting at once (accounts 1 to 3, 14, 17); PMs and product leaders who own the decision (7); engineers who watch a result being bent (5, 6). The "nobody looks" part is a scale effect: bonniemuffin's team sees under 10% of experiments, and withinboredom's five-year experiments were only found during unrelated code removal. At two-person scale (8) everything is hand-run and the health checks are the first thing dropped.

---

## Pain 2 - Flag configuration drifting between environments, promoting by hand

**Read: weakly supported. In eight HN searches aimed at this pain (four returned nothing, because the API requires every query word to match) I found no one describing a release-time chore of comparing flags across environments or promoting them by hand. What exists is three accounts of flag state differing and biting someone, and a larger group complaining about the opposite design: flags kept in git, where promotion is slow.**

### First-hand accounts, directly about flag state differing between environments

1. `[FH]` **Andys**, 2024-12-31 (V). Put a `require` inside a feature flag and got surprise failures tied to staging and test environments; now keeps the `require` outside the flag and wraps the smallest possible part. The returned quote is cut off, so check the exact mechanism. "surprise failures when your staging and test environments" https://news.ycombinator.com/item?id=42560881
2. `[FH]` **superuser2**, 2016-08-09, large mostly on-metal distributed system (S, seen in two separate queries). Faithful staging copies do not exist, so integration testing means flipping a flag in production, sometimes for test accounts only, and watching logs and metrics; some layers (service comms, Puppet, router config) do not respect per-account flags. "flipping a feature flag and watching the logs/metrics" https://news.ycombinator.com/item?id=12256510
3. `[FH]` **MaulingMonkey**, 2026-08-09, game development (S; comment ID returned as 49227985, unconfirmed). A flag that was disabled in a local build hid a memory-corruption bug and cost hours of repro work. Thread: https://news.ycombinator.com/item?id=49160383

### First-hand accounts, adjacent (promotion friction, config sprawl, per-environment practice)

4. `[FH]` **nijave**, 2026-05-27, small company (V). Git-based flag changes take 10 to 90+ minutes to go live through CI; customer attributes in the repo risk leaking data; business users cannot self-serve. "Usually at least 10 minutes but sometimes 30, 60, 90+ minutes" https://news.ycombinator.com/item?id=48292757
5. `[FH]` **doublet00th**, 2025-12-30, previous startup (Pangea) (V). Flags lived in a YAML file in the monorepo; a change needed a merge request and a CI run; people got angry at the delay and flags moved to a separate service that became a "special snowflake" few understood. "pretty quickly people got mad at the time it took" https://news.ycombinator.com/item?id=46438158
6. `[FH]` **raviojha**, Ask HN, 2017-02-21 (S). Flags are constants in the repo; slow CI delays production changes; they sometimes need an instant toggle. "we can't afford to have any delay" https://news.ycombinator.com/item?id=13694538
7. `[FH]` **paulryanrogers**, 2026-08-09 (V). Worked somewhere with a settings table of about 5,000 non-default records across hundreds of possible settings, and flag records that could overwrite each other. "Worked at a place with a literal settings table of 5K" https://news.ycombinator.com/item?id=49228381
8. `[FH-thin]` **CSMastermind**, 2022-12-22 (S). Features are flipped first in staging, Product and QA do a full pass, then the production release is a flag flip with no deploy. A practice, stated without complaint. https://news.ycombinator.com/item?id=34097012
9. `[FH-thin]` **solatic**, 2024-10-21 (V). QA works in a production tenant where the flag is on only for the QA tenant, so QA's view differs from every customer's. https://news.ycombinator.com/item?id=41906307
10. `[FH-thin]` **verdverm**, 2023-01-18 (S). Keeps a JSON file per branch for CI config and flags; notes that someone flipping a flag mid-build breaks multi-step checks. https://news.ycombinator.com/item?id=34425273
11. `[FH-thin]` **pondidum**, 2023-01-18 (S). Reads flags once at the start of a build and exports them as environment variables so a mid-build flip cannot change behaviour. https://news.ycombinator.com/item?id=34433623

### General opinions

1. `[GO]` **RandomBK**, 2022-04-04 (V): critical config belongs in version control; bootstrapping staging databases with the values the app needs is "a constant challenge". Experience implied, not described. https://news.ycombinator.com/item?id=30902723
2. `[GO]` **_y5hn**, 2020-08-09 (S): without synchronisation, environments stop reflecting production. https://news.ycombinator.com/item?id=24098485
3. `[GO]` **matsemann**, 2026-11-06 (S): flag values vary by environment, market, cohort and custom rule. https://news.ycombinator.com/item?id=50393065
4. `[GO]` **Xirdus**, 2026-09-02 (S): hardcoded flags stop you running one build with two flag sets side by side. https://news.ycombinator.com/item?id=49535042
5. `[GO]` **odyssey7**, 2026-09-02 (S): if a production flag change needs a PR merge and release approval, it is effectively hardcoded. https://news.ycombinator.com/item?id=49535698
6. `[GO]` **kyle-ssg**, 2020-09-03 (S): DIY systems often end as static config that needs a rebuild; per-environment off switches without a deploy are a real need. https://news.ycombinator.com/item?id=24363579

### Who feels it and when

Engineers and QA. The direct accounts involve build-time or locally set flags, or organisations too large to have a faithful staging copy. Nobody in this sample ties the pain to company size.

---

## Pain 3 - Removing stale flags safely

**Read: real and widely felt, confirming 06. The new information is about the two hard sub-parts: knowing a flag is unused, and getting anyone to do it. Several teams have already built a reminder bot or tracker, and several experienced people say it is only an annoyance.**

### First-hand accounts

1. `[FH]` **ZephyrBlu**, 2026-05-27, ex-Shopify (V). Flags were often left in code for months, so Shopify mandated a 2 to 4 week lifetime with exceptions. The mandate was painful for his team, which had many operational flags needing exemptions. Only operational kill switches (for example, disabling Apple Pay) justified long life. "When they rolled out the mandate it was very annoying for my team" https://news.ycombinator.com/item?id=48292123 and https://news.ycombinator.com/item?id=48292539
2. `[FH]` **mkr-plse**, 2020-06-15, Uber (Piranha) (V). Removed more than 2,500 flags with manual code review and CI as the only safety net; tests would have caught one problem. A flag is marked stale after prolonged inactivity, a diff is generated, the owner decides. Adds detail to the Uber material in 06. "In our experience of deleting more than 2.5K flags" https://news.ycombinator.com/item?id=23526839
3. `[FH]` **pondidum**, 2020-09-22 (V). Builds monitoring on top of whatever flag system is in use: if a flag has not changed state or been queried for a set period, an issue is filed against the relevant repositories, with per-team thresholds and exclusions for long-lived flags. Wanted automatic removal PRs but judged them not worth the effort at the time. "an issue is filed against the relevant repositories" https://news.ycombinator.com/item?id=24551653
4. `[FH]` **viraptor**, 2024-12-01 (V). Every flag has a delete-by date; if it is still in code afterwards the owning team gets a daily Slack reminder; sometimes the right action is to extend the date. "it's a loud reminder to do some action" https://news.ycombinator.com/item?id=42290006
5. `[FH]` **collinc777**, Ask HN, 2024-12-01, startup (S). Relies on flags more and more; cleanup is a growing burden; wants automation, not process, such as a PR per flag that removes it and the old path. "What's hard is actually remembering to cleanup the code." https://news.ycombinator.com/item?id=42289569
6. `[FH]` **kcorbitt**, 2017-10-01, Google (V). Every significant feature was behind a flag; cleanup often was not done properly; velocity suffered. He would avoid flags at small and mid-sized companies. "it significantly impacted developer velocity" https://news.ycombinator.com/item?id=15380221
7. `[FH]` **paxys**, 2020-12-19 (V). His team found a bug caused by a flag left at a tiny rollout percentage; the person who set it had left the company and it stayed that way for two years. "someone set a feature flag to a tiny rollout" https://news.ycombinator.com/item?id=25473687
8. `[FH]` **gsdatta**, 2026-07-09 (V). Organisation ran an initiative on flag cleanups and full rollouts and tracked it every week in an operational review; credits the tracking for it working. "we tracked religiously during our weekly OpEx review" https://news.ycombinator.com/item?id=48852514
9. `[FH]` **tedk-42**, 2026-05-30 (V). Company uses flags for layout A/B tests; flags are not cleaned up, keep being evaluated, and the vendor bill grows. "not cleaned up leaving billing to grow exponentially" https://news.ycombinator.com/item?id=48341667
10. `[FH]` **wingerlang**, 2023-09-06, large company, about a dozen app teams (V). Everything was behind flags, each variation had unit and UI tests, and a Grafana view listed old experiments awaiting removal. Knows of no incidents from it. https://news.ycombinator.com/item?id=37401460
11. `[FH]` **zellyn**, 2023-09-22/25, Block/Square, team owning the internal flag system (V for 37639757 and 37613456; S for 37613236). Mobile clients and proxies that do not send an explicit flag list get every flag, so usage metrics show everything as used and nothing can be retired. Flag names built programmatically make references nearly impossible to find. "keep serving all those flags for all eternity" https://news.ycombinator.com/item?id=37639757 and https://news.ycombinator.com/item?id=37613236
12. `[FH]` **paledot**, 2023-09-12, former employer with about 13,000 flags (V). An outage was resolved by flipping a coarse flag that had been accidentally left in production for months. "that was accidentally left in production months after deployment" https://news.ycombinator.com/item?id=37480456
13. `[FH-thin]` **jjice**, 2026-09-02 (V). Always creates the removal ticket when the flag is added; nested if/else flags became a headache. https://news.ycombinator.com/item?id=49537423
14. `[FH-thin]` **navinsylvester**, 2019-01-08 (V). The feature ticket stays open until the flag and old schema are removed. https://news.ycombinator.com/item?id=18852057
15. `[FH-thin]` **hinkley**, 2023-09-22 (V). Demos happen long before the flag is removed, so removal has no audience; wants a per-flag age summary. https://news.ycombinator.com/item?id=37617260
16. `[FH-thin]` **bluesign**, 2020-06-15 (S). Wraps each flag in a helper, retires it by hardcoding the return, and a CI step removes assets tied to stale flags. https://news.ycombinator.com/item?id=23529521
17. `[FH-thin]` **darkxanthos**, 2011-09-23, Cheezburger Network (S). Checks whether the flag is enabled in production and deletes it once it has been there a while. https://news.ycombinator.com/item?id=3028851
18. `[FH-thin]` **stopping**, 2026-08-09 (S; IDs returned as 49232506 and 49228831, unconfirmed). Former organisation required a flag on every change including refactors. Thread: https://news.ycombinator.com/item?id=49160383
19. `[FH-thin]` **Scott Mallinson**, senior software engineer, dev.to, date shown as Jun 11 with no year (S). A quiet week of two PRs, both removing flags that had outlived their purpose. No numbers, process or breakage. https://dev.to/scottmallinson/the-quiet-work-of-removing-feature-flags-293j

Already in earlier notes, seen again and not counted: **yojo** (24550442, 24551232: adds that the organisation had about 500 developers, the outage happened twice and took about four hours to fix); **scrubs** (39341544: removal of old code paths "lagged"); **hinkley** 50398680; **jhoward321** 50400448; **classictraffic** 49227875.

### General opinions

1. `[GO]` **rubicon33**, 2023-09-22 (S): flags are never removed in practice. Thread: https://news.ycombinator.com/item?id=37611136
2. `[GO]` **konfusinomicon**, 2026-11-06 (S): values keep piling up and get forgotten. https://news.ycombinator.com/item?id=50393501
3. `[GO]` **aussieguy1234**, 2026-11-08 (S): personal rule that a flag outliving a set time becomes a regular setting. https://news.ycombinator.com/item?id=50410817
4. `[GO]` **tantalor**, 2023-09-23 (S): an automatic removal PR will be rejected at once if the flag is still used, and if cleanup waits for "unused" the expiry date means nothing. https://news.ycombinator.com/item?id=37628090
5. `[GO]` **strken**, 2023-09-22 (S): flags should need an expiry date and notify when overdue. https://news.ycombinator.com/item?id=37618287
6. `[GO]` **lpribis**, 2026-09-02 (S): removing a flag means removing every reference, including inside combined boolean expressions. https://news.ycombinator.com/item?id=49541871
7. `[GO]` **chasd00**, 2026-09-02 (S): combined flag expressions break silently on removal if the language treats a missing flag as false. https://news.ycombinator.com/item?id=49538144
8. `[GO]` **ojkelly**, 2024-07-29 (S): budget the number of in-flight flags like an error budget. https://news.ycombinator.com/item?id=41100828
9. `[GO]` **0x0**, 2016-05-17 (S): an old cleanup branch misses flag checks added to main later. https://news.ycombinator.com/item?id=11718142
10. `[GO]` **patrick451**, 2023-09-23 (S): leftover branches make codebases nearly impossible to understand. https://news.ycombinator.com/item?id=37623882
11. `[GO]` **otterley**, 2026-08-09 (S): "Everyone intends to collect the garbage. Few actually do." Thread: https://news.ycombinator.com/item?id=49160383
12. `[GO]` **jdwyah**, 2026-11-10, founder of a flag/config startup, so vendor-adjacent (S): wants stale detection, a "ready for cleanup" marker so an agent opens the PR, and a way to convert a flag into permanent config. https://news.ycombinator.com/item?id=50442214
13. `[GO]` **chaotic_neutral_dev**, dev.to comment, Jul 2 (S): the dead conditional stays because removing it is nobody's job. Promotes own library. Same dev.to URL as account 19.

### Who feels it and when

Engineers, at every size, but it turns from annoyance into an organisational programme at large scale: Shopify issued a mandate, Uber built Piranha, one organisation ran a tracked initiative (8). One startup asker (5) says it is a growing burden. The person who feels the "is it really dead?" part most sharply is the platform team that owns the flag service (11).

---

## Pain 4 - During an incident: was it a flag, and using a flag as the kill switch

**Read: real. One strong account matches the "was it a flag?" half exactly. The kill-switch half has three accounts of the switch being hard to use when needed, which the shortlist did not anticipate.**

### First-hand accounts

1. `[FH]` **ZephyrBlu**, 2026-05-27, ex-Shopify (V). One team flipping a flag often broke other teams, who then struggled to find the cause, because unlike a deploy there was no obvious place to look. Says he experienced this several times and that flipping flags in production was a major incident source. "Usually you can check for recent deploys" https://news.ycombinator.com/item?id=48292231 and https://news.ycombinator.com/item?id=48292123
2. `[FH]` **Mouse47**, 2024-07-29 (V). In the middle of an incident he could not work out how to configure one of the team's kill-switch flags because the vendor had changed the UI. "I was in the middle of an incident" https://news.ycombinator.com/item?id=41100872
3. `[FH]` **simonw**, 2023-08-09, worked on a very high-scale flag system (MySQL plus local memcached) (V). Flag values were cached for at least a minute, so during an outage you changed a flag and waited a minute or more to learn whether it helped. "They were being cached for at least a minute" https://news.ycombinator.com/item?id=37066138
4. `[FH]` **caspar**, 2019-02-28, engineering manager at a roughly 2,000-developer SOX-compliant company (V). About 95% of production issues are diagnosed from Datadog and Splunk; the fix is an automated rollback, turning off a flag, a redeploy, or (under 5% of the time) rolling forward. "turn off a feature flag to disable code" https://news.ycombinator.com/item?id=19272610
5. `[FH]` **paledot**, 2023-09-12/14 (V). An outage was fixed by a flag that existed by accident; the employer later "implemented kill switches on purpose instead of by accident". https://news.ycombinator.com/item?id=37480456 and https://news.ycombinator.com/item?id=37508978
6. `[FH]` **hasyimibhar**, 2026-09-02, large company (V). A team gated paid features on the flag service; the service went down and paying users lost access. "Users temporarily got locked out of the features they paid for." https://news.ycombinator.com/item?id=49538271
7. `[FH]` **somesaba**, Ask HN, 2022-10-30 (S). When production breaks the first move is to find and revert what changed, but changes come from deploys, experiments, flags, config and one-off scripts; asks how others track them all. The thread got three replies, one of which was "git and pen and paper". "find and revert what changed" https://news.ycombinator.com/item?id=33390613
8. `[FH-thin]` **skeeter2020**, 2026-11-06 (V). Has lived through a flag system causing a system-wide outage; customers do not care that it was the vendor. https://news.ycombinator.com/item?id=50391781
9. `[FH-thin]` **hinkley**, 2023-09-22 (V). Before settings moved into version control the audit trail was tribal knowledge for years. https://news.ycombinator.com/item?id=37617315
10. `[FH-thin]` **conradludgate**, 2026-08-09, Postgres proxy (S; ID returned as 49228936, unconfirmed). Connections are stateful and old pods linger five days, so deploy-plus-rollback leaves three times the pods; they use a flag as the off switch instead. Thread: https://news.ycombinator.com/item?id=49160383
11. `[FH-thin]` **digging**, 2023-06-07 (S). Ran Unleash in production for years; a couple of times a critical error left a flag untouchable. https://news.ycombinator.com/item?id=36229729
12. `[FH-thin]` **rswskg**, 2024-09-06 (S). Used a git-backed config app; when GitHub went down, everything stopped. https://news.ycombinator.com/item?id=41464483
13. `[FH-thin]` **baq**, 2023-09-22 (S). Their config system has a break-glass button that resets to a known-good failsafe default, and scheduled rollouts with a reviewer. https://news.ycombinator.com/item?id=37614435
14. `[FH-thin]` **LinuxBender**, 2022-10-30 (S). Previous employer had change managers who risk-ranked and approved every change ticket; says it cut unplanned outages considerably. About change tracking generally, not flags. https://news.ycombinator.com/item?id=33394505
15. `[FH-thin]` **drews64**, 2022-10-30 (S). Tracks production changes with "git and pen and paper". https://news.ycombinator.com/item?id=33391816

Already in earlier notes, not counted: **scott_w** 49543137 (vendor incident reverted flags to defaults); **yojo** (flag-service outage, defaults off).

### General opinions

1. `[GO]` **m11a**, 2024-09-06 (S): git-backed flags mean state only changes on a release, which makes incident debugging much easier; database-backed flags are one more source of production change. https://news.ycombinator.com/item?id=41461575
2. `[GO]` **GeorgeMac**, 2023-10-10, Flipt founder, so vendor (S): asks a DIY user whether they built audit logging to correlate error-rate changes with flag toggles. https://news.ycombinator.com/item?id=37831551
3. `[GO]` **jdwyah**, 2026-09-02, vendor-adjacent, ex-HubSpot (S): engineers get confused about whether a flag is on and why. https://news.ycombinator.com/item?id=49539224
4. `[GO]` **NBJack**, 2023-09-23, architect (S): runtime config raises ownership, approval and audit questions; has seen well-meant changes fail. https://news.ycombinator.com/item?id=37620508
5. `[GO]` **ec109685**, 2026-05-27 (S): flag changes themselves need a canary so a bad one is not an instant severe incident. https://news.ycombinator.com/item?id=48288602
6. `[GO]` **jeremyjh**, 2026-05-27 (S): teams skip most flag combinations and find the bad one in production. https://news.ycombinator.com/item?id=48292217
7. `[GO]` **wdb**, 2021-11-11 (S): wishes more was written about ops and kill-switch flags. https://news.ycombinator.com/item?id=29194632
8. `[GO]` **telotortium**, 2019-07-11, SRE at Google (S): the most interesting outages are emergent interactions that a rollback does not fix. https://news.ycombinator.com/item?id=20415149
9. `[GO]` **baq**, 2026-05-27 (S): flags triggering incidents is acceptable because turning one off beats a rollback. https://news.ycombinator.com/item?id=48292171
10. `[GO]` **the_fury** and **esafak**, 2026 (S): always build a safe default for when the lookup fails. https://news.ycombinator.com/item?id=50393368

### Who feels it and when

On-call engineers and SREs. The "was it a flag?" problem appears where many teams share one production system and one team's flip lands on another (Shopify). The kill-switch-readiness problem (2, 3, 11) can hit any size.

---

## Pain 5 - Babysitting a gradual rollout

**Read: plausibly real but thinly voiced. Two accounts describe the watching and recording directly. More accounts describe rollouts that stall or are paced by people, not metrics. Several SREs say the answer already exists and is a canary deploy.**

### First-hand accounts

1. `[FH]` **serial_dev**, 2024-08-07, mobile developer on payments at a large European e-commerce company (S, seen consistently in two queries). Shipped Google Pay and Apple Pay behind a flag after sandbox testing, bought small items with developers' own cards, opened to a percentage of users, checked analytics and error logs often, raised the percentage after real payments succeeded, and fixed undocumented error codes along the way. Stabilising took a couple of weeks. "Check analytics and error logs frequently." https://news.ycombinator.com/item?id=41182306
2. `[FH]` **shipit**, Ask HN, 2024-04-30, DevOps team releasing mobile apps (S). After publishing to the app stores they turn on traffic and flags and monitor crashes and endpoints. Operators juggle Rollbar, Crashlytics and CI/CD tabs and keep spreadsheets to record what they did. They want a read-only ops view and switches to increase or halt a rollout. One reply only, so little corroboration, and the asker may be scoping a tool. "a set of spreadsheets to record actions" https://news.ycombinator.com/item?id=40215108
3. `[FH]` **deathanatos**, 2026-08-09/10, SRE (V). Has watched staged rollouts get bogged down by approval steps and developer pushback; at one job rollout time was dominated by slow startup that nobody would fund fixing. "I have seen each of those steps then get bogged down" https://news.ycombinator.com/item?id=49229449 and https://news.ycombinator.com/item?id=49247401
4. `[FH]` **paxys**, 2020-12-19 (V). A rollout parked at a tiny percentage for two years after its owner left (same account as pain 3, item 7). https://news.ycombinator.com/item?id=25473687
5. `[FH]` **ozim**, 2026-09-02, B2B product with large customers (V). A feature cannot go to everyone until large customers have been notified and onboarded on their own timelines; staff take the angry calls when that goes wrong. "we have actual people taking angry calls and angry e-mails" https://news.ycombinator.com/item?id=49541143
6. `[FH-thin]` **nijave**, 2026-05-27, small company (V). Big features go first to low-risk customers, picked by age, value and features used. https://news.ycombinator.com/item?id=48292707
7. `[FH-thin]` **solatic**, 2024-10-21 (V). Documentation is held back until a feature reaches 100% and then published by hand, so docs lag flagged features. https://news.ycombinator.com/item?id=41906307
8. `[FH-thin]` **joshstrange**, 2023-10-10 (S). Salt pushes a config file to chosen boxes as a canary before going global. https://news.ycombinator.com/item?id=37831574
9. `[FH-thin]` **mapmap**, 2023-10-10 (S). When unsure about a feature, used the App Store's phased release tools. https://news.ycombinator.com/item?id=37833997
10. `[FH-thin]` **dpflan**, 2024-07-29, Rails shop (S). Central flags let them manage one cross-team rollout across several services. https://news.ycombinator.com/item?id=41100861
11. `[FH-thin]` **ayoubElk**, 2024-02-11 (S). Used LaunchDarkly migration flags to move analytics queries from MongoDB to ClickHouse in controlled steps. https://news.ycombinator.com/item?id=39334327
12. `[FH-thin]` **bobthepanda**, 2020-06-21 (S). A tiny set of users drives a disproportionate share of volume, so a percentage step can miss them. https://news.ycombinator.com/item?id=23594582
13. `[FH-thin]` **primitivesuave**, 2016-12-21 (S). A custom rollout dashboard at a previous large employer had no percentage rollout or targeting and still saved many hours. https://news.ycombinator.com/item?id=13231391
14. `[FH-thin]` **zellyn**, 2023-09-22 (V). Lists "rollouts that never hit 100%" among the reasons flags live forever. https://news.ycombinator.com/item?id=37613456

### General opinions

1. `[GO]` **baq**, 2023-09-22 (S): the usual PM pattern is to run on 5% of traffic for two weeks and then decide. https://news.ycombinator.com/item?id=37617705
2. `[GO]` **hobofan**, 2026-11-06 (S): rollouts driven from analytics tools hard-wire attributes in code, so every rollout "requires a engineer in the hot path". https://news.ycombinator.com/item?id=50393782
3. `[GO]` **fragmede**, 2026-05-27 (S, a wish): predefined ramp cadences, auto-disable on errors, hooks into the observability stack. https://news.ycombinator.com/item?id=48290612
4. `[GO]` **tantalor**, 2023-06-07 (S): never schedule a flag flip; a human must flip it and be on call to roll back. https://news.ycombinator.com/item?id=36226970
5. `[GO]` **Phlebsy**, 2024-08-13 (S): do releases early in the week so someone can watch them. https://news.ycombinator.com/item?id=41230787
6. `[GO]` **JoshuaDavid**, 2020-06-15 (S): a 95% rollout can hide a marketplace-wide problem you would only see at 100%. https://news.ycombinator.com/item?id=23533733
7. `[GO]` **stevekemp**, 2024-07-29 (V, hypothetical): marketing wants phased country rollouts on its own schedule, so mobile teams keep rebuilding this tooling. https://news.ycombinator.com/item?id=41101794
8. `[GO]` **daxfohl**, 2026-01-12 (S, speculative): once AI writes the code, the flag rollout becomes the long pole. https://news.ycombinator.com/item?id=46584964
9. `[GO]` **erik_seaberg**, 2023-09-22 (S): a canary gives a coarse 1/n treatment group; percentage flags are needed for finer steps. https://news.ycombinator.com/item?id=37616858
10. `[GO]` **hamandcheese**, 2023-09-22 (S): without a per-flag salt the same users always get every rollout first. https://news.ycombinator.com/item?id=37615319

### Who feels it and when

The engineer who owns the feature (1), release operators on mobile (2), SREs (3), and in B2B the account-facing staff (5). Mobile is over-represented, probably because store review removes the fast-rollback option.

---

## Other pains found (not in the five)

Each has at least two independent first-hand accounts unless marked.

### A. Flags turning into permanent config, entitlements and data stores
- `[FH]` **hasyimibhar**, 2026-09-02 (V): at one large company, three teams misused the flag service three ways: product gating (outage locked out paying users), dynamic pricing evaluated against every user on per-MAU billing (six-figure annual bill), and a flag used as a JSON store (a bad schema broke things). https://news.ycombinator.com/item?id=49538271
- `[FH]` **scott_w**, 2026-09-02, large engineering department (S): argued repeatedly against collapsing experiments, permission checks, plan gating, rollouts and config into one `hasFeatureFlag` call. https://news.ycombinator.com/item?id=49536328
- `[FH]` **mabbo**, 2023-09-22 (S; comment ID unconfirmed): introduced file-backed flags as a stopgap, a colleague built permanent per-entity config on them, and his objection in review was overruled. Thread: https://news.ycombinator.com/item?id=37611136
- `[FH]` **zellyn**, 2023-09-22, Block/Square (V): "I have almost completely given up" on keeping flags pure; people use them for preview groups, tax regimes and rollouts that never finish. https://news.ycombinator.com/item?id=37613456
- `[FH]` **bfivyvysj**, 2026-05-27, about 50 enterprise customers (S): half the customers are contractually on year-old UIs, so flags track contract versions. https://news.ycombinator.com/item?id=48290448
- `[GO]` **xnorswap**, 2023-08-14 (S): flags get used to configure different environments for different customers, which slows bug reproduction. https://news.ycombinator.com/item?id=37119909
- Wish: jdwyah wants a "convert this flag into config" action (pain 3, GO 12).

### B. Not being able to tell whether, or where, a flag is still used
- `[FH]` **zellyn** on mobile clients and proxies inflating usage, and on programmatically built flag names (pain 3, account 11).
- `[GO]` **dgorton**, **athenot**, **grork**, 2023-09-22 (S): keep the full flag string literal in code so one search finds every use. Thread: https://news.ycombinator.com/item?id=37611136
- Already in 02: matsemann 50400096.

### C. Experiment implementation review and collision tracking
- `[FH]` **withinboredom**: a review team found most surprising results were implementation errors (pain 1, account 1).
- `[FH]` **bluesign**, 2020-06-15 (S): conflicting flags, such as two setting the same UI property, cause bugs; asks whether anyone detects conflicts automatically. https://news.ycombinator.com/item?id=23531127
- `[GO]` **cantSpellSober**: overlaps cannot be tracked in a spreadsheet at enterprise scale (pain 1, GO 6).

### D. Vendor cost surprises and vendor churn
- `[FH]` **hasyimibhar**: six-figure bill (above). `[FH]` **tedk-42**: uncleaned flags inflate evaluation billing (pain 3, account 9).
- `[FH]` **4lx87**, 2026-11-06 (V): "My company has used 3 different feature flag services in 5 years", with migrations each time. https://news.ycombinator.com/item?id=50395322
- `[FH]` **bearjaws** and **DowagerDave**, 2024-07-29 (S): chose Unleash over LaunchDarkly, and ruled out Statsig, on cost at high traffic. https://news.ycombinator.com/item?id=41100741 and https://news.ycombinator.com/item?id=41101116

### E. Homegrown flag systems that rot
- `[FH]` **jameshush**, 2024-04-03, adtech (V): a six-year-old in-house system was "Absolute pain to work with." https://news.ycombinator.com/item?id=39914466
- `[FH]` **goodoldneon**, 2023-01-18 (V): former company's bespoke system grew into something "no one enjoys using and no one wants to maintain"; HTTP lookups caused latency and reliability problems. https://news.ycombinator.com/item?id=34425511
- `[FH]` **a4isms**, 2026-11-06 (S): in-house system became a buggy, slow half-copy of LaunchDarkly. https://news.ycombinator.com/item?id=50399405
- `[FH]` **hinkley**, 2026-11-06 (V): a convoluted toggle system was hurting deployment time and cluster density. https://news.ycombinator.com/item?id=50398648
- `[FH]` **ctkhn**, 2026-11-06 (V): previous job ran on env vars plus a config table that business staff updated by CSV upload, with per-user enablement hacked in by email address; was glad to move to a vendor. "I was very happy when we eventually moved to Launchdarkly" https://news.ycombinator.com/item?id=50393185

### F. Kill-switch readiness (a sub-case of pain 4 that suggests a different product)
Mouse47 (UI changed mid-incident), simonw (a minute or more of cache delay), digging (flag untouchable). Together they point at a periodic "can we still flip this, how, and how fast?" drill, which nobody described having.

### G. Documentation and customer communication lagging a flagged rollout
solatic (docs published by hand at 100%), ozim (customers must be notified before the flip).

### Internal tools, scripts and bots people said they built
- Issue-filing monitor for flags unchanged or unqueried for a period (pondidum, 2020).
- Delete-by date with a daily Slack reminder to the owning team (viraptor, 2024).
- Grafana view of old experiments awaiting removal (wingerlang, 2023).
- Alert on a skewed split that caught missing-exposure bugs within hours (withinboredom, 2023).
- Hourly and daily automatic experiment readouts, plus an MCP server for agents (wmichelin, 2026).
- Automated randomisation validation and sequential SRM detection (eBay, 2022).
- Break-glass "reset to failsafe default" button and reviewer-gated scheduled rollouts (baq, 2023).
- CI step that removes assets tied to stale flags (bluesign, 2020).
- Weekly ops-review tracking of flag cleanup (gsdatta, 2026).
- A/A simulator comparing peeking with not peeking (welpo, 2025, https://news.ycombinator.com/item?id=44344836).
- Spreadsheets to record rollout actions (shipit, 2024).

### Things people said they wish existed
- A PR per flag, opened automatically, that removes it and the old path (collinc777).
- A "ready for cleanup" marker an agent acts on; "convert flag to config" (jdwyah, vendor-adjacent).
- Automatic detection of conflicting flags (bluesign).
- One place that tracks every kind of production change (somesaba).
- A read-only ops view with increase and halt switches for a rollout (shipit).
- Ramp cadences with auto-disable on errors (fragmede).
- Canarying of flag changes themselves (ec109685).
- A per-flag age summary (hinkley).
- Tooling that stops stakeholders slicing for a win (throwaway202351).

---

## Contrarian evidence

### Against pain 1 (experiment health tooling)
1. `[C-FH]` **simonw**, 2025-06-22, former large employer (V): most A/B results showed no significant difference, yet a test added about six weeks and double the development work; tests were demanded by a senior person lacking confidence. Suggests a prototype and two or three usability sessions instead. "twice the development work to the feature" https://news.ycombinator.com/item?id=44346850
2. `[C-FH]` **scott_w**, 2025-06-22, SaaS (V): pricing tests took about three months for lack of conversions; the company moved away from them. "the tests took 3 months to run" https://news.ycombinator.com/item?id=44344145
3. `[C-FH]` **Jemaclus**, 2025-06-22/23, engineering manager (V): waited six weeks for significance and the final numbers matched the 48-hour numbers. Argues reverting is cheap, so most startups can live with a 20% chance of being wrong. "we spent 6 weeks waiting for stat sig" https://news.ycombinator.com/item?id=44341704
4. `[C-FH]` **PheonixPharts**, 2023-06-16, data science team (S): a proposed bandit framework was demoed and showed negligible return at their scale. https://news.ycombinator.com/item?id=36356511
5. `[C-FH]` **slotrans**, 2022-07-13 (V): in 17 years of watching companies run A/B tests has not seen one convincing, durable result. "No one EVER tests for mean-reversion over time." https://news.ycombinator.com/item?id=32090191
6. `[C-FH]` **meindnoch**, 2025-06-22 (S): has never seen micro-optimisation tests move a software company's bottom line by more than 3%. https://news.ycombinator.com/item?id=44345714
7. `[C-FH]` **2OEH8eoCRo0**, 2023-06-16, defence and kernel work (S): has not run an A/B test in his last three roles. https://news.ycombinator.com/item?id=36355976
8. `[C-GO]` Not enough traffic: **alberth** https://news.ycombinator.com/item?id=36355769 ; **cornel_io** https://news.ycombinator.com/item?id=44344224 ; **parpfish** (experiments used for covering yourself) https://news.ycombinator.com/item?id=44343893 ; **calrain** ("a billion dollar company problem") https://news.ycombinator.com/item?id=44345319 ; **gojkoa** (below enough traffic it is "just numerology", pain 1 account 8).
9. `[C-GO]` Just ship: **rossdavidh** https://news.ycombinator.com/item?id=44348933 ; **ssharp** https://news.ycombinator.com/item?id=36357493 ; **axg11** ("Early stage startups should never A/B test.") https://news.ycombinator.com/item?id=32070098 ; **TheLogothete** https://news.ycombinator.com/item?id=10874657
10. `[C-GO]` Qualitative work does the heavy lifting: **arrrg**, user researcher https://news.ycombinator.com/item?id=36355586 ; **masswerk** https://news.ycombinator.com/item?id=36361461

### Against pain 2 (drift): "we avoid the problem by design"
1. `[C-FH]` **joshstrange**, 2023-10-10 (S): flags are a Salt-pushed config file compiled into PHP constants. "it works very well in practice" https://news.ycombinator.com/item?id=37831574
2. `[C-FH]` **mattbrewsbytes**, 2020 and 2023 (S): a DB table, a small admin UI for business staff, flags default off, engineers delete the code, tests and row after rollout. An external service means "purposely introducing more failure modes to your app". https://news.ycombinator.com/item?id=37831219
3. `[C-FH]` **bob1029**, 2021-02-23 (S): after months of worrying that the test environment was a poor copy of production, testing in production behind a flag was "all it took to get unblocked". https://news.ycombinator.com/item?id=26238098
4. `[C-FH]` **XCSme**, 2024-02-13 (S): build-time flags in `.env` files, disabled code stripped at build. https://news.ycombinator.com/item?id=39353242
5. `[C-FH]` **forgotmypw17**, 2023-10-09 (S): defaults in the repo, local overrides outside it, one 250-line `GetConfig()`. https://news.ycombinator.com/item?id=37825943
6. `[C-FH]` **phendrenad2**, 2024-02-12 (S): no flag system, one config file, no long pipeline, changes are near-instant. https://news.ycombinator.com/item?id=39349024
7. `[C-GO]` **verdverm**, 2023-01-18 (S): flags outside source control make CI unreproducible. https://news.ycombinator.com/item?id=34425513
8. `[C-GO]` **5701652400**, 2026-05-27 (S): one JSON file in git, with git as the admin UI and audit trail. https://news.ycombinator.com/item?id=48291323
9. `[C-GO]` **jillesvangurp**, 2020-03-04 (S): staging makes little sense for microservices; production is the only realistic environment. https://news.ycombinator.com/item?id=22481763

### Against pain 3 (stale flags)
1. `[C-FH]` **dasil003**, 2023-09-22 (V): in the codebases he has worked on, stale flags are "more of an annoyance but not cracking the top 3 or 5 biggest problems"; prune opportunistically. https://news.ycombinator.com/item?id=37618035
2. `[C-FH]` **wingerlang**, 2023-09-06 (V): everything behind flags at a large company and "Overall we never had incidents around this, to my knowledge anyway." https://news.ycombinator.com/item?id=37401460
3. `[C-FH]` **paledot** (V): a flag left in production by accident is what fixed an outage (pain 3, account 12).
4. `[C-FH]` **pondidum**, 2020 (V): built detection, then decided auto-generated removal PRs were not worth the effort (pain 3, account 3).
5. `[C-FH]` **ZeWaka**, 2026-05-27 (S): the vendor's unused-flag tooling already covers it for his team. https://news.ycombinator.com/item?id=48290622
6. `[C-FH]` **zellyn** and `[C-GO]` **rubicon33**: flags are never removed, so stop fighting and treat them as runtime config.
7. `[C-GO]` **locknitpicker**, 2026-08-09 (S): flags are ephemeral by design and release managers remove them, so accumulation is not a real problem. Thread: https://news.ycombinator.com/item?id=49160383
8. `[C-GO]` **tantalor** (S): automatic cleanup PRs cannot work (pain 3, GO 4).
9. Already in 02: classictraffic 49227875 (flags are cheap; tracking is the real need).

### Against pains 4 and 5 (flags as the incident and rollout lever)
1. `[C-FH]` **ZephyrBlu**, ex-Shopify (V): prefers shipping to production with a 5% canary that can be cancelled, because a deploy is traceable and a flag flip was not. https://news.ycombinator.com/item?id=48292231
2. `[C-FH]` **sgarland**, 2026-08-09, SRE/DBRE (V): flags lull you, since something passes at first and fails a week later; prefers canaries; says metric-gated automatic ramps are easy to build. "I can be lulled into a false sense of security" https://news.ycombinator.com/item?id=49228373 and https://news.ycombinator.com/item?id=49231196
3. `[C-FH]` **aranchelk**, 2023-09-22 (S): canary testing works at scale and the cost-benefit of flags "has never proven out for me". https://news.ycombinator.com/item?id=37615145
4. `[C-FH]` **kcorbitt**, Google (V): gradual flagged rollouts cost enough velocity that he would skip them at smaller companies (pain 3, account 6).
5. `[C-FH]` **kalcode**, 2026-11-06, small teams (S): with hundreds of deploys a week, changes are tracked in logs and observability already; start with env vars. https://news.ycombinator.com/item?id=50405337
6. `[C-FH]` **notacoward**, 2022-01-20, storage systems (S): rolling back can leave data the old code cannot read; sometimes rolling forward is safer. https://news.ycombinator.com/item?id=30016994
7. `[C-GO]` **otterley**, 2026-08-09 (S; disputed in-thread): Google and Amazon roll back instead of switching flags. Thread: https://news.ycombinator.com/item?id=49160383
8. `[C-GO]` **evanelias**, 2020-06-29 (S): many outages are tied to neither a deploy nor a flag. https://news.ycombinator.com/item?id=23678267
9. `[C-GO]` **bluefirebrand**, 2023-09-22 (S): each flag multiplies states; the rollback benefit is "a terrible bandaid". https://news.ycombinator.com/item?id=37616695
10. `[C-GO]` **jimbob45**, 2026-08-09 (S): reaching for flags because rollbacks feel risky means the pipeline is brittle. Thread: https://news.ycombinator.com/item?id=49160383

### Against flag platforms in general ("it is a boolean")
The most common contrarian position in the whole sample, and almost all opinion. Representative: **liampulles** https://news.ycombinator.com/item?id=49538553 ; **joaohaas** (a Redis key and a static page) https://news.ycombinator.com/item?id=50392664 ; **rtpg** (add a table) https://news.ycombinator.com/item?id=34425257 ; **dboreham** https://news.ycombinator.com/item?id=48288164 ; **iTokio** https://news.ycombinator.com/item?id=48290246 ; **WorldMaker** ("if-condition-as-a-service") https://news.ycombinator.com/item?id=34431421 ; **JohnFen** https://news.ycombinator.com/item?id=41057675 ; **larsthorup** (one file plus a URL override, used on three projects) https://news.ycombinator.com/item?id=24362278 ; **dyeje** ("I typically roll my own. Never had an issue.") https://news.ycombinator.com/item?id=24365022 ; **lgkk** https://news.ycombinator.com/item?id=39337220 ; **builder555** (tried flags, "it ended up being a mess", went back to branches) https://news.ycombinator.com/item?id=39328009 ; **hnbad** (a vendor that touches user IDs also means a DPA and privacy-policy work) https://news.ycombinator.com/item?id=34425771

The reply from the other side is in "Other pains", section E: five people describe a homegrown system that rotted.

---

## Counts

Distinct speakers, new in this note. "First-hand" includes `[FH-thin]`; the bracket gives the number with real specifics.

| Pain | First-hand accounts | General opinions | Contrarian |
|---|---|---|---|
| 1. Unhealthy experiments nobody notices | 17 (14 with specifics) | 12 | 7 first-hand + 10 opinion |
| 2. Environment drift, promotion by hand | 11 (3 directly on point, 4 on promotion friction or config sprawl, 4 thin) | 6 | 6 first-hand + 3 opinion |
| 3. Removing stale flags safely | 19 (12 with specifics) | 13 | 6 first-hand + 3 opinion |
| 4. Incident: was it a flag; kill switch | 15 (7 with specifics) | 11 | 6 first-hand + 4 opinion (shared with pain 5) |
| 5. Babysitting a gradual rollout | 14 (5 with specifics) | 10 | shared with pain 4 |
| Other pains A to E | 16 (10 from people not already counted under a pain above) | 4 | 12 saying "it is a boolean", mostly opinion (4 cite their own projects) |

Caveats on the table:
- The same person can appear under two pains (ZephyrBlu, paxys, paledot, zellyn, pondidum, hasyimibhar).
- Some contrarian entries come from people who also gave a first-hand account of the pain (wingerlang, paledot, pondidum and zellyn on pain 3; ZephyrBlu on pain 4). They felt the pain and still doubt the fix.
- Pain 1's count leans on one prolific commenter (withinboredom, four incidents) and one newsletter author (four incidents).
- For pain 2 the "directly on point" figure of 3 is the number to trust.

---

## Low-confidence and excluded sources

- **Pravin Khandke, dev.to, May 2026** (opened): describes a 2:47 AM incident fixed by one kill switch, a weekly stale-flag script, a 90-day auto-ticket rule and a 1% / 5% / 25% ramp. No employer or numbers that can be checked, heavy LaunchDarkly promotion, and a style that reads as polished advice. Not counted. https://dev.to/pravin-khandke/feature-flags-that-actually-ship-lessons-from-the-trenches-b7a
- **Puneet Khandelwal, dev.to, Oct 2026** (opened): "Feature Flags Aren't a Staging Environment". No first-hand content. Not counted. https://dev.to/puneet_khandelwal_429a72e/feature-flags-arent-a-staging-environment-3fik
- **sdods.com Q&A** (opened): a thread about a build-time checkout flag on in staging and off in production, with eleven scenarios failing post-deploy. The page says its threads are examples written by the vendor's own team with illustrative names. Not counted. https://sdods.com/questions/run-skip-flag-gated-scenarios-per-environment/

## Leads not opened (search snippets only; not counted)

- "How a Forgotten Feature Flag Took Down a Critical Feature" (Medium, HTTP 403). The snippet says a Live Chat flag had never been enabled in production, users hit a legacy path whose API had been retired, and customers reported it first. If real, this is the best single account for pain 2. https://navczydev.medium.com/how-a-forgotten-feature-flag-took-down-a-critical-feature-e9e0a1515772
- "Feature Flags in Production: I Used LaunchDarkly, Unleash, and DIY" (Medium, 403). https://navanathjadhav.medium.com/feature-flags-in-production-i-used-launchdarkly-unleash-and-diy-71b3f919fbab
- "Feature Flag Anti-Patterns: Learnings from Outages" (Medium, 403). https://shahbhat.medium.com/feature-flag-anti-paterns-learnings-from-outages-e1b805f23725
- DoorDash, "Addressing the Challenges of Sample Ratio Mismatch in A/B Testing" (403). The snippet says a 49.5/50.5 split failed the check because all employees were exposed to treatment. https://careersatdoordash.com/blog/addressing-the-challenges-of-sample-ratio-mismatch-in-a-b-testing/
- Ministry of Testing article listed in 06 remains unopened.

## HN threads read in full for this note

50391145 (Unleash, Nov 2026), 37611136 (flag system principles, 2023), 49534524 (hardcode flags, 2026 thread), 41054800 and 39912304 (Ask HN, 2024), 34409878 (flags in CI, 2023), 36354280 (A/B testing mistakes, 2023), 44308328 (p-hacking in startups, 2025, first 150 of 293 comments), 48287468 and 41460061 (Cloudflare Flagship; Flipt, first 200 of 320 comments), 24549917, 49160383, 23516823 and 36225227 (about 170 comments read before truncation), 49498145, 8382877, 8929813 and 10872359 (A/B threads), and eight small Ask HN threads (33390613, 42289569, 37824558, 24361586, 39327972, 13694538, 40215108, 3028814). Thread URL pattern: `https://news.ycombinator.com/item?id=<id>`.
