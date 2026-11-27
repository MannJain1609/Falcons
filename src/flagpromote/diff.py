"""Diff engine: compare a flag's config in the source vs the target environment and
describe what promoting source->target would change. Pure; no I/O.

Promotion semantics mirror a `__future__` PATCH: we set the environment default and
the named segment overrides from the source; target-only overrides are kept by default
and only rendered as removals when `prune=True`.
"""
from __future__ import annotations

from .models import AspectChange, FlagConfig, FlagDiff, SegmentOverride, Value, Variant


def _value_repr(v: Value | None) -> str:
    return "∅" if v is None else f"{v.type}:{v.value!r}"


def _variants_map(variants: tuple[Variant, ...]) -> dict[int, float]:
    # same 1e-6 granularity as hashing._variants_key, so diff and apply/verify agree
    return {v.id: round(float(v.weight), 6) for v in variants}


def _override_signature(o: SegmentOverride) -> tuple:
    return (o.enabled,
            None if o.value is None else (o.value.type, o.value.value),
            tuple(sorted(_variants_map(o.variants).items())),
            o.priority)


def diff_flag(source: FlagConfig, target: FlagConfig, *, prune: bool = False) -> FlagDiff:
    d = FlagDiff(feature_id=source.feature_id, feature_name=source.feature_name)

    # --- block cases (original edge cases we own) ---
    if source.variants or target.variants:
        src_ids = {v.id for v in source.variants}
        tgt_ids = {v.id for v in target.variants}
        if src_ids and tgt_ids and src_ids != tgt_ids:
            d.refused_reason = ("multivariate option sets differ between environments "
                                f"(source={sorted(src_ids)}, target={sorted(tgt_ids)}); "
                                "promotion blocked")
            return d
    if (source.value and target.value and source.value.value is not None
            and target.value.value is not None and source.value.type != target.value.type):
        d.refused_reason = (f"value type mismatch (source={source.value.type}, "
                            f"target={target.value.type}); promotion blocked")
        return d

    # --- enabled ---
    d.changes.append(AspectChange(
        "enabled", "=" if source.enabled == target.enabled else "~",
        target.enabled, source.enabled))

    # --- value ---
    sv, tv = source.value, target.value
    same_val = (sv is None and tv is None) or (sv is not None and tv is not None
                                               and sv.type == tv.type and sv.value == tv.value)
    d.changes.append(AspectChange(
        "value", "=" if same_val else "~", _value_repr(tv), _value_repr(sv)))

    # --- variants (MV weights) ---
    if source.variants or target.variants:
        smap, tmap = _variants_map(source.variants), _variants_map(target.variants)
        same = smap == tmap
        d.changes.append(AspectChange("variants", "=" if same else "~", tmap, smap))

    # --- segment overrides (match by segment id) ---
    s_over = {o.segment_id: o for o in source.segment_overrides}
    t_over = {o.segment_id: o for o in target.segment_overrides}
    for sid, so in s_over.items():
        label = f"segment:{so.segment_name or sid}"
        if sid not in t_over:
            d.changes.append(AspectChange(label, "+", None, _override_summary(so)))
        elif _override_signature(so) != _override_signature(t_over[sid]):
            d.changes.append(AspectChange(label, "~", _override_summary(t_over[sid]), _override_summary(so)))
        else:
            d.changes.append(AspectChange(label, "=", _override_summary(so), _override_summary(so)))
    for sid, to in t_over.items():
        if sid not in s_over:
            label = f"segment:{to.segment_name or sid}"
            if prune:
                d.changes.append(AspectChange(label, "-", _override_summary(to), None,
                                              note="removed by --prune"))
            else:
                d.warnings.append(f"target-only override on {label} kept (use --prune to remove)")
    return d


def _override_summary(o: SegmentOverride) -> dict:
    return {"priority": o.priority, "enabled": o.enabled,
            "value": _value_repr(o.value),
            "variants": {v.id: v.weight for v in o.variants} or None}
