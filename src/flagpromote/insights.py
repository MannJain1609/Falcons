"""Read-only insight views over Flagsmith for the MCP/CLI surface.

Three questions, no writes and no governance (these never touch a plan):
  * `activity`    — recent audit-log entries for the project / an environment.
  * `list_flags`  — every flag's enabled state + value in one environment, optionally
                    filtered to a tag.
  * `user_flags`  — the flags a single identity evaluates to, either a REAL stored
                    identity (its saved traits drive segment membership) or a SIMULATED
                    one built from traits you pass (never persisted).
  * `list_users`  — persisted identifiers in an environment, to feed `user_flags`.

Flag values are passed through `render.mask_if_secret` so a credential-looking value is
never returned in the clear (flow 33).
"""
from __future__ import annotations

from typing import Any

from .render import mask_if_secret


class InsightError(ValueError):
    """A caller mistake (e.g. neither identifier nor traits given)."""


def _author(a: Any) -> str:
    if isinstance(a, dict):
        return a.get("email") or a.get("first_name") or (f"user#{a['id']}" if a.get("id") else "unknown")
    return "system"


def _enabled_first(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows.sort(key=lambda r: (not r["enabled"], (r.get("flag") or "")))
    return rows


def normalise_traits(traits: Any) -> list[dict[str, Any]]:
    """Accept traits as a `{key: value}` dict, a list of `{trait_key, trait_value}`
    dicts, or a list of `[key, value]` pairs; emit Flagsmith's wire form."""
    if traits is None:
        return []
    if isinstance(traits, dict):
        return [{"trait_key": k, "trait_value": v} for k, v in traits.items()]
    out: list[dict[str, Any]] = []
    if isinstance(traits, (list, tuple)):
        for t in traits:
            if isinstance(t, dict) and "trait_key" in t:
                out.append({"trait_key": t["trait_key"], "trait_value": t.get("trait_value")})
            elif isinstance(t, (list, tuple)) and len(t) == 2:
                out.append({"trait_key": t[0], "trait_value": t[1]})
            else:
                raise InsightError(f"unrecognised trait entry: {t!r}")
    return out


def activity(client, *, environment_id: int | None = None,
             search: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
    rows = client.list_audit(environment_id=environment_id, search=search, limit=limit)
    out = []
    for r in rows:
        env = r.get("environment")
        out.append({
            "at": r.get("created_date"),
            "log": r.get("log"),
            "author": _author(r.get("author")),
            "environment": env.get("name") if isinstance(env, dict) else None,
            "object_type": r.get("related_object_type"),
            "system_event": bool(r.get("is_system_event")),
        })
    return out


def list_flags(client, env_id: int, *, tag: str | None = None,
               enabled_only: bool = False) -> list[dict[str, Any]]:
    feats = client.list_features(env_id)
    tag_names = {t["id"]: t.get("label") for t in client.list_tags(client.s.project_id)}
    want = (tag or "").strip().lower() or None
    rows: list[dict[str, Any]] = []
    for f in feats:
        tag_ids = f.get("tags") or []
        labels = [tag_names.get(tid) or str(tid) for tid in tag_ids]
        if want is not None:
            haystack = {str(tid) for tid in tag_ids} | {str(l).lower() for l in labels}
            if want not in haystack:
                continue
        efs = f.get("environment_feature_state") or {}
        enabled = bool(efs.get("enabled"))
        if enabled_only and not enabled:
            continue
        rows.append({
            "flag": f.get("name"),
            "enabled": enabled,
            "value": mask_if_secret(f.get("name"), efs.get("feature_state_value")),
            "tags": labels,
            "segment_overrides": f.get("num_segment_overrides"),
            "identity_overrides": f.get("num_identity_overrides"),
        })
    return _enabled_first(rows)


def user_flags(client, env_key: str, *, identifier: str | None = None,
               traits: Any = None, enabled_only: bool = False) -> dict[str, Any]:
    if not identifier and traits is None:
        raise InsightError("provide an `identifier` (real stored identity) and/or `traits` "
                           "(simulated identity)")
    if traits is not None:
        data = client.evaluate_identity(env_key, normalise_traits(traits),
                                        identifier=identifier or "flagpromote-sim", transient=True)
        mode = "simulated"
    else:
        data = client.get_identity(env_key, identifier)
        mode = "stored"
    rows: list[dict[str, Any]] = []
    for fl in data.get("flags") or []:
        enabled = bool(fl.get("enabled"))
        if enabled_only and not enabled:
            continue
        name = (fl.get("feature") or {}).get("name")
        rows.append({
            "flag": name,
            "enabled": enabled,
            "value": mask_if_secret(name, fl.get("feature_state_value")),
            "reason": fl.get("reason"),
            "variant": fl.get("variant"),
        })
    return {
        "identifier": data.get("identifier") or identifier,
        "mode": mode,
        "enabled_only": enabled_only,
        "traits": data.get("traits") if data.get("traits") is not None else normalise_traits(traits),
        "flags": _enabled_first(rows),
    }


def list_users(client, env_key: str, *, search: str | None = None,
               limit: int = 50) -> list[dict[str, Any]]:
    rows = client.list_identities(env_key, search=search, limit=limit)
    return [{"identifier": r.get("identifier"), "id": r.get("id")} for r in rows]
