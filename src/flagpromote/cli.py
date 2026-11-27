"""Flag Promote CLI: diff, plan, approve, reject, withdraw, apply, verify, undo, status,
ledger. The CLI is where humans make out-of-band decisions — note there is an `approve`
verb here but NO approve tool on the MCP server (separation of duties, flow 5).

Exit codes (CI convention, flows 3/38): 0 = no differences / success, 2 = differences
found (diff/plan), 1 = error.
"""
from __future__ import annotations

import json as _json
from typing import Optional

import typer

from flagpromote import __version__
from flagpromote import apply as apply_mod
from flagpromote import render, undo as undo_mod, verify as verify_mod
from flagpromote.approval import ApprovalError, approve as approve_fn, reject as reject_fn, withdraw as withdraw_fn
from flagpromote.planner import PlanError, build_plan
from flagpromote.runtime import open_runtime

app = typer.Typer(help="Flag Promote — promote Flagsmith flags like code ships.", no_args_is_help=True)


@app.callback()
def _root() -> None:
    """Flag Promote: plan, approve, apply, verify, undo Flagsmith promotions."""


@app.command()
def version() -> None:
    """Print the Flag Promote version."""
    typer.echo(f"flagpromote {__version__}")


def _features(names: Optional[list[str]]) -> Optional[list[str]]:
    return list(names) if names else None


@app.command()
def diff(
    feature: list[str] = typer.Option(None, "--feature", "-f", help="feature name(s); default = all"),
    tag: Optional[str] = typer.Option(None, "--tag", help="expand a tag to its flags"),
    prune: bool = typer.Option(False, "--prune", help="render target-only overrides as removals"),
    reveal: bool = typer.Option(False, "--reveal", help="reveal masked sensitive values"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable output"),
) -> None:
    """Show what promoting source -> target would change. Creates no plan."""
    with open_runtime() as rt:
        try:
            res = build_plan(rt.client, rt.store, source=rt.source, target=rt.target,
                             requester="(diff)", reason="standalone diff",
                             feature_names=_features(feature), tag=tag, prune=prune, persist=False)
        except PlanError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        typer.echo(_json.dumps(render.plan_to_dict(res, reveal=reveal), indent=2, default=str)
                   if as_json else render.plan_to_text(res, reveal=reveal))
        raise typer.Exit(2 if res.diffs else 0)


@app.command()
def plan(
    requester: str = typer.Option(..., "--requester", "-r", help="who is requesting the promotion"),
    reason: str = typer.Option(..., "--reason", help="why"),
    feature: list[str] = typer.Option(None, "--feature", "-f"),
    tag: Optional[str] = typer.Option(None, "--tag"),
    prune: bool = typer.Option(False, "--prune"),
    include: list[str] = typer.Option(None, "--include", help="force-include a kill-switch-tagged flag"),
    yes: bool = typer.Option(False, "--yes", "-y", help="skip the typed prune confirm (CI)"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Create an approvable promotion plan."""
    with open_runtime() as rt:
        common = dict(source=rt.source, target=rt.target, requester=requester, reason=reason,
                      feature_names=_features(feature), tag=tag, prune=prune,
                      include=tuple(include or ()), batch_cap=rt.settings.batch_cap,
                      ttl_hours=rt.settings.plan_ttl_hours)
        try:
            # preview first (no persist) so an un-confirmed prune leaves no stored plan
            preview = build_plan(rt.client, rt.store, persist=False, **common)
            if prune and not _confirm_prune(preview, yes):
                typer.echo("aborted (prune not confirmed)", err=True); raise typer.Exit(1)
            res = build_plan(rt.client, rt.store, **common)
        except PlanError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        typer.echo(_json.dumps(render.plan_to_dict(res), indent=2, default=str)
                   if as_json else render.plan_to_text(res))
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


@app.command()
def approve(plan_id: str, approver: str = typer.Option(..., "--as", help="your name (allowlisted)")) -> None:
    """Approve a plan (out-of-band; requester/editor may not approve)."""
    with open_runtime() as rt:
        allow = rt.settings.approvers_for(rt.target.id)
        try:
            d = approve_fn(rt.store, plan_id, approver, approvers=allow)
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state} by {d.actor} (hash {(d.bound_hash or '')[:12]})")


@app.command()
def reject(plan_id: str, approver: str = typer.Option(..., "--as"),
           reason: str = typer.Option(..., "--reason", help="required")) -> None:
    """Reject a plan with a required reason."""
    with open_runtime() as rt:
        try:
            d = reject_fn(rt.store, plan_id, approver, approvers=rt.settings.approvers_for(rt.target.id), reason=reason)
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state}")


@app.command()
def withdraw(plan_id: str, requester: str = typer.Option(..., "--as")) -> None:
    """Withdraw your own plan."""
    with open_runtime() as rt:
        try:
            d = withdraw_fn(rt.store, plan_id, requester)
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state}")


def _apply_next(msg: str, plan_id: str) -> str:
    """Error text that says what to do next (clig.dev): who must act, which command."""
    if "must be APPROVED" in msg:
        return (f"{msg}. An allowlisted person other than the requester must run "
                f"`fp approve {plan_id} --as <name>` first; check `fp status {plan_id}`.")
    if "not found" in msg:
        return f"{msg}. List plans with `fp ledger`."
    if "expired" in msg:
        return f"{msg}: run `fp plan` again and get it re-approved."
    if "locked" in msg:
        return f"{msg}. If no apply is running, inspect with `fp unlock <target_env_id>`."
    return msg


@app.command()
def apply(plan_id: str, actor: str = typer.Option(..., "--as")) -> None:
    """Apply an approved plan to the target environment."""
    with open_runtime() as rt:
        try:
            res = apply_mod.apply_plan(rt.client, rt.store, plan_id, actor=actor)
        except apply_mod.ApplyError as e:
            typer.echo(f"error: {_apply_next(str(e), plan_id)}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {res.state}")
        if res.applied:
            typer.echo(f"  applied: {', '.join(res.applied)}")
        if res.noop:
            typer.echo(f"  already desired: {', '.join(res.noop)}")
        if res.message:
            typer.echo(f"  {res.message}")
        raise typer.Exit(0 if res.state in ("APPLIED",) else 1)


@app.command()
def resume(plan_id: str, actor: str = typer.Option(..., "--as")) -> None:
    """Recover a plan left stuck APPLYING by a crash (re-reads each flag; flow 24)."""
    with open_runtime() as rt:
        try:
            res = apply_mod.resume_plan(rt.client, rt.store, plan_id, actor=actor)
        except apply_mod.ApplyError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {res.state}")
        if res.applied:
            typer.echo(f"  applied: {', '.join(res.applied)}")
        if res.message:
            typer.echo(f"  {res.message}")
        raise typer.Exit(0 if res.state == "APPLIED" else 1)


@app.command()
def unlock(target_env: int = typer.Argument(..., help="target env id whose lock to break"),
           force: bool = typer.Option(False, "--force", help="break even a fresh-heartbeat lock"),
           yes: bool = typer.Option(False, "--yes", "-y", help="skip the typed confirm")) -> None:
    """Break a stuck apply lock after showing holder, age and last journal row (flow 27)."""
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
            typer.echo(f"heartbeat is fresh (<{rt.settings.lock_stale_seconds}s); an apply may still be "
                       "running — use --force to break it anyway", err=True)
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


@app.command()
def abort(plan_id: str, actor: str = typer.Option(..., "--as")) -> None:
    """Request a cooperative abort: a running apply stops after its current flag (flow 32)."""
    with open_runtime() as rt:
        rt.store.request_abort(plan_id, requested_by=actor)
        typer.echo(f"{plan_id}: abort requested by {actor}; the apply will stop after the current flag")


@app.command()
def verify(plan_id: str) -> None:
    """Verify an applied plan structurally and behaviourally."""
    with open_runtime() as rt:
        try:
            vr = verify_mod.verify_plan(rt.client, rt.store, plan_id)
        except verify_mod.VerifyError as e:
            typer.echo(f"error: {e}. Verify works on an applied plan; check `fp status {plan_id}`.",
                       err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {vr.state}")
        for v in vr.verdicts:
            mark = "✓" if v.structural_ok else "✗"
            typer.echo(f"  {mark} {v.feature_name} [{v.behavioural}]")
            for n in v.notes:
                typer.echo(f"      - {n}")
        raise typer.Exit(0 if vr.ok else 1)


@app.command()
def undo(plan_id: str, requester: str = typer.Option(..., "--as"),
         reason: str = typer.Option("revert", "--reason")) -> None:
    """Build an undo (restore) plan from an applied plan's snapshot."""
    with open_runtime() as rt:
        try:
            res = undo_mod.build_undo_plan(rt.client, rt.store, plan_id, requester=requester, reason=reason)
        except PlanError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        if res.diffs:
            typer.echo(render.plan_to_text(res))   # what the undo will restore (flow 16)
        else:
            typer.echo(res.message or f"undo plan {res.plan_id}")


@app.command()
def status(plan_id: str) -> None:
    """Show a plan's current state, approvals and journal."""
    with open_runtime() as rt:
        p = rt.store.get_plan(plan_id)
        if not p:
            typer.echo(f"no such plan {plan_id}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {p['state']}  kind={p['kind']}  requester={p['requester']}")
        typer.echo(f"  hash={p['plan_hash'][:12]} approved={ (p['approved_hash'] or '')[:12] } expires={p['expires_at']}")
        for a in rt.store.approvals(plan_id):
            typer.echo(f"  approval: {a['decision']} by {a['actor']} ({a.get('reason') or ''})")
        for j in rt.store.journal(plan_id):
            typer.echo(f"  journal: {j['status']} {j.get('detail') or ''}")


@app.command()
def ledger(target_env: Optional[int] = typer.Option(None, "--target-env"),
           requester: Optional[str] = typer.Option(None, "--requester"),
           actor: Optional[str] = typer.Option(None, "--actor", help="requester OR approver"),
           tag: Optional[str] = typer.Option(None, "--tag", help="scope tag the plan was built from"),
           since: Optional[str] = typer.Option(None, "--since", help="ISO date lower bound"),
           until: Optional[str] = typer.Option(None, "--until", help="ISO date upper bound"),
           as_json: bool = typer.Option(False, "--json")) -> None:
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
