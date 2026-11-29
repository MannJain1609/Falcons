"""Direct operational flag toggle: journaled + drift-checked, but UNGOVERNED.

`set_flag_enabled` flips a single flag's per-environment `enabled` state immediately —
there is no approval gate. It is the one path that changes what an environment serves
without plan -> approve -> apply, so separation of duties is deliberately bypassed here;
that trade-off is the caller's (use it for fast operational on/off, e.g. a kill switch).

Every other safety rail is kept:
  * read the live state first; a flag already in the requested state is a no-op (no write);
  * refuse if the flag has a pending GOVERNED plan into this env (don't race plan/apply);
  * take the single-writer env lock (flow 26) for the write;
  * re-read under the lock and refuse to clobber a change that landed since the first read
    (flow 35);
  * surgically PATCH only `enabled` inside `environment_default`, leaving value, variants
    and segment overrides untouched;
  * record the change as an APPLIED plan of kind "toggle" with a pre-toggle snapshot, so it
    shows in the ledger and the ordinary `undo` path can revert it.

A flag carrying a governance tag is still toggled (an operator flipping a kill switch is the
whole point), but the tag is surfaced in the result so the caller sees what they touched.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

import httpx

from .client import FlagsmithClient, FlagsmithError
from .hashing import flag_fingerprint, plan_hash
from .identity import Identity
from .models import FlagConfig, PlanState
from .planner import EnvRef
from .store import Store
from .tags import GOVERNANCE_TAGS, TagError, _resolve_flag


class OpsError(ValueError):
    """A bad or unsafe direct-toggle request: unknown flag, env locked, or live drift."""


@dataclass
class ToggleResult:
    flag: str
    feature_id: int
    environment: str
    enabled_before: bool
    enabled_after: bool
    changed: bool
    plan_id: str | None = None
    governance_tags: list[str] = field(default_factory=list)
    message: str | None = None


def _governance_tags(client: FlagsmithClient, feature: dict) -> list[str]:
    labels = {t["id"]: t.get("label", "") for t in client.list_tags(client.s.project_id)}
    gov = set(GOVERNANCE_TAGS)
    return sorted(lbl for lbl in (labels.get(t) for t in (feature.get("tags") or [])) if lbl in gov)


def set_flag_enabled(client: FlagsmithClient, store: Store, *, flag: str | int,
                     enabled: bool, env: EnvRef, env_label: str, actor: Identity,
                     reason: str = "operational toggle") -> ToggleResult:
    """Enable/disable `flag` in `env`. Idempotent: already-desired is a no-op. See module docs."""
    enabled = bool(enabled)
    if not isinstance(actor, Identity):
        raise OpsError("the toggle needs an authenticated Flagsmith account as actor (`fp login`)")
    try:
        features = client.list_project_features()
        feature = _resolve_flag(client, flag, features)
    except TagError as e:
        raise OpsError(str(e)) from e
    fid, name = feature["id"], feature["name"]
    gov = _governance_tags(client, feature)
    word = "enabled" if enabled else "disabled"

    before_raw = client.get_flag_raw(env.key, fid)
    before_cfg = FlagConfig.from_future(fid, name, before_raw)

    # already in the desired state: write nothing, create no plan (flow 25).
    if before_cfg.enabled == enabled:
        return ToggleResult(flag=name, feature_id=fid, environment=env_label,
                            enabled_before=before_cfg.enabled, enabled_after=enabled,
                            changed=False, governance_tags=gov,
                            message=f"{name} already {word} in {env_label}; nothing written")

    # don't race a governed plan already in flight for this flag/env.
    clash = store.pending_plans_for_flag(env.id, fid)
    if clash:
        raise OpsError(f"flag {name!r} has a pending governed plan ({clash[0]}) into {env_label}; "
                       "resolve or withdraw it before toggling directly")

    desired_cfg = dataclasses.replace(before_cfg, enabled=enabled)
    ph = plan_hash([(desired_cfg, before_cfg)])
    before_fp = flag_fingerprint(before_cfg)

    # Write the flag with only `enabled` changed (value, variants and segment overrides are
    # carried through unchanged from the live read). Serialise via FlagConfig.to_future_body
    # like the promote path, so a non-multivariate flag gets no empty `variants: []` — which
    # the __future__ endpoint rejects (see undo.py).
    write_body = desired_cfg.to_future_body()

    plan_id = store.create_plan(
        source_env_id=env.id, source_env_key=env.key,
        target_env_id=env.id, target_env_key=env.key,
        plan_hash=ph, reason=reason, requester=actor, kind="toggle", expected_items=1)
    store.add_item(plan_id, fid, name, "toggle",
                   before=before_cfg.to_future_body(), after=desired_cfg.to_future_body())
    store.save_snapshot(plan_id, fid, before_raw)   # pre-toggle state, for `undo`
    store.add_journal(plan_id, "PLANNED",
                      detail=f"direct toggle {name} -> {'on' if enabled else 'off'} "
                             f"in {env_label} by {actor.principal} (user {actor.user_id})")

    if not store.acquire_lock(env.id, holder=actor.principal, plan_id=plan_id):
        held = store.get_lock(env.id)
        store.set_state(plan_id, PlanState.VOIDED.value)
        store.add_journal(plan_id, "VOIDED", detail=f"{env_label} locked; no write")
        raise OpsError(f"env {env_label} is locked by {held['holder']} (plan {held['plan_id']}); "
                       "wait for it to finish or unlock if stale")
    try:
        # flow 35: re-read under the lock; refuse to clobber a change since the first read.
        live_raw = client.get_flag_raw(env.key, fid)
        live_cfg = FlagConfig.from_future(fid, name, live_raw)
        if flag_fingerprint(live_cfg) != before_fp:
            store.set_state(plan_id, PlanState.VOIDED.value)
            if live_cfg.enabled == enabled:
                store.add_journal(plan_id, "VOIDED",
                                  detail=f"{name} already {word} on re-read; nothing written")
                return ToggleResult(flag=name, feature_id=fid, environment=env_label,
                                    enabled_before=live_cfg.enabled, enabled_after=enabled,
                                    changed=False, plan_id=plan_id, governance_tags=gov,
                                    message=f"{name} already {word} in {env_label} on re-read; "
                                            "nothing written")
            store.add_journal(plan_id, "VOIDED",
                              detail=f"{name} changed between read and write; refused to clobber")
            raise OpsError(f"{name} changed in {env_label} between read and write; "
                           "re-run to pick up the new state")

        store.set_state(plan_id, PlanState.APPLYING.value)
        store.add_journal(plan_id, "APPLY_START", detail=f"direct toggle by {actor.principal} (user {actor.user_id})")
        store.set_applied_by(plan_id, actor)
        try:
            client.patch_flag(env.key, fid, write_body)
        except (FlagsmithError, httpx.HTTPError) as e:
            store.add_journal(plan_id, "FLAG_FAILED", feature_id=fid, detail=f"{name}: {e}")
            store.set_state(plan_id, PlanState.FAILED.value)
            raise OpsError(f"toggle write failed for {name}: {e}") from e
        store.add_journal(plan_id, "FLAG_APPLIED", feature_id=fid, detail=name)
        store.set_state(plan_id, PlanState.APPLIED.value)
        store.add_journal(plan_id, "APPLY_DONE", detail=f"{name} -> {'on' if enabled else 'off'}")
    finally:
        store.release_lock(env.id, plan_id=plan_id)

    msg = f"{name} {word} in {env_label} (plan {plan_id}); undo with the undo path"
    if gov:
        msg += f". NOTE: this flag carries governance tag(s) {gov}"
    return ToggleResult(flag=name, feature_id=fid, environment=env_label,
                        enabled_before=before_cfg.enabled, enabled_after=enabled,
                        changed=True, plan_id=plan_id, governance_tags=gov, message=msg)
