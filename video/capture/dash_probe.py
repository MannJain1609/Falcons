"""Probe: can Playwright reach the Flagsmith dashboard via the token cookie, and is any key visible?

Prints only booleans. Screenshot goes to /tmp/dash/. Never prints a key or token.
"""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import settings, token, dashboard_context, secrets_in  # noqa: E402

from playwright.sync_api import sync_playwright

s = settings()
url = sys.argv[1] if len(sys.argv) > 1 else "features"
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = dashboard_context(b)
    pg = ctx.new_page()
    try:
        pg.goto(f"http://localhost:8000/project/{s.project_id}/environment/{s.source_env_key}/features",
                wait_until="load", timeout=30000)
        pg.wait_for_timeout(4000)
        pathlib.Path("/tmp/dash").mkdir(exist_ok=True)
        pg.screenshot(path="/tmp/dash/features.png")
        print("title:", pg.title())
        print("secrets visible in page text:", secrets_in(pg.inner_text("body")))
    except Exception as e:  # redact anything the error echoes
        print("error:", type(e).__name__, secrets_in(str(e)) or "(no secrets in message)")
    b.close()
