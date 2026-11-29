"""Shared helpers for real Playwright captures. Secrets come from .env at runtime only.

Nothing here prints a key: `secrets_in()` returns the *names* of any secrets present in text.
"""
from __future__ import annotations

import json
import pathlib
import re
import time

from flagpromote.config import Settings

ROOT = pathlib.Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "video" / "captures"
DASH = "http://localhost:8000"
STAGING = "http://localhost:3001/promo"
PROD = "http://localhost:3002/promo"


def settings() -> Settings:
    return Settings.from_env()


def token() -> str:
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("FLAGSMITH_API_TOKEN="):
            return line.split("=", 1)[1].strip().strip("\"'")
    raise SystemExit("FLAGSMITH_API_TOKEN missing from .env")


def _secret_values() -> dict[str, str]:
    out = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            v = v.strip().strip("\"'")
            if len(v) >= 12 and ("KEY" in k or "TOKEN" in k):
                out[k] = v
    # the (fake) sensitive value the OSS seed gives app_api-token; read from the seed, not repeated here
    seed = (ROOT / "docs" / "oss-app" / "seed_app_flags.py").read_text()
    m = re.search(r'value="(sk_live_[^"]+)"', seed)
    if m:
        out["app_api-token seed"] = m.group(1)
    return out


def secrets_in(text: str) -> list[str]:
    """Names of secrets whose full value OR any 12-char prefix (UIs truncate) appears in text."""
    return [k for k, v in _secret_values().items() if v in text or v[:12] in text]


def secrets_redact(text: str) -> str:
    """Replace every secret (full value, then 12-char prefix) with <NAME>; for error messages."""
    for k, v in _secret_values().items():
        text = text.replace(v, f"<{k}>").replace(v[:12], f"<{k}>")
    return text


def dashboard_context(browser, record_dir: pathlib.Path | None = None, size=(1920, 1080)):
    kw = {"viewport": {"width": size[0], "height": size[1]}}
    if record_dir is not None:
        kw["record_video_dir"] = str(record_dir)
        kw["record_video_size"] = {"width": size[0], "height": size[1]}
    ctx = browser.new_context(**kw)
    ctx.add_cookies([{"name": "t", "value": token(), "domain": "localhost", "path": "/"}])
    return ctx


class ClickLog:
    """Sidecar of every click {t, x, y, label} in seconds from recording start (for auto-zoom)."""

    def __init__(self):
        self.t0 = time.monotonic()
        self.events: list[dict] = []

    def click(self, page, locator, label: str, pause_ms: int = 600):
        box = locator.bounding_box()
        if box:
            x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            page.mouse.move(x, y, steps=12)
            self.events.append({"t": round(time.monotonic() - self.t0, 3), "x": round(x), "y": round(y),
                                "w": round(box["width"]), "h": round(box["height"]), "label": label})
        locator.click()
        page.wait_for_timeout(pause_ms)

    def mark(self, label: str, **extra):
        self.events.append({"t": round(time.monotonic() - self.t0, 3), "label": label, **extra})

    def save(self, path: pathlib.Path):
        path.write_text(json.dumps({"events": self.events}, indent=1))
