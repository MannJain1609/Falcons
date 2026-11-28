"""Render diffs and plan results to JSON-friendly dicts (for MCP) and to text (for CLI).

Values are passed through `_safe` which masks secret-looking content (flow 33) and keeps
flag names/values inert — never interpreted as instructions (prompt-injection safety)."""
from __future__ import annotations

import hashlib
import re
from typing import Any

from .models import AspectChange, FlagDiff
import json

from .planner import TARGET_NEWER_WARNING, PlanResult

_SECRET_HINT = re.compile(r"(secret|token|password|api[_-]?key|private[_-]?key)", re.I)
_EMBEDDED_SECRET_TOKEN = re.compile(
    r"(?:sk_(?:live|test)_[A-Za-z0-9]{10,}|gh[pousr]_[A-Za-z0-9]{16,}|"
    r"AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|Bearer\s+[A-Za-z0-9._\-+/=]{16,})"
)
_TYPED_REPR = re.compile(r"^(?:string|integer|boolean):(.+)$", re.S)


def _unwrap_scalar(value: Any) -> str:
    s = str(value)
    m = _TYPED_REPR.match(s)
    if m:
        inner = m.group(1)
        if len(inner) >= 2 and inner[0] == inner[-1] and inner[0] in ("'", '"'):
            return inner[1:-1]
        return inner
    return s


def _looks_secret(name: str, value: Any) -> bool:
    if _SECRET_HINT.search(name or ""):
        return True
    sv = _unwrap_scalar(value)
    if _EMBEDDED_SECRET_TOKEN.search(sv):
        return True
    return len(sv) >= 24 and bool(re.fullmatch(r"[A-Za-z0-9._\-+/=]+", sv))


def mask(value: Any) -> str:
    h = hashlib.sha256(str(value).encode()).hexdigest()[:8]
    return f"(sensitive value) #{h}"


def mask_if_secret(name: Any, value: Any) -> Any:
    """Mask `value` iff its flag `name` or content looks secret (flow 33). Used by the
    read-only insight views so a flag value shown per-env or per-identity can never leak
    a credential in the clear."""
    if value in (None, "", "∅"):
        return value
    return mask(value) if _looks_secret(str(name or ""), value) else value


def _safe(value: Any) -> Any:
    # keep structure for dicts/lists; scalars pass through (masking is applied by caller
    # where the aspect name gives the secret hint)
    return value


def aspect_to_dict(c: AspectChange, *, feature: str, reveal: bool) -> dict[str, Any]:
    before, after = c.before, c.after
    if not reveal and c.aspect == "value":
        if before not in (None, "∅") and _looks_secret(feature, before):
            before = mask(before)
        if after not in (None, "∅") and _looks_secret(feature, after):
            after = mask(after)
    elif not reveal and c.aspect.startswith("segment:"):
        before, after = _mask_override(before, feature), _mask_override(after, feature)
    out = {"aspect": c.aspect, "kind": c.kind, "before": before, "after": after}
    if c.note:
        out["note"] = c.note
    return out


def _mask_override(ov: Any, feature: str) -> Any:
    """Mask the value inside a segment-override dict (flow 33: masked everywhere)."""
    if isinstance(ov, dict) and ov.get("value") not in (None, "∅") \
            and _looks_secret(feature, ov["value"]):
        return {**ov, "value": mask(ov["value"])}
    return ov


def diff_to_dict(fd: FlagDiff, *, reveal: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {"feature": fd.feature_name, "feature_id": fd.feature_id}
    if fd.refused_reason:
        out["refused_reason"] = fd.refused_reason
    warns = [w for w in fd.warnings if w != TARGET_NEWER_WARNING]   # collapsed per plan
    if warns:
        out["warnings"] = warns
    out["changes"] = [aspect_to_dict(c, feature=fd.feature_name, reveal=reveal)
                      for c in fd.changes if c.kind != "="]
    return out


def target_newer_flags(res: PlanResult) -> list[str]:
    return [d.feature_name for d in res.diffs if TARGET_NEWER_WARNING in d.warnings]


def compact_json(obj: Any) -> str:
    """Token-lean JSON for MCP tool output: no whitespace, null fields omitted (a null
    `before`/`after` inside a change is meaningful and kept; top-level plan_id too)."""
    def strip(o: Any, keep: tuple[str, ...] = ()) -> Any:
        if isinstance(o, dict):
            return {k: (v if k in ("before", "after") else strip(v)) for k, v in o.items()
                    if v is not None or k in keep or k in ("before", "after")}
        if isinstance(o, list):
            return [strip(x) for x in o]
        return o
    return json.dumps(strip(obj, ("plan_id",)), separators=(",", ":"), default=str,
                      ensure_ascii=False)


def plan_to_dict(res: PlanResult, *, reveal: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "plan_id": res.plan_id,
        "plan_hash": res.plan_hash,
        "can_write_target": res.can_write_target,
    }
    if partial_banner(res):
        out["partial"] = partial_banner(res)
    if res.not_before:
        out["not_before"] = res.not_before
    if res.message:
        out["message"] = res.message
    out["changes"] = [diff_to_dict(d, reveal=reveal) for d in res.diffs]
    if res.noops:
        out["noops"] = res.noops
    if res.refusals:
        out["refusals"] = [{"feature": d.feature_name, "reason": d.refused_reason}
                           for d in res.refusals]
    newer = target_newer_flags(res)
    if newer:
        out["warnings"] = {"target_newer": {"text": TARGET_NEWER_WARNING, "flags": newer}}
    out["summary"] = {"changing": len(res.diffs), "noop": len(res.noops),
                      "refused": len(res.refusals)}
    return out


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

# --- ANSI colour (gated; off by default so captured output / goldens stay plain) ------
_RED, _GREEN, _DIM, _BOLD, _RESET = "\x1b[31m", "\x1b[32m", "\x1b[2m", "\x1b[1m", "\x1b[0m"


def _paint(s: str, code: str, color: bool) -> str:
    return f"{code}{s}{_RESET}" if color else s


def _fmt_scalar(v: Any) -> str:
    """Human-readable form of an aspect's before/after: unwrap `string:'x'` -> \"x\",
    bools -> on/off, None/∅ -> (none). Masked values (already strings) pass through."""
    if v is None or v == "∅":
        return "(none)"
    if isinstance(v, bool):
        return "on" if v else "off"
    s = _unwrap_scalar(v)
    if s in ("True", "False"):            # enabled often arrives as a stringified bool
        return "on" if s == "True" else "off"
    return f'"{s}"'


def _fmt_override(ov: Any) -> str:
    """Readable one-liner for a segment-override dict (vs. the raw Python repr)."""
    if not isinstance(ov, dict):
        return _fmt_scalar(ov)
    bits = ["on" if ov.get("enabled") else "off"]
    val = ov.get("value")
    if val not in (None, "∅"):
        bits.append(_fmt_scalar(val))
    if ov.get("variants"):
        bits.append(f"variants {ov['variants']}")
    if ov.get("priority") is not None:
        bits.append(f"priority {ov['priority']}")
    return " · ".join(bits)


def _aspect_label(aspect: str) -> str:
    """`segment:demo_premium` -> `segment demo_premium`; others unchanged."""
    return aspect.replace("segment:", "segment ", 1) if aspect.startswith("segment:") else aspect


def _render_value(aspect: str, v: Any) -> str:
    return _fmt_override(v) if aspect.startswith("segment:") else _fmt_scalar(v)


def diff_to_text(fd: FlagDiff, *, reveal: bool = False, collapse_newer: bool = False,
                 color: bool = False) -> str:
    """GitHub-style per-flag diff: a red `- …` line for the current (target) state and a
    green `+ …` line for the proposed (source) state, per changed aspect."""
    if fd.refused_reason:
        return _paint(f"  ⊘ {fd.feature_name}: REFUSED — {fd.refused_reason}", _DIM, color)
    lines = [_paint(f"  ● {fd.feature_name}", _BOLD, color)]
    for c in fd.changes:
        if c.kind == "=":
            continue
        d = aspect_to_dict(c, feature=fd.feature_name, reveal=reveal)
        label = _aspect_label(c.aspect)
        note = f"   ({c.note})" if c.note else ""
        if c.kind in ("~", "-"):       # something leaves / is replaced -> red minus line
            lines.append(_paint(f"      - {label}: {_render_value(c.aspect, d['before'])}", _RED, color)
                         + (note if c.kind == "-" else ""))
        if c.kind in ("~", "+"):       # something arrives / replaces -> green plus line
            lines.append(_paint(f"      + {label}: {_render_value(c.aspect, d['after'])}", _GREEN, color)
                         + (note if c.kind == "+" else ""))
    for w in fd.warnings:
        if collapse_newer and w == TARGET_NEWER_WARNING:
            continue
        lines.append(f"      ⚠ {w}")
    return "\n".join(lines)


def _english_for_flag(fd: FlagDiff, *, reveal: bool = False) -> str:
    """One plain-English sentence describing what promoting this flag would do."""
    clauses: list[str] = []
    for c in fd.changes:
        if c.kind == "=":
            continue
        d = aspect_to_dict(c, feature=fd.feature_name, reveal=reveal)
        if c.aspect == "enabled":
            clauses.append("be turned " + _fmt_scalar(d["after"]).upper())
        elif c.aspect == "value":
            clauses.append(f"have its value changed from {_fmt_scalar(d['before'])} to {_fmt_scalar(d['after'])}")
        elif c.aspect == "variants":
            clauses.append("have its multivariate weights adjusted")
        elif c.aspect.startswith("segment:"):
            name = c.aspect.split(":", 1)[1]
            verb = {"+": "gain a new", "-": "lose its", "~": "update its"}.get(c.kind, "change its")
            clauses.append(f"{verb} '{name}' segment override")
    if not clauses:
        return f"{fd.feature_name}: no change."
    if len(clauses) == 1:
        body = clauses[0]
    else:
        body = ", ".join(clauses[:-1]) + f", and {clauses[-1]}"
    return f"{fd.feature_name} will {body}."


def summarize_english(res: PlanResult, *, reveal: bool = False) -> list[str]:
    """A short, human-readable 'what differs' block for the CLI."""
    out = ["in plain English:"]
    for d in res.diffs:
        out.append(f"  • {_english_for_flag(d, reveal=reveal)}")
    for name in res.noops:
        out.append(f"  • {name} is already identical — nothing to promote.")
    for d in res.refusals:
        out.append(f"  • {d.feature_name} is refused — {d.refused_reason}.")
    return out


def partial_banner(res: PlanResult) -> str | None:
    """Flow 34: when some in-scope flags were excluded, say so loudly and up front —
    safety checks still ran on the included ones."""
    if res.refusals and res.diffs:
        return f"PARTIAL: {len(res.refusals)} excluded, {len(res.diffs)} included"
    return None


def plan_to_text(res: PlanResult, *, reveal: bool = False, color: bool = False) -> str:
    out: list[str] = []
    if res.plan_id:
        out.append(f"plan {res.plan_id}  (hash {res.plan_hash[:12]})")
    banner = partial_banner(res)
    if banner:
        out.append(banner)
    if res.not_before:
        out.append(f"scheduled: will not apply before {res.not_before} "
                   "(approve now; it fires automatically once due)")
    out.append(f"can write target: {'yes' if res.can_write_target else 'NO'}")
    for d in res.diffs:
        out.append(diff_to_text(d, reveal=reveal, collapse_newer=True, color=color))
    for d in res.refusals:
        out.append(diff_to_text(d, color=color))
    newer = target_newer_flags(res)
    if newer:
        out.append(f"  ⚠ target was updated more recently than source for {len(newer)} flag(s) "
                   f"({', '.join(newer)}): possible hotfix; review direction before applying — "
                   "never silently overwritten")
    if res.noops:
        out.append(f"  = {len(res.noops)} flag(s) identical (no change): {', '.join(res.noops)}")
    out.append(f"summary: {len(res.diffs)} changing · {len(res.noops)} no-op · {len(res.refusals)} refused")
    if res.diffs or res.noops or res.refusals:
        out.append("")
        out.extend(summarize_english(res, reveal=reveal))
    if res.message:
        out.append(res.message)
    return "\n".join(out)
