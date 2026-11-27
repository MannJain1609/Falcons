"""Verify an applied plan (flows 9, 25).

Two independent checks per flag:
  1. Structural (authoritative): re-GET the target `__future__` and re-diff the config
     we intended to write against what is now live. VERIFIED only if no PLANNED aspect
     still differs; target-only overrides we deliberately kept (flow 29) surface as
     informational notes, never contradictions, and any leftover planned difference is
     reported as a plan-accuracy bug (flow 31).
  2. Behavioural (corroborating): identify a throwaway *transient* identity and read
     the flag back through the evaluation path — the environment default with no traits,
     and, where a segment's rule yields a concrete trait, an identity that should match
     the override. Percentage-split / underivable cases are reported inconclusive, not
     failed.

Outcome is tri-state: VERIFIED (structural match), CONTRADICTED (structural mismatch),
with behavioural notes attached. Behavioural inconclusiveness never downgrades a
structural pass.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import httpx

from . import render
from .client import FlagsmithClient, FlagsmithError
from .diff import diff_flag
from .hashing import flag_hash
from .models import FlagConfig, PlanState, enrich_segment_names, strip_pipeline_overrides
from .statemachine import next_state
from .store import Store


class VerifyError(RuntimeError):
    pass


@dataclass
class FlagVerdict:
    feature_name: str
    structural_ok: bool
    behavioural: str = "inconclusive"   # "confirmed" | "contradicted" | "inconclusive"
    notes: list[str] = field(default_factory=list)


@dataclass
class VerifyResult:
    plan_id: str
    state: str
    verdicts: list[FlagVerdict] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(v.structural_ok for v in self.verdicts)


def _first_equal_condition(rules: Any) -> dict | None:
    """Walk a Flagsmith segment rule tree for the first EQUAL (property,value)."""
    if isinstance(rules, dict):
        for cond in rules.get("conditions", []) or []:
            if cond.get("operator") == "EQUAL" and cond.get("property") and cond.get("value") is not None:
                return {"trait_key": cond["property"], "trait_value": cond["value"]}
        return _first_equal_condition(rules.get("rules"))
    if isinstance(rules, list):
        for r in rules:
            got = _first_equal_condition(r)
            if got:
                return got
    return None


def verify_plan(client: FlagsmithClient, store: Store, plan_id: str) -> VerifyResult:
    plan = store.get_plan(plan_id)
    if plan is None:
        raise VerifyError(f"plan {plan_id} not found; run `fp ledger` to list recent plan IDs")
    cur = PlanState(plan["state"])
    if cur not in (PlanState.APPLIED, PlanState.VERIFIED, PlanState.CONTRADICTED):
        raise VerifyError(
            f"cannot verify plan {plan_id} in state {cur.value} (must be APPLIED); "
            f"run `fp apply {plan_id} --as <actor>` first or check `fp status {plan_id}`"
        )

    target_key = plan["target_env_key"]
    is_undo = plan["kind"] == "undo"
    is_prune = bool(plan.get("prune"))
    items = [i for i in store.items(plan_id) if i["action"] != "refused"]
    try:
        segments = {s["id"]: s for s in client.list_segments()}
    except (FlagsmithError, httpx.HTTPError) as e:
        raise VerifyError(f"Flagsmith unreadable during verify: {e}") from e
    seg_names = {sid: s.get("name") for sid, s in segments.items()}

    verdicts: list[FlagVerdict] = []
    for it in items:
        fid, name = it["feature_id"], it["feature_name"]
        desired = FlagConfig.from_future(fid, name, json.loads(it["after_json"]))
        try:
            live = client.get_flag(target_key, fid, name)
        except (FlagsmithError, httpx.HTTPError) as e:
            raise VerifyError(f"Flagsmith unreadable during verify: {e}") from e
        if not is_undo:
            desired, _ = strip_pipeline_overrides(enrich_segment_names(desired, seg_names))
            live, _ = strip_pipeline_overrides(enrich_segment_names(live, seg_names))
        # flow 31 (post-apply re-diff) + flow 29 (tolerate kept/skipped): re-diff the
        # intended config against the live target. Any PLANNED aspect still differing is
        # a contradiction / plan-accuracy bug; target-only overrides we never touched
        # surface as warnings, not contradictions.
        rediff = diff_flag(desired, live, prune=is_prune)
        structural = not rediff.has_changes and not rediff.refused_reason
        v = FlagVerdict(feature_name=name, structural_ok=structural)
        if not structural:
            leftover = []
            for c in rediff.changes:
                if c.kind == "=":
                    continue
                d = render.aspect_to_dict(c, feature=name, reveal=False)
                leftover.append(f"{c.aspect} (live={d['before']!r} ≠ intended={d['after']!r})")
            v.notes.append("structural mismatch on planned aspects: " + "; ".join(leftover))
            v.notes.append(f"intended #{flag_hash(desired)[:8]} vs live #{flag_hash(live)[:8]}")
        for w in rediff.warnings:
            v.notes.append(f"informational: {w}")

        # --- behavioural: environment default via a transient identity with no traits ---
        try:
            flags = client.evaluate_transient(target_key, traits=[], identifier=f"fp-verify-default-{fid}")
            by_name = {f.get("feature", {}).get("name"): f for f in flags}
            row = by_name.get(name)
            if row is not None:
                want_enabled = desired.enabled
                got_enabled = bool(row.get("enabled"))
                if got_enabled == want_enabled:
                    v.behavioural = "confirmed"
                    v.notes.append(f"default evaluates enabled={got_enabled}")
                else:
                    v.behavioural = "contradicted"
                    v.notes.append(f"default evaluates enabled={got_enabled}, expected {want_enabled}")
        except Exception as e:  # behavioural is best-effort; never crash verify
            v.notes.append(f"behavioural default check skipped: {e}")

        # --- behavioural: one segment override, if we can synthesise a matching trait ---
        for o in desired.segment_overrides:
            seg = segments.get(o.segment_id)
            trait = _first_equal_condition(seg.get("rules")) if seg else None
            label = (seg or {}).get("name", o.segment_id)
            if not trait:
                v.notes.append(f"segment {label}: no concrete trait derivable (inconclusive)")
                continue
            try:
                flags = client.evaluate_transient(
                    target_key,
                    traits=[{"trait_key": trait["trait_key"], "trait_value": trait["trait_value"]}],
                    identifier=f"fp-verify-seg-{o.segment_id}")
                row = {f.get("feature", {}).get("name"): f for f in flags}.get(name)
                if row is not None and bool(row.get("enabled")) == o.enabled:
                    v.notes.append(f"segment {label}: matching identity evaluates enabled={o.enabled} ✓")
                elif row is not None:
                    v.behavioural = "contradicted"
                    v.notes.append(f"segment {label}: matching identity enabled={row.get('enabled')}, expected {o.enabled}")
            except Exception as e:
                v.notes.append(f"segment {label} check skipped: {e}")

        verdicts.append(v)

    all_ok = all(v.structural_ok for v in verdicts) and \
        not any(v.behavioural == "contradicted" for v in verdicts)
    event = "verified" if all_ok else "contradicted"
    # only transition from APPLIED; re-verify of a terminal verdict just returns it
    if cur == PlanState.APPLIED:
        new = next_state(cur, event)
        store.set_state(plan_id, new.value)
        store.add_journal(plan_id, new.value,
                          detail=f"{sum(v.structural_ok for v in verdicts)}/{len(verdicts)} flags structurally match")
        state = new.value
    else:
        state = cur.value
    return VerifyResult(plan_id=plan_id, state=state, verdicts=verdicts)
