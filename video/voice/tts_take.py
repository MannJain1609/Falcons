"""Synthesise the WHOLE narration as one continuous ElevenLabs take (voice: Eric).

Reads ELEVENLABS_API_KEY from the process environment only (never from a file, never logged).
Writes, per take N:
  video/voice/take-N.mp3              the audio
  video/voice/take-N.alignment.json   character-level timings from the API, used for
                                      scene boundaries (paragraph breaks) and captions
Usage:
  python video/voice/tts_take.py voices          # find the Eric voice id
  python video/voice/tts_take.py take N [--stability 0.4 --style 0.35]
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_tts_input import paragraphs  # noqa: E402

API = "https://api.elevenlabs.io/v1"
MODEL = "eleven_multilingual_v2"


def _key() -> str:
    k = os.environ.get("ELEVENLABS_API_KEY", "")
    if not k:
        sys.exit("ELEVENLABS_API_KEY is not set in the environment")
    return k


def _call(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        API + path, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"xi-api-key": _key(), "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:  # body never contains the key
        sys.exit(f"ElevenLabs HTTP {e.code}: {e.read().decode(errors='replace')[:400]}")


def voices() -> None:
    for v in _call("GET", "/voices").get("voices", []):
        labels = v.get("labels") or {}
        print(f"{v['voice_id']}  {v['name']:<40} {labels.get('use_case', '')} {labels.get('descriptive', '')}")


def find_voice(name: str) -> str:
    for v in _call("GET", "/voices").get("voices", []):
        if v["name"].split(" ")[0].strip(" -").lower() == name.lower():
            return v["voice_id"]
    sys.exit(f"voice {name!r} not found in this account")


def take(n: int, stability: float, style: float, similarity: float) -> None:
    text = "\n\n".join(paragraphs())
    vid = find_voice("Eric")
    body = {
        "text": text,
        "model_id": MODEL,
        "voice_settings": {"stability": stability, "similarity_boost": similarity,
                           "style": style, "use_speaker_boost": True},
    }
    res = _call("POST", f"/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128", body)
    mp3 = HERE / f"take-{n}.mp3"
    mp3.write_bytes(base64.b64decode(res["audio_base64"]))
    al = res.get("normalized_alignment") or res.get("alignment")
    meta = {"voice": "Eric", "voice_id": vid, "model": MODEL, "settings": body["voice_settings"],
            "text": text, "alignment": res.get("alignment"), "normalized_alignment": res.get("normalized_alignment")}
    (HERE / f"take-{n}.alignment.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    end = al["character_end_times_seconds"][-1] if al else float("nan")
    print(f"take {n}: {mp3.name} {mp3.stat().st_size // 1024} KiB, speech ends at {end:.1f}s, {len(text)} chars")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["voices", "take"])
    ap.add_argument("n", nargs="?", type=int, default=1)
    ap.add_argument("--stability", type=float, default=0.40)
    ap.add_argument("--style", type=float, default=0.35)
    ap.add_argument("--similarity", type=float, default=0.80)
    a = ap.parse_args()
    voices() if a.cmd == "voices" else take(a.n, a.stability, a.style, a.similarity)
