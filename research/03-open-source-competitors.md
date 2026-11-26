# 03 - Pain points of teams on open-source / self-hosted feature-flag platforms

Slice: Unleash, GrowthBook, Flipt, FeatBit, GO Feature Flag, Flagr, flagd / OpenFeature, and library-style tools (Flipper; Togglz and FF4J were not reached).
Researched 2026-11-25 for Toggle Wars Track 02 ("AI Agents and Feature Flags").

## How to read this

- Method: WebSearch and WebFetch only, about 41 calls. GitHub issue lists were pulled from the public GitHub search API sorted by thumbs-up, then individual issues, docs and blog posts were opened.
- "Verified" means I opened the URL. Where I only saw an issue in an API listing (title, counts, body paraphrase) and did not open its own page, it is marked "listing only". Anything seen only in a search-result snippet is marked "unverified".
- Reaction counts are as of 2026-11-25. They are low across all of these repos: the most-upvoted non-SDK request I found anywhere has 15 thumbs-up. These projects take most feedback in Slack/Discord, so treat reaction counts as a relative signal within a repo, not as absolute demand.
- Quotes are short and were returned by an automated page reader. Re-check the wording at the source before reusing any of them publicly.
- Reddit, Hacker News and G2 produced nothing usable for this slice (see "Where evidence is thin"). Almost everything below rests on GitHub issues, project docs and maintainer blog posts.

## Ranking (strength of evidence x how repetitive)

| # | Pain point | Evidence | Repetitive? |
|---|---|---|---|
| 1 | Removing a finished flag from code, then archiving it | Strong: every project documents it, two maintainers ship AI workflows for it, three independent community tools exist | Every flag, forever |
| 2 | Nobody is told a flag went stale; someone has to remember to look | Strong: open requests on GrowthBook and Unleash, enterprise customer polling an endpoint as a workaround | Weekly |
| 3 | "Is it safe to delete?" checks, and deleting things that are still referenced | Medium-strong: Flipper built telemetry for it, several bug reports | Every cleanup |
| 4 | Moving flag config between environments, namespaces and instances | Medium-strong: long-open requests on GrowthBook, FeatBit, Flipt; long tail of Unleash import bugs | Per release / per migration |
| 5 | Flag creation ceremony: metadata, owner, type, expiry, rollout issue, pre-launch checklist | Medium: GitLab's documented process, GrowthBook's top non-SDK request | Every flag |
| 6 | "What changed and who changed it?" plus guardrails on risky toggles | Medium: top-voted requests on Flipper and Flagr | Per incident |
| 7 | File/Git-based flags: hand-editing YAML, and Git sync as a failure point | Medium: top requests on flagd and GO Feature Flag, four Flipt v2 sync issues | Every flag change |
| 8 | Experiment operations (GrowthBook): health diagnosis, deciding to ship, cleaning up the temporary rollout | Thin-to-medium: docs and MCP design show it, direct user complaints not verified | Per experiment |
| 9 | Hand-maintained targeting lists and segments | Medium demand, but a product gap, poor agent fit | Ongoing |

---

## 1. Removing a finished flag from code, then archiving it

**The chore.** After a rollout completes, someone has to decide which branch wins, delete the losing branch plus its helpers and tests, ship that, confirm production no longer evaluates the flag, then archive the flag record. Detection is largely solved by the platforms. The code removal and the final archive are still manual.

**Who and how often.** The engineer who owned the feature (or whoever inherits it). Once per flag, which for an active team means a steady weekly trickle that tends to be deferred indefinitely.

**Evidence.**
- Unleash docs describe three states (active, potentially stale, stale), auto-mark flags "potentially stale" once past the expected lifetime for their type, and compute a per-project technical-debt rating. The docs tell users to archive stale flags and remove them from code but give no steps for the code part. https://docs.getunleash.io/concepts/technical-debt
- Unleash blog, June 2025: the team tested six coding assistants on flag removal. Results were non-deterministic, sometimes clean and sometimes a large unjustified diff, and a developer still has to approve. The post cites a Reddit thread calling the work "manual diff-hunting in code" (secondhand; I did not find the thread). https://getunleash.io/blog/ai-flag-cleanup
- Unleash blog, April 2026: a full pipeline. Marking a flag Completed fires a webhook, which creates a labelled GitHub issue, which a GitHub Action assigns to Copilot, which uses the Unleash MCP server to find references and open a PR. The post says "Stale flags carry real cost." It reports no usage numbers and notes Copilot struggles to locate references in monorepos. https://www.getunleash.io/blog/automating-feature-flag-cleanup-github-copilot
- GrowthBook ships stale detection (flag unchanged for two weeks and serving one value to everyone, or no active environments) and Code References, which lists the files and lines that mention a flag. Both only report; neither edits code. https://docs.growthbook.io/features/stale-detection and https://docs.growthbook.io/features/code-references
- Community tools built to fill the gap: a Go CLI, `stale-flag-detector`, that lists stale Unleash flags and can emit them as a regex for grepping the codebase (https://dev.to/kromiii/introducing-a-cli-tool-for-automatically-detecting-unused-unleash-flags-256i), and FlagShark, a scanner with a GitHub Action whose author filed its report as an issue on Unleash's own repo in April 2026 (https://github.com/Unleash/unleash/issues/11831). The maintainers closed it, saying their lifecycle features already cover this.
- GitLab, which uses the Flipper library, documents a multi-MR removal procedure and lets authors commit a `.patch` file beside the flag definition so a periodic housekeeper job (`DeleteOldFeatureFlags`) can apply the removal later. https://docs.gitlab.com/development/feature_flags/ An older GitLab issue lists the manual steps (delete the YAML definition, delete the database override, close the rollout issue) and proposes a worker that opens the removal MR and assigns it to the flag's author. https://gitlab.com/gitlab-org/gitlab/-/issues/276170
- FeatBit blog, June 2026: argues age alone is a poor signal and proposes scoring candidates by confidence, with PRs only for high-confidence ones, issues for medium, and no automatic edits for partial rollouts, experiments, permission or ops flags. https://www.featbit.co/blogs/stale-flag-cleanup-automation
- Oldest trace: Unleash #306 (2018, 3 thumbs-up, listing only) asked for a list of toggles at 100% that had not changed in 30 days. https://github.com/Unleash/unleash/issues/306

**How people cope today.** Filter the dashboard for stale flags, grep the repo, hand-write the removal PR. Some run a scanner in CI. GitLab pre-writes the removal patch at creation time.

**Already automated by the project?** Detection: yes (Unleash, GrowthBook, Flipper Cloud). Code removal: Unleash has a documented recipe built on Copilot, not a product feature. GrowthBook's MCP server can answer which flags are stale. Nobody in this slice ships an end-to-end, verified cleanup.

**Agent fit.** Needs the flag platform API (state, rollout percentage, last evaluation, owner), the repo, and CI. Safe to automate: finding candidates, locating references, drafting the removal PR, running tests, posting the evidence. Needs a human: choosing which branch to keep when the flag is not plainly at 100% or 0%, merging, and archiving. The gap worth aiming at is what existing recipes skip: confidence scoring before opening a PR, never touching kill switches and permission flags, and holding the archive step until production evaluations reach zero after the code ships.

---

## 2. Nobody is told a flag went stale

**The chore.** The stale list lives in a dashboard. Someone has to remember to open it, work out who owns each flag, and chase them. This is distinct from pain 1: the request is for a push notification or a ticket, not for code changes.

**Who and how often.** A tech lead or platform engineer, weekly or per sprint, or never.

**Evidence.**
- GrowthBook #2051, open since January 2024, 7 thumbs-up: asks for a stale event on webhooks and Slack because the dashboard has to be checked by hand. One commenter (February 2025) wants it to create Jira cleanup tickets. A GrowthBook staff comment from November 2026 says an enterprise customer wants the event in order to automate cleanup and code removal, and is polling `GET /v2/stale-features` in the meantime. A September 2026 triage note confirms no stale event exists and suggests a scheduled digest. https://github.com/growthbook/growthbook/issues/2051
- Unleash #3898 (2023): asks for a webhook when a flag becomes "potentially stale", because existing stale events only fire when a person clicks. Maintainers said it was prioritised; a bot closed it and the page does not confirm it shipped. https://github.com/Unleash/unleash/issues/3898
- Unleash #4205 "Improve staleness handling" and #726 "feature stale events" (listing only) cover the same ground.

**How people cope today.** Polling an API from a cron job; manual review meetings.

**Already automated?** Unleash emits `feature-stale-on` for manual marking. GrowthBook has a pull endpoint and an MCP query, no push.

**Agent fit.** Needs read-only platform API access plus Slack or an issue tracker, and optionally `git blame` or CODEOWNERS to find an owner. Entirely safe to automate, since it only reads and notifies. It is also a natural front door to pain 1: a weekly digest per owner with "open cleanup PR" as the approval action.

---

## 3. "Is it safe to delete?" and deleting things that are still referenced

**The chore.** Before archiving a flag, or deleting a segment or variation, someone has to confirm nothing still depends on it: code references, other flags, recent evaluations. When they skip it, things break.

**Who and how often.** Whoever is cleaning up, every time.

**Evidence.**
- Flipper maintainers (January 2024) describe wanting reassurance that nothing breaks before deleting a flag and built "last checked" telemetry for it. They note the safe waiting period depends on how often the flag is evaluated, and that "Some flags are used as virtual circuit breakers and should never be removed." https://www.flippercloud.io/blog/how-to-tell-when-its-safe-to-remove-a-feature-flag/
- Unleash's April 2026 post recommends confirming usage metrics fall to zero before archiving. https://www.getunleash.io/blog/automating-feature-flag-cleanup-github-copilot
- Unleash #642 "add lastSeenAt timestamp" (4 thumbs-up, closed, listing only). https://github.com/Unleash/unleash/issues/642
- Flipt #2403: warn when deleting a segment that is in use (2 thumbs-up, closed, listing only). https://github.com/flipt-io/flipt/issues/2403
- FeatBit #752, open: deleting a variation through the API while it is still referenced breaks the flag list (listing only). https://github.com/featbit/featbit/issues/752
- Name collisions with archived or deleted flags: Flagr #255 (3 thumbs-up), Unleash #290 and #203 (all listing only). Unleash #6040: the API accepted enabling an archived toggle and returned 200 (listing only).

**How people cope today.** Wait and watch a last-seen timestamp; grep.

**Already automated?** Partly: last-seen telemetry (Unleash, Flipper Cloud), code references (GrowthBook).

**Agent fit.** Needs platform API, usage metrics and repo search. A pre-delete safety report (references found, last evaluated, dependents, flag type) is safe to automate and is a clear, checkable output. The delete itself stays with a human.

---

## 4. Moving flag config between environments, namespaces and instances

**The chore.** Recreating a flag's rules in the next environment or another instance, or migrating between self-hosted and cloud. Import/export exists but leaves manual pre-work and has sharp edges.

**Who and how often.** Release owners per release; platform engineers per migration.

**Evidence.**
- GrowthBook #443, open since July 2022, 6 thumbs-up, labelled roadmap: export and import features between instances with a confirmation diff. A 2025 comment asks to include experiments. A September 2026 triage note suggests closing it because the supported paths are now the REST API, MCP and Git. https://github.com/growthbook/growthbook/issues/443
- Unleash's import/export docs list what the user must do by hand: create missing segments and custom strategies in the target first, align context fields, resolve archived-name clashes, clear pending change requests, recreate release plans, and split exports over 500 kB. Where change requests are on, an import becomes a draft change request. https://docs.getunleash.io/concepts/import-export
- Unleash import issues (listing only, low reactions but numerous): `drop=true` deleted existing client API keys (#1444), drop-before-import removed default environments (#3447), startup import disabled environments (#2186), tag imports hit duplicate-key errors (#3662), plus requests for cross-instance sync (#3544), clone environment (#2253) and a Terraform provider (#4201). Listing: https://api.github.com/search/issues?q=repo:Unleash/unleash+is:issue+import+OR+export+OR+clone+OR+terraform+OR+%22as+code%22+in:title&sort=reactions&order=desc&per_page=20
- GrowthBook #3326 Terraform/Pulumi provider (7 thumbs-up, closed, listing only). https://github.com/growthbook/growthbook/issues/3326
- FeatBit #496: import/export between separate dev/stage and prod instances (closed, listing only). https://github.com/featbit/featbit/issues/496
- Flipt #2404, open, 3 thumbs-up: "Copy to Namespace" drops rollouts and linked segments, which users rebuild by hand. #2780, open: a copy-namespace API, because the current route is export then import (both listing only). https://github.com/flipt-io/flipt/issues/2404

**How people cope today.** Click through each environment, or script the REST API, or adopt Terraform.

**Already automated?** Partly, through import/export, clone and change requests. Nothing I found produces a readable diff of what differs between two environments.

**Agent fit.** Needs platform API for both sides. Safe to automate: a drift report ("these 6 flags differ between staging and production, here is how") and a proposed change set. Needs a human: applying to production, ideally through the platform's own change-request mechanism. Evidence for drift as a named pain is indirect; the requests are for copy and sync, not for a diff.

---

## 5. Flag creation ceremony and governance

**The chore.** Creating a flag properly means more than a name: type, owner or team, description, expected lifetime, a rollout tracking issue, tags, and sometimes a checklist before launch.

**Who and how often.** Every engineer, every flag.

**Evidence.**
- GitLab (Flipper) requires a YAML definition with seven mandatory fields, a rollout issue for most types, documentation for some, and enforces maximum lifespans by type (2, 4 or 6 months; ops flags reviewed every 12 months). A generator script and a Danger bot help, but the rollout issue is still created by hand. https://docs.gitlab.com/development/feature_flags/
- GrowthBook #4119, 15 thumbs-up, the most-upvoted non-SDK request in that repo: let the pre-launch checklist be scoped per project instead of org-wide. Shipped September 2025. https://github.com/growthbook/growthbook/issues/4119
- Organisation requests (listing only): Flipper #26 per-flag description (8 thumbs-up, 24 comments), Flagr #362 tags (6), Flipt #3739 tagging inside a namespace (4, open), Unleash #2255 dependent flags (9, shipped).

**How people cope today.** Templates, generator scripts, conventions enforced in review.

**Already automated?** Partly: generators, Unleash flag types with default lifetimes, GrowthBook checklists, and both MCP servers can create flags.

**Agent fit.** Needs platform API, issue tracker and repo. Drafting the flag with complete metadata and a linked rollout issue from a ticket is safe if the flag is created off, and a human approves before anything is enabled. This supports the "feature request to flagged rollout" starter idea, but the evidence is about metadata discipline, not about people asking for flags to be generated.

---

## 6. "What changed and who changed it?" plus guardrails on risky toggles

**The chore.** During an incident, working out which flag changed, in which environment, by whom. Separately, avoiding the wrong-environment or wrong-button click.

**Who and how often.** On-call engineers, per incident.

**Evidence.**
- Flipper #164 auditing (14 thumbs-up, closed) and Flagr #214 notification channel for flag updates (9, closed) are among the top-voted requests in their repos (listing only). https://github.com/flippercloud/flipper/issues/164 and https://github.com/openflagr/flagr/issues/214
- Flipper #654, "The UI is incredibly easy to misuse" (7 thumbs-up): the fully-enable button is prominent and has no confirmation while add-actor is subtle. No specific incident is reported. Closed with "open to PRs". https://github.com/flippercloud/flipper/issues/654
- Flipper #101 and Flipt #3080 (3 each, listing only) ask for a visual marker for production.
- Unleash's MCP server has an `audit` tool that reads what changed, by whom and when, for up to 31 days. https://raw.githubusercontent.com/unleash/unleash-mcp/HEAD/README.md

**How people cope today.** Scroll the event log; Slack notifications where they exist.

**Already automated?** Mostly, on the mature platforms (audit logs, change requests, Slack integrations). This is a solved problem for Unleash and GrowthBook, less so for the libraries.

**Agent fit.** Needs read-only audit log access plus the deploy and alert timeline. Summarising recent flag changes around an incident is safe. I found no post-mortem in this slice that blames a mis-toggled flag, so the incident angle is asserted by vendors more than evidenced by users.

---

## 7. File/Git-based flags: hand-editing and sync failures

**The chore.** On flagd, GO Feature Flag and Flipt v2, flags are files in Git. Every change is a hand-edited YAML or JSON file and a PR, non-engineers cannot make changes, and the sync from Git becomes something to monitor.

**Who and how often.** Engineers, every flag change; operators when sync breaks.

**Evidence.**
- flagd #1177 "UI to manage feature flags", 10 thumbs-up, the most-reacted issue in the list I pulled: non-technical users need a UI. https://github.com/open-feature/flagd/issues/1177
- GO Feature Flag #1477 "Add a web UI for editing feature flag settings", 9 thumbs-up, open, its top issue. https://github.com/thomaspoignant/go-feature-flag/issues/1477 (both listing only)
- Flipt #5306, open: the reporter worries they cannot revert a flag during a GitHub outage because v2 has no way to pause Git sync. https://github.com/flipt-io/flipt/issues/5306
- Flipt sync issues (listing only): sync fails on a second replica until restart (#4972), failures visible only in logs (#4590), and a report opened 2026-11-25 that a stale instance can overwrite another's commits, silently losing flag changes (#6752). https://github.com/flipt-io/flipt/issues/6752

**How people cope today.** Edit files by hand, review in PRs, alert on logs.

**Already automated?** GO Feature Flag has a config linter (not verified here). Flipt v2 added a UI on top of Git.

**Agent fit.** This is the closest existing analogue to "an agent opens a PR that changes a flag and a human approves": Git is already the approval surface. Needs repo and CI. Safe: drafting the flag-file change from a plain-language request, linting it, explaining the diff. Human: merge. Relevance to Flagsmith depends on whether the team manages flags as code; that is outside this slice.

---

## 8. Experiment operations (GrowthBook)

**The chore.** Checking experiment health (sample ratio mismatch, multiple exposures), deciding when to stop and whether to ship, rolling the winner out, then removing the leftover flag rule.

**Who and how often.** Product managers and analysts, per experiment.

**Evidence.**
- GrowthBook's stale detection has a rule specifically for a flag whose only served rule is the released variation of an experiment stopped more than 30 days ago, and a Health column for lingering temporary rollouts. That the product needs this rule shows winners get shipped through the flag and then left there. https://docs.growthbook.io/features/stale-detection
- GrowthBook's MCP docs use "what are the results of the checkout experiment, and should we ship the winner?" as a headline example, and default hosted access to a human-in-the-loop mode where risky changes wait for confirmation. https://docs.growthbook.io/integrations/mcp
- Lower-voted statistics requests (listing only): one SQL query for multiple metrics (#113, 5), conversion-window options (#405, 5), one-tailed tests (#3202, 5).
- Unverified: GrowthBook's public Slack archive has several threads from users confused by SRM and multiple-exposure warnings, with staff replying that SRM usually indicates an implementation bug. I saw these only in search results; the one thread I tried to open returned HTTP 429.

**How people cope today.** Read the results tab, ask in Slack.

**Already automated?** Health warnings, stale detection and the MCP server exist. The decision and the cleanup remain manual.

**Agent fit.** Needs the experiment API and results; warehouse access is not needed if the platform already computes results. Safe: a health and readiness summary with a recommendation. Human: the ship decision. Honest assessment: within this slice the evidence that shipping the winner is a painful chore is weak. The better-evidenced chore is what happens afterwards, the cleanup, which is pain 1 again.

---

## 9. Hand-maintained targeting lists and segments

Demand is real: Flipper #514 "explicitly disabling actors" is that repo's top issue (19 thumbs-up, open), with Unleash #220 reusable lists (5), Flagr #346 shared segments (4) and Flipt #318, #2884, #2886 on constraint operators (all listing only). https://github.com/flippercloud/flipper/issues/514 These are product gaps in the rule engine. An agent cannot fix them and bulk-editing who sees what is a poor candidate for automation. Listed for completeness.

---

## AI and automation features in these projects

Shipped by maintainers (validated demand):

| What | What it actually does | Source |
|---|---|---|
| Unleash MCP server | The README at HEAD lists 11 tools: search, inspect, evaluate (is this flag on for this context), release, kill_switch, experiment, manage_flag (define, mark completed, archive; cannot delete), configure, audit, docs, send_feedback. Release, kill-switch and experiment open a change request where the environment requires one. Described as alpha and not on npm; a remote version is in Unleash Enterprise. | https://raw.githubusercontent.com/unleash/unleash-mcp/HEAD/README.md |
| Unleash MCP, earlier tool set | The April 2026 blog names `detect_flag`, `get_flag_state` and `cleanup_flag` (framework-specific removal guidance). Search snippets also mention `evaluate_change` (risk-scores a change and recommends a flag) and `wrap_change`; those two are unverified, and the current README does not list them. | https://www.getunleash.io/blog/automating-feature-flag-cleanup-github-copilot |
| Unleash + Copilot cleanup pipeline | Flag marked Completed with an outcome, webhook creates a GitHub issue, an Action assigns Copilot, Copilot opens the removal PR. A recipe, not a product feature. | same |
| Unleash lifecycle and technical-debt features | Auto "potentially stale" marking by flag type, bulk mark-stale, `feature-stale-on` events, project technical-debt rating. | https://docs.getunleash.io/concepts/technical-debt |
| GrowthBook MCP server (2.x) | Four tools: list skills, read skill, API read, API write. Workflow logic lives in bundled skills (flag creation, draft/review/publish, safe rollouts). Hosted default is human-in-the-loop; self-hosted keys can require confirmation. | https://docs.growthbook.io/integrations/mcp |
| GrowthBook stale detection and Code References | Stale column and filters, `GET /v2/stale-features`; a GitHub Action or `gb-find-code-refs` CLI reports where a flag appears. Report only. | https://docs.growthbook.io/features/stale-detection |
| Flipper Cloud telemetry | Shows when each flag was last checked, to judge whether removal is safe. No recommendation yet as of the January 2024 post. | https://www.flippercloud.io/blog/how-to-tell-when-its-safe-to-remove-a-feature-flag/ |
| GitLab housekeeper (Flipper adopter) | Applies a pre-written `.patch` to remove old flags on a schedule. | https://docs.gitlab.com/development/feature_flags/ |

Built by the community: `stale-flag-detector` (Go CLI for Unleash) and FlagShark (`npx flagshark scan`, GitHub Action). Sources under pain 1.

Open requests (unmet demand):

- GrowthBook #2051: push event when a flag turns stale, for Slack, Jira and automated cleanup. 7 thumbs-up, open, enterprise customer asking as of November 2026.
- GrowthBook #443: import/export of flags between instances with a diff. 6 thumbs-up, open since 2022.
- GO Feature Flag #1477 (9, open) and flagd #1177 (10, closed): a UI over file-based flags.
- Flipt #2404 and #2780: copy rules, rollouts and whole namespaces without rebuilding by hand. Open.
- Flipt #5306: a way to change flags when Git is unavailable. Open.
- FeatBit #752: block deleting a variation that is still referenced. Open.

---

## What this says about the organisers' starter ideas

| Starter idea | Evidence in this slice |
|---|---|
| Agent opens PRs to remove stale flags | Strongest by a wide margin. Also the most crowded: Unleash already has a Copilot recipe. Differentiation would come from confidence scoring, flag-type awareness and gating the archive on zero evaluations. |
| Feature request to flagged rollout | Maintainers built it into both MCP servers, so it is validated from the supply side. I found no user requests for it. The related, evidenced pain is metadata and checklist discipline at creation (pain 5). |
| PR reviewer that wraps risky code in flags | Weak. Unleash's earlier MCP tools reportedly did this (unverified) and the current README no longer lists them. No user requests found. |
| Roll out the winning variant after approval | Weak-to-medium. GrowthBook's MCP docs lead with it; no user complaints verified. The leftover rollout rule after shipping is the better-evidenced problem. |
| Bot that explains which flags a user sees | Weak. Unleash's MCP `evaluate` tool covers it; I found no issue asking for it. |

Evidenced pains that are not on the starter list:

- A stale-flag digest that finds the owner and nags them, with a ticket or PR as the approval action (pain 2). Small, safe, and has an open request with a paying customer behind it.
- A pre-delete safety report (pain 3).
- An environment drift report and promotion proposal (pain 4).
- An incident-time "what flag changes happened around this alert" summary (pain 6).

## Where evidence is thin

- Reddit, Hacker News, G2 and Capterra: two searches returned no threads specific to these platforms about day-to-day chores. The only Reddit trace is a phrase quoted secondhand in Unleash's blog.
- Incidents: I found no post-mortem from a team on these platforms describing a wrong-environment toggle or a deleted-while-referenced flag causing an outage. The closest items are bug reports (Unleash #1444 deleting client keys on import, Flipt #6752 silent loss of flag changes, FeatBit #752) and Flipt #5306, which is a worry, not an event.
- Togglz, FF4J, Unleash-compatible forks and the OpenFeature CLI were not reached within the budget. Nothing here should be read as covering them.
- FeatBit and Flagr issue trackers are dominated by SDK and infrastructure requests; they add little on workflow pain.
- Reaction counts are small everywhere, so the ranking leans on convergence (several projects independently building or requesting the same thing) more than on vote totals.

## Sources opened

- https://docs.getunleash.io/concepts/technical-debt
- https://docs.getunleash.io/concepts/import-export
- https://getunleash.io/blog/ai-flag-cleanup
- https://www.getunleash.io/blog/automating-feature-flag-cleanup-github-copilot
- https://raw.githubusercontent.com/unleash/unleash-mcp/HEAD/README.md
- https://github.com/Unleash/unleash/issues/3898
- https://github.com/Unleash/unleash/issues/11831
- https://docs.growthbook.io/features/stale-detection
- https://docs.growthbook.io/features/code-references
- https://docs.growthbook.io/integrations/mcp
- https://github.com/growthbook/growthbook/issues/443
- https://github.com/growthbook/growthbook/issues/2051
- https://github.com/growthbook/growthbook/issues/4119
- https://github.com/flipt-io/flipt/issues/5306
- https://github.com/flippercloud/flipper/issues/654
- https://www.flippercloud.io/blog/how-to-tell-when-its-safe-to-remove-a-feature-flag/
- https://docs.gitlab.com/development/feature_flags/
- https://gitlab.com/gitlab-org/gitlab/-/issues/276170
- https://www.featbit.co/blogs/stale-flag-cleanup-automation
- https://dev.to/kromiii/introducing-a-cli-tool-for-automatically-detecting-unused-unleash-flags-256i
- GitHub search API listings sorted by thumbs-up for Unleash/unleash, growthbook/growthbook, flipt-io/flipt, featbit/featbit, thomaspoignant/go-feature-flag, open-feature/flagd, openflagr/flagr and flippercloud/flipper, plus keyword listings for Unleash (stale/cleanup/archive; import/export/clone/terraform) and Flipt (promote/sync/copy/stale). Pattern: `https://api.github.com/search/issues?q=repo:OWNER/REPO+is:issue+sort:reactions-%2B1-desc`
