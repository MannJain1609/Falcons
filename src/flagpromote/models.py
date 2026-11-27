"""Domain models for Flag Promote.

A `FlagConfig` is the promotable configuration of one feature in one environment,
parsed from the Flagsmith `__future__` GET body and serialisable back to a PATCH/PUT
body. Everything here is plain data; no I/O.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import dataclasses
from enum import Enum
import math
from typing import Any


class PlanState(str, Enum):
    PLANNED = "PLANNED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"
    APPLYING = "APPLYING"
    APPLIED = "APPLIED"
    FAILED = "FAILED"
    VERIFIED = "VERIFIED"
    CONTRADICTED = "CONTRADICTED"
    VOIDED = "VOIDED"
    UNDONE = "UNDONE"


TERMINAL_STATES = frozenset({
    PlanState.REJECTED, PlanState.WITHDRAWN, PlanState.VOIDED,
    PlanState.VERIFIED, PlanState.CONTRADICTED, PlanState.UNDONE,
})


@dataclass(frozen=True)
class Value:
    """A typed feature value. `type` is one of string|integer|boolean.

    Flagsmith stores the value as a string even for ints/bools; we keep that
    representation so round-trips are exact.
    """
    type: str
    value: str | None

    def to_api(self) -> dict[str, Any]:
        return {"type": self.type, "value": self.value}

    @staticmethod
    def from_api(d: dict[str, Any] | None) -> "Value | None":
        if d is None:
            return None
        if not isinstance(d, dict):
            raise TypeError(f"Value payload must be a dict, got {type(d).__name__}")
        return Value(type=str(d.get("type") or "string"), value=d.get("value"))


@dataclass(frozen=True)
class Variant:
    id: int
    weight: float

    def to_api(self) -> dict[str, Any]:
        return {"id": self.id, "weight": self.weight}

    @staticmethod
    def from_api(d: dict[str, Any]) -> "Variant":
        if not isinstance(d, dict):
            raise TypeError(f"Variant payload must be a dict, got {type(d).__name__}")
        weight = float(d["weight"])
        if not math.isfinite(weight):
            raise ValueError(f"Variant weight must be finite, got {weight!r}")
        return Variant(id=int(d["id"]), weight=0.0 if weight == 0.0 else weight)


@dataclass(frozen=True)
class SegmentOverride:
    segment_id: int
    priority: int
    enabled: bool
    value: Value | None
    variants: tuple[Variant, ...] = ()
    segment_name: str | None = None  # resolved for display/matching; not sent

    def to_api(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "segment": {"id": self.segment_id},
            "priority": self.priority,
            "enabled": self.enabled,
            "value": self.value.to_api() if self.value else None,
        }
        if self.variants:
            body["variants"] = [v.to_api() for v in self.variants]
        return body

    @staticmethod
    def from_api(d: dict[str, Any]) -> "SegmentOverride":
        if not isinstance(d, dict):
            raise TypeError(f"SegmentOverride payload must be a dict, got {type(d).__name__}")
        seg = d["segment"]
        if not isinstance(seg, dict):
            raise TypeError("SegmentOverride.segment must be a dict")
        raw_prio = d.get("priority")
        raw_vars = d.get("variants")
        if raw_vars is not None and not isinstance(raw_vars, list):
            raise TypeError("SegmentOverride.variants must be a list or null")
        return SegmentOverride(
            segment_id=int(seg["id"]),
            priority=0 if raw_prio is None else int(raw_prio),
            enabled=bool(d.get("enabled", False)),
            value=Value.from_api(d.get("value")),
            variants=tuple(Variant.from_api(v) for v in (raw_vars or ())),
        )


@dataclass(frozen=True)
class FlagConfig:
    """Promotable config of one feature in one environment."""
    feature_id: int
    feature_name: str
    enabled: bool
    value: Value | None
    variants: tuple[Variant, ...] = ()
    segment_overrides: tuple[SegmentOverride, ...] = ()
    is_multivariate: bool = False

    @staticmethod
    def from_future(feature_id: int, feature_name: str, body: dict[str, Any]) -> "FlagConfig":
        if not isinstance(body, dict):
            raise TypeError(f"FlagConfig payload must be a dict, got {type(body).__name__}")
        raw_ed = body.get("environment_default")
        if raw_ed is not None and not isinstance(raw_ed, dict):
            raise TypeError("environment_default must be a dict or null")
        ed = raw_ed or {}
        raw_vars = ed.get("variants")
        if raw_vars is not None and not isinstance(raw_vars, list):
            raise TypeError("environment_default.variants must be a list or null")
        raw_overs = body.get("segment_overrides")
        if raw_overs is not None and not isinstance(raw_overs, list):
            raise TypeError("segment_overrides must be a list or null")
        variants = tuple(Variant.from_api(v) for v in (raw_vars or ()))
        return FlagConfig(
            feature_id=feature_id,
            feature_name=feature_name,
            enabled=bool(ed.get("enabled", False)),
            value=Value.from_api(ed.get("value")),
            variants=variants,
            segment_overrides=tuple(
                sorted(
                    (SegmentOverride.from_api(o) for o in (raw_overs or ())),
                    key=lambda o: (o.priority, o.segment_id),
                )
            ),
            is_multivariate=bool(variants),
        )

    def to_future_body(self, *, replace: bool = False) -> dict[str, Any]:
        """Serialise to a `__future__` PATCH (replace=False) or PUT (replace=True) body."""
        ed: dict[str, Any] = {"enabled": self.enabled, "value": self.value.to_api() if self.value else None}
        if self.variants:
            ed["variants"] = [v.to_api() for v in self.variants]
        body: dict[str, Any] = {"environment_default": ed}
        body["segment_overrides"] = [o.to_api() for o in self.segment_overrides]
        return body


def enrich_segment_names(cfg: FlagConfig, names: dict[int, str]) -> FlagConfig:
    if not cfg.segment_overrides:
        return cfg
    overs = tuple(
        dataclasses.replace(o, segment_name=names.get(o.segment_id))
        for o in cfg.segment_overrides
    )
    return dataclasses.replace(cfg, segment_overrides=overs)


def strip_pipeline_overrides(
    cfg: FlagConfig, prefix: str = "pipeline:"
) -> tuple[FlagConfig, list[str]]:
    """Drop segment overrides whose segment name marks them pipeline-managed (flow 12)."""
    if not prefix or not cfg.segment_overrides:
        return cfg, []
    kept, skipped = [], []
    for o in cfg.segment_overrides:
        if o.segment_name and o.segment_name.startswith(prefix):
            skipped.append(o.segment_name)
        else:
            kept.append(o)
    if not skipped:
        return cfg, []
    return dataclasses.replace(cfg, segment_overrides=tuple(kept)), skipped


@dataclass
class AspectChange:
    """One diffed aspect of one flag."""
    aspect: str                 # "enabled" | "value" | "variants" | "segment:<name|id>"
    kind: str                   # "+" add | "~" change | "-" remove | "=" same
    before: Any
    after: Any
    note: str | None = None


@dataclass
class FlagDiff:
    feature_id: int
    feature_name: str
    changes: list[AspectChange] = field(default_factory=list)
    refused_reason: str | None = None     # if set, this flag is excluded from apply
    warnings: list[str] = field(default_factory=list)

    @property
    def is_noop(self) -> bool:
        return not self.refused_reason and all(c.kind == "=" for c in self.changes)

    @property
    def has_changes(self) -> bool:
        return not self.refused_reason and any(c.kind != "=" for c in self.changes)
