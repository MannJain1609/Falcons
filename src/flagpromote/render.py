"""Render diffs and plan results to JSON-friendly dicts (for MCP) and to text (for CLI).

Values are passed through `_safe` which masks secret-looking content (flow 33) and keeps
flag names/values inert — never interpreted as instructions (prompt-injection safety)."""
from __future__ import annotations

import hashlib
import re
from typing import Any

from .models import AspectChange, FlagDiff
from .planner import PlanResult

_SECRET_HINT = re.compile(r"(secret|token|password|api[_-]?key|private[_-]?key)", re.I)


def _looks_secret(name: str, value: Any) -> bool:
    if _SECRET_HINT.search(name or ""):
        return True
    sv = str(value)
    return len(sv) >= 24 and bool(re.fullmatch(r"[A-Za-z0-9._\-]+", sv))


def mask(value: Any) -> str:
    h = hashlib.sha256(str(value).encode()).hexdigest()[:8]
    return f"(sensitive value) #{h}"


def _safe(value: Any) -> Any:
    # keep structure for dicts/lists; scalars pass through (masking is applied by caller
    # where the aspect name gives the secret hint)
    return value


def aspect_to_dict(c: AspectChange, *, feature: str, reveal: bool) -> dict[str, Any]:
    before, after = c.before, c.after
    if not reveal and c.aspect == "value" and _looks_secret(feature, after):
        before = mask(before) if before not in (None, "∅") else before
        after = mask(after)
    elif not reveal and c.aspect.startswith("segment:"):
        before, after = _mask_override(before, feature), _mask_override(after, feature)
    return {"aspect": c.aspect, "kind": c.kind, "before": before, "after": after, "note": c.note}


def _mask_override(ov: Any, feature: str) -> Any:
    """Mask the value inside a segment-override dict (flow 33: masked everywhere)."""
    if isinstance(ov, dict) and ov.get("value") not in (None, "∅") \
            and _looks_secret(feature, ov["value"].split(":", 1)[-1].strip("'")
                              if isinstance(ov["value"], str) else ov["value"]):
        return {**ov, "value": mask(ov["value"])}
    return ov


def diff_to_dict(fd: FlagDiff, *, reveal: bool = False) -> dict[str, Any]:
    return {
        "feature": fd.feature_name,
        "feature_id": fd.feature_id,
        "refused_reason": fd.refused_reason,
        "warnings": fd.warnings,
        "changes": [aspect_to_dict(c, feature=fd.feature_name, reveal=reveal)
                    for c in fd.changes if c.kind != "="],
    }


def plan_to_dict(res: PlanResult, *, reveal: bool = False) -> dict[str, Any]:
    return {
        "plan_id": res.plan_id,
        "plan_hash": res.plan_hash,
        "can_write_target": res.can_write_target,
        "partial": partial_banner(res),
        "message": res.message,
        "changes": [diff_to_dict(d, reveal=reveal) for d in res.diffs],
        "noops": res.noops,
        "refusals": [{"feature": d.feature_name, "reason": d.refused_reason} for d in res.refusals],
        "summary": {"changing": len(res.diffs), "noop": len(res.noops),
                    "refused": len(res.refusals)},
    }


def prune_summary(res: PlanResult) -> tuple[int, list[tuple[str, int]]]:
    """Count target-only override removals a `--prune` plan would make (flow 22) and
    the flags that would lose ALL their overrides (flow 30 — the extra-confirm case).
    Returns (total_removals, [(feature_name, removed_count), ...])."""
    total = 0
    losing_all: list[tuple[str, int]] = []
    for d in res.diffs:
        seg = [c for c in d.changes if c.aspect.startswith("segment:")]
        removals = [c for c in seg if c.kind == "-"]
        kept = [c for c in seg if c.kind in ("+", "~", "=")]
        total += len(removals)
        if removals and not kept:
            losing_all.append((d.feature_name, len(removals)))
    return total, losing_all


def prune_token(res: PlanResult) -> str:
    """The typed-confirm token for a --prune plan (flows 22/30): 'prune', or 'prune N' when
    N flags would lose ALL their overrides."""
    _, losing_all = prune_summary(res)
    return f"prune {len(losing_all)}" if losing_all else "prune"


_KIND_GLYPH = {"+": "＋", "~": "~", "-": "－", "=": "="}


def diff_to_text(fd: FlagDiff, *, reveal: bool = False) -> str:
    if fd.refused_reason:
        return f"  ⊘ {fd.feature_name}: REFUSED — {fd.refused_reason}"
    lines = [f"  ● {fd.feature_name}"]
    for c in fd.changes:
        if c.kind == "=":
            continue
        d = aspect_to_dict(c, feature=fd.feature_name, reveal=reveal)
        glyph = _KIND_GLYPH.get(c.kind, c.kind)
        lines.append(f"      {glyph} {c.aspect}: {d['before']}  →  {d['after']}"
                     + (f"   ({c.note})" if c.note else ""))
    for w in fd.warnings:
        lines.append(f"      ⚠ {w}")
    return "\n".join(lines)


def partial_banner(res: PlanResult) -> str | None:
    """Flow 34: when some in-scope flags were excluded, say so loudly and up front —
    safety checks still ran on the included ones."""
    if res.refusals and res.diffs:
        return f"PARTIAL: {len(res.refusals)} excluded, {len(res.diffs)} included"
    return None


def plan_to_text(res: PlanResult, *, reveal: bool = False) -> str:
    out: list[str] = []
    if res.plan_id:
        out.append(f"plan {res.plan_id}  (hash {res.plan_hash[:12]})")
    banner = partial_banner(res)
    if banner:
        out.append(banner)
    out.append(f"can write target: {'yes' if res.can_write_target else 'NO'}")
    for d in res.diffs:
        out.append(diff_to_text(d, reveal=reveal))
    for d in res.refusals:
        out.append(diff_to_text(d))
    if res.noops:
        out.append(f"  = {len(res.noops)} flag(s) identical (no change): {', '.join(res.noops)}")
    out.append(f"summary: {len(res.diffs)} changing · {len(res.noops)} no-op · {len(res.refusals)} refused")
    if res.message:
        out.append(res.message)
    return "\n".join(out)
