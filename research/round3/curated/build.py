"""Merge the eight round-3 slice files into one de-duplicated list of problem statements.

The cluster map below was written by hand after reading every title; this script
checks that each collected statement is assigned exactly once, then writes:
  problem-statements.json  - every cluster with its members and aggregate counts
  INDEX.md                 - one row per cluster
  chunk-<X>.md             - full detail per theme, for the stage-two reviewers
"""
import json, glob, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)

CHUNKS = {
    "A": "Flag lifecycle and code hygiene",
    "B": "Environments, flags as code, validation",
    "C": "Approvals, agent safety, notifications, audit",
    "D": "Targeting, customers, support, verifying what is live",
    "E": "Developer workflow, testing, rollout, incidents, cost",
    "F": "Experimentation",
    "G": "Migration, onboarding, agent tooling, other",
}

# (id, title, problem, members)
CLUSTERS = [
 ("A1", "Nobody is told when a flag is stale or ready to remove",
  "A team finishes a rollout and the flag stays. The platform may mark it stale, but no owner is notified, no ticket is created, and building the list of cleanup candidates takes ad-hoc queries. Cleanup happens as an occasional manual sweep, or never.",
  "S2-06 S2-07 S3-28 S4-02 S8-19 S1-21 S6-24 S8-20"),
 ("A2", "Removing a finished flag from the code and the platform stops at a report",
  "Even when a stale flag is identified, someone still has to remove the code path, open the pull request and retire the flag. Tools stop at a list or an issue.",
  "S7-15 S5-31"),
 ("A3", "Code-reference scans miss flags behind wrappers, constants and generated names",
  "An engineer asks where a flag is used and gets an incomplete answer, because the scanner only matches literal keys in certain call patterns, is slow or noisy on large repositories, and works with GitHub only. A missed reference can produce a false 'safe to remove'.",
  "S5-05 S8-02 S4-03 S8-04 S8-03"),
 ("A4", "'Safe to remove' is judged on empty or misleading data",
  "Before deleting a flag an engineer needs to know nothing still depends on it. Usage data can be empty (analytics off), inflated (clients fetch every flag), or silent about dependents such as variants, segments and experiments, so a removal verdict can be wrong and the failure shows up late.",
  "S7-16 S5-33 S8-28 S3-43"),
 ("A5", "In-code fallback values disagree with what the platform serves",
  "Every flag read has a default in code. Those defaults drift from the dashboard value, and nobody finds out until the flag is deleted or the flag service is unreachable, when the fallback silently takes over.",
  "S6-17 S5-07 S7-17 S2-26"),
 ("A6", "Leftover segments, overrides, identities and experiment flags pile up after a rollout",
  "After a rollout or experiment ends, the temporary pieces stay behind: segment overrides, hand-picked identities, the winning rollout rule, the experiment's flag. Nobody inventories or clears them.",
  "S1-20 S3-14 S4-04"),
 ("A7", "Flag keys and values are unchecked strings in code",
  "Code refers to flags by bare string. A typo, a deleted or archived flag, or a wrong value type compiles and fails silently at runtime. Generated typed clients, where they exist, go stale.",
  "S1-38 S2-23 S4-14 S5-06 S8-07 S5-04 S8-06 S6-19 S3-26"),
 ("A8", "No trustworthy register of flags: purpose, owner, type and expiry",
  "Nobody can answer 'what flags do we have, why, and who owns each' without asking around. There is no in-repo or in-tool register that stays current.",
  "S6-22 S3-27 S3-48"),

 ("B1", "Copying a flag's full configuration between environments is manual",
  "To promote a flag from staging to production an engineer retypes its value, state, variant weights and segment overrides by hand, one flag at a time. Some teams keep private scripts for it.",
  "S1-01 S2-02 S8-14 S5-27 S4-06 S7-20"),
 ("B2", "Flag config drifts between separate projects or instances",
  "Teams that run several projects or several flag-server instances recreate shared flags and segments in each by hand and compare them by eye before a release.",
  "S2-01 S3-33 S1-18"),
 ("B3", "Flags managed as code drift from dashboard edits",
  "A team keeps flags in Terraform or Git for review, but people still edit in the dashboard, so state and reality diverge. Short of Terraform there is no light flags-as-code workflow with a preview step, and bringing existing flags under Terraform means hand-writing definitions.",
  "S1-04 S5-14 S8-11 S8-13 S2-05 S3-39 S8-12"),
 ("B4", "No snapshot, point-in-time view or undo for an environment's flag configuration",
  "Nobody can see what an environment's flags looked like at a past moment, take a snapshot before a risky change, or roll the whole environment back. Export and import do not round-trip reliably enough to serve as a backup.",
  "S1-39 S2-21 S2-03"),
 ("B5", "Per-pull-request preview environments have no matching flag configuration",
  "Teams with a preview deployment per pull request cannot give each one its own flag state without creating and deleting flag environments by hand.",
  "S2-25 S3-53 S8-31"),
 ("B6", "Flag values carrying JSON or config are saved without validation",
  "A flag whose value is JSON, a number or a config string can be saved with the wrong shape or content. The error surfaces at runtime in the application.",
  "S1-02 S2-22 S3-29 S4-29 S4-17 S5-26"),
 ("B7", "Changes that must happen together are made one flag at a time",
  "A release that needs several flags flipped together, across services or repositories, is done as separate manual edits. There is no way to freeze flag changes during a critical period.",
  "S1-35 S6-23 S2-37"),

 ("C1", "No approval step or change history on free, open-source and homegrown setups",
  "Approvals and audit history sit on paid plans. Small teams on free tiers, open-source installs or homemade flags improvise with chat messages and git, and seat limits turn one or two people into gatekeepers.",
  "S1-34 S6-25 S4-07 S6-07"),
 ("C2", "Scripts and agents cannot route changes through the approval workflow",
  "A team that requires approval for flag changes finds that changes made by API key, CLI or agent either fail or bypass the approval. Approval requests created by agents are missing fields, hard to read, and hard to track.",
  "S1-11 S5-16 S7-06 S1-10 S1-12"),
 ("C3", "Agent writes to production are not gated, scoped or environment-aware",
  "An agent connected to the flag platform holds a broad key, can write to production as easily as to development, can switch off the approval meant to gate it, and sometimes acts on the wrong project or environment. Blanket approval prompts get disabled.",
  "S7-05 S2-15 S7-04 S4-19 S3-34 S7-11"),
 ("C4", "Agent and scripted changes cannot be previewed, and can silently wipe configuration",
  "A change made by an agent or a script is applied without a preview or readable diff. Update calls replace instead of merge, wiping rules or overrides, and people, scripts and agents overwrite each other's edits or collide with a running rollout.",
  "S5-17 S7-07 S1-05 S4-16 S3-24 S5-30 S5-29"),
 ("C5", "Flag-change notifications and webhooks do not say what changed",
  "Teammates hear that 'a flag was updated' with no before and after, or hear nothing for whole classes of change (segments, identities, projects). Webhook payloads cannot tell a new flag from an edit, and failed deliveries are silent.",
  "S2-20 S8-15 S1-08 S4-01 S8-22 S1-09 S1-06 S3-31 S3-08 S8-16 S3-49 S8-25"),
 ("C6", "The reason for a change is not recorded where teammates look",
  "The audit trail shows that something changed, not why, and an agent's rationale lives in a chat transcript nobody else sees. Asking 'what changed and who changed it' has no direct answer.",
  "S5-15 S7-30 S7-10"),
 ("C7", "Team conventions for new flags are not enforced at creation",
  "Naming rules, required tags, an owner, a type and an expiry date depend on memory. Flags created by an agent skip them, so a human finishes the job in the dashboard.",
  "S1-27 S2-19 S5-25 S8-23 S7-12 S2-14 S4-45 S3-02"),
 ("C8", "Keys and tokens used by automation are broad and long-lived",
  "Automation needs an organisation-admin key because nothing narrower exists on the plans small teams use. Keys are long-lived and poorly tracked.",
  "S1-29 S2-33 S8-33 S5-35 S1-28 S7-35"),
 ("C9", "Asking about or approving a flag change means leaving chat",
  "Chat integrations only notify. Reading a flag's state, flipping it, or approving a pending change means opening the dashboard.",
  "S8-17 S8-18 S7-33"),

 ("D1", "Finding out why a user gets a flag value, or what a customer has switched on",
  "Support, success and engineering staff are asked 'why does this customer see this?' Answering takes many clicks, an engineer, or a guess; there is no one place that lists everything a customer or tenant has and the reason for each.",
  "S1-03 S1-36 S2-13 S4-11 S5-20 S6-09 S7-08 S3-35"),
 ("D2", "Per-customer enablement and beta lists are maintained by hand",
  "Turning a feature on for one customer or a beta group means pinging an engineer, who edits a targeting list. Lists are copied from trackers or spreadsheets, changing one entry by API is awkward, and nobody reviews who is on them.",
  "S6-08 S5-23 S2-17 S4-43 S1-19"),
 ("D3", "Account- and plan-level entitlements built on flags drift from billing",
  "B2B teams use flags to gate features by customer account or plan. Targeting a whole account is awkward, and what the flags grant drifts from what the customer pays for.",
  "S5-22 S2-18 S6-10 S4-25"),
 ("D4", "Targeting by behaviour or by data held in another system",
  "A team wants to target users by what they did or by data in a CRM or warehouse. The workaround is exporting a list and re-uploading it.",
  "S4-26"),
 ("D5", "Nobody checks that a targeting change reaches the intended users",
  "Segment rules are fiddly to write. A rule can be contradictory, unreachable or broader than intended, and nothing shows which flags a segment edit will affect or which users a change will actually reach before it is live.",
  "S7-09 S4-12 S3-21 S2-08 S1-33 S5-21 S1-17 S2-09"),
 ("D6", "Seeing a variant as yourself without changing it for everyone",
  "A developer, QA engineer or product manager who wants to see one variant in a shared environment has to edit the real targeting. There is no in-app toolbar, shareable preview link or override that reaches server-side code.",
  "S4-13 S5-03 S6-16 S8-08 S8-09 S8-32"),
 ("D7", "The dashboard says one thing and users get another; kill switches are never exercised",
  "A flag is flipped and the application does not react, or local and remote evaluation disagree, while health checks stay green. A kill switch that has never been tested may be slow or broken when it is needed.",
  "S2-36 S2-35 S4-10 S3-32 S1-32 S4-22 S6-18"),

 ("E1", "Setting up known flag states for tests, CI and local runs is hand-rolled",
  "Tests and local runs depend on live flag state or the vendor's cloud. Each team writes its own fake client, mock or seeding script to get a known state.",
  "S5-01 S5-02 S8-10 S1-16 S2-24 S2-04"),
 ("E2", "Flagged code ships with one state untested",
  "A feature goes out behind a flag with only the 'on' path (or only the 'off' path) tested. The other state breaks when the flag is flipped.",
  "S6-15"),
 ("E3", "Pull requests, tickets and editors do not show the flags a change touches",
  "A reviewer cannot see which flags a diff adds, reads or removes, or their current state. Linking a flag to its ticket and pull request is manual, and there is no editor integration.",
  "S8-01 S1-37 S8-05 S8-21"),
 ("E4", "Deciding whether a change deserves a flag",
  "Small teams have no rule for which changes go behind a flag. It is decided ad hoc at review time, or not at all.",
  "S6-02 S7-13 S2-16"),
 ("E5", "From ticket to flag, code and rollout plan is assembled by hand",
  "Going from a feature request to a created flag, wired code and a rollout plan is several manual steps, with launch preconditions kept in one person's head. Agents that create a flag stop there, and the flag is never evaluated.",
  "S7-14 S4-15 S6-28"),
 ("E6", "A gradual rollout is manual steps, and nothing stops it when errors rise",
  "Ramping a feature means repeating the same edit at each percentage, watching dashboards, and reverting by hand if someone notices a problem. An alert cannot turn a flag off, and a plain rollout has no metric read-out.",
  "S1-22 S4-09 S2-30 S7-18 S4-08 S8-24 S6-11 S3-22"),
 ("E7", "Timed and scheduled flag changes need a paid plan or someone at the keyboard",
  "A launch at a set time, a recurring change, or a staged schedule needs a paid feature or a person online at that moment. Scheduled changes sometimes misfire and nobody verifies the outcome.",
  "S2-29 S1-31 S8-29 S7-19 S5-28 S3-42"),
 ("E8", "Flag changes are not visible next to errors and monitoring during an incident",
  "When something breaks, the on-call engineer cannot see recent flag changes beside error and performance data, and an error report does not show which flags that user had.",
  "S1-07 S5-32 S8-34 S2-32 S1-40"),
 ("E9", "Cannot tell what is driving metered flag usage and cost",
  "Bills and quotas are tied to request counts. Teams cannot see which code path or client is generating the requests, are surprised by spikes, and write scripts to investigate.",
  "S4-20 S1-30 S6-06 S5-34 S3-36"),

 ("F1", "Nothing checks an experiment's setup before it launches",
  "An experiment can start with a wrong event name, events that never reach the warehouse, a variant that is not served, or an identity that changes at login. Checking each variant by hand is slow and usually skipped, so the problem is found days later.",
  "S3-01 S7-23 S5-11 S3-52 S1-24 S5-10 S6-14 S3-11 S4-24 S1-25"),
 ("F2", "No way to tell beforehand whether traffic supports a test, or how long it must run",
  "A team with modest traffic cannot tell whether an A/B test can reach a conclusion, how many users it needs, or when it is fair to stop. Duration is a guess.",
  "S3-03 S6-12 S4-36 S7-22"),
 ("F3", "Nobody watches a running experiment",
  "Once launched, an experiment is left alone. One collecting no data, sending traffic to a clear loser, or ready to stop is noticed only when someone remembers to look.",
  "S4-33 S3-06 S3-04 S4-31 S7-26"),
 ("F4", "Diagnosing an uneven split or polluted exposure count is detective work",
  "When the tool warns that the traffic split is off or users were exposed to several variants, finding the cause means slicing data by hand.",
  "S3-07 S4-34 S7-25"),
 ("F5", "Changing or restarting a running experiment loses data or biases it",
  "Editing variants, weights or targeting mid-run can quietly invalidate results, and there is no record of what changed. Starting again cleanly after a broken setup, or re-running a past experiment, means rebuilding it by hand.",
  "S1-23 S3-12 S4-35 S3-13 S4-40"),
 ("F6", "Turning results into a decision and a record is manual",
  "A results page has to be read by someone without statistics training, turned into ship, iterate or stop, and written up. Significance is misread or called early, the decision record is skipped, and ending the experiment has side effects on live users that are not obvious.",
  "S6-13 S3-05 S3-15 S7-28 S4-05"),
 ("F7", "Experiment results and lessons do not reach people outside the tool",
  "Stakeholders see results only when someone reports them by hand. There is no overview of what ran, what won and what was learned, and automation cannot write findings back onto the experiment.",
  "S3-16 S4-41 S8-30 S3-18 S7-29 S3-19"),
 ("F8", "Slicing, exporting and re-analysing experiment results",
  "Breaking results down by segment, getting raw data out for independent analysis, or measuring impact after the test has ended means rebuilding the analysis elsewhere.",
  "S4-37 S3-46 S3-17 S4-44 S3-23 S2-12"),
 ("F9", "Experiment metrics break silently, are rebuilt each time, or cannot be expressed",
  "Metric definitions break when underlying data changes, the same metrics are re-created for every experiment, and some metrics a team cares about cannot be defined.",
  "S3-09 S4-38 S4-39 S3-45"),
 ("F10", "Concurrent experiments share users and nobody can see it",
  "Two experiments running at once may interfere, and nothing shows the overlap.",
  "S3-20 S4-32"),
 ("F11", "A first experiment stalls on wiring and on the flag-versus-experiment model",
  "A team trying its first A/B test gets stuck connecting data, assigning users and understanding how a flag relates to an experiment.",
  "S3-10 S4-42 S2-31"),
 ("F12", "Agents cannot run the experiment lifecycle, and report stale numbers",
  "An agent can create an experiment but cannot start, pause, complete or refresh it, and when it reads results it may return figures that are out of date or truncated without saying so.",
  "S7-24 S3-25 S4-18 S7-27"),
 ("F13", "Choosing what to test and writing a testable hypothesis",
  "Experiment ideas and their priority live outside the tool, and hypotheses are written loosely or not at all.",
  "S7-21 S3-51"),
 ("F14", "Non-engineers cannot run page tests without an engineer",
  "A marketer who wants to test a headline or page layout needs an engineer to build each variant.",
  "S4-30 S3-47"),

 ("G1", "Outgrowing env-var, YAML or database-table flags and migrating by hand",
  "A small team starts with flags in environment variables, a config file or a table, outgrows it, and then moves every flag and call site to a platform by hand.",
  "S6-04 S3-38"),
 ("G2", "Switching flag vendors means rewriting call sites and re-creating flags",
  "Moving from one flag tool to another means inventorying flags, re-creating them, and rewriting every SDK call. Importers exist only for some sources and can silently change behaviour.",
  "S6-05 S5-12 S8-27 S7-32 S2-34 S1-26 S8-26 S5-13 S2-27"),
 ("G3", "Long path from sign-up to a first working flag",
  "A new user has to choose a tool, install and configure the SDK, and get one flag working. Coding agents wire the SDK wrongly without vendor guidance.",
  "S6-03 S7-31 S3-41 S6-01"),
 ("G4", "No packaged agent workflows for Flagsmith; the MCP server lacks intent-level tools",
  "Every team writes its own agent instructions for Flagsmith. Simple intents take multi-call sequences that agents get wrong, whole areas are missing from the MCP server and CLI, tool catalogues crowd the agent's context, and missing capabilities fail quietly.",
  "S7-01 S1-13 S7-02 S7-03 S7-34 S1-15 S7-37 S7-36 S5-18"),
 ("G5", "Rolling out a model or prompt change with a quality signal",
  "A team shipping an AI feature wants to roll out a new model or prompt gradually and judge it on a quality measure, not only on errors.",
  "S6-21"),
 ("G6", "User data is sent to the flag vendor without anyone reviewing it",
  "Traits and identifiers are passed to the flag service for targeting, and nobody reviews what personal data is leaving.",
  "S6-26"),
 ("G7", "Flag tools show evaluations, not whether a feature was adopted",
  "After a rollout a team can see that a flag was evaluated, not whether customers actually used the feature.",
  "S5-24"),
]

SET_ASIDE = {
 "Targeting features missing from the product itself (operators, stickiness, dependencies, app-version targeting)":
   "S2-10 S2-11 S2-40 S4-27 S4-28 S3-44 S2-28",
 "SDK and runtime behaviour (server rendering, late identity, many workers, multiple projects, OpenFeature exposure standard, shell use)":
   "S5-08 S4-23 S6-20 S5-09 S4-21 S5-36 S3-40 S2-39",
 "Cost and effort of self-hosting":
   "S2-41 S6-27 S3-37 S3-50",
 "Quality of the vendor's API, CLI and docs":
   "S1-14 S2-38 S5-19",
 "Non-engineers editing flags in file-based tools (Flagsmith has a dashboard)":
   "S3-30",
}

# ---- load
items = {}
for f in sorted(glob.glob(os.path.join(SRC, "S*.json"))):
    for x in json.load(open(f)):
        items[x["id"]] = x

assigned = collections.Counter()
for _, _, _, m in CLUSTERS:
    assigned.update(m.split())
for m in SET_ASIDE.values():
    assigned.update(m.split())
missing = sorted(set(items) - set(assigned))
unknown = sorted(set(assigned) - set(items))
dupes = sorted(k for k, v in assigned.items() if v > 1)
assert not missing and not unknown and not dupes, (missing, unknown, dupes)

RANK = {"strong": 3, "moderate": 2, "weak": 1}
def first(s):
    return str(s or "unknown").split()[0].strip(" -,:;").lower()

out = []
for cid, title, problem, m in CLUSTERS:
    mem = [items[i] for i in m.split()]
    ev = [e for x in mem for e in x.get("evidence", [])]
    out.append({
        "id": cid, "theme": CHUNKS[cid[0]], "title": title, "problem": problem,
        "member_ids": m.split(),
        "slices": sorted({i.split("-")[0] for i in m.split()}),
        "members": len(mem),
        "evidence_total": len(ev),
        "evidence_first_hand": sum(1 for e in ev if e.get("first_hand")),
        "evidence_first_hand_verified": sum(1 for e in ev if e.get("first_hand") and e.get("verified")),
        "strongest_member_rating": max((x.get("evidence_strength", "weak") for x in mem), key=lambda s: RANK.get(s, 0)),
        "member_ratings": dict(collections.Counter(x.get("evidence_strength", "?") for x in mem)),
        "small_team_relevance": dict(collections.Counter(first(x.get("small_team_relevance")) for x in mem)),
        "flagsmith_status": dict(collections.Counter(x.get("flagsmith_status", "unknown") for x in mem)),
        "agent_addressable": dict(collections.Counter(x.get("agent_addressable", "?") for x in mem)),
        "vendors": sorted({v for x in mem for v in x.get("vendors_affected", [])}),
    })
json.dump({"clusters": out,
           "set_aside": [{"reason": r, "member_ids": m.split(),
                          "titles": [items[i]["title"] for i in m.split()]} for r, m in SET_ASIDE.items()]},
          open(os.path.join(HERE, "problem-statements.json"), "w"), indent=1)

# ---- index
L = ["# Curated problem statements (stage one, de-duplicated)", "",
     f"{len(items)} collected statements from eight slices merged into {len(out)} problem statements; "
     f"{sum(len(m.split()) for m in SET_ASIDE.values())} set aside as not addressable by an agent or tool built on Flagsmith.", "",
     "Columns: members = collected statements merged in; slices = how many of the eight independent source slices raised it; "
     "first-hand = evidence entries where a user describes their own need (verified ones in brackets).", ""]
for k, name in CHUNKS.items():
    L += [f"## {k}. {name}", "", "| ID | Problem | Members | Slices | Evidence | First-hand |", "|---|---|---|---|---|---|"]
    for c in out:
        if c["id"][0] == k:
            L.append(f"| {c['id']} | {c['title']} | {c['members']} | {len(c['slices'])} | {c['evidence_total']} | {c['evidence_first_hand']} ({c['evidence_first_hand_verified']}) |")
    L.append("")
L += ["## Set aside at curation", ""]
for r, m in SET_ASIDE.items():
    L.append(f"- **{r}:** " + "; ".join(f"{i} {items[i]['title']}" for i in m.split()))
open(os.path.join(HERE, "INDEX.md"), "w").write("\n".join(L) + "\n")

# ---- chunk files for reviewers
def clip(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"

for k, name in CHUNKS.items():
    L = [f"# Chunk {k}: {name}", "",
         "Each problem statement below merges several collected statements (the members). "
         "Up to six evidence entries are shown per member, first-hand and verified ones first; "
         "the full entries are in the slice files `../S*.json` under the member ID.", ""]
    for cid, title, problem, m in CLUSTERS:
        if cid[0] != k:
            continue
        L += [f"## {cid}. {title}", "", problem, ""]
        for i in m.split():
            x = items[i]
            L += [f"### {i} - {x['title']}",
                  f"- Problem: {clip(x.get('problem'), 600)}",
                  f"- Who: {clip(x.get('who'), 200)} | Frequency: {x.get('frequency')} | Small-team relevance: {clip(x.get('small_team_relevance'), 120)}",
                  f"- Today: {clip(x.get('current_workaround'), 300)}",
                  f"- Rated {x.get('evidence_strength')}: {clip(x.get('evidence_note'), 250)}",
                  f"- Flagsmith ({x.get('flagsmith_status')}): {clip(x.get('flagsmith_note'), 400)}",
                  f"- Competitors: {clip(x.get('competitor_solutions'), 400)}",
                  f"- Agent ({x.get('agent_addressable')}): {clip(x.get('agent_angle'), 400)}"]
            ev = sorted(x.get("evidence", []), key=lambda e: (not e.get("first_hand"), not e.get("verified")))
            L.append(f"- Evidence ({len(ev)} entries):")
            for e in ev[:6]:
                tag = ("first-hand" if e.get("first_hand") else "second-hand") + ("" if e.get("verified") else ", UNVERIFIED")
                L.append(f"  - [{tag}; {e.get('vendor')}; {e.get('date')}] {e.get('url')} - {clip(e.get('signal'), 260)}")
            L.append("")
    open(os.path.join(HERE, f"chunk-{k}.md"), "w").write("\n".join(L) + "\n")

print("collected", len(items), "clusters", len(out), "set aside", sum(len(m.split()) for m in SET_ASIDE.values()))
for k in CHUNKS:
    p = os.path.join(HERE, f"chunk-{k}.md")
    n = sum(1 for c in out if c["id"][0] == k)
    print(k, n, "clusters", sum(c["members"] for c in out if c["id"][0] == k), "members", os.path.getsize(p) // 1024, "KB")
