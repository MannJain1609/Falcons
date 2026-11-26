"""Join the stage-two verdicts onto the curated problem statements and write FILTERED.md / filtered.json."""
import json, glob, os, collections
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.dirname(HERE)

cur = json.load(open(os.path.join(HERE, "problem-statements.json")))
clusters = {c["id"]: c for c in cur["clusters"]}
items = {x["id"]: x for f in glob.glob(os.path.join(SRC, "S*.json")) for x in json.load(open(f))}
verd = {}
for f in sorted(glob.glob(os.path.join(HERE, "verdicts-*.json"))):
    for v in json.load(open(f)):
        verd[v["id"]] = v
assert set(verd) == set(clusters), (sorted(set(clusters) - set(verd)), sorted(set(verd) - set(clusters)))

# Which surviving problem statements one tool would solve together (from the reviewers' combine_with notes).
TOOLS = [
 ("T1", "Approval gate and change journal for agent and script changes", "C1 C2 C3 C4 C5 C6 C7 C9"),
 ("T2", "Customer flag desk: explain, enable and audit what a customer has", "D1 D2 D3 D4 D5 D6"),
 ("T3", "Experiment guard: pre-flight, watch and close-out", "F1 F2 F3 F4 F5 F6 F7 F9 F11 F12"),
 ("T4", "Removal-impact check and flag cleanup", "A1 A2 A3 A4 A5 A6 A8"),
 ("T5", "Promote flags between environments, with drift detection and undo", "B1 B2 B3 B4"),
 ("T6", "Validate flag values before they go live", "B6"),
 ("T7", "Rollout operator: staged ramp, schedule and revert", "E6 E7"),
 ("T8", "Pull-request guard: flag wired and both states tested", "E1 E2 E3 E4 E5"),
 ("T9", "Kill-switch drill and propagation check", "D7"),
 ("T10", "Migration to Flagsmith with a parity check", "G1 G2"),
]
tool_of = {i: t for t, _, m in TOOLS for i in m.split()}
kept = {i for i, v in verd.items() if v["verdict"] != "drop"}
assert kept == set(tool_of), (sorted(kept - set(tool_of)), sorted(set(tool_of) - kept))

def rating(x):
    return (x or {}).get("rating", "?") if isinstance(x, dict) else str(x)
def note(x):
    return (x or {}).get("note", "") if isinstance(x, dict) else ""
def top_evidence(cid, n=4):
    ev = [e for m in clusters[cid]["member_ids"] for e in items[m].get("evidence", [])]
    ev.sort(key=lambda e: (not (e.get("first_hand") and e.get("verified")), not e.get("first_hand"), not e.get("verified")))
    seen, out = set(), []
    for e in ev:
        if e.get("url") in seen: continue
        seen.add(e.get("url")); out.append(e)
        if len(out) == n: break
    return out

counts = collections.Counter(v["verdict"] for v in verd.values())
L = ["# Filtered problem statements for Track 02", "",
     f"Stage two reviewed all {len(verd)} curated problem statements against five tests (real problem; not already solved by Flagsmith; "
     "an agent or tool working through Flagsmith's CLI, API or MCP server; possible on Free Cloud or open-source self-hosting; can be shown working). "
     "Build effort was not a test.", "",
     f"**Result: {counts['keep']} keep, {counts['keep-rescoped']} keep in a narrower form, {counts['drop']} drop.**", "",
     "Nothing here was tested against a live Flagsmith account. Each entry lists what still needs a live check.", "",
     "The surviving problem statements are grouped by the tool that would solve them together, as the reviewers recommended.", ""]
for tid, tname, m in TOOLS:
    L += [f"## {tid}. {tname}", ""]
    for cid in m.split():
        c, v = clusters[cid], verd[cid]
        L += [f"### {cid}. {c['title']} - {v['verdict'].upper()}", "",
              c["problem"], "",
              f"- **Verdict:** {v.get('one_line_reason','')}"]
        if v.get("rescope"):
            L.append(f"- **Narrowed to:** {v['rescope']}")
        L += [f"- **Real problem ({rating(v.get('real_problem'))}):** {note(v.get('real_problem'))}",
              f"- **Small-team fit ({rating(v.get('small_team_fit'))}):** {note(v.get('small_team_fit'))}",
              f"- **Track 02 fit ({rating(v.get('track02_fit'))}):** {note(v.get('track02_fit'))}",
              f"- **What Flagsmith does today:** {v.get('flagsmith_today','')}",
              f"- **What is still unsolved:** {v.get('remaining_gap','')}",
              f"- **What the agent does:** {v.get('what_the_agent_does','')}",
              f"- **Plan limits:** {v.get('plan_gating','')}",
              f"- **How to show it:** {v.get('demo','')}",
              f"- **Crowding:** {v.get('crowding','')}"]
        surf = v.get("flagsmith_surfaces") or []
        if surf:
            L.append("- **Flagsmith surfaces:**")
            for s in surf:
                L.append(f"  - {s.get('surface')}: `{s.get('name')}` - {s.get('used_for')} ({'checked' if s.get('verified') else 'NOT checked'})")
        unk = v.get("unknowns_to_test") or []
        if unk:
            L.append("- **Needs a live check:**")
            L += [f"  - {u}" for u in unk]
        L.append(f"- **Reviewer confidence:** {v.get('confidence','')}. Collected from {c['members']} statements across {len(c['slices'])} source slices; "
                 f"{c['evidence_first_hand']} first-hand evidence entries of {c['evidence_total']}.")
        L.append("- **Evidence (first-hand first):**")
        for e in top_evidence(cid):
            tag = "first-hand" if e.get("first_hand") else "second-hand"
            if not e.get("verified"): tag += ", unverified"
            sig = " ".join(str(e.get("signal","")).split())
            L.append(f"  - [{tag}] {e.get('url')} - {sig[:220]}")
        L.append("")
L += ["## Dropped", "", "| ID | Problem | Why |", "|---|---|---|"]
for cid in sorted((i for i, v in verd.items() if v["verdict"] == "drop"), key=lambda s: (s[0], int(s[1:]))):
    L.append(f"| {cid} | {clusters[cid]['title']} | {verd[cid].get('one_line_reason','').replace('|','/')} |")
L += ["", "## Set aside before review", "",
      "These collected statements were not sent to review because an agent or tool built on Flagsmith could not address them.", ""]
for s in cur["set_aside"]:
    L.append(f"- **{s['reason']}:** " + "; ".join(s["titles"]))
open(os.path.join(HERE, "FILTERED.md"), "w").write("\n".join(L) + "\n")
json.dump([{**{k: clusters[i][k] for k in ("id","theme","title","problem","member_ids","members","evidence_total","evidence_first_hand")},
            "tool": tool_of.get(i), **{k: v for k, v in verd[i].items() if k != "id"}} for i in clusters],
          open(os.path.join(HERE, "filtered.json"), "w"), indent=1)

print(dict(counts))
for tid, tname, m in TOOLS:
    print(f"\n{tid} {tname}")
    for cid in m.split():
        v, c = verd[cid], clusters[cid]
        print(f"  {cid:4}|{v['verdict'][:6]:6}|real:{rating(v.get('real_problem'))[:4]:4}|fit:{rating(v.get('track02_fit'))[:4]:4}|small:{rating(v.get('small_team_fit'))[:4]:4}|conf:{str(v.get('confidence'))[:4]:4}|fh:{c['evidence_first_hand']:3}| {c['title'][:70]}")
print("\nFILTERED.md", os.path.getsize(os.path.join(HERE, "FILTERED.md")) // 1024, "KB")
