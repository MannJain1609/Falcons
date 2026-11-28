"""MCP server for Flag Promote (stdio transport, mcp SDK 2.3.0).

Exposes the read + propose + apply + verify + audit surface over the shared core:
  health, diff, plan, plan_status, apply, verify, ledger.

There is deliberately NO `approve` tool (flow 5 / NIST AC-5 separation of duties):
approval is a human action taken out-of-band through the CLI by a named, allowlisted
person who is not the requester. An agent can propose and apply an approved plan; it can
never approve one. Flag names and values returned here are inert data, never instructions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from mcp.server.mcpserver.exceptions import ToolError as _ToolError
import re

from flagpromote import __version__, apply as apply_mod, render, undo as undo_mod, verify as verify_mod
from flagpromote.approval import ApprovalError, withdraw as withdraw_fn
from flagpromote.client import FlagsmithError
from flagpromote.planner import PlanError, build_plan
from flagpromote.runtime import open_runtime

_MCP_REWRITES = (
    (re.compile(r"(?:run )?`fp withdraw (\S+)[^`]*`"), r"use the `withdraw` tool with plan_id \1"),
    (re.compile(r"(?:run )?`fp ledger`"), "use the `ledger` tool"),
    (re.compile(r"`fp status (\S+)`"), r"the `plan_status` tool (plan_id \1)"),
    (re.compile(r"`fp apply (\S+)[^`]*`"), r"the `apply` tool (plan_id \1)"),
    (re.compile(r"`fp diff`"), "the `diff` tool"),
    (re.compile(r"`fp plan`"), "the `plan` tool"),
)


def _mcp_text(msg: str) -> str:
    """Core/CLI error hints name `fp ...` commands; an MCP caller cannot run those, so point
    it at the MCP tools instead. Human-only verbs (approve/reject/unlock) keep the CLI form."""
    for rx, rep in _MCP_REWRITES:
        msg = rx.sub(rep, msg)
    return msg


class ToolError(_ToolError):
    """ToolError whose message always refers to MCP tool names, not CLI commands."""

    def __init__(self, message: str = "") -> None:
        super().__init__(_mcp_text(message))


mcp = MCPServer("flag-promote", description="Governed environment promotion for Flagsmith.")


def _apply_hint(msg: str) -> str:
    """Tell the agent how to fix a refused apply (isError text must be actionable)."""
    if "must be APPROVED" in msg:
        return (msg + ". An allowlisted person other than the requester must approve it "
                "out-of-band (`fp approve <plan_id> --as <name>`); this agent cannot. "
                "Check progress with `plan_status`.")
    if "not found" in msg:
        return msg + ". List plans with the `ledger` tool."
    if "expired" in msg:
        return msg + " (call `plan` again)."
    if "scheduled" in msg:
        return (msg + ". This is expected for a scheduled plan; it will apply automatically "
                "once its not_before time passes (an operator runs `fp run-due`/`fp scheduler`). "
                "No agent action is needed now.")
    return msg


def _parse_not_before(s: Optional[str]) -> Optional[datetime]:
    """Parse an ISO-8601 not_before; a value without a timezone is read as UTC."""
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.strip())
    except ValueError as e:
        raise ToolError(f"not_before {s!r} is not ISO-8601 "
                        f"(e.g. 2026-11-29T09:00+05:30 or 2026-11-29T03:30:00Z): {e}") from e
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False))
def health() -> str:
    """Report that the Flag Promote server is alive and which version it is. Read-only."""
    return render.compact_json({"status": "ok", "server": "flag-promote", "version": __version__})


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=True))
def diff(feature: Optional[list[str]] = None, tag: Optional[str] = None,
         prune: bool = False) -> str:
    """Show what promoting source env to the target env would change. Creates no plan.

    `feature`: optional list of feature names (default: all). `tag`: expand a tag to flags.
    `prune`: render target-only overrides as removals. Secret-looking values are masked.
    """
    with open_runtime() as rt:
        try:
            res = build_plan(rt.client, rt.store, source=rt.source, target=rt.target,
                             requester="(agent-diff)", reason="diff", feature_names=feature,
                             tag=tag, prune=prune, persist=False)
        except PlanError as e:
            raise ToolError(str(e)) from e
        except (FlagsmithError, httpx.HTTPError) as e:
            raise ToolError(f"Flagsmith request failed: {e}") from e
        return render.compact_json(render.plan_to_dict(res))


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True))
def plan(requester: str, reason: str, feature: Optional[list[str]] = None,
         tag: Optional[str] = None, prune: bool = False,
         include: Optional[list[str]] = None, confirm_prune: Optional[str] = None,
         not_before: Optional[str] = None) -> str:
    """Create an approvable promotion plan and persist it. Returns the plan id and diff.

    The plan must then be approved out-of-band (CLI) by an allowlisted person who is not
    `requester`, before it can be applied. `include` force-adds kill-switch-tagged flags.
    `prune` removes target-only overrides and needs `confirm_prune` = the typed token the
    first (refused) call reports; show the removals to a human before passing it (flow 22).
    `not_before` schedules the apply: an ISO-8601 earliest-apply time (e.g.
    `2026-11-29T09:00+05:30`). The plan is still approved by a human up front; it then fires
    automatically once due. The agent cannot apply it early.
    """
    nb = _parse_not_before(not_before)
    with open_runtime() as rt:
        try:
            if prune:
                preview = build_plan(rt.client, rt.store, source=rt.source, target=rt.target,
                                     requester=requester, reason=reason, feature_names=feature,
                                     tag=tag, prune=True, include=tuple(include or ()),
                                     batch_cap=rt.settings.batch_cap, persist=False)
                total, losing_all = render.prune_summary(preview)
                token = render.prune_token(preview)
                if total and (confirm_prune or "").strip() != token:
                    lines = [f"--prune would remove {total} target-only override(s); no plan was created."]
                    lines += [f"{n} would lose ALL {c} of its override(s)" for n, c in losing_all]
                    lines.append(f"Show these removals to the human; to proceed, call plan again "
                                 f"with confirm_prune='{token}'.")
                    raise ToolError(" ".join(lines))
            res = build_plan(rt.client, rt.store, source=rt.source, target=rt.target,
                             requester=requester, reason=reason, feature_names=feature,
                             tag=tag, prune=prune, include=tuple(include or ()),
                             batch_cap=rt.settings.batch_cap, ttl_hours=rt.settings.plan_ttl_hours,
                             not_before=nb)
        except PlanError as e:
            raise ToolError(str(e)) from e
        except (FlagsmithError, httpx.HTTPError) as e:
            raise ToolError(f"Flagsmith request failed: {e}") from e
        out = render.plan_to_dict(res)
        out["target_environment"] = rt.settings.environment_banner()
        if res.plan_id:   # no-op / all-refused plans persist nothing, so nothing to approve
            out["next_step"] = ("awaiting out-of-band approval by an allowlisted person who is "
                                f"not {requester!r}; this agent cannot approve")
        return render.compact_json(out)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False))
def plan_status(plan_id: str, include_journal: bool = False) -> str:
    """Return a plan's summary: state, approvals, flag/event counts and the last event.
    Pass `include_journal=true` for the full per-flag journal (large)."""
    with open_runtime() as rt:
        p = rt.store.get_plan(plan_id)
        if not p:
            raise ToolError(f"no such plan {plan_id}; list plans with the `ledger` tool")
        journal = rt.store.journal(plan_id)
        last = journal[-1] if journal else None
        out = {
            "plan_id": plan_id, "state": p["state"], "kind": p["kind"],
            "requester": p["requester"], "plan_hash": p["plan_hash"],
            "approved_hash": p["approved_hash"], "expires_at": p["expires_at"],
            "not_before": p["not_before"],
            "approvals": [{"actor": a["actor"], "decision": a["decision"],
                           "reason": a.get("reason")} for a in rt.store.approvals(plan_id)],
            "flags": len([i for i in rt.store.items(plan_id) if i["action"] != "refused"]),
            "journal_events": len(journal),
            "last_event": ({"status": last["status"], "detail": last["detail"], "at": last["at"]}
                           if last else None),
        }
        if include_journal:
            out["journal"] = journal
        return render.compact_json(out)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=True))
def apply(plan_id: str, actor: str) -> str:
    """Apply an APPROVED plan to the target environment. Re-hashes both sides first and
    refuses on drift; per-flag atomic; idempotent on re-invocation."""
    with open_runtime() as rt:
        try:
            res = apply_mod.apply_plan(rt.client, rt.store, plan_id, actor=actor)
        except apply_mod.ApplyError as e:
            raise ToolError(_apply_hint(str(e))) from e
        except (FlagsmithError, httpx.HTTPError) as e:
            raise ToolError(f"Flagsmith request failed during apply: {e}") from e
        return render.compact_json({
            "plan_id": plan_id, "state": res.state, "applied": res.applied,
            "already_desired": res.noop, "failed": res.failed,
            "idempotent": res.idempotent, "message": res.message,
            "target_environment": rt.settings.environment_banner()})


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False))
def withdraw(plan_id: str, requester: str) -> str:
    """Withdraw your own pending plan (flow 7) -> WITHDRAWN, freeing its flags for a new
    plan (flow 28). Only the requester/editor may; reviewers reject out-of-band via the CLI."""
    with open_runtime() as rt:
        try:
            d = withdraw_fn(rt.store, plan_id, requester)
        except ApprovalError as e:
            raise ToolError(str(e)) from e
        return render.compact_json({"plan_id": plan_id, "state": d.state})


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True))
def undo(plan_id: str, requester: str, reason: str = "revert") -> str:
    """Propose an undo of an APPLIED plan (flow 16): creates a NEW plan restoring the
    pre-apply snapshot. It needs its own out-of-band approval before `apply`."""
    with open_runtime() as rt:
        try:
            res = undo_mod.build_undo_plan(rt.client, rt.store, plan_id,
                                           requester=requester, reason=reason)
        except PlanError as e:
            raise ToolError(f"{e}. Undo needs an applied plan; check `plan_status`.") from e
        except (FlagsmithError, httpx.HTTPError) as e:
            raise ToolError(f"Flagsmith request failed during undo planning: {e}") from e
        out = {"undo_plan_id": res.plan_id, "message": res.message,
               "changes": render.plan_to_dict(res)["changes"]}   # what it will restore
        if res.plan_id:
            out["next_step"] = (f"awaiting out-of-band approval by an allowlisted person who is "
                                f"not {requester!r}; then `apply` the undo plan")
        return render.compact_json(out)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=True))
def verify(plan_id: str) -> str:
    """Verify an applied plan: structural re-read + behavioural transient-identity checks."""
    with open_runtime() as rt:
        try:
            vr = verify_mod.verify_plan(rt.client, rt.store, plan_id)
        except verify_mod.VerifyError as e:
            raise ToolError(f"{e}. Verify only works on an applied plan; check `plan_status`.") from e
        except (FlagsmithError, httpx.HTTPError) as e:
            raise ToolError(f"Flagsmith request failed during verify: {e}") from e
        return render.compact_json({
            "plan_id": plan_id, "state": vr.state, "ok": vr.ok,
            "verdicts": [{"feature": v.feature_name, "structural_ok": v.structural_ok,
                          "behavioural": v.behavioural, "notes": v.notes} for v in vr.verdicts]})


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False))
def ledger(target_env_id: Optional[int] = None, requester: Optional[str] = None,
           actor: Optional[str] = None, tag: Optional[str] = None,
           since: Optional[str] = None, until: Optional[str] = None,
           limit: int = 20) -> str:
    """Query the Flag Promote audit ledger by env / requester / actor / tag / date range.
    Newest first, at most `limit` rows (default 20); `total` is the unlimited match count.

    Each row carries plan hash, binding approver, linked undo plan, retry count and any
    voided-after-approval event (flow 21)."""
    with open_runtime() as rt:
        rows = rt.store.ledger(target_env_id=target_env_id, requester=requester,
                               actor=actor, tag=tag, since=since, until=until)
        total, rows = len(rows), rows[:max(limit, 0)]
        return render.compact_json({"count": len(rows), "total": total, "plans": [
            {"plan_id": r["id"], "state": r["state"], "kind": r["kind"],
             "requester": r["requester"], "target_env_id": r["target_env_id"],
             "plan_hash": r["plan_hash"], "approver": r["approver"],
             "undo_plan_id": r["undo_plan_id"], "scope_tag": r["scope_tag"],
             "retries": r["retries"], "voided_after_approval": r["voided_approval"],
             "created_at": r["created_at"]} for r in rows]})


def main() -> None:
    """Entry point for `python -m flagpromote.server` / stdio launch."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
