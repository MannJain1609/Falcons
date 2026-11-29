"""Shared helpers for the OSS-app (microblog) scenario scripts.

Pass/fail for every scenario comes from these assertions plus Playwright reads of
the two running app instances (:3001 staging, :3002 prod). Flag Promote is driven
through the real `fp` CLI (subprocess); drift is injected through the Flagsmith
client the product itself uses.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

_ONBOARDING_RE = re.compile(r'data-testid="onboarding">([^<]*)<')

REPO = Path(__file__).resolve().parents[3]          # worktree root
SHOTS = Path(__file__).resolve().parents[1] / "screenshots"
SHOTS.mkdir(exist_ok=True)

STAGING = "http://localhost:3001/promo"
PROD = "http://localhost:3002/promo"

# Flag Promote client (same env the product reads) for drift injection / inspection.
sys.path.insert(0, str(REPO / "src"))
from flagpromote.client import FlagsmithClient          # noqa: E402
from flagpromote.config import Settings                 # noqa: E402

SETTINGS = Settings.from_env()


def fp(*args: str) -> subprocess.CompletedProcess:
    """Run the fp CLI in the worktree; return the completed process (any exit code)."""
    return subprocess.run(["uv", "run", "fp", *map(str, args)],
                          cwd=REPO, capture_output=True, text=True)


def fp_json(*args: str) -> dict:
    """Run an fp command with --json and parse the JSON (skips the leading env banner)."""
    p = fp(*args, "--json")
    out = p.stdout
    i = out.find("{")
    if i < 0:
        raise AssertionError(f"no JSON in `fp {' '.join(args)}` output:\n{out}\n{p.stderr}")
    return json.loads(out[i:])


def fp_rows(*args: str) -> list:
    """Run an fp command with --json that returns a JSON array (e.g. `ledger`)."""
    p = fp(*args, "--json")
    out = p.stdout
    i = out.find("[")
    if i < 0:
        raise AssertionError(f"no JSON array in `fp {' '.join(args)}` output:\n{out}\n{p.stderr}")
    return json.loads(out[i:])


def plan_id_of(*plan_args: str) -> tuple[str, dict]:
    payload = fp_json("plan", *plan_args)
    return payload["plan_id"], payload


def iso_in(seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


# -- Flagsmith drift / inspection --------------------------------------------
def _client() -> FlagsmithClient:
    return FlagsmithClient(SETTINGS, auth="token")


def _project_features(c) -> list[dict]:
    d = c.api("GET", f"/projects/{SETTINGS.project_id}/features/?page_size=200")
    return d.get("results", d) if isinstance(d, dict) else d


def feature_id(name: str) -> int:
    c = _client()
    try:
        return next(f["id"] for f in _project_features(c) if f["name"] == name)
    finally:
        c.close()


def drift_target(name: str, *, enabled: bool, value, vtype: str = "string") -> None:
    """Edit a flag on the Target (prod) env directly — simulating a racing dashboard edit."""
    c = _client()
    try:
        fid = next(f["id"] for f in _project_features(c) if f["name"] == name)
        ed = {"enabled": enabled,
              "value": None if value is None else {"type": vtype, "value": value}}
        c.patch_flag(SETTINGS.target_env_key, fid, {"environment_default": ed})
    finally:
        c.close()


def sample_onboarding(base_url: str, n: int, plan: str | None = None) -> Counter:
    """Hit /promo?uid=u{i} n times (distinct identities) and tally the multivariate
    onboarding variant the app renders. Behavioural check of promoted MV weights;
    stdlib only, so it adds no dependency to the worktree venv."""
    tally: Counter = Counter()
    for i in range(n):
        q = f"?uid=mvsample-{i}" + (f"&plan={plan}" if plan else "")
        with urllib.request.urlopen(base_url + q, timeout=10) as r:
            body = r.read().decode("utf-8", "replace")
        m = _ONBOARDING_RE.search(body)
        tally[m.group(1) if m else "(none)"] += 1
    return tally


# -- Playwright reads ---------------------------------------------------------
class Page:
    def __init__(self, pw_page):
        self._p = pw_page

    def testid(self, tid: str) -> str | None:
        loc = self._p.locator(f'[data-testid="{tid}"]')
        return loc.first.inner_text() if loc.count() else None

    def present(self, tid: str) -> bool:
        return self._p.locator(f'[data-testid="{tid}"]').count() > 0

    def count(self, tid: str) -> int:
        return self._p.locator(f'[data-testid="{tid}"]').count()

    def html(self) -> str:
        return self._p.content()

    def shot(self, name: str) -> Path:
        path = SHOTS / name
        self._p.screenshot(path=str(path), full_page=True)
        return path


class Browser:
    """Context manager yielding a function to load a url into a Page."""
    def __enter__(self):
        self._pw = sync_playwright().start()
        self._b = self._pw.chromium.launch()
        self._ctx = self._b.new_context()
        return self

    def load(self, url: str) -> Page:
        pg = self._ctx.new_page()
        pg.goto(url, wait_until="networkidle")
        return Page(pg)

    def __exit__(self, *exc):
        self._ctx.close(); self._b.close(); self._pw.stop()


# -- assertion bookkeeping ----------------------------------------------------
class Checks:
    def __init__(self, scenario: str):
        self.scenario = scenario
        self.rows: list[tuple[bool, str]] = []

    def check(self, ok: bool, desc: str) -> bool:
        self.rows.append((bool(ok), desc))
        print(f"  [{'PASS' if ok else 'FAIL'}] {desc}")
        return ok

    def done(self) -> int:
        passed = sum(1 for ok, _ in self.rows if ok)
        total = len(self.rows)
        verdict = "PASS" if passed == total else "FAIL"
        print(f"== Scenario {self.scenario}: {verdict} ({passed}/{total}) ==")
        return 0 if passed == total else 1
