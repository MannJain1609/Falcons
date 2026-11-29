"""Feature (flag) lifecycle for Flag Promote: create and update the project-level feature,
and *governed* deletion (plan -> approve -> apply) with a restore snapshot for recreate.

Create and update are additive/safe and run directly (like the tag tools): they touch only
the feature *definition* (name / description / tags / type / initial value / archive flag),
never a flag's per-environment enabled/value — those stay behind the governed promotion path,
so there is no way to change what an environment serves without going through plan/apply.

Deletion is different: a Flagsmith feature delete is project-wide (it removes the flag from
EVERY environment and loses its history/analytics) and irreversible server-side. So delete is
governed exactly like a promotion — `build_delete_plan` proposes it, a second person approves
out-of-band, and the existing `apply` path executes it (see apply._apply_delete). Before a flag
can even enter a delete plan it must clear three guards: not enabled in production, no segment
overrides in any environment, and no governance tag. A full restore snapshot (feature definition
+ every environment's state) is captured so `recreate_deleted_flags` can rebuild it afterwards
(with a new id; history is not restored).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .client import FlagsmithClient, FlagsmithError
from .hashing import plan_hash
from .identity import Identity
from .models import FlagConfig, PlanState
from .planner import EnvRef
from .statemachine import can, next_state
from .store import Store
from .tags import GOVERNANCE_TAGS, TagError, _resolve_flag, resolve_tag


class FlagError(ValueError):
    """A bad flag-lifecycle request: duplicate name, unknown flag, or a guarded delete."""


# -- helpers --------------------------------------------------------------

def _tag_labels(client: FlagsmithClient) -> dict[int, str]:
    return {t["id"]: t.get("label", "") for t in client.list_tags(client.s.project_id)}


def _resolve_tag_ids(client: FlagsmithClient, idents: list[str | int] | None) -> list[int]:
    if not idents:
        return []
    all_tags = client.list_tags(client.s.project_id)
    return sorted({resolve_tag(client, t, all_tags)["id"] for t in idents})


def _feature_public(client: FlagsmithClient, f: dict[str, Any],
                    labels: dict[int, str] | None = None) -> dict[str, Any]:
    labels = _tag_labels(client) if labels is None else labels
    return {
        "id": f.get("id"),
        "name": f.get("name"),
        "type": f.get("type", "STANDARD"),
        "description": f.get("description") or None,
        "is_archived": bool(f.get("is_archived", False)),
        "tags": sorted(lbl for lbl in (labels.get(t) for t in (f.get("tags") or [])) if lbl),
    }


# -- create / update ------------------------------------------------------

def create_flag(client: FlagsmithClient, *, name: str, feature_type: str = "STANDARD",
                description: str | None = None, initial_value: Any = None,
                tags: list[str | int] | None = None,
                mv_options: list[dict[str, Any]] | None = None,
                is_archived: bool = False) -> dict[str, Any]:
    """Create a new project feature. Refuses a duplicate name (every environment starts it
    disabled). `tags` are existing tag labels or ids. Per-environment values are NOT set here —
    use a promotion plan to change what an environment serves."""
    name = (name or "").strip()
    if not name:
        raise FlagError("flag name must be non-empty")
    existing = client.list_project_features()
    if any(f.get("name") == name for f in existing):
        raise FlagError(f"a flag named {name!r} already exists in project {client.s.project_id}")
    ftype = (feature_type or "STANDARD").strip().upper()
    if ftype not in ("STANDARD", "MULTIVARIATE"):
        raise FlagError(f"feature_type must be STANDARD or MULTIVARIATE, got {feature_type!r}")
    if ftype == "MULTIVARIATE" and not mv_options:
        raise FlagError("a MULTIVARIATE flag needs at least one multivariate option")
    tag_ids = _resolve_tag_ids(client, tags)
    created = client.create_feature(client.s.project_id, name, ftype=ftype,
                                    initial_value=initial_value, mv_options=mv_options,
                                    tags=tag_ids or None)
    patch: dict[str, Any] = {}
    if description is not None:
        patch["description"] = description
    if is_archived:
        patch["is_archived"] = True
    if patch:
        created = client.update_feature(created["id"], patch) or created
    out = _feature_public(client, created)
    out["created"] = True
    return out


def update_flag(client: FlagsmithClient, flag: str | int, *,
                description: str | None = None, is_archived: bool | None = None,
                new_name: str | None = None) -> dict[str, Any]:
    """Update a feature's *definition* metadata: description, archive flag, and (guardedly)
    its name. Per-environment enabled/value are deliberately out of scope — promote those.
    Renaming changes the key SDKs look up, so it is reported as a warning."""
    features = client.list_project_features()
    f = _resolve_flag(client, flag, features)
    fields: dict[str, Any] = {}
    warnings: list[str] = []
    if description is not None:
        fields["description"] = description
    if is_archived is not None:
        fields["is_archived"] = bool(is_archived)
    if new_name is not None and new_name.strip() and new_name.strip() != f.get("name"):
        nn = new_name.strip()
        if any(o.get("name") == nn for o in features):
            raise FlagError(f"a flag named {nn!r} already exists; names must be unique")
        fields["name"] = nn
        warnings.append("renaming a flag changes the key SDKs evaluate; update client/SDK "
                        "references or they will stop finding this flag")
    if not fields:
        raise FlagError("nothing to update (pass description, is_archived, and/or new_name)")
    updated = client.update_feature(f["id"], fields)
    row = updated if isinstance(updated, dict) and updated.get("id") else {**f, **fields}
    out = _feature_public(client, row)
    out["updated"] = True
    if warnings:
        out["warnings"] = warnings
    return out


# -- governed delete ------------------------------------------------------

@dataclass
class DeletePlanResult:
    plan_id: str | None
    plan_hash: str
    deletable: list[str] = field(default_factory=list)
    refusals: list[dict[str, Any]] = field(default_factory=list)   # {name, reasons, feature_id?}
    message: str | None = None


def _recreate_payload(client: FlagsmithClient, feature_row: dict[str, Any],
                      states: dict[str, dict], labels: dict[int, str],
                      env_names: dict[str, str]) -> dict[str, Any]:
    """Everything needed to rebuild a flag after deletion (minus its history/analytics)."""
    try:
        full = client.get_feature(feature_row["id"])
    except (FlagsmithError, Exception):
        full = feature_row
    return {
        "feature": {
            "name": full.get("name"),
            "type": full.get("type", "STANDARD"),
            "description": full.get("description"),
            "initial_value": full.get("initial_value"),
            "is_archived": bool(full.get("is_archived", False)),
            "multivariate_options": full.get("multivariate_options") or [],
            "tags": sorted(lbl for lbl in (labels.get(t) for t in (full.get("tags") or [])) if lbl),
        },
        "states": states,          # {env_key: __future__ GET body}
        "env_names": env_names,    # {env_key: human name}
    }


def build_delete_plan(client: FlagsmithClient, store: Store, *,
                      feature_names: list[str], requester: Identity, reason: str,
                      prod_env: EnvRef, ttl_hours: int = 24, batch_cap: int = 50,
                      persist: bool = True) -> DeletePlanResult:
    """Propose a governed deletion. A flag is eligible only if it is (a) NOT enabled in the
    production env, (b) has NO segment overrides in any environment, and (c) carries NO
    governance tag — and has no pending plan. Eligible flags get a full restore snapshot."""
    if not feature_names:
        raise FlagError("name at least one flag to delete")
    if len(feature_names) > batch_cap:
        raise FlagError(f"scope of {len(feature_names)} flags exceeds batch cap {batch_cap}")

    project_features = {f["name"]: f for f in client.list_project_features()}
    labels = _tag_labels(client)
    envs = client.list_environments()
    env_names = {e["api_key"]: e.get("name", e["api_key"]) for e in envs}
    gov = set(GOVERNANCE_TAGS)

    deletable: list[tuple[int, str, dict, dict]] = []   # (fid, name, prod_snapshot, recreate_payload)
    refusals: list[dict[str, Any]] = []

    for name in feature_names:
        f = project_features.get(name)
        if f is None:
            refusals.append({"name": name, "reasons": ["no such flag in the project"]})
            continue
        fid = f["id"]
        reasons: list[str] = []

        feat_tags = {labels.get(t) for t in (f.get("tags") or [])}
        gov_hit = sorted(lbl for lbl in feat_tags if lbl in gov)
        if gov_hit:
            reasons.append(f"carries governance tag(s) {gov_hit}")

        prod_raw = client.get_flag_raw(prod_env.key, fid)
        if (prod_raw.get("environment_default") or {}).get("enabled"):
            reasons.append(f"enabled in production env {env_names.get(prod_env.key, prod_env.key)!r}")

        states: dict[str, dict] = {}
        override_envs: list[str] = []
        for e in envs:
            ekey = e["api_key"]
            raw = prod_raw if ekey == prod_env.key else client.get_flag_raw(ekey, fid)
            states[ekey] = raw
            if raw.get("segment_overrides"):
                override_envs.append(e.get("name", ekey))
        if override_envs:
            reasons.append(f"has segment overrides in {sorted(set(override_envs))}")

        clash = store.pending_plans_for_flag(prod_env.id, fid)
        if clash:
            reasons.append(f"has a pending plan ({clash[0]})")

        if reasons:
            refusals.append({"name": name, "reasons": reasons, "feature_id": fid})
            continue
        deletable.append((fid, name, prod_raw, _recreate_payload(client, f, states, labels, env_names)))

    if not deletable:
        note = f"; {len(refusals)} flag(s) blocked by guards" if refusals else ""
        return DeletePlanResult(None, "", refusals=refusals,
                                message=f"no flags eligible to delete{note}")

    pairs = [(FlagConfig.from_future(fid, name, snap), FlagConfig.from_future(fid, name, snap))
             for fid, name, snap, _ in deletable]
    ph = plan_hash(pairs)

    plan_id: str | None = None
    if persist:
        with store.transaction():
            for fid, name, _snap, _payload in deletable:
                clash = store.pending_plans_for_flag(prod_env.id, fid)
                if clash:
                    raise FlagError(f"flag {name!r} already has a pending plan ({clash[0]}); "
                                    "withdraw it first")
            plan_id = store.create_plan(
                source_env_id=prod_env.id, source_env_key=prod_env.key,
                target_env_id=prod_env.id, target_env_key=prod_env.key,
                plan_hash=ph, reason=reason, requester=requester, ttl_hours=ttl_hours,
                kind="delete", expected_items=len(deletable))
            for fid, name, snap, payload in deletable:
                store.add_item(plan_id, fid, name, "delete", before=payload, after=snap)
                store.save_snapshot(plan_id, fid, snap)
            for r in refusals:
                if r.get("feature_id") is not None:
                    store.add_item(plan_id, r["feature_id"], r["name"], "refused",
                                   before=None, after=None, refused_reason="; ".join(r["reasons"]))
            store.add_journal(plan_id, "PLANNED", detail=f"delete {len(deletable)} flag(s)")

    return DeletePlanResult(
        plan_id=plan_id, plan_hash=ph, deletable=[n for _, n, _, _ in deletable], refusals=refusals,
        message=(f"delete plan {plan_id} created for {len(deletable)} flag(s); approve out-of-band "
                 "then apply. Deleting removes the flag from ALL environments and loses its "
                 "history/analytics; a restore snapshot is saved so it can be recreated afterwards "
                 "(recreate_flags) but with a new id."))


def recreate_deleted_flags(client: FlagsmithClient, store: Store, delete_plan_id: str,
                           actor: Identity) -> dict[str, Any]:
    """Undo of a delete: rebuild the deleted features from the plan's restore snapshot. The
    recreated flags get NEW ids; history/analytics are not restored, and feature-specific
    segments (removed with the flag) cannot come back. Flips the delete plan to UNDONE."""
    plan = store.get_plan(delete_plan_id)
    if plan is None:
        raise FlagError(f"plan {delete_plan_id} not found; run `fp ledger` to list recent plan IDs")
    if plan["kind"] != "delete":
        raise FlagError(f"plan {delete_plan_id} is a {plan['kind']} plan, not a delete")
    cur = PlanState(plan["state"])
    if cur != PlanState.APPLIED:
        raise FlagError(f"can only recreate from an APPLIED delete plan (state is {cur.value})")

    deleted_fids = {j["feature_id"] for j in store.journal(delete_plan_id)
                    if j["status"] == "FLAG_APPLIED" and j["feature_id"] is not None}
    items = [i for i in store.items(delete_plan_id) if i["action"] == "delete"]
    existing = {f.get("name") for f in client.list_project_features()}
    label_to_id = {t.get("label"): t["id"] for t in client.list_tags(client.s.project_id)}

    recreated: list[dict[str, Any]] = []
    warnings: list[str] = []
    for it in items:
        if it["feature_id"] not in deleted_fids:
            continue
        payload = json.loads(it["before_json"]) if isinstance(it["before_json"], str) else it["before_json"]
        fdef = (payload or {}).get("feature") or {}
        name = fdef.get("name") or it["feature_name"]
        if name in existing:
            warnings.append(f"{name}: a flag with this name already exists; skipped")
            continue
        tag_ids = [label_to_id[l] for l in fdef.get("tags", []) if l in label_to_id]
        missing = [l for l in fdef.get("tags", []) if l not in label_to_id]
        if missing:
            warnings.append(f"{name}: tag(s) {missing} no longer exist; recreated without them")
        try:
            created = client.create_feature(
                client.s.project_id, name, ftype=fdef.get("type", "STANDARD"),
                initial_value=fdef.get("initial_value"),
                mv_options=fdef.get("multivariate_options") or None,
                tags=tag_ids or None)
        except (FlagsmithError, Exception) as e:
            warnings.append(f"{name}: recreate failed ({e})")
            continue
        new_fid = created["id"]
        patch: dict[str, Any] = {}
        if fdef.get("description") is not None:
            patch["description"] = fdef["description"]
        if fdef.get("is_archived"):
            patch["is_archived"] = True
        if patch:
            try:
                client.update_feature(new_fid, patch)
            except (FlagsmithError, Exception) as e:
                warnings.append(f"{name}: metadata not restored ({e})")
        for env_key, raw in ((payload or {}).get("states") or {}).items():
            body = FlagConfig.from_future(new_fid, name, raw).to_future_body(replace=True)
            try:
                client.put_flag(env_key, new_fid, body)
            except (FlagsmithError, Exception) as e:
                where = (payload.get("env_names") or {}).get(env_key, env_key)
                warnings.append(f"{name}@{where}: state not restored ({e})")
        recreated.append({"name": name, "new_feature_id": new_fid})

    if recreated and can(cur, "undone"):
        store.set_state(delete_plan_id, next_state(cur, "undone").value)
        store.add_journal(delete_plan_id, "UNDONE",
                          detail=f"recreated {len(recreated)} flag(s) by {actor.principal} (user {actor.user_id})")

    return {
        "delete_plan_id": delete_plan_id,
        "recreated": recreated,
        "warnings": warnings,
        "note": ("recreated flags have NEW feature ids; their pre-deletion history and analytics "
                 "are not restored."),
    }
