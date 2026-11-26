# Pain points of LaunchDarkly and Harness FME (Split) / Harness Feature Flags users

Research date: 2026-11-25. Slice: LaunchDarkly, Harness Feature Management & Experimentation (formerly Split.io), Harness Feature Flags.
Purpose: find the repetitive or painful work a Flagsmith agent could take over (Toggle Wars hackathon, Track 02).

## How to read this

**Evidence labels**

- **Opened** - I fetched the page and read the content.
- **Unverified** - seen only in a search-result snippet, or the page refused the fetch. Do not repeat these as fact.

**Caveats on the evidence**

- Quotes were pulled out of the opened pages by a fetch-and-summarize tool. Each is under 15 words. Spot-check any quote against its source before reusing it in a pitch.
- Hacker News comments were read through the HN Algolia API (the URL I opened). The `news.ycombinator.com/item?id=...` permalinks are derived from the comment IDs and were not opened themselves.
- Reddit blocks this crawler, so there is no first-hand Reddit evidence here. G2 returned 403 on every attempt, so all G2 material is unverified.
- The AWS Marketplace review list returned the same newest reviews (13-21 Nov 2026) for three different page numbers, so the sample is one page of about ten reviews, not three.
- Split/Harness evidence is much thinner than LaunchDarkly evidence. Most Split findings are vendor docs plus a handful of PeerSpot cons.
- I found no first-hand postmortem of a LaunchDarkly or Split misconfiguration incident from a named company. The incident evidence is HN comments and one non-LaunchDarkly post.
- Vendor docs and blogs describe problems in order to sell the fix. I treat a vendor shipping a feature as a signal of demand, not as proof of how much pain users feel.

## Summary of findings

1. Stale-flag cleanup is the dominant, best-evidenced chore. Users say it, both vendors document it, and both vendors plus Atlassian built agents for it. It is also the most crowded idea.
2. The riskier and less-solved half of cleanup is the check before removal: is this flag really unused, in every repo and environment, and which behaviour must survive? Code-reference scanners miss references, and vendors warn against trusting flag status alone.
3. Governance friction is real and user-voiced: approval on every change, approvals that do not apply themselves, roles that are too coarse, and manual copying of flag config between environments.
4. Flag creation at PR time, rollout babysitting and experiment setup are heavily vendor-validated (LaunchDarkly Release Autopilot covers all three) but I found little independent user complaint about them.
5. Two starter ideas have weak evidence in this slice: "roll out the winning variant after approval" and "explain which flags a user sees". Neither showed up as a stated user pain.

## Pain points

Ranked by strength of evidence multiplied by how often the work recurs.

### 1. Removing stale flags from code and archiving them

**The chore.** After a flag reaches 100%, someone has to find every usage, inline the winning branch, delete the dead branch and its tests, run checks, open a PR, get it merged, then archive the flag in the dashboard.

**Who and how often.** The engineer who shipped the feature, in theory once per flag. In practice it is batched into monthly or quarterly reviews or a "cleanup day", or never done.

**Evidence**

- AWS Marketplace review, 16 Nov 2026 (opened): flags left defaulting to true pile up, and "there is no good way of doing that using LaunchDarkly". https://aws.amazon.com/marketplace/reviews/reviews-list/B08PMS1MB8?page=15
- HN comment, 7 Nov 2026 (opened via API): removing dead flags has "always been a big pain point of mine with launch darkly"; the author built a tool that opens removal PRs. https://news.ycombinator.com/item?id=50400448 (API: https://hn.algolia.com/api/v1/search?tags=comment,story_50391145&hitsPerPage=100)
- HN comment, 9 Aug 2026 (opened via API): "engineers typically aren't great about cleaning up feature flags". https://news.ycombinator.com/item?id=49227875
- HN comment, 10 Jul 2023 (opened via API): even when LaunchDarkly and Datadog show a flag is unused, "getting a team to prioritise cleanup is difficult". https://news.ycombinator.com/item?id=36669622 (API: https://hn.algolia.com/api/v1/search?query=launchdarkly%20flags%20cleanup&tags=comment&hitsPerPage=30)
- LaunchDarkly professional-services guide (opened): recommends a quarterly cleanup day because "cleanup tickets tend to get deprioritized in favor of new work". https://launchdarkly-labs.github.io/ps-flag-book/platform-readiness/governance/flag-lifecycle.md
- PeerSpot Split cons (opened): flags that are not cleaned up add complexity and technical debt. https://www.peerspot.com/products/split-pros-and-cons
- Atlassian engineering post, 23 Sep 2026 (opened; internal flag system, not LaunchDarkly): describes a growing stale-flag backlog and says the work "requires codebase-specific knowledge that isn't easy to automate with a script". https://www.atlassian.com/blog/bitbucket/how-we-automated-ff-cleanup-with-agentic-pipelines
- Unverified: a G2 LaunchDarkly review saying stale flags pile up with no nudge to deprecate them (https://www.g2.com/products/launchdarkly/reviews/launchdarkly-review-8304584, 403); G2's Harness listing reportedly shows 13 reviews citing difficulty removing obsolete flags in Split; an AWS Marketplace review saying removal often means asking the original author; a LaunchDarkly blog post saying teams track flag debt in spreadsheets and manual Jira tasks.

**How people cope today.** Cleanup days, a cleanup ticket per feature epic, a second "removal PR" opened at feature time, on-call rotation picking flags off a list, home-built tools (see "Tools people built").

**Does the vendor automate it?** Yes, both.

- LaunchDarkly Vega / Release Autopilot auto-cleanup opens one PR per repo per flag. Details in "Vendor AI features".
- Harness FME cleanup templates open one PR per flag per pipeline run.
- Gaps visible in the docs: LaunchDarkly is GitHub-only, scheduled runs need a paid add-on, and it is not available in EU or federal instances. Merging the PR does not archive the flag. Harness handles one flag per execution and needs a raw Anthropic API key.

**Agent fit**

- Needs: flag platform API (flag list, per-environment state, last-evaluated data), repo read and PR write, CI results.
- Safe to automate: selecting candidates, searching code, drafting the PR, running tests, commenting on the ticket.
- Needs a human: merging the PR, and archiving the flag afterwards. Never delete; archive.
- Note: this is starter idea 3 and the most validated idea, but every vendor and several third parties already ship it. A hackathon entry here needs a differentiator; pain point 2 is the obvious one.

### 2. Proving a flag is safe to remove

**The chore.** Before touching a flag, cross-reference four things: evaluation data per environment, code references across every repo, dependencies (prerequisite flags), and whether the flag is really temporary or a permanent kill switch. Then decide which variation the code must keep.

**Who and how often.** Whoever does cleanup, once per flag. This is the step that makes cleanup slow and scary, so it is the reason cleanup gets skipped.

**Evidence**

- LaunchDarkly technical-debt guide (opened): do not archive on status alone; flags removed from code can still appear active; archiving a flag whose fallback is the old behaviour can silently revert behaviour; deleting a flag frees its key for reuse so code may hit the wrong flag. https://launchdarkly.com/docs/guides/flags/technical-debt.md
- HN comment, Nov 2026 (opened via API): "How do you know they're unused and can be cleaned up?" https://news.ycombinator.com/item?id=50400096
- ld-find-code-refs GitHub issues (opened via API): the scanner misses flags held in constants (#104), misses React camelCased keys (#86), misses some C# constants even with aliases (#390), reported zero references across 313 flags (#393), and hit a regex size limit at about 2,000 flags (#91). https://api.github.com/search/issues?q=repo:launchdarkly/ld-find-code-refs+is:issue&sort=comments&order=desc&per_page=40
- LaunchDarkly auto-cleanup docs (opened): Vega still opens a PR, with a warning, when a flag serves multiple variations or looks like a permanent control, and opens nothing if it finds no references. https://launchdarkly.com/docs/home/release-autopilot/autocleanup.md
- LaunchDarkly PS guide (opened): only flags marked temporary get stale detection, so a mislabeled flag is either wrongly flagged or never checked. https://launchdarkly-labs.github.io/ps-flag-book/platform-readiness/governance/flag-lifecycle.md
- Unverified: LaunchDarkly support article "How to investigate removed flags that appear active" (403); Harness cleanup skill advising a check of other repos before calling a flag unused.

**How people cope today.** Ask the original author, eyeball the dashboard, grep the repos, hope.

**Does the vendor automate it?** Partly. LaunchDarkly's MCP server has a `get-removal-readiness` tool returning safe, caution or blocked with evidence. Harness asks you to describe the selection criteria in a sentence and trusts the result.

**Agent fit**

- Needs: flag platform API (read-only is enough), read access to all repos that might reference the flag, optionally analytics for evaluation counts.
- Safe to automate: the whole thing. It is a read-only report: per-flag verdict, the evidence behind it, the variation to keep, the repos and files affected, and what is blocking.
- Needs a human: acting on the verdict.
- Note: a read-only "removal readiness" report is low-risk, easy to demo, and addresses the reason cleanup stalls. Semantic search by an LLM can catch the wrapped and aliased references that a regex scanner misses.

### 3. The recurring flag review: ownership, labels, tickets

**The chore.** A periodic meeting or rotation where someone walks the flag list, creates cleanup tickets, reassigns flags whose owner left or moved, fixes tags, and marks flags temporary or permanent.

**Who and how often.** A tech lead or platform engineer, monthly or quarterly. Per flag at creation: write the owner, expected removal date and dependencies into the description.

**Evidence**

- LaunchDarkly PS guide (opened): prescribes monthly or quarterly reviews to create cleanup tickets and reassign orphaned flags, plus a cleanup ticket attached to every flagged epic. https://launchdarkly-labs.github.io/ps-flag-book/platform-readiness/governance/flag-lifecycle.md
- LaunchDarkly technical-debt guide (opened): lists naming conventions, sprint or date tags, the permanent toggle, views with a maintainer, a "Flag Cleanup Day", and periodic testing of fallback values. https://launchdarkly.com/docs/guides/flags/technical-debt.md
- Atlassian post (opened): a Jira ticket is auto-created for each flag and a scheduled job queries Jira for stale ones. https://www.atlassian.com/blog/bitbucket/how-we-automated-ff-cleanup-with-agentic-pipelines
- HN comment, Nov 2026 (opened via API): toggles that outlive their epic "become immortal" and need tracking and alerts. https://news.ycombinator.com/item?id=50398680
- Unverified: LaunchDarkly blog on automated archival describing spreadsheets, manual Jira tasks and "archival days"; a third-party skill that scopes audits to a team using CODEOWNERS.

**How people cope today.** Calendar reminders, spreadsheets, Jira tickets, Slack alerts for flags ready to remove, tags by sprint.

**Does the vendor automate it?** Partly. LaunchDarkly has lifecycle stages, list filters, a flag-health metric, Slack alerts and a `launchdarkly-flag-discovery` audit skill. I found nothing that assigns an owner to an orphaned flag or files the tickets.

**Agent fit**

- Needs: flag platform API, repo (git blame and CODEOWNERS to infer an owner), ticket system, Slack.
- Safe to automate: the weekly digest, owner inference, drafting tickets, proposing tag and temporary/permanent fixes.
- Needs a human: accepting ownership reassignment and bulk metadata edits.
- Note: user-voiced evidence is thin; this is mostly vendor guidance saying teams should do it. It pairs naturally with pain point 2 as the input list.

### 4. Approval and permission friction on routine flag changes

**The chore.** Every flag change needs a reviewer, the approved change then has to be applied by hand, and people without the right role file a request or chase a PM.

**Who and how often.** Any engineer or PM changing targeting, per change. Daily in teams with approvals enforced on production.

**Evidence**

- AWS Marketplace review, financial services, 19 Nov 2026 (opened): "every flag change needs a reviewer" feels excessive for non-code changes, and an admin approval does not apply the change. https://aws.amazon.com/marketplace/reviews/reviews-list/B08PMS1MB8?page=15
- AWS Marketplace review, 13 Nov 2026 (opened): "The basic Reader, Writer, and Admin roles are too broad for our needs."; wants dev-only write access. Same URL.
- AWS Marketplace review, 20 Nov 2026 (opened): the web UI takes many clicks, so the reviewer uses the MCP integration instead. Same URL.
- HN comment, 24 Sep 2025 (opened via API; the author is pitching a product): toggling a flag means "talk to PM, worry about permissions, then context-switch back". https://news.ycombinator.com/item?id=45354678 (API: https://hn.algolia.com/api/v1/search?query=launchdarkly&tags=comment&hitsPerPage=60&numericFilters=created_at_i%3E1704067200)
- Harness FME MCP docs (opened): MCP changes are applied directly; approvers, approval workflows and audit logs are managed only in the UI. https://developer.harness.io/feature-management-experimentation/use-fme/release-agent/mcp-tools.md

**How people cope today.** Blanket approval rules, pinging approvers in Slack, custom roles on higher plans, or using MCP from the editor to avoid the UI.

**Does the vendor automate it?** Partly. LaunchDarkly ships a `launchdarkly-approval-requests` skill (request, follow up, apply) and a read-only `should-auto-approve` skill that rates a change low, medium or high risk. Harness's MCP path bypasses approvals, which is the opposite problem.

**Agent fit**

- Needs: flag platform API (change requests, audit log), Slack.
- Safe to automate: summarising the proposed change in plain language, estimating blast radius (which environments, how many users or segments), rating risk, nudging approvers, applying the change once approved.
- Needs a human: the approval itself. This fits the hackathon's "a human approves changes" criterion directly.
- Note: four independent user statements in a small sample. Not on the organisers' starter list.

### 5. Promoting flag config between environments, and drift

**The chore.** Recreate or copy a flag's targeting from dev to staging to production by hand, keep the environments consistent, and keep the SDK's in-code default in line with what the platform serves.

**Who and how often.** The engineer shipping the feature, per flag per environment. Drift checks are effectively never done.

**Evidence**

- AWS Marketplace review, 14 Nov 2026 (opened): "migrating flags between environments or projects is still a manual process". https://aws.amazon.com/marketplace/reviews/reviews-list/B08PMS1MB8?page=15
- HN comment, 10 Jul 2023 (opened via API): a Split user creates three flags per product (alpha, beta, rc) as a manual workaround for staged release. https://news.ycombinator.com/item?id=36671373 (API: https://hn.algolia.com/api/v1/search?query=split.io%20feature%20flags&tags=comment&hitsPerPage=40)
- LaunchDarkly ai-tooling README (opened): ships a `launchdarkly-flag-drift` skill that reconciles in-code SDK defaults with the LaunchDarkly default rule. https://raw.githubusercontent.com/launchdarkly/ai-tooling/main/README.md
- HN comment, 2 Sep 2026 (opened via API): a vendor incident made flags fall back to defaults and changed behaviour for many customers. https://news.ycombinator.com/item?id=49543137
- Pearl Health post (opened; Django Waffle, not LaunchDarkly or Split): an engineer deleted a flag in production instead of dev during cleanup and locked clinicians out for about 15 minutes; nothing alerted on the missing flag. https://www.pearlhealth.com/blog/the-high-seas-of-feature-flags-a-tale-of-blunder-plunder-and-waffles
- Unverified: LaunchDarkly's 20 Oct 2025 service disruption tied to an AWS us-east-1 outage.

**How people cope today.** Click through each environment, a production-coloured admin UI as a warning, Terraform for flag config in some teams.

**Does the vendor automate it?** Partly. LaunchDarkly has the drift skill and release plans that sequence environments. I found no evidence of an environment-diff report from either vendor in what I opened.

**Agent fit**

- Needs: flag platform API across environments, repo (to read SDK default values).
- Safe to automate: the diff report (flags that differ between environments, flags whose code default disagrees with the served value, flags present in one environment only).
- Needs a human: applying any promotion to production, ideally as a change request.
- Note: the fallback-value audit is a small, concrete, under-served check with an incident story behind it.

### 6. Deciding whether a PR needs a flag, then creating and wiring it

**The chore.** For each risky change: decide to flag it, check whether an existing flag covers it, create the flag with the right name, maintainer and tags, and wrap the code.

**Who and how often.** The PR author, per risky PR.

**Evidence**

- LaunchDarkly Release Autopilot post, 16 Nov 2026 (opened): says of flags that "each one still requires a person to create it" and that doing this by hand does not scale to agent-written code. https://launchdarkly.com/blog/release-autopilot-releases-that-run-themselves/
- LaunchDarkly ai-tooling README (opened): `should-flag-change`, `launchdarkly-flag-create`, `flag-and-release-change` skills. https://raw.githubusercontent.com/launchdarkly/ai-tooling/main/README.md
- AWS Marketplace review, 20 Nov 2026 (opened): flag changes in the UI take many clicks. https://aws.amazon.com/marketplace/reviews/reviews-list/B08PMS1MB8?page=15

**How people cope today.** By hand in the dashboard, or through an MCP server from the editor.

**Does the vendor automate it?** Yes. LaunchDarkly's change classifier comments on the PR with a recommendation, and after approval auto-flagging creates the flag and commits the wrapper to the same PR.

**Agent fit**

- Needs: repo and PR access, flag platform API (existing flags, create flag).
- Safe to automate: the recommendation comment, the proposed wrapper as a commit or suggestion.
- Needs a human: accepting the recommendation before the flag is created and the commit lands.
- Note: this covers starter ideas 1 and 2. The evidence is almost entirely the vendor's own framing. I found no user saying that creating flags is painful, only that the UI is click-heavy. Strong market signal, weak complaint signal.

### 7. Watching a rollout and rolling back

**The chore.** Ramp a flag in steps, watch error and latency dashboards between steps, and flip it off if something regresses.

**Who and how often.** The releasing engineer or on-call, per release.

**Evidence**

- LaunchDarkly Release Autopilot post (opened): describes "A team of humans babysitting it all the way to production". https://launchdarkly.com/blog/release-autopilot-releases-that-run-themselves/
- HN comment, 8 Oct 2026 (opened via API): in an AI SRE workflow, flag-flip remediation still waits for a person by default. https://news.ycombinator.com/item?id=50010775
- HN comment, Nov 2026 (opened via API): automated rollback in an in-house setup saved the team several times. https://news.ycombinator.com/item?id=50393827
- HN comment, Nov 2026 (opened via API): old toggles "get toggled years after they were supposed to be static", with Knight Capital as the cautionary case. https://news.ycombinator.com/item?id=50398680

**How people cope today.** Manual percentage bumps, dashboards open in another tab, kill switch on standby.

**Does the vendor automate it?** Yes. LaunchDarkly release plans (instant, progressive, guarded) with automatic rollback on a metric regression. Harness FME exposes kill, restore and reallocate through MCP and has significance-regression alerting.

**Agent fit**

- Needs: flag platform API (write), analytics or APM metrics.
- Safe to automate: proposing the next step with the metrics that justify it; pausing.
- Needs a human: each ramp to a wider audience, unless the team has opted into auto-advance. Rollback is the one action teams accept automated.
- Note: needs a metrics source to demo convincingly.

### 8. Experiment setup, readout and aftermath

**The chore.** Pick and define metrics, instrument events, write a hypothesis, configure the experiment, interpret results, ship the winner, and remove the losing code path.

**Who and how often.** PM, analyst and engineer, per experiment.

**Evidence** (thin)

- PeerSpot Split cons (opened): difficulty finding analytics and understanding setup at first; reporting and visualisation need work. https://www.peerspot.com/products/split-pros-and-cons
- HN comment, 10 Jul 2023 (opened via API): finished experiments leave zombie branches and tests that nobody removes; The Guardian blocked builds on expired experiments. https://news.ycombinator.com/item?id=36669622
- LaunchDarkly ai-tooling README (opened): six skills for experiment guide, setup, hypothesis grading, metric choice, metric creation and metric instrumentation. https://raw.githubusercontent.com/launchdarkly/ai-tooling/main/README.md
- Harness Release Agent docs (opened): "AI Summarize" explains metric and experiment results, with a warning that LLMs struggle with numerical precision. https://developer.harness.io/feature-management-experimentation/use-fme/release-agent.md

**How people cope today.** Not established by the evidence I found.

**Does the vendor automate it?** Setup and readout, yes. I found no vendor feature in the opened pages that ships the winning variant on approval; LaunchDarkly lists an `experiment-orchestration` skill for AWS DevOps Agent that runs a goal through an experiment and a rollout.

**Agent fit**

- Needs: flag platform API (experiments, results), analytics, repo for instrumentation and cleanup.
- Safe to automate: drafting the experiment, summarising results with the raw numbers attached, drafting the "ship winner" change and the cleanup PR.
- Needs a human: the ship decision, and a check of any numbers the model states.
- Note: starter idea 4 (roll out the winner after approval) has no direct user-complaint evidence in this slice. The aftermath, removing loser code, is really pain point 1 again.

### 9. Explaining what a user sees and why

**The chore.** Support or a PM asks why a customer does or does not have a feature; an engineer reads targeting rules across flags and environments to answer.

**Evidence** (weak)

- AWS Marketplace review, 21 Nov 2026 (opened): the rule-ordering hierarchy is not intuitive. https://aws.amazon.com/marketplace/reviews/reviews-list/B08PMS1MB8?page=15
- HN comment, 14 Aug 2023 (opened via API): a mobile team wanted a change history that non-developers could read. https://news.ycombinator.com/item?id=37127220
- LaunchDarkly ai-tooling README (opened): a `launchdarkly-flag-command` skill for quick flag lookups. https://raw.githubusercontent.com/launchdarkly/ai-tooling/main/README.md

**Agent fit.** Read-only and safe: flag platform API plus a user identifier. Starter idea 5. I found no one in this slice describing it as a recurring chore, so treat demand as unproven here.

## Starter ideas against the evidence

| Starter idea | Evidence in this slice | Already shipped by these vendors |
|---|---|---|
| Feature request to flagged rollout | Vendor framing only | LaunchDarkly Release Autopilot, `flag-and-release-change` |
| PR reviewer that wraps risky code in flags | Vendor framing only | LaunchDarkly change classifier and auto-flagging |
| Agent that opens PRs to remove stale flags | Strong, user-voiced, multi-source | LaunchDarkly Vega, Harness templates, several third parties |
| Roll out winning variant after approval | None found | Not found in opened pages |
| Bot that explains which flags a user sees | Weak | Lookup skill only |

Pains not on the starter list, with user-voiced evidence: removal-readiness verification (2), approval and permission friction (4), environment promotion and default drift (5).

## Vendor AI and automation features

### LaunchDarkly

- **Vega flag cleanup** (opened: https://launchdarkly.com/docs/home/flags/manage/flag-cleanup-vega.md). Started from a flag's menu or run daily per project. Checks whether the flag serves one variation across critical environments, searches connected GitHub repos, opens one PR per repo with the staleness analysis. If the flag is not stale it still opens the PR with a warning. GitHub only; not in EU or federal instances.
- **Release Autopilot auto-cleanup** (opened: https://launchdarkly.com/docs/home/release-autopilot/autocleanup.md). Scheduled mode picks temporary flags launched in every critical environment, oldest first, a limited number per day. Skips flags with an open or previously closed cleanup PR. Merging does not archive the flag; automatic archival is a separate beta setting. Scheduled runs stop if the member who saved the settings loses GitHub access.
- **Release Autopilot** (opened: https://launchdarkly.com/blog/release-autopilot-releases-that-run-themselves/, GA 16 Nov 2026). Five parts: change classifier (comments on a PR: new flag, reuse, already flagged, or no flag), auto-flagging (creates the flag and commits the wrapper after approval), release plans (instant, progressive, guarded), guarded releases (auto-rollback on metric regression), auto-cleanup.
- **Hosted MCP server** (opened: https://launchdarkly.com/docs/home/getting-started/mcp.md). Create, view and update flags, toggle per environment, edit targeting, experimentation and observability toolsets, `get-removal-readiness`. Guardrails are the client's "Run tool" confirmation and URL parameters that restrict toolsets and writes. No approval workflow described.
- **Agent skills** (opened: https://raw.githubusercontent.com/launchdarkly/ai-tooling/main/README.md). About 40 skills, including flag discovery, create, targeting, cleanup, drift, guarded rollout, approval requests, `should-flag-change`, `should-auto-approve`, experiment and metric setup, and auto-cleanup and auto-archival settings.
- Unverified: a flag-cleanup custom agent for GitHub Copilot; code references (`ld-find-code-refs`) extinction events described in the technical-debt guide but not opened separately.

### Harness FME (Split) and Harness Feature Flags

- **Automated feature flag cleanup templates** (opened: https://developer.harness.io/feature-management-experimentation/management-and-administration/automated-feature-flag-cleanup). Pipeline templates take a natural-language selection sentence, pull flag metadata through the Admin API, write candidates to a file, pause for a human to pick one, then clone the repo, inline the treatment and open a PR. One flag per run. Needs a raw Anthropic API key. An alternative "Feature Flag Cleanup" Worker Agent commits straight to a branch instead of opening a PR.
- **FME MCP tools** (opened: https://developer.harness.io/feature-management-experimentation/use-fme/release-agent/mcp-tools.md). Generic list, get, create, update, delete and execute over flags, flag definitions, segments, environments, metrics and experiments. Execute actions include kill, restore, reallocate, archive. Writes are applied directly. Rate limit about 20 Admin API requests per 10 seconds.
- **Release Agent** (opened: https://developer.harness.io/feature-management-experimentation/use-fme/release-agent.md). In-app chatbot answering from docs, plus "AI Summarize" for metric and experiment results. The page does not describe it taking actions. Uses OpenAI for summarisation.
- Unverified: `cleanup-feature-flags` and `manage-feature-flags` skills in a `harness-ai` repo.
- I found nothing specific to the older Harness Feature Flags module beyond G2 summary snippets.

## Tools people built themselves

- **featureflip** (opened via HN API): tracks dead flags and opens removal PRs; the author promotes it on HN. https://news.ycombinator.com/item?id=50400448
- **RM Flags**, 2023 (opened via HN API): removal automation where users typed in the flags to remove by hand; LaunchDarkly integration was planned. https://news.ycombinator.com/item?id=38159449
- **Atlassian agentic pipeline**, in use since April 2026 (opened): Jira ticket per flag, scheduled dispatcher, coding agent with a versioned cleanup skill, PR for an engineer to merge, ticket closes after archive. Stops and asks when the surviving branch is unclear. https://www.atlassian.com/blog/bitbucket/how-we-automated-ff-cleanup-with-agentic-pipelines
- **The Guardian** (opened via HN API, second-hand): expired experiments blocked the build. https://news.ycombinator.com/item?id=36669622
- Unverified: DoorDash multi-agent stale-flag cleanup from Jira ticket to PR; Uber Piranha; an Augment Code weekly-scan workflow; Tray.ai and Kestra templates that post stale-flag alerts to Slack and file Jira tickets.

## Pricing and complexity, one line

Pricing complaints are common (three of about twenty recent HN LaunchDarkly comments in one sample were pricing only) and Split is reportedly no longer sold standalone (unverified); neither points at a task, apart from an unverified claim that unarchived flags add cost.

## What I could not establish

- A first-hand, named-company postmortem of a LaunchDarkly or Split misconfiguration.
- Any first-hand Reddit evidence.
- User complaints about experiment stop decisions or shipping the winner.
- How much of the vendor automation above Flagsmith already has. That is outside this slice and worth checking before picking an idea.
