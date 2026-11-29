"""Derive beat boundaries + word timings from the ElevenLabs character alignment of the take.

Writes video/remotion/src/timing.json:
  {"duration": s, "beats": [{"id": "b0", "start": s, "end": s, "text": ...}],
   "words": [{"w": "Here's", "start": s, "end": s, "beat": 0}]}
Beats are the script paragraphs (blank-line separated in the TTS input), in order b0..b8.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "remotion" / "src" / "timing.json"

d = json.loads((HERE / "narration.alignment.json").read_text())
a = d["alignment"]
chars, st, en = a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]
text = "".join(chars)
assert text == d["text"], "alignment text mismatch"

dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                     "csv=p=0", str(HERE / "narration.mp3")]).strip())

beats, words = [], []
for bi, m in enumerate(re.finditer(r"[^\n]+(?:\n(?!\n)[^\n]+)*", text)):
    s, e = m.start(), m.end() - 1
    beats.append({"id": f"b{bi}", "start": round(st[s], 3), "end": round(en[e], 3), "text": m.group(0)})
    for w in re.finditer(r"\S+", m.group(0)):
        ws, we = m.start() + w.start(), m.start() + w.end() - 1
        words.append({"w": w.group(0), "start": round(st[ws], 3), "end": round(en[we], 3), "beat": bi})

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"duration": round(dur, 3), "beats": beats, "words": words}, indent=1))
for b in beats:
    print(f'{b["id"]}  {b["start"]:7.2f} - {b["end"]:7.2f}  ({b["end"]-b["start"]:5.1f}s)  {b["text"][:50]}')
print("audio duration", round(dur, 2), "words", len(words))
