"""Edit decision list: which real capture plays when, anchored to words in the narration take.

Writes src/edl.json, consumed by the Remotion composition. Every segment is a window into a real
capture in video/captures/ (played at 1x, sped up for agent "thinking" waits, or held on a frame).
Anchors are phrases from docs/demo-script.md, resolved to seconds via the ElevenLabs alignment, so a
re-generated take re-times the cut automatically.

Segment: {src, at, dur, from, rate, layout}. rate 0 = hold on frame `from`.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
CAP = HERE.parent / "captures"
T = json.loads((HERE / "src" / "timing.json").read_text())
W = T["words"]
END = T["duration"]
TAIL = 4.0   # end card holds after the last word


def norm(s):
    return re.sub(r"[^\w']", "", s.lower())


def at(phrase: str, nth: int = 1) -> float:
    ws = [norm(x) for x in phrase.split()]
    hits = 0
    for i in range(len(W) - len(ws) + 1):
        if all(norm(W[i + k]["w"]) == ws[k] for k in range(len(ws))):
            hits += 1
            if hits == nth:
                return W[i]["start"]
    raise SystemExit(f"anchor not found: {phrase!r} #{nth}")


def beat(i):
    return T["beats"][i]


_dur_cache: dict[str, float] = {}


def clip_dur(src):
    if src not in _dur_cache:
        _dur_cache[src] = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(CAP / src)]).strip())
    return _dur_cache[src]


segs: list[dict] = []


def put(src, t0, t1, frm, rate=1.0, layout="full", note=""):
    """Show capture `src` from narration time t0 to t1, starting at clip time `frm`."""
    dur = round(t1 - t0, 3)
    assert dur > 0, (src, t0, t1)
    cd = clip_dur(src) - 0.07
    if rate == 0:
        segs.append(dict(src=src, at=t0, dur=dur, frm=min(frm, cd), rate=0, layout=layout, note=note))
        return
    play = min(dur, (cd - frm) / rate)
    segs.append(dict(src=src, at=t0, dur=round(play, 3), frm=frm, rate=rate, layout=layout, note=note))
    if play < dur - 1e-3:   # ran out of footage: hold the last frame
        segs.append(dict(src=src, at=round(t0 + play, 3), dur=round(dur - play, 3), frm=cd, rate=0,
                         layout=layout, note=note + " (hold)"))


# ---- B0: same app, twice ------------------------------------------------------------------------
b1s = beat(1)["start"]
put("b0-staging.mp4", 0, b1s, 1.9, layout="left", note="staging premium")
put("b0-prod.mp4", 0, b1s, 0.4, layout="right", note="prod premium")

# ---- B1: today, by hand (dashboard) -------------------------------------------------------------
t_again, t_override, b2s = at("opening it again"), at("And the override"), beat(2)["start"]
put("b1-dash.mp4", b1s, t_again, 3.0, note="staging app_editor-v2")
put("b1-dash.mp4", t_again, t_override, 9.5, note="switch to Production, open again")
put("b1-dash.mp4", t_override, b2s, 19.6, note="premium-banner Segment Overrides tab")

# ---- B2: diff via the agent ---------------------------------------------------------------------
t_ask, b3s = at("I ask Claude"), beat(3)["start"]
put("b2-agent.mp4", b2s, t_ask, 7.0, note="Claude Code + flag-promote MCP, ready")
put("b2-agent.mp4", t_ask, t_ask + 3.0, 12.95, note="typing the diff prompt")
put("b2-agent.mp4", t_ask + 3.0, t_ask + 3.0 + (35.3 - 15.95) / 5, 15.95, rate=5, note="agent working (5x)")
put("b2-agent.mp4", t_ask + 3.0 + (35.3 - 15.95) / 5, b3s, 36.6, rate=0, note="diff result")

# ---- B3: plan, refused apply, no approve tool, separation of duties -----------------------------
t_tool, t_even, t_hash = at("Look at its toolbox"), at("Even then"), at("bound to a hash")
b4s = beat(4)["start"]
x = b3s + (43.4 - 37.3) / 2
put("b2-agent.mp4", b3s, x, 37.3, rate=2, note="typing plan+apply prompt (2x)")
y = x + (66.6 - 43.4) / 8
put("b2-agent.mp4", x, y, 43.4, rate=8, note="agent working (8x)")
put("b2-agent.mp4", y, t_tool, 66.6, rate=0, note="apply refused: not approved")
put("b2-agent.mp4", t_tool, t_even, 68.5, note="/mcp -> flag-promote -> tools (no approve)")
put("b3-approve-apply.mp4", t_even, b4s, 2.3, note="approve --as mann refused; --as siddhesh approved")

# ---- B4: apply + verify + real impact -----------------------------------------------------------
t_prod, t_anon, b5s = at("And here's production"), at("An anonymous"), beat(5)["start"]
put("b3-approve-apply.mp4", b4s, t_prod, 12.1, note="apply, verify")
put("b4-prod.mp4", t_prod, t_anon, 2.0, note="prod premium user: perks")
put("b4-prod.mp4", t_anon, b5s, 14.3, note="prod anonymous visitor: no perks")

# ---- B5: drift void ----------------------------------------------------------------------------
t_runs, t_sched, b6s = at("When the approved plan runs"), at("The same check"), beat(6)["start"]
put("b5-dash.mp4", b5s, t_runs, max(2.7, 9.9 - (t_runs - b5s)), note="teammate edits prod page size -> 5")
put("b5-void.mp4", t_runs, t_sched, 2.5, note="apply -> VOIDED, names app_page-size")
put("b5-void.mp4", t_sched, b6s, 8.6, note="fp plan --help: --not-before")

# ---- B6: undo + ledger -------------------------------------------------------------------------
t_returns, t_ledger, b7s = at("production returns"), at("The ledger"), beat(7)["start"]
put("b6-undo.mp4", b6s, t_returns, 2.3, rate=max(1.0, (14.8 - 2.3) / (t_returns - b6s)),
    note="undo --as vedang, approve siddhesh, apply")
put("b6-prod.mp4", t_returns, t_ledger, 2.0, note="prod back to the old release")
put("b6-undo.mp4", t_ledger, b7s, 16.5, note="ledger with undo= link")

# ---- B7: flag management from the agent --------------------------------------------------------
t_toggle, b8s = at("toggle a flag"), beat(8)["start"]
put("b2-agent.mp4", b7s, t_toggle + 1.0, 78.5, rate=0, note="tool list: set_flag, tags, create/update/delete")
put("b7-set-flag.mp4", t_toggle + 1.0, b8s, 15.3, note="fp set-flag app_comments --on")

# ---- B8: end card (component, not a capture) -----------------------------------------------------
endcard = dict(at=b8s, dur=round(END + TAIL - b8s, 3))

out = {"fps": 30, "duration": round(END + TAIL, 3), "narration": "narration.mp3", "segments": segs,
       "endcard": endcard, "beats": [{k: b[k] for k in ("id", "start", "end")} for b in T["beats"]]}
(HERE / "src" / "edl.json").write_text(json.dumps(out, indent=1))
for s in segs:
    print(f'{s["at"]:7.2f} +{s["dur"]:5.2f}  {s["src"]:22s} from {s["frm"]:6.2f} x{s["rate"]:<4} {s["layout"]:5s} {s["note"]}')
print("end card", endcard, "total", out["duration"])
