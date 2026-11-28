"""Seed the OSS-app (microblog) flags into the configured Flagsmith project.

Creates six `app_`-prefixed flags, each with a "new" state in Source (staging) and
an "old" state in Target (prod), so promotion has something real to move. Idempotent:
re-running deletes the existing `app_`-prefixed features and the `app_premium` segment
first. Run from the Falcons repo with the project venv:

    uv run python research/oss-app/seed_app_flags.py

Flag -> UI mapping (see app/promo/routes.py in the microblog):
  app_editor-v2    bool+string   editor banner + copy          (basic promote, flow 1)
  app_comments     bool, KILL    comments section on/off       (kill-switch, flow 10)
  app_premium-banner bool+seg    banner for plan=premium only  (segment copy + verify)
  app_page-size    integer       feed item count               (value typing round-trip)
  app_onboarding   multivariate  signup variant A/B/C          (MV weight copy, flow 4)
  app_api-token    secret string read server-side, never shown (masking, flow 33)
"""
from __future__ import annotations

from flagpromote.client import FlagsmithClient
from flagpromote.config import Settings

PREFIX = "app_"


def _rows(d):
    return d.get("results", d) if isinstance(d, dict) else d


def _project_features(c: FlagsmithClient, pid: int) -> list[dict]:
    """List all project features (env-independent). The origin/main client exposes only
    env-scoped list_features(); the project features endpoint carries the same id/name/tags."""
    return _rows(c.api("GET", f"/projects/{pid}/features/?page_size=200"))


def _tags(c: FlagsmithClient, pid: int) -> list[dict]:
    return _rows(c.api("GET", f"/projects/{pid}/tags/?page_size=200"))


def _tag_by_label(c: FlagsmithClient, pid: int, label: str) -> int:
    for t in _tags(c, pid):
        if t.get("label") == label:
            return t["id"]
    return c.create_tag(pid, label)["id"]


def _cleanup(c: FlagsmithClient, pid: int) -> None:
    for f in _project_features(c, pid):
        if f["name"].startswith(PREFIX):
            try:
                c.api("DELETE", f"/projects/{pid}/features/{f['id']}/")
            except Exception:
                pass
    for s in c.list_segments():
        if (s.get("name") or "").startswith(PREFIX):
            try:
                c.api("DELETE", f"/projects/{pid}/segments/{s['id']}/")
            except Exception:
                pass


def _set(c, key, fid, *, enabled, value, vtype="string", overrides=None):
    ed = {"enabled": enabled, "value": None if value is None else {"type": vtype, "value": value}}
    body = {"environment_default": ed}
    if overrides is not None:
        body["segment_overrides"] = overrides
    c.patch_flag(key, fid, body)


def _set_mv_weights(c, pid, key, fid, weights: dict[str, float]) -> None:
    """Set per-environment MV weights by option string_value (A/B/C).

    The __future__ body carries variants only as {id, weight}; the id->label map
    lives on the project feature-detail endpoint, so resolve it there.
    """
    detail = c.api("GET", f"/projects/{pid}/features/{fid}/")
    id_to_label = {o["id"]: o.get("string_value") for o in detail.get("multivariate_options", [])}
    raw = c.get_flag_raw(key, fid)
    variants = raw["environment_default"].get("variants", []) or []
    for v in variants:
        label = id_to_label.get(v["id"])
        if label in weights:
            v["weight"] = float(weights[label])
    c.patch_flag(key, fid, {"environment_default": {"enabled": True, "value": None, "variants": variants}})


def main() -> None:
    s = Settings.from_env()
    c = FlagsmithClient(s, auth="token")
    pid = s.project_id
    src, tgt = s.source_env_key, s.target_env_key
    print(f"seeding OSS-app flags into project {pid}: {src[:6]}… (Source) -> {tgt[:6]}… (Target)")

    _cleanup(c, pid)

    batch = _tag_by_label(c, pid, "oss-batch")
    kill = _tag_by_label(c, pid, "do-not-promote")
    seg = c.create_segment(pid, f"{PREFIX}premium", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "premium"}]}])["id"]

    # 1) editor-v2 (bool + string)
    f_editor = c.create_feature(pid, f"{PREFIX}editor-v2", tags=[batch])["id"]
    _set(c, tgt, f_editor, enabled=False, value="(coming soon)")
    _set(c, src, f_editor, enabled=True, value="Editor v2 — markdown & drafts")

    # 2) comments (bool, kill-switch)
    f_comments = c.create_feature(pid, f"{PREFIX}comments", tags=[batch, kill])["id"]
    _set(c, tgt, f_comments, enabled=False, value="off")
    _set(c, src, f_comments, enabled=True, value="on")

    # 3) premium-banner (bool + segment override plan=premium)
    f_premium = c.create_feature(pid, f"{PREFIX}premium-banner", tags=[batch])["id"]
    _set(c, tgt, f_premium, enabled=False, value="(none)")   # old prod: no override
    _set(c, src, f_premium, enabled=False, value="(none)", overrides=[
        {"segment": {"id": seg}, "priority": 1, "enabled": True,
         "value": {"type": "string", "value": "Premium perks"}}])

    # 4) page-size (integer)
    f_page = c.create_feature(pid, f"{PREFIX}page-size", tags=[batch])["id"]
    _set(c, tgt, f_page, enabled=True, value="3", vtype="integer")
    _set(c, src, f_page, enabled=True, value="10", vtype="integer")

    # 5) onboarding (multivariate A/B/C)
    f_onb = c.create_feature(pid, f"{PREFIX}onboarding", tags=[batch], mv_options=[
        {"type": "unicode", "string_value": "A", "default_percentage_allocation": 34},
        {"type": "unicode", "string_value": "B", "default_percentage_allocation": 33},
        {"type": "unicode", "string_value": "C", "default_percentage_allocation": 33},
    ])["id"]
    _set(c, tgt, f_onb, enabled=True, value=None)
    _set(c, src, f_onb, enabled=True, value=None)
    _set_mv_weights(c, pid, tgt, f_onb, {"A": 100.0, "B": 0.0, "C": 0.0})   # old prod: everyone A
    _set_mv_weights(c, pid, src, f_onb, {"A": 20.0, "B": 40.0, "C": 40.0})  # new staging

    # 6) api-token (secret-looking string — masked by Flag Promote, never rendered)
    f_tok = c.create_feature(pid, f"{PREFIX}api-token", tags=[batch])["id"]
    _set(c, tgt, f_tok, enabled=True, value="disabled")
    _set(c, src, f_tok, enabled=True, value="sk_live_4eC39HqLyjWDarjtT1zdp7dc_FAKEKEY")

    print("done. app_ flags tagged 'oss-batch':")
    for n in ("editor-v2", "comments (do-not-promote)", "premium-banner",
              "page-size (int)", "onboarding (MV)", "api-token (secret)"):
        print(f"  {PREFIX}{n}")
    c.close()


if __name__ == "__main__":
    main()
