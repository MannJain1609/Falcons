"""Record the real Flagsmith dashboard (localhost:8000) with Playwright video + click sidecar.

Shots:
  b1-dash   today's manual way: app_editor-v2 in Staging, then again in Production, then
            app_premium-banner's Segment Overrides tab in Production (the one you forget).
  b5-dash   a teammate edits production while a plan waits: app_page-size -> 5 -> Update.

Never expands the "Code example" panels (they embed the environment key). The features list is
always filtered with the Search box so app_api-token's (truncated) value never renders.
The page text is checked for secrets after every step; any hit aborts and deletes the take.
Usage: uv run python video/capture/dash.py <shot> [--explore]
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import CAPTURES, DASH, ClickLog, dashboard_context, secrets_in, secrets_redact, settings  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

S = settings()


class Shot:
    def __init__(self, page, log: ClickLog, explore: bool):
        self.page, self.log, self.explore, self.n = page, log, explore, 0

    def check(self):
        leaked = secrets_in(self.page.inner_text("body"))
        if leaked:
            raise SystemExit(f"ABORT: secret(s) visible on dashboard: {leaked}")

    def snap(self, name):
        self.n += 1
        if self.explore:
            self.page.screenshot(path=f"/tmp/dash/{self.n:02d}-{name}.png")

    def wait(self, s):
        self.page.wait_for_timeout(int(s * 1000))
        self.check()

    def click(self, loc, label, pause=700):
        loc.wait_for(state="visible", timeout=15000)
        self.log.click(self.page, loc, label, pause)
        self.check()
        self.snap(label)

    def open_env(self, key, label, search):
        # ?search= pre-filters the list, so the unfiltered list (with app_api-token) never renders
        self.page.goto(f"{DASH}/project/{S.project_id}/environment/{key}/features?search={search}",
                       wait_until="load")
        self.page.get_by_placeholder("Search").first.wait_for(timeout=20000)
        self.page.wait_for_timeout(1500)
        self.log.mark("nav", note=label)
        self.check()

    def search(self, text):
        box = self.page.get_by_placeholder("Search").first
        self.click(box, "search", 200)
        # replace the filter atomically: typing char by char would pass through prefixes such as
        # "app_" that match (and render) app_api-token's value
        box.fill(text)
        self.page.wait_for_timeout(1400)
        self.check()
        self.snap(f"search-{text}")

    def open_feature(self, name):
        self.click(self.page.get_by_text(name, exact=True).first, f"open {name}", 1600)

    def close_panel(self):
        self.page.keyboard.press("Escape")
        self.page.wait_for_timeout(900)
        self.check()


def b1(sh: Shot):
    sh.open_env(S.source_env_key, "Staging features", "app_editor-v2")
    sh.wait(1.5)
    sh.open_feature("app_editor-v2")
    sh.wait(2.5)
    sh.close_panel()
    # same flag, other environment: switch via the sidebar environment picker
    sh.click(sh.page.locator("[class*=control]").first, "environment picker", 900)
    sh.click(sh.page.get_by_text("Production", exact=True).first, "Production", 1800)
    sh.page.get_by_placeholder("Search").first.wait_for(timeout=20000)
    if sh.page.get_by_placeholder("Search").first.input_value() != "app_editor-v2":
        sh.search("app_editor-v2")
    sh.open_feature("app_editor-v2")
    sh.wait(2.5)   # let the side panel finish sliding in (it intercepts clicks while animating)
    # Flagsmith's built-in per-flag compare: shows Enabled + Value only (no segment overrides)
    sh.click(sh.page.get_by_text("Compare across environments").first, "Compare across environments", 1500)
    sh.wait(3.0)
    # the compare view ignores Escape: close the side panel with its X (top-right)
    sh.page.mouse.move(1884, 30, steps=12)
    sh.log.events.append({"t": round(__import__("time").monotonic() - sh.log.t0, 3), "x": 1884, "y": 30,
                          "w": 24, "h": 24, "label": "close panel"})
    sh.page.mouse.click(1884, 30)
    sh.page.wait_for_timeout(1200)
    sh.check()
    sh.search("app_premium-banner")
    sh.open_feature("app_premium-banner")
    sh.wait(1.2)
    sh.click(sh.page.get_by_role("button", name="Segment Overrides").first, "Segment Overrides tab", 1200)
    sh.wait(3.0)


def b5(sh: Shot):
    sh.open_env(S.target_env_key, "Production features", "app_page-size")
    sh.wait(1.5)
    sh.open_feature("app_page-size")
    sh.wait(1.0)
    panel = sh.page.locator(".modal-content, [role=dialog], .side-modal, .modal").last
    editor = panel.locator("textarea, [contenteditable=true], input[type=text]").first
    sh.click(editor, "value field", 300)
    # the value box is a code editor: select-all shortcuts are unreliable, so clear explicitly
    sh.page.keyboard.press("End")
    for _ in range(6):
        sh.page.keyboard.press("Backspace")
        sh.page.wait_for_timeout(90)
    sh.page.keyboard.type("5", delay=120)
    sh.wait(1.0)
    sh.snap("typed")
    sh.click(sh.page.get_by_role("button", name="Update Feature Value").first, "Update Feature Value", 1200)
    # Flagsmith may ask for confirmation
    confirm = sh.page.get_by_role("button", name="Confirm")
    if confirm.count() and confirm.first.is_visible():
        sh.click(confirm.first, "Confirm", 1200)
    sh.wait(2.5)
    sh.snap("after-update")


def main(shot: str, explore: bool):
    pathlib.Path("/tmp/dash").mkdir(exist_ok=True)
    raw_dir = CAPTURES / ".raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out = CAPTURES / f"{shot}.mp4"
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = dashboard_context(b, record_dir=raw_dir)
        page = ctx.new_page()
        log = ClickLog()
        sh = Shot(page, log, explore)
        ok = False
        try:
            {"b1-dash": b1, "b5-dash": b5}[shot](sh)
            ok = True
        except SystemExit:
            raise
        except Exception as e:  # never echo a URL with an env key
            page.screenshot(path=f"/tmp/dash/fail-{shot}.png")
            print("error:", type(e).__name__, secrets_redact(str(e))[:600])
        finally:
            video = page.video
            ctx.close()
            raw = pathlib.Path(video.path())
            b.close()
    if not ok:
        raw.unlink(missing_ok=True)
        raise SystemExit(1)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-vf",
                    "fps=30,format=yuv420p", "-an", "-c:v", "libx264", "-crf", "16", str(out)], check=True)
    raw.unlink(missing_ok=True)
    log.save(CAPTURES / f"{shot}.clicks.json")
    print(out.relative_to(CAPTURES.parent.parent), len(log.events), "events")


if __name__ == "__main__":
    main(sys.argv[1], "--explore" in sys.argv)
