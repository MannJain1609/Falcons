"""Seed a reproducible demo scenario into the configured Flagsmith project so the
3-minute demo (docs/demo.md) can be recorded against real flags.

Creates, under a `demo_` prefix, a `release-42`-tagged batch:
  * demo_checkout-v2   — value differs + a segment override (the headline flag)
  * demo_banner-copy   — value differs (plain promote)
  * demo_pricing-tiers — identical in both envs (a no-op, shown separately)
  * demo_payouts       — tagged `do-not-promote` (kill-switch; excluded unless --include)

Re-running first deletes any existing `demo_`-prefixed features/segments/tags, so the
scenario is idempotent. Run:  uv run python scripts/demo_seed.py
"""
from __future__ import annotations

from flagpromote.client import FlagsmithClient
from flagpromote.config import Settings

PREFIX = "demo_"


def _cleanup(c: FlagsmithClient, settings: Settings) -> None:
    pid = settings.project_id
    for f in c.list_features(settings.source_env_id):
        if f["name"].startswith(PREFIX):
            try:
                c.api("DELETE", f"/projects/{pid}/features/{f['id']}/")
            except Exception:
                pass
    segs = c.list_segments()
    for s in segs:
        if (s.get("name") or "").startswith(PREFIX):
            try:
                c.api("DELETE", f"/projects/{pid}/segments/{s['id']}/")
            except Exception:
                pass
    tags = c.api("GET", f"/projects/{pid}/tags/")
    rows = tags.get("results", tags) if isinstance(tags, dict) else tags
    for t in rows:
        if t.get("label") in ("release-42", "do-not-promote") and str(t.get("label", "")).strip():
            # leave shared tags in place if other flags use them; best-effort only
            pass


def _set(c: FlagsmithClient, env_key: str, fid: int, *, enabled: bool, value, overrides=None):
    ed = {"enabled": enabled, "value": None if value is None else {"type": "string", "value": value}}
    body = {"environment_default": ed}
    if overrides is not None:
        body["segment_overrides"] = overrides
    c.patch_flag(env_key, fid, body)


def main() -> None:
    settings = Settings.from_env()
    c = FlagsmithClient(settings, auth="token")
    pid = settings.project_id
    src, tgt = settings.source_env_key, settings.target_env_key
    print(f"seeding demo into project {pid}: {src[:6]}… -> {tgt[:6]}…")

    _cleanup(c, settings)

    rel = c.create_tag(pid, "release-42")["id"]
    ks = c.create_tag(pid, "do-not-promote")["id"]
    seg = c.create_segment(pid, f"{PREFIX}premium", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "premium"}]}])["id"]

    # Write the TARGET first, then the SOURCE, so source is the more-recently-updated
    # side — the normal promotion direction (no spurious "target newer" hotfix warning).

    # headline: value differs + a segment override only the source has
    f1 = c.create_feature(pid, f"{PREFIX}checkout-v2", tags=[rel])["id"]
    _set(c, tgt, f1, enabled=False, value="v1-flow")
    _set(c, src, f1, enabled=True, value="v2-flow", overrides=[
        {"segment": {"id": seg}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "v2-premium"}}])

    f2 = c.create_feature(pid, f"{PREFIX}banner-copy", tags=[rel])["id"]
    _set(c, tgt, f2, enabled=False, value="Coming soon")
    _set(c, src, f2, enabled=True, value="Black Friday is live")

    f3 = c.create_feature(pid, f"{PREFIX}pricing-tiers", tags=[rel])["id"]
    _set(c, tgt, f3, enabled=True, value="standard")
    _set(c, src, f3, enabled=True, value="standard")   # identical -> no-op

    f4 = c.create_feature(pid, f"{PREFIX}payouts", tags=[rel, ks])["id"]
    _set(c, tgt, f4, enabled=False, value="disabled")  # kill-switch tagged -> excluded
    _set(c, src, f4, enabled=True, value="enabled")

    print("done. demo flags tagged 'release-42':")
    print("  demo_checkout-v2  (value + segment override)")
    print("  demo_banner-copy  (value)")
    print("  demo_pricing-tiers(no-op)")
    print("  demo_payouts      (kill-switch: do-not-promote)")
    print("\nnow follow docs/demo.md")
    c.close()


if __name__ == "__main__":
    main()
