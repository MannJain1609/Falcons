"""Canonical content hashing for plans (flow 23).

A plan is bound to a hash of the in-scope *stable* fields of both the source and the
target flag configs — never ids that churn, timestamps, or version numbers. If either
side drifts in-scope after approval, the live hash stops matching and apply refuses.
"""
from __future__ import annotations

import hashlib
import json
from typing import Iterable

from .models import FlagConfig, Value, Variant


def _value_key(v: Value | None):
    return None if v is None else [v.type, v.value]


def _variants_key(variants: Iterable[Variant]):
    # weights only; option ids are stable per project and part of identity
    # (+ 0.0 normalises IEEE-754 -0.0 to 0.0 so JSON serialisation stays canonical)
    return sorted([[v.id, round(float(v.weight), 6) + 0.0] for v in variants])


def flag_fingerprint(f: FlagConfig) -> dict:
    """Stable, order-independent representation of one flag's promotable state."""
    return {
        "feature_name": f.feature_name,
        "enabled": f.enabled,
        "value": _value_key(f.value),
        "variants": _variants_key(f.variants),
        "segment_overrides": sorted(
            [
                {
                    "segment_id": o.segment_id,
                    "priority": o.priority,
                    "enabled": o.enabled,
                    "value": _value_key(o.value),
                    "variants": _variants_key(o.variants),
                }
                for o in f.segment_overrides
            ],
            key=lambda o: (o["priority"], o["segment_id"]),
        ),
    }


def _digest(obj) -> str:
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(blob).hexdigest()


def flag_hash(f: FlagConfig) -> str:
    return _digest(flag_fingerprint(f))


def plan_hash(items: list[tuple[FlagConfig, FlagConfig]]) -> str:
    """Hash of both sides for every flag in scope. `items` = [(source, target), ...]."""
    payload = sorted(
        [{"source": flag_fingerprint(s), "target": flag_fingerprint(t)} for s, t in items],
        key=lambda d: json.dumps(d, sort_keys=True),
    )
    return _digest(payload)
