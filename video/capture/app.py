"""Record the real microblog /promo page (staging :3001 or production :3002) with Playwright video.

Shots (each writes video/captures/<shot>.mp4 + <shot>.clicks.json sidecar):
  b0-staging / b0-prod   960x1080 halves for the opening split (premium user, before promotion)
  b4-prod                1920x1080: production as a premium user, then as an anonymous visitor
  b6-prod                1920x1080: production after the undo (premium user)

Safety: the page DOM text is checked for secrets before and after every step; abort on any hit.
Usage: uv run python video/capture/app.py <shot>
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import CAPTURES, PROD, STAGING, ClickLog, secrets_in  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

import time as _t

# Flagsmith stores identity traits server-side, so each persona gets its own fresh identity per take
# (the app default uid "promo-anon" would keep a previously sent plan=premium trait).
_RUN = str(int(_t.time()))
PREMIUM = f"?plan=premium&uid=premium-{_RUN}"
ANON = f"?uid=visitor-{_RUN}"

SHOTS = {
    "b0-staging": dict(size=(960, 1080), steps=[("goto", STAGING + PREMIUM, "staging premium"),
                                                ("wait", 2.5), ("scroll", 520, 2.2), ("wait", 2.0),
                                                ("scroll", -520, 1.5), ("wait", 2.5)]),
    "b0-prod": dict(size=(960, 1080), steps=[("goto", PROD + PREMIUM, "prod premium"),
                                             ("wait", 2.5), ("scroll", 520, 2.2), ("wait", 2.0),
                                             ("scroll", -520, 1.5), ("wait", 2.5)]),
    "b4-prod": dict(size=(1920, 1080), steps=[("goto", PROD + PREMIUM, "prod premium user"),
                                              ("wait", 3.0), ("focus", "premium-banner"), ("wait", 2.5),
                                              ("scroll", 420, 1.5), ("wait", 1.5), ("scroll", -420, 1.0),
                                              ("goto", PROD + ANON, "prod anonymous visitor"), ("wait", 3.0),
                                              ("scroll", 420, 1.5), ("wait", 2.0)]),
    "b6-prod": dict(size=(1920, 1080), steps=[("goto", PROD + PREMIUM, "prod after undo"),
                                              ("wait", 3.0), ("scroll", 420, 1.5), ("wait", 2.5)]),
}


def check(page):
    leaked = secrets_in(page.inner_text("body"))
    if leaked:
        raise SystemExit(f"ABORT: secret(s) visible on page: {leaked}")


def smooth_scroll(page, dy: int, seconds: float):
    n = max(1, int(seconds * 30))
    for _ in range(n):
        page.mouse.wheel(0, dy / n)
        page.wait_for_timeout(int(1000 / 30))


def main(shot: str):
    spec = SHOTS[shot]
    w, h = spec["size"]
    raw_dir = CAPTURES / ".raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    log = None
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": w, "height": h}, record_video_dir=str(raw_dir),
                            record_video_size={"width": w, "height": h}, device_scale_factor=1)
        page = ctx.new_page()
        log = ClickLog()
        page.mouse.move(w / 2, h / 2)
        for st in spec["steps"]:
            kind = st[0]
            if kind == "goto":
                page.goto(st[1], wait_until="load")
                page.wait_for_selector("[data-testid=env-label]")
                check(page)
                log.mark("nav", url=st[1].replace("http://localhost", ""), note=st[2])
            elif kind == "wait":
                page.wait_for_timeout(int(st[1] * 1000))
            elif kind == "scroll":
                smooth_scroll(page, st[1], st[2])
                log.mark("scroll", dy=st[1])
            elif kind == "focus":
                loc = page.locator(f"[data-testid={st[1]}]")
                if loc.count():
                    box = loc.first.bounding_box()
                    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=15)
                    log.events.append({"t": round(__import__("time").monotonic() - log.t0, 3),
                                       "x": round(box["x"] + box["width"] / 2), "y": round(box["y"] + box["height"] / 2),
                                       "w": round(box["width"]), "h": round(box["height"]), "label": st[1]})
                else:
                    log.mark("absent", testid=st[1])
            check(page)
        page.screenshot(path=f"/tmp/{shot}.png")
        video = page.video
        ctx.close()
        raw = pathlib.Path(video.path())
        b.close()
    out = CAPTURES / f"{shot}.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-vf",
                    "fps=30,format=yuv420p", "-an", "-c:v", "libx264", "-crf", "16", str(out)], check=True)
    raw.unlink(missing_ok=True)
    log.save(CAPTURES / f"{shot}.clicks.json")
    print(out.relative_to(CAPTURES.parent.parent), len(log.events), "events")


if __name__ == "__main__":
    main(sys.argv[1])
