"""Tag management core for Flag Promote: create / list / update / delete project tags,
and attach or detach them on flags. Shared by the CLI and the MCP server.

Tags are not cosmetic here: the planner refuses to promote flags carrying a *governance*
tag (a kill-switch or a running-experiment tag). So deleting or relabelling one of those
silently changes what a future promotion will do. Those mutations — and deleting any tag
that is still attached to flags — are guarded: the caller must pass the exact confirm token
the first (refused) call reports, mirroring the --prune confirmation (flow 22).
"""
from __future__ import annotations

from typing import Any

from .client import FlagsmithClient

# Mirrors the defaults in planner.build_plan; keep the two in sync. A flag carrying any of
# these is refused (kill-switch) or blocked (experiment) by a promotion plan.
KILL_SWITCH_TAGS = ("do-not-promote", "kill-switch")
EXPERIMENT_TAGS = ("experiment", "running-experiment")
GOVERNANCE_TAGS = KILL_SWITCH_TAGS + EXPERIMENT_TAGS


class TagError(ValueError):
    """A bad tag request: not found, ambiguous, or a guarded mutation missing confirmation."""


def _is_id(identifier: str | int) -> bool:
    return isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit())


def _tag_public(t: dict[str, Any]) -> dict[str, Any]:
    return {"id": t["id"], "label": t.get("label", ""), "color": t.get("color"),
            "description": t.get("description") or None}


def resolve_tag(client: FlagsmithClient, identifier: str | int,
                tags: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Resolve a tag by numeric id or exact label. Raise TagError if missing or ambiguous."""
    tags = client.list_tags(client.s.project_id) if tags is None else tags
    if _is_id(identifier):
        tid = int(identifier)
        for t in tags:
            if t["id"] == tid:
                return t
        raise TagError(f"no tag with id {tid} in project {client.s.project_id}")
    matches = [t for t in tags if t.get("label") == identifier]
    if not matches:
        raise TagError(f"no tag labelled {identifier!r}; list tags with the `tags` tool "
                       "or create it with `create_tag`")
    if len(matches) > 1:
        ids = sorted(m["id"] for m in matches)
        raise TagError(f"{len(matches)} tags are labelled {identifier!r}; refer to one by id {ids}")
    return matches[0]


def _resolve_flag(client: FlagsmithClient, identifier: str | int,
                  features: list[dict[str, Any]]) -> dict[str, Any]:
    if _is_id(identifier):
        fid = int(identifier)
        for f in features:
            if f["id"] == fid:
                return f
        raise TagError(f"no flag with id {fid} in project {client.s.project_id}")
    matches = [f for f in features if f.get("name") == identifier]
    if not matches:
        raise TagError(f"no flag named {identifier!r} in project {client.s.project_id}")
    return matches[0]


def _usage(client: FlagsmithClient, tag_id: int,
           features: list[dict[str, Any]] | None = None) -> list[str]:
    """Names of flags currently carrying `tag_id`."""
    features = client.list_project_features() if features is None else features
    return sorted(f.get("name", str(f["id"])) for f in features if tag_id in (f.get("tags") or []))


def _delete_token(tag: dict[str, Any]) -> str:
    return f"delete-tag-{tag['id']}"


# -- operations -----------------------------------------------------------

def list_tags(client: FlagsmithClient) -> list[dict[str, Any]]:
    """All project tags with their flag-usage count (and whether each gates promotion)."""
    tags = client.list_tags(client.s.project_id)
    features = client.list_project_features()
    out = []
    for t in tags:
        row = _tag_public(t)
        used = _usage(client, t["id"], features)
        row["flag_count"] = len(used)
        row["flags"] = used
        row["governance"] = row["label"] in GOVERNANCE_TAGS
        out.append(row)
    return out


def create_tag(client: FlagsmithClient, label: str, color: str = "#3d4db6",
               description: str | None = None) -> dict[str, Any]:
    """Create a project tag. Refuses a duplicate label (Flagsmith would allow it, but a
    duplicate makes every label-based lookup ambiguous — including the planner's)."""
    label = label.strip()
    if not label:
        raise TagError("tag label must be non-empty")
    existing = client.list_tags(client.s.project_id)
    if any(t.get("label") == label for t in existing):
        raise TagError(f"a tag labelled {label!r} already exists; labels must be unique")
    created = client.create_tag(client.s.project_id, label, color=color, description=description)
    out = _tag_public(created)
    out["governance"] = out["label"] in GOVERNANCE_TAGS
    return out


def update_tag(client: FlagsmithClient, identifier: str | int, *,
               label: str | None = None, color: str | None = None,
               description: str | None = None, confirm: str | None = None) -> dict[str, Any]:
    """Change a tag's label/color/description. Relabelling a governance tag is guarded."""
    tag = resolve_tag(client, identifier)
    fields: dict[str, Any] = {}
    if label is not None and label.strip() and label.strip() != tag.get("label"):
        fields["label"] = label.strip()
    if color is not None:
        fields["color"] = color
    if description is not None:
        fields["description"] = description
    if not fields:
        raise TagError("nothing to update (pass label, color, and/or description)")

    relabel = "label" in fields
    old_is_gov = tag.get("label") in GOVERNANCE_TAGS
    new_is_gov = fields.get("label") in GOVERNANCE_TAGS
    if relabel and (old_is_gov or new_is_gov):
        token = _delete_token(tag)
        if (confirm or "").strip() != token:
            raise TagError(
                f"relabelling tag {tag['label']!r} (id {tag['id']}) changes which flags the "
                f"planner gates (governance tag); {len(_usage(client, tag['id']))} flag(s) use it. "
                f"Show the human; to proceed call update_tag again with confirm='{token}'.")
    updated = client.update_tag(client.s.project_id, tag["id"], fields)
    out = _tag_public(updated if isinstance(updated, dict) and updated.get("id") else {**tag, **fields})
    out["governance"] = out["label"] in GOVERNANCE_TAGS
    return out


def delete_tag(client: FlagsmithClient, identifier: str | int,
               confirm: str | None = None) -> dict[str, Any]:
    """Delete a project tag. Guarded when the tag is a governance tag or still attached to
    flags: deleting a kill-switch tag un-gates every flag it protected. Deleting detaches the
    tag from all its flags (Flagsmith cascades the m2m); no flag or its value is deleted."""
    tag = resolve_tag(client, identifier)
    used = _usage(client, tag["id"])
    is_gov = tag.get("label") in GOVERNANCE_TAGS
    if is_gov or used:
        token = _delete_token(tag)
        if (confirm or "").strip() != token:
            why = []
            if is_gov:
                why.append("it is a governance tag that gates promotion")
            if used:
                why.append(f"it is attached to {len(used)} flag(s): {used}")
            raise TagError(
                f"refusing to delete tag {tag['label']!r} (id {tag['id']}) because "
                f"{' and '.join(why)}. Deleting it detaches the tag from those flags. "
                f"Show the human; to proceed call delete_tag again with confirm='{token}'.")
    client.delete_tag(client.s.project_id, tag["id"])
    return {"deleted": True, "id": tag["id"], "label": tag.get("label"),
            "detached_from": used, "was_governance": is_gov}


def _set_flag_tags(client: FlagsmithClient, flag_ident: str | int, tag_idents: list[str | int],
                   *, add: bool) -> dict[str, Any]:
    if not tag_idents:
        raise TagError("pass at least one tag")
    all_tags = client.list_tags(client.s.project_id)
    features = client.list_project_features()
    flag = _resolve_flag(client, flag_ident, features)
    resolved = [resolve_tag(client, t, all_tags) for t in tag_idents]
    label_by_id = {t["id"]: t.get("label", "") for t in all_tags}

    current = set(flag.get("tags") or [])
    delta = {t["id"] for t in resolved}
    new = (current | delta) if add else (current - delta)
    if new == current:
        return {"flag": flag.get("name"), "flag_id": flag["id"], "changed": False,
                "tags": sorted(label_by_id.get(i, i) for i in current)}
    client.set_feature_tags(client.s.project_id, flag["id"], sorted(new))
    return {"flag": flag.get("name"), "flag_id": flag["id"], "changed": True,
            "before": sorted(label_by_id.get(i, i) for i in current),
            "after": sorted(label_by_id.get(i, i) for i in new)}


def tag_flag(client: FlagsmithClient, flag: str | int, tags: list[str | int]) -> dict[str, Any]:
    """Attach one or more existing tags to a flag (additive; idempotent)."""
    return _set_flag_tags(client, flag, tags, add=True)


def untag_flag(client: FlagsmithClient, flag: str | int, tags: list[str | int]) -> dict[str, Any]:
    """Detach one or more tags from a flag (idempotent; the tag itself is not deleted)."""
    return _set_flag_tags(client, flag, tags, add=False)
