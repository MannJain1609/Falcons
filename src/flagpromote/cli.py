"""Flag Promote CLI: diff, plan, approve, reject, withdraw, apply, verify, undo, status,
ledger. The CLI is where humans make out-of-band decisions — note there is an `approve`
verb here but NO approve tool on the MCP server (separation of duties, flow 5).

Exit codes (CI convention, flows 3/38): 0 = no differences / success, 2 = differences
found (diff/plan), 1 = error.
"""
from __future__ import annotations

import json as _json
import os
import sys
import time as _time
from datetime import datetime, timezone
from typing import Optional

import httpx
import typer

from flagpromote import __version__
from flagpromote import apply as apply_mod
from flagpromote import render, scheduler as scheduler_mod, undo as undo_mod, verify as verify_mod
from flagpromote.approval import ApprovalError, approve as approve_fn, reject as reject_fn, withdraw as withdraw_fn
from flagpromote.client import FlagsmithError
from flagpromote.planner import PlanError, build_plan
from flagpromote.runtime import open_runtime as _open_runtime


def open_runtime(*a, **kw):
    """open_runtime + a loud stderr banner naming the resolved environments and their source.
    Printed for every verb that opens a runtime so a silent redirect is impossible; stderr
    keeps --json stdout machine-parseable."""
    cm = _open_runtime(*a, **kw)
    return _Announced(cm)


class _Announced:
    def __init__(self, cm):
        self._cm = cm

    def __enter__(self):
        rt = self._cm.__enter__()
        typer.echo(rt.settings.environment_banner(), err=True)
        return rt

    def __exit__(self, *exc):
        return self._cm.__exit__(*exc)

app = typer.Typer(
    help="Flag Promote — promote Flagsmith flags like code ships.",
    epilog="Quick flow: fp diff -> fp plan -> fp approve -> fp apply -> fp verify -> fp undo",
    no_args_is_help=True,
)


@app.callback()
def _root() -> None:
    """Flag Promote: plan, approve, apply, verify, undo Flagsmith promotions."""


@app.command(epilog="Example: fp version")
def version() -> None:
    """Print the Flag Promote version."""
    typer.echo(f"flagpromote {__version__}")


def _features(names: Optional[list[str]]) -> Optional[list[str]]:
    return list(names) if names else None


def _color() -> bool:
    """Colourise human output only on a real terminal, and never when NO_COLOR is set."""
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _parse_not_before(s: Optional[str]) -> Optional[datetime]:
    """Parse an ISO-8601 `--not-before` value. A value without a timezone is read as UTC;
    include an offset (e.g. 2026-11-29T09:00+05:30) to schedule in a local zone."""
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.strip())
    except ValueError as e:
        raise typer.BadParameter(
            f"--not-before {s!r} is not ISO-8601 (e.g. 2026-11-29T09:00+05:30 or "
            f"2026-11-29T03:30:00Z): {e}"
        )
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@app.command(epilog="Example: fp diff --tag release-42   (exit 0=no diff, 2=changes, 1=error)")
def diff(
    feature: list[str] = typer.Option(None, "--feature", "-f", help="feature name(s) to diff; default = all"),
    tag: Optional[str] = typer.Option(None, "--tag", help="expand a Flagsmith tag to its flags"),
    prune: bool = typer.Option(False, "--prune", help="render target-only overrides as removals"),
    reveal: bool = typer.Option(False, "--reveal", help="reveal masked sensitive values"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """Show what promoting source -> target would change. Creates no plan."""
    with open_runtime() as rt:
        try:
            res = build_plan(rt.client, rt.store, source=rt.source, target=rt.target,
                             requester="(diff)", reason="standalone diff",
                             feature_names=_features(feature), tag=tag, prune=prune, persist=False)
        except (PlanError, FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        typer.echo(_json.dumps(render.plan_to_dict(res, reveal=reveal), indent=2, default=str)
                   if as_json else render.plan_to_text(res, reveal=reveal, color=_color()))
        raise typer.Exit(2 if res.diffs else 0)


@app.command(epilog="Example: fp plan -r mann --reason \"ship release-42\" --tag release-42")
def plan(
    requester: str = typer.Option(..., "--requester", "-r", help="who is requesting the promotion"),
    reason: str = typer.Option(..., "--reason", help="human-readable change reason"),
    feature: list[str] = typer.Option(None, "--feature", "-f", help="feature name(s) in scope; default = all"),
    tag: Optional[str] = typer.Option(None, "--tag", help="expand a Flagsmith tag to its flags"),
    prune: bool = typer.Option(False, "--prune", help="remove target-only segment overrides (requires confirm)"),
    include: list[str] = typer.Option(None, "--include", help="force-include a kill-switch-tagged flag"),
    not_before: Optional[str] = typer.Option(
        None, "--not-before",
        help="schedule apply: ISO-8601 earliest-apply time (e.g. 2026-11-29T09:00+05:30). "
             "Approve now; it fires automatically once due via `fp run-due`/`fp scheduler`."),
    yes: bool = typer.Option(False, "--yes", "-y", help="skip the typed prune confirm (CI)"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """Create an approvable promotion plan."""
    nb = _parse_not_before(not_before)
    with open_runtime() as rt:
        common = dict(source=rt.source, target=rt.target, requester=requester, reason=reason,
                      feature_names=_features(feature), tag=tag, prune=prune,
                      include=tuple(include or ()), batch_cap=rt.settings.batch_cap,
                      ttl_hours=rt.settings.plan_ttl_hours, not_before=nb)
        try:
            # preview first (no persist) so an un-confirmed prune leaves no stored plan
            preview = build_plan(rt.client, rt.store, persist=False, **common)
            if prune and not _confirm_prune(preview, yes):
                typer.echo("aborted (prune not confirmed)", err=True); raise typer.Exit(1)
            res = build_plan(rt.client, rt.store, **common)
        except (PlanError, FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        if as_json:
            payload = render.plan_to_dict(res)
            payload["target_environment"] = rt.settings.environment_banner()   # parity with MCP
            typer.echo(_json.dumps(payload, indent=2, default=str))
        else:
            typer.echo(render.plan_to_text(res, color=_color()))
        raise typer.Exit(2 if res.diffs else 0)


def _confirm_prune(res, yes: bool) -> bool:
    """Argo-style typed confirm for destructive prunes (flows 22, 30). Returns True to
    proceed. No removals -> always True. Removing ALL of a flag's overrides demands a
    stronger token that names the count (flow 30)."""
    total, losing_all = render.prune_summary(res)
    if total == 0:
        return True
    typer.echo(f"--prune will remove {total} target-only override(s):")
    for name, n in losing_all:
        typer.echo(f"  ⚠ {name} will lose ALL {n} of its override(s)")
    if yes:
        return True
    token = f"prune {len(losing_all)}" if losing_all else "prune"
    try:
        resp = typer.prompt(f"type '{token}' to confirm")
    except typer.Abort:
        return False
    return resp.strip() == token


@app.command(epilog="Example: fp approve <plan_id> --as siddhesh")
def approve(
    plan_id: str = typer.Argument(..., help="plan ID to approve"),
    approver: str = typer.Option(..., "--as", help="allowlisted approver name (must differ from requester)"),
) -> None:
    """Approve a plan (out-of-band; requester/editor may not approve)."""
    with open_runtime() as rt:
        allow = rt.settings.approvers_for(rt.target.id)
        try:
            d = approve_fn(rt.store, plan_id, approver, approvers=allow)
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state} by {d.actor} (hash {(d.bound_hash or '')[:12]})")


@app.command(epilog="Example: fp reject <plan_id> --as siddhesh --reason \"hold until Monday\"")
def reject(
    plan_id: str = typer.Argument(..., help="plan ID to reject"),
    approver: str = typer.Option(..., "--as", help="allowlisted reviewer name (must differ from requester)"),
    reason: str = typer.Option(..., "--reason", help="non-empty rejection reason (required)"),
) -> None:
    """Reject a plan with a required reason."""
    with open_runtime() as rt:
        try:
            d = reject_fn(rt.store, plan_id, approver, approvers=rt.settings.approvers_for(rt.target.id), reason=reason)
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state}")


@app.command(epilog="Example: fp withdraw <plan_id> --as mann")
def withdraw(
    plan_id: str = typer.Argument(..., help="pending plan ID to withdraw"),
    requester: str = typer.Option(..., "--as", help="requester or editor withdrawing the plan"),
) -> None:
    """Withdraw your own plan."""
    with open_runtime() as rt:
        try:
            d = withdraw_fn(rt.store, plan_id, requester)
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state}")


@app.command(epilog="Example: fp apply <plan_id> --as siddhesh")
def apply(
    plan_id: str = typer.Argument(..., help="approved plan ID to apply"),
    actor: str = typer.Option(..., "--as", help="actor executing the apply"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """Apply an approved plan to the target environment."""
    with open_runtime() as rt:
        try:
            res = apply_mod.apply_plan(rt.client, rt.store, plan_id, actor=actor)
        except apply_mod.ApplyError as e:
            typer.echo(f"error: {e}", err=True)
            raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith request failed during apply: {e}", err=True)
            raise typer.Exit(1)
        if as_json:
            payload = {
                "plan_id": plan_id,
                "state": res.state,
                "applied": res.applied,
                "already_desired": res.noop,
                "failed": res.failed,
                "idempotent": res.idempotent,
                "message": res.message,
                "target_environment": rt.settings.environment_banner(),
            }
            typer.echo(_json.dumps(payload, indent=2, default=str))
        else:
            typer.echo(f"{plan_id}: {res.state}")
            if res.applied:
                typer.echo(f"  applied: {', '.join(res.applied)}")
            if res.noop:
                typer.echo(f"  already desired: {', '.join(res.noop)}")
            if res.message:
                typer.echo(f"  {res.message}")
        raise typer.Exit(0 if res.state in ("APPLIED",) else 1)


def _print_due_outcomes(outcomes) -> int:
    """Render run-due results; return a process exit code (0 unless an apply errored)."""
    if not outcomes:
        typer.echo("no scheduled plans are due")
        return 0
    bad = 0
    for o in outcomes:
        typer.echo(f"{o.plan_id}: {o.state}" + (f"  ({o.message})" if o.message else ""))
        if o.state == "ERROR":
            bad += 1
    typer.echo(f"fired {len(outcomes)} due plan(s); {bad} error(s)")
    return 1 if bad else 0


@app.command("run-due", epilog="Example: fp run-due --as scheduler   (cron/launchd calls this)")
def run_due(
    actor: str = typer.Option(..., "--as", help="actor recorded as executing the scheduled applies"),
) -> None:
    """Apply every APPROVED plan whose --not-before time has passed, then exit. Idempotent:
    safe to run on a cron/launchd timer. Each apply still re-hashes both sides and voids on
    drift. This is the unattended trigger behind scheduled apply."""
    with open_runtime() as rt:
        outcomes = scheduler_mod.run_due(rt.client, rt.store, actor=actor)
        raise typer.Exit(_print_due_outcomes(outcomes))


@app.command(epilog="Example: fp scheduler --as scheduler --interval 60")
def scheduler(
    actor: str = typer.Option(..., "--as", help="actor recorded as executing the scheduled applies"),
    interval: int = typer.Option(60, "--interval", help="seconds between due-plan checks"),
    once: bool = typer.Option(False, "--once", help="run a single pass and exit (same as run-due)"),
) -> None:
    """Foreground loop that fires due scheduled plans every --interval seconds (Ctrl-C to
    stop). Convenient for a live demo; for production use `fp run-due` from cron/launchd so
    the schedule survives logout and reboot."""
    if interval < 1:
        raise typer.BadParameter("--interval must be at least 1 second")
    with open_runtime() as rt:
        if once:
            raise typer.Exit(_print_due_outcomes(scheduler_mod.run_due(rt.client, rt.store, actor=actor)))
        typer.echo(f"scheduler: polling every {interval}s as {actor} (Ctrl-C to stop)", err=True)
        try:
            while True:
                for o in scheduler_mod.run_due(rt.client, rt.store, actor=actor):
                    typer.echo(f"{o.plan_id}: {o.state}" + (f"  ({o.message})" if o.message else ""))
                _time.sleep(interval)
        except KeyboardInterrupt:
            typer.echo("scheduler stopped", err=True)
            raise typer.Exit(0)


@app.command(epilog="Example: fp resume <plan_id> --as siddhesh")
def resume(
    plan_id: str = typer.Argument(..., help="APPLYING or FAILED plan ID to resume"),
    actor: str = typer.Option(..., "--as", help="actor resuming the apply"),
) -> None:
    """Recover a plan left stuck APPLYING or FAILED by a crash (re-reads each flag)."""
    with open_runtime() as rt:
        try:
            res = apply_mod.resume_plan(rt.client, rt.store, plan_id, actor=actor)
        except apply_mod.ApplyError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith request failed during resume: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {res.state}")
        if res.applied:
            typer.echo(f"  applied: {', '.join(res.applied)}")
        if res.message:
            typer.echo(f"  {res.message}")
        raise typer.Exit(0 if res.state == "APPLIED" else 1)


@app.command(epilog="Example: fp unlock 2 --force --yes")
def unlock(
    target_env: int = typer.Argument(..., help="target env id whose lock to break"),
    force: bool = typer.Option(False, "--force", help="break even a fresh-heartbeat lock"),
    yes: bool = typer.Option(False, "--yes", "-y", help="skip the typed confirm"),
) -> None:
    """Break a stuck apply lock after showing holder, age and last journal row."""
    with open_runtime() as rt:
        lk = rt.store.get_lock(target_env)
        if not lk:
            typer.echo(f"no lock held on env {target_env}"); raise typer.Exit(0)
        age = rt.store.lock_age_seconds(target_env) or 0.0
        typer.echo(f"lock on env {target_env}: holder={lk['holder']} plan={lk['plan_id']} age={age:.0f}s")
        if lk["plan_id"]:
            jr = rt.store.journal(lk["plan_id"])
            if jr:
                typer.echo(f"  last journal: {jr[-1]['status']} {jr[-1].get('detail') or ''}")
        if age < rt.settings.lock_stale_seconds and not force:
            typer.echo(
                f"heartbeat for env {target_env} lock (plan {lk['plan_id']}, holder {lk['holder']}) is fresh "
                f"(<{rt.settings.lock_stale_seconds}s); wait for apply or run `fp unlock {target_env} --force` to break it anyway",
                err=True,
            )
            raise typer.Exit(1)
        if not yes:
            try:
                if typer.prompt("type 'unlock' to confirm").strip() != "unlock":
                    typer.echo("aborted", err=True); raise typer.Exit(1)
            except typer.Abort:
                typer.echo("aborted", err=True); raise typer.Exit(1)
        rt.store.release_lock(target_env)
        if lk["plan_id"]:
            rt.store.add_journal(lk["plan_id"], "LOCK_BROKEN",
                                 detail=f"env {target_env} unlocked by operator (age {age:.0f}s)")
        typer.echo(f"unlocked env {target_env}")


@app.command(epilog="Example: fp abort <plan_id> --as siddhesh")
def abort(
    plan_id: str = typer.Argument(..., help="currently-applying plan ID to abort cooperatively"),
    actor: str = typer.Option(..., "--as", help="actor requesting cooperative abort"),
) -> None:
    """Request a cooperative abort: a running apply stops after its current flag."""
    with open_runtime() as rt:
        rt.store.request_abort(plan_id, requested_by=actor)
        typer.echo(f"{plan_id}: abort requested by {actor}; the apply will stop after the current flag")


@app.command(epilog="Example: fp verify <plan_id>")
def verify(plan_id: str = typer.Argument(..., help="APPLIED plan ID to verify")) -> None:
    """Verify an applied plan structurally and behaviourally."""
    with open_runtime() as rt:
        try:
            vr = verify_mod.verify_plan(rt.client, rt.store, plan_id)
        except verify_mod.VerifyError as e:
            typer.echo(f"error: {e}", err=True)
            raise typer.Exit(1)
        typer.echo(f"{plan_id}: {vr.state}")
        for v in vr.verdicts:
            mark = "✓" if v.structural_ok else "✗"
            typer.echo(f"  {mark} {v.feature_name} [{v.behavioural}]")
            for n in v.notes:
                typer.echo(f"      - {n}")
        raise typer.Exit(0 if vr.ok else 1)


@app.command(epilog="Example: fp undo <plan_id> --as mann --reason \"rollback checkout-v2\"")
def undo(
    plan_id: str = typer.Argument(..., help="APPLIED or VERIFIED plan ID to undo"),
    requester: str = typer.Option(..., "--as", help="actor proposing the undo restore plan"),
    reason: str = typer.Option("revert", "--reason", help="human-readable reason for the undo plan"),
) -> None:
    """Build an undo (restore) plan from an applied plan's snapshot."""
    with open_runtime() as rt:
        try:
            res = undo_mod.build_undo_plan(rt.client, rt.store, plan_id, requester=requester, reason=reason)
        except (PlanError, FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        if res.diffs:
            typer.echo(render.plan_to_text(res, color=_color()))   # what the undo will restore (flow 16)
        else:
            typer.echo(res.message or f"undo plan {res.plan_id}")


@app.command(epilog="Example: fp status <plan_id>")
def status(plan_id: str = typer.Argument(..., help="plan ID to inspect")) -> None:
    """Show a plan's current state, approvals and journal."""
    with open_runtime() as rt:
        p = rt.store.get_plan(plan_id)
        if not p:
            typer.echo(f"no such plan {plan_id}; run `fp ledger` to list recent plan IDs", err=True)
            raise typer.Exit(1)
        typer.echo(f"{plan_id}: {p['state']}  kind={p['kind']}  requester={p['requester']}")
        typer.echo(f"  hash={p['plan_hash'][:12]} approved={ (p['approved_hash'] or '')[:12] } expires={p['expires_at']}")
        if p.get("not_before"):
            typer.echo(f"  scheduled: not before {p['not_before']} (fires via `fp run-due`/`fp scheduler`)")
        for a in rt.store.approvals(plan_id):
            typer.echo(f"  approval: {a['decision']} by {a['actor']} ({a.get('reason') or ''})")
        for j in rt.store.journal(plan_id):
            typer.echo(f"  journal: {j['status']} {j.get('detail') or ''}")


@app.command(epilog="Example: fp ledger --actor siddhesh --tag release-42 --json")
def ledger(
    target_env: Optional[int] = typer.Option(None, "--target-env", help="filter by target environment ID"),
    requester: Optional[str] = typer.Option(None, "--requester", help="filter by plan requester name"),
    actor: Optional[str] = typer.Option(None, "--actor", help="filter by requester OR approver name"),
    tag: Optional[str] = typer.Option(None, "--tag", help="scope tag the plan was built from"),
    since: Optional[str] = typer.Option(None, "--since", help="ISO date/datetime lower bound (inclusive)"),
    until: Optional[str] = typer.Option(None, "--until", help="ISO date/datetime upper bound (inclusive)"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """Query the Flag Promote ledger by env / actor / tag / date."""
    with open_runtime() as rt:
        rows = rt.store.ledger(target_env_id=target_env, requester=requester, actor=actor,
                               tag=tag, since=since, until=until)
        if as_json:
            typer.echo(_json.dumps(rows, indent=2, default=str))
        else:
            for r in rows:
                extra = f"approver={r['approver'] or '—'} hash={r['plan_hash'][:8]}"
                if r["undo_plan_id"]:
                    extra += f" undo={r['undo_plan_id']}"
                if r["voided_approval"]:
                    extra += " VOIDED-AFTER-APPROVAL"
                if r["retries"]:
                    extra += f" retries={r['retries']}"
                typer.echo(f"{r['created_at']}  {r['id']}  {r['state']:<11} {r['kind']:<8} "
                           f"by {r['requester']}  → env {r['target_env_id']}  {extra}")
            if not rows:
                typer.echo("(no plans)")


if __name__ == "__main__":
    app()
