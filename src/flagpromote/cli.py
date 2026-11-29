"""Flag Promote CLI: diff, plan, approve, reject, withdraw, apply, verify, undo, status,
ledger. The CLI is where humans make out-of-band decisions — note there is an `approve`
verb here but NO approve tool on the MCP server (separation of duties, flow 5).

Identity is the caller's own Flagsmith account (`fp login` / FP_USER_TOKEN), resolved via
`/auth/users/me/` on every command. There is no `--as` or `--requester`: passing either is
an error pointing at `fp login`.

Exit codes (CI convention, flows 3/38): 0 = no differences / success, 2 = differences
found (diff/plan), 1 = error.
"""
from __future__ import annotations

import json as _json
import os
import sys
import time as _time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
import typer

from flagpromote import __version__
from flagpromote import authz
from flagpromote import identity as identity_mod
from flagpromote import apply as apply_mod
from flagpromote import flags as flags_mod
from flagpromote import insights as insights_mod
from flagpromote import ops as ops_mod
from flagpromote import render, scheduler as scheduler_mod, tags as tags_mod, undo as undo_mod, verify as verify_mod
from flagpromote.approval import ApprovalError, withdraw as withdraw_fn
from flagpromote.client import FlagsmithClient, FlagsmithError
from flagpromote.config import Settings
from flagpromote.identity import IdentityError
from flagpromote.flags import FlagError
from flagpromote.insights import InsightError
from flagpromote.ops import OpsError
from flagpromote.planner import EnvRef, PlanError, build_plan
from flagpromote.runtime import open_runtime as _open_runtime
from flagpromote.tags import TagError


def open_runtime(*a, **kw):
    """open_runtime + a loud stderr banner naming the resolved environments and their source.
    Printed for every verb that opens a runtime so a silent redirect is impossible; stderr
    keeps --json stdout machine-parseable."""
    cm = _open_runtime(*a, **kw)
    return _Announced(cm)


class _Announced:
    def __init__(self, cm):
        self._cm = cm
        self._entered = False

    def __enter__(self):
        try:
            rt = self._cm.__enter__()
        except IdentityError as e:
            typer.echo(f"error: {e}", err=True)
            raise typer.Exit(1)
        self._entered = True
        try:
            who = rt.who()
        except (IdentityError, FlagsmithError, httpx.HTTPError) as e:
            self._cm.__exit__(None, None, None)
            typer.echo(f"error: {e}", err=True)
            raise typer.Exit(1)
        typer.echo(rt.settings.environment_banner(), err=True)
        typer.echo(f"acting as {who.principal} (Flagsmith user id {who.user_id})", err=True)
        return rt

    def __exit__(self, *exc):
        return self._cm.__exit__(*exc)


_LEGACY_IDENTITY = ("{opt} is no longer supported: Flag Promote identifies you by your own Flagsmith "
                    "account, not a typed name. Run `fp login` (or set FP_USER_TOKEN for an agent/CI "
                    "account); `fp whoami` shows who you are.")


def _no_legacy_identity(**given: Optional[str]) -> None:
    """Refuse the removed free-text identity options before doing anything else. Exit 1 (an
    error), never 2, so CI cannot mistake it for 'differences found'."""
    for opt, val in given.items():
        if val is not None:
            typer.echo(f"error: {_LEGACY_IDENTITY.format(opt=opt)}", err=True)
            raise typer.Exit(1)


def _legacy_as() -> Any:
    return typer.Option(None, "--as", hidden=True, help="removed; use `fp login`")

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


def _token_client(token: str) -> tuple[Settings, FlagsmithClient]:
    import dataclasses
    s = dataclasses.replace(Settings.from_env(), api_token=token)
    return s, FlagsmithClient(s, auth="token")


@app.command(epilog="Example: fp login --email you@example.com   (password is prompted, never echoed)")
def login(
    email: Optional[str] = typer.Option(None, "--email", help="your Flagsmith account email"),
    password_stdin: bool = typer.Option(False, "--password-stdin",
                                        help="read the password from stdin (scripts) instead of prompting"),
) -> None:
    """Log in with your own Flagsmith account; the token is stored owner-only (0600) and is
    never printed. Every later command acts as this account."""
    api_url = Settings.from_env().api_url
    email = (email or typer.prompt("Flagsmith email")).strip()
    password = sys.stdin.readline().rstrip("\r\n") if password_stdin else \
        typer.prompt("Flagsmith password", hide_input=True)
    try:
        token = identity_mod.login(api_url, email, password)
        _s, client = _token_client(token)
        with client:
            who = identity_mod.resolve_identity(client)
        path = identity_mod.save_token(token, email=who.email, api_url=api_url)
    except IdentityError as e:
        typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
    except (FlagsmithError, httpx.HTTPError) as e:
        typer.echo(f"error: could not reach Flagsmith at {api_url}: {type(e).__name__}", err=True)
        raise typer.Exit(1)
    typer.echo(f"logged in as {who.email} (Flagsmith user id {who.user_id}); token saved to {path} (owner-only)")
    if os.environ.get(identity_mod.ENV_TOKEN):
        typer.echo(f"note: {identity_mod.ENV_TOKEN} is set and takes precedence over this login", err=True)


@app.command(epilog="Example: fp whoami --json")
def whoami(as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output")) -> None:
    """Show which Flagsmith account you are acting as, where its token comes from (never the
    token itself), and its permissions on the source and target environments."""
    s0 = Settings.from_env()
    try:
        stored = identity_mod.load_token(s0.api_url)
        if stored is None:
            raise identity_mod.NotLoggedIn(f"not logged in to Flagsmith at {s0.api_url}; {identity_mod.LOGIN_HINT}")
        s, client = _token_client(stored.token)
        with client:
            who = identity_mod.resolve_identity(client)
            perms = {}
            for label, key in (("source", s.source_env_key), ("target", s.target_env_key)):
                if key:
                    p = identity_mod.env_permissions(client, key)
                    perms[label] = {"env_key": key, "admin": p.admin, "permissions": sorted(p.permissions),
                                    "can_approve": p.has(identity_mod.APPROVE),
                                    "can_update": p.has(identity_mod.UPDATE)}
    except IdentityError as e:
        typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
    except (FlagsmithError, httpx.HTTPError) as e:
        typer.echo(f"error: Flagsmith request failed: {e}", err=True); raise typer.Exit(1)
    out = {**who.as_dict(), "token_source": stored.source, "api_url": s.api_url, "environments": perms}
    if as_json:
        typer.echo(_json.dumps(out, indent=2))
        return
    typer.echo(f"{who.email} (Flagsmith user id {who.user_id}) via {stored.source}")
    for label, p in perms.items():
        role = "admin" if p["admin"] else ", ".join(p["permissions"]) or "no access"
        typer.echo(f"  {label} ({p['env_key']}): {role}")


@app.command(epilog="Example: fp logout   |   fp logout --local-only")
def logout(
    local_only: bool = typer.Option(False, "--local-only",
                                    help="only delete the stored file; do not revoke the token on Flagsmith"),
) -> None:
    """Forget your stored login. By default the token is also revoked on Flagsmith, which
    signs this account out everywhere that token is used."""
    s0 = Settings.from_env()
    path = identity_mod.credentials_path()
    revoked = False
    if path.exists() and not local_only:
        try:
            stored = identity_mod.load_token(s0.api_url, env={k: v for k, v in os.environ.items()
                                                              if k != identity_mod.ENV_TOKEN})
            if stored is not None:
                _s, client = _token_client(stored.token)
                with client:
                    identity_mod.revoke_token(client)
                revoked = True
        except (IdentityError, FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"warning: could not revoke the token on Flagsmith ({type(e).__name__}); "
                       f"removing the local copy anyway", err=True)
    removed = identity_mod.clear_token()
    typer.echo(("logged out" + (" (token revoked on Flagsmith)" if revoked else "")) if removed
               else f"no stored login at {path}")
    if os.environ.get(identity_mod.ENV_TOKEN):
        typer.echo(f"note: {identity_mod.ENV_TOKEN} is still set; unset it to stop acting as that account", err=True)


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


@app.command(epilog="Example: fp plan --reason \"ship release-42\" --tag release-42")
def plan(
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
    legacy_requester: Optional[str] = typer.Option(None, "--requester", "-r", hidden=True,
                                                   help="removed; use `fp login`"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Create an approvable promotion plan, requested by your Flagsmith account."""
    _no_legacy_identity(**{"--requester": legacy_requester, "--as": legacy_as})
    nb = _parse_not_before(not_before)
    with open_runtime() as rt:
        common = dict(source=rt.source, target=rt.target, requester=rt.who(), reason=reason,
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
            payload["acting_as"] = rt.who().as_dict()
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


@app.command(epilog="Example: fp approve <plan_id> --reason \"reviewed diff\"")
def approve(
    plan_id: str = typer.Argument(..., help="plan ID to approve"),
    reason: Optional[str] = typer.Option(None, "--reason", help="optional approval note"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Approve a plan as your Flagsmith account. Needs APPROVE_CHANGE_REQUEST (or environment
    admin) on the target environment; the requester/an editor (by account) may not approve."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        try:
            d = authz.approve_as(rt.client, rt.store, plan_id, rt.who(), reason=reason)
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith permission check failed: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state} by {d.actor} (Flagsmith user id {d.actor_id}) "
                   f"(hash {(d.bound_hash or '')[:12]})")


@app.command(epilog="Example: fp reject <plan_id> --reason \"hold until Monday\"")
def reject(
    plan_id: str = typer.Argument(..., help="plan ID to reject"),
    reason: str = typer.Option(..., "--reason", help="non-empty rejection reason (required)"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Reject a plan with a required reason (a reviewer decision: same permission as approve)."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        try:
            d = authz.reject_as(rt.client, rt.store, plan_id, rt.who(), reason=reason)
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith permission check failed: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state}")


@app.command(epilog="Example: fp withdraw <plan_id>")
def withdraw(
    plan_id: str = typer.Argument(..., help="pending plan ID to withdraw"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Withdraw your own plan (you must be its requester or an editor, by account)."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        try:
            d = withdraw_fn(rt.store, plan_id, rt.who())
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"{plan_id}: {d.state}")


@app.command(epilog="Example: fp apply <plan_id>")
def apply(
    plan_id: str = typer.Argument(..., help="approved plan ID to apply"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Apply an approved plan with your own Flagsmith token (Flagsmith enforces
    UPDATE_FEATURE_STATE on the target). With FP_APPLY_REQUIRES_APPROVER=1 only the approving
    account may apply."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        try:
            authz.check_can_apply(rt.client, rt.store, plan_id, rt.who(),
                                  require_approver=rt.settings.require_approver_applies)
            res = apply_mod.apply_plan(rt.client, rt.store, plan_id, actor=rt.who())
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True)
            raise typer.Exit(1)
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


@app.command("set-flag", epilog="Example: fp set-flag checkout --on   (or --off; --env source)")
def set_flag(
    flag: str = typer.Argument(..., help="flag name or numeric id"),
    enabled: bool = typer.Option(..., "--on/--off", help="enable (--on) or disable (--off) the flag"),
    env: Optional[str] = typer.Option(None, "--env", help="'source'/'target' (default: target)"),
    reason: str = typer.Option("operational toggle", "--reason", help="why (recorded in the ledger)"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Directly enable/disable ONE flag in one environment — an immediate, UNGOVERNED write with
    no approval gate (bypasses separation of duties; your Flagsmith account is recorded as sole
    author and Flagsmith enforces your UPDATE_FEATURE_STATE). Still journaled to the ledger,
    drift-checked, and reversible with `fp undo`. No-op if the flag is already in the requested
    state. Use for fast operational on/off such as a kill switch."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        env_key, env_id, scope = _resolve_env_cli(rt, env)
        try:
            res = ops_mod.set_flag_enabled(
                rt.client, rt.store, flag=flag, enabled=enabled,
                env=EnvRef(key=env_key, id=env_id), env_label=scope, actor=rt.who(), reason=reason)
        except OpsError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith request failed during toggle: {e}", err=True); raise typer.Exit(1)
        if as_json:
            typer.echo(_json.dumps({
                "flag": res.flag, "feature_id": res.feature_id, "environment": res.environment,
                "enabled_before": res.enabled_before, "enabled_after": res.enabled_after,
                "changed": res.changed, "plan_id": res.plan_id,
                "governance_tags": res.governance_tags, "message": res.message,
                "target_environment": rt.settings.environment_banner(),
            }, indent=2, default=str))
        else:
            mark = "●" if res.enabled_after else "○"
            state = "enabled" if res.enabled_after else "disabled"
            if res.changed:
                typer.echo(f"{mark} {res.flag} {state} in {res.environment}  (plan {res.plan_id})")
                typer.echo(f"  undo with: fp undo {res.plan_id}")
            else:
                typer.echo(f"{mark} {res.flag} already {state} in {res.environment}; no change")
            if res.governance_tags:
                typer.echo(f"  note: carries governance tag(s) {res.governance_tags}", err=True)
        raise typer.Exit(0)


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


def _due_precheck(rt):
    def check(pid: str) -> None:
        try:
            authz.check_can_apply(rt.client, rt.store, pid, rt.who(),
                                  require_approver=rt.settings.require_approver_applies)
        except ApprovalError as e:
            raise apply_mod.ApplyError(str(e)) from e
    return check


@app.command("run-due", epilog="Example: fp run-due   (cron/launchd calls this, logged in as the scheduler account)")
def run_due(legacy_as: Optional[str] = _legacy_as()) -> None:
    """Apply every APPROVED plan whose --not-before time has passed, then exit, as the logged-in
    account (it needs UPDATE_FEATURE_STATE on the target). Idempotent: safe to run on a
    cron/launchd timer. Each apply still re-hashes both sides and voids on drift."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        outcomes = scheduler_mod.run_due(rt.client, rt.store, actor=rt.who(), precheck=_due_precheck(rt))
        raise typer.Exit(_print_due_outcomes(outcomes))


@app.command(epilog="Example: fp scheduler --interval 60")
def scheduler(
    interval: int = typer.Option(60, "--interval", help="seconds between due-plan checks"),
    once: bool = typer.Option(False, "--once", help="run a single pass and exit (same as run-due)"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Foreground loop that fires due scheduled plans every --interval seconds (Ctrl-C to
    stop). Convenient for a live demo; for production use `fp run-due` from cron/launchd so
    the schedule survives logout and reboot."""
    _no_legacy_identity(**{"--as": legacy_as})
    if interval < 1:
        raise typer.BadParameter("--interval must be at least 1 second")
    with open_runtime() as rt:
        who, pre = rt.who(), _due_precheck(rt)
        if once:
            raise typer.Exit(_print_due_outcomes(
                scheduler_mod.run_due(rt.client, rt.store, actor=who, precheck=pre)))
        typer.echo(f"scheduler: polling every {interval}s as {who.principal} (Ctrl-C to stop)", err=True)
        try:
            while True:
                for o in scheduler_mod.run_due(rt.client, rt.store, actor=who, precheck=pre):
                    typer.echo(f"{o.plan_id}: {o.state}" + (f"  ({o.message})" if o.message else ""))
                _time.sleep(interval)
        except KeyboardInterrupt:
            typer.echo("scheduler stopped", err=True)
            raise typer.Exit(0)


@app.command(epilog="Example: fp resume <plan_id>")
def resume(
    plan_id: str = typer.Argument(..., help="APPLYING or FAILED plan ID to resume"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Recover a plan left stuck APPLYING or FAILED by a crash (re-reads each flag)."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        try:
            authz.check_can_apply(rt.client, rt.store, plan_id, rt.who(),
                                  require_approver=rt.settings.require_approver_applies)
            res = apply_mod.resume_plan(rt.client, rt.store, plan_id, actor=rt.who())
        except ApprovalError as e:
            typer.echo(f"refused: {e}", err=True); raise typer.Exit(1)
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


@app.command(epilog="Example: fp abort <plan_id>")
def abort(
    plan_id: str = typer.Argument(..., help="currently-applying plan ID to abort cooperatively"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Request a cooperative abort: a running apply stops after its current flag."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        who = rt.who()
        rt.store.request_abort(plan_id, requested_by=who)
        typer.echo(f"{plan_id}: abort requested by {who.principal}; the apply will stop after the current flag")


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


@app.command(epilog="Example: fp undo <plan_id> --reason \"rollback checkout-v2\"")
def undo(
    plan_id: str = typer.Argument(..., help="APPLIED or VERIFIED plan ID to undo"),
    reason: str = typer.Option("revert", "--reason", help="human-readable reason for the undo plan"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Build an undo (restore) plan from an applied plan's snapshot, requested by you."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        try:
            res = undo_mod.build_undo_plan(rt.client, rt.store, plan_id, requester=rt.who(), reason=reason)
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
        typer.echo(f"{plan_id}: {p['state']}  kind={p['kind']}  requester={p['requester']} "
                   f"(user {p['requester_id'] if p['requester_id'] is not None else '?'})")
        typer.echo(f"  hash={p['plan_hash'][:12]} approved={ (p['approved_hash'] or '')[:12] } expires={p['expires_at']}")
        if p.get("not_before"):
            typer.echo(f"  scheduled: not before {p['not_before']} (fires via `fp run-due`/`fp scheduler`)")
        for a in rt.store.approvals(plan_id):
            typer.echo(f"  approval: {a['decision']} by {a['actor']} (user {a.get('actor_id')}) "
                       f"({a.get('reason') or ''})")
        for j in rt.store.journal(plan_id):
            typer.echo(f"  journal: {j['status']} {j.get('detail') or ''}")


@app.command(epilog="Example: fp ledger --actor siddhesh --tag release-42 --json")
def ledger(
    target_env: Optional[int] = typer.Option(None, "--target-env", help="filter by target environment ID"),
    requester: Optional[str] = typer.Option(None, "--requester", help="filter by plan requester email"),
    actor: Optional[str] = typer.Option(None, "--actor", help="filter by requester OR approver email"),
    user_id: Optional[int] = typer.Option(None, "--user-id", help="filter by Flagsmith user id (requester OR approver)"),
    tag: Optional[str] = typer.Option(None, "--tag", help="scope tag the plan was built from"),
    since: Optional[str] = typer.Option(None, "--since", help="ISO date/datetime lower bound (inclusive)"),
    until: Optional[str] = typer.Option(None, "--until", help="ISO date/datetime upper bound (inclusive)"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """Query the Flag Promote ledger by env / actor / tag / date."""
    with open_runtime() as rt:
        rows = rt.store.ledger(target_env_id=target_env, requester=requester, actor=actor,
                               tag=tag, since=since, until=until, user_id=user_id)
        if as_json:
            typer.echo(_json.dumps(rows, indent=2, default=str))
        else:
            for r in rows:
                apv = f"{r['approver']}#{r['approver_id']}" if r["approver"] else "—"
                extra = f"approver={apv} hash={r['plan_hash'][:8]}"
                if r["undo_plan_id"]:
                    extra += f" undo={r['undo_plan_id']}"
                if r["voided_approval"]:
                    extra += " VOIDED-AFTER-APPROVAL"
                if r["retries"]:
                    extra += f" retries={r['retries']}"
                typer.echo(f"{r['created_at']}  {r['id']}  {r['state']:<11} {r['kind']:<8} "
                           f"by {r['requester']}#{r['requester_id'] if r['requester_id'] is not None else '?'}"
                           f"  → env {r['target_env_id']}  {extra}")
            if not rows:
                typer.echo("(no plans)")


tag_app = typer.Typer(
    help="Manage Flagsmith project tags and attach them to flags (parity with the MCP tag tools).",
    no_args_is_help=True,
)
app.add_typer(tag_app, name="tag")


def _tag_confirm(e: TagError, yes: bool) -> str:
    """A guarded tag mutation refuses with a `confirm='<token>'` in its message (governance
    delete/relabel). Show it, then either auto-confirm (--yes) or prompt for the exact token."""
    msg = str(e)
    if "confirm='" not in msg:
        typer.echo(f"error: {msg}", err=True); raise typer.Exit(1)
    token = msg.split("confirm='", 1)[1].split("'", 1)[0]
    typer.echo(msg, err=True)
    if yes:
        return token
    try:
        resp = typer.prompt(f"type '{token}' to confirm")
    except typer.Abort:
        typer.echo("aborted", err=True); raise typer.Exit(1)
    if resp.strip() != token:
        typer.echo("aborted", err=True); raise typer.Exit(1)
    return token


@tag_app.command("list", epilog="Example: fp tag list --json")
def tag_list(as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output")) -> None:
    """List every project tag with its flag-usage count and whether it gates promotion."""
    with open_runtime() as rt:
        try:
            rows = tags_mod.list_tags(rt.client)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        if as_json:
            typer.echo(_json.dumps(rows, indent=2, default=str)); return
        if not rows:
            typer.echo("(no tags)"); return
        for r in rows:
            gov = "  [governance]" if r["governance"] else ""
            typer.echo(f"{r['id']:>5}  {r['label']:<24} {r['color'] or '':<9} "
                       f"used by {r['flag_count']} flag(s){gov}")


@tag_app.command("create", epilog="Example: fp tag create release-43 --color '#ff8800'")
def tag_create(
    label: str = typer.Argument(..., help="unique tag label"),
    color: str = typer.Option("#3d4db6", "--color", help="hex colour, e.g. '#ff8800'"),
    description: Optional[str] = typer.Option(None, "--description", help="optional description"),
) -> None:
    """Create a new project tag (label must be unique)."""
    with open_runtime() as rt:
        try:
            created = tags_mod.create_tag(rt.client, label, color=color, description=description)
        except TagError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"created tag {created['label']!r} (id {created['id']})")


@tag_app.command("update", epilog="Example: fp tag update release-43 --color '#00aa00'")
def tag_update(
    tag: str = typer.Argument(..., help="tag label or numeric id to update"),
    label: Optional[str] = typer.Option(None, "--label", help="new label"),
    color: Optional[str] = typer.Option(None, "--color", help="new hex colour"),
    description: Optional[str] = typer.Option(None, "--description", help="new description"),
    yes: bool = typer.Option(False, "--yes", "-y", help="skip the typed confirm for a guarded relabel"),
) -> None:
    """Change a tag's label/color/description. Relabelling a governance tag needs confirmation."""
    with open_runtime() as rt:
        try:
            out = tags_mod.update_tag(rt.client, tag, label=label, color=color, description=description)
        except TagError as e:
            token = _tag_confirm(e, yes)
            out = tags_mod.update_tag(rt.client, tag, label=label, color=color,
                                      description=description, confirm=token)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"updated tag {out['label']!r} (id {out['id']})")


@tag_app.command("delete", epilog="Example: fp tag delete 123 --yes")
def tag_delete(
    tag: str = typer.Argument(..., help="tag label or numeric id to delete"),
    yes: bool = typer.Option(False, "--yes", "-y", help="skip the typed confirm for a guarded delete"),
) -> None:
    """Delete a project tag (detaches it from every flag). Governance/in-use tags are guarded."""
    with open_runtime() as rt:
        try:
            res = tags_mod.delete_tag(rt.client, tag)
        except TagError as e:
            token = _tag_confirm(e, yes)
            res = tags_mod.delete_tag(rt.client, tag, confirm=token)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        detached = f"; detached from {res['detached_from']}" if res.get("detached_from") else ""
        typer.echo(f"deleted tag {res['label']!r} (id {res['id']}){detached}")


@tag_app.command("add", epilog="Example: fp tag add demo_checkout-v2 release-43 qa")
def tag_add(
    flag: str = typer.Argument(..., help="flag name or numeric id"),
    tags: list[str] = typer.Argument(..., help="one or more tag labels/ids to attach"),
) -> None:
    """Attach one or more existing tags to a flag (additive, idempotent)."""
    with open_runtime() as rt:
        try:
            res = tags_mod.tag_flag(rt.client, flag, list(tags))
        except TagError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        if res.get("changed"):
            typer.echo(f"{res['flag']}: {res['before']} -> {res['after']}")
        else:
            typer.echo(f"{res['flag']}: no change ({res['tags']})")


@tag_app.command("remove", epilog="Example: fp tag remove demo_payouts do-not-promote")
def tag_remove(
    flag: str = typer.Argument(..., help="flag name or numeric id"),
    tags: list[str] = typer.Argument(..., help="one or more tag labels/ids to detach"),
) -> None:
    """Detach one or more tags from a flag (idempotent; tag definitions are left intact)."""
    with open_runtime() as rt:
        try:
            res = tags_mod.untag_flag(rt.client, flag, list(tags))
        except TagError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        if res.get("changed"):
            typer.echo(f"{res['flag']}: {res['before']} -> {res['after']}")
        else:
            typer.echo(f"{res['flag']}: no change ({res['tags']})")


flag_app = typer.Typer(
    help="Create, update and (governed) delete flags, and recreate a deleted one (parity with "
         "the MCP flag tools).",
    no_args_is_help=True,
)
app.add_typer(flag_app, name="flag")


@flag_app.command("create", epilog="Example: fp flag create new_checkout --description 'v3 checkout' --tag qa")
def flag_create(
    name: str = typer.Argument(..., help="unique flag name"),
    feature_type: str = typer.Option("STANDARD", "--type", help="STANDARD or MULTIVARIATE"),
    description: Optional[str] = typer.Option(None, "--description", help="optional description"),
    initial_value: Optional[str] = typer.Option(None, "--value", help="initial value (all envs start disabled)"),
    tag: list[str] = typer.Option([], "--tag", help="existing tag label/id to attach (repeatable)"),
    archived: bool = typer.Option(False, "--archived", help="create it archived"),
) -> None:
    """Create a new project feature. Per-environment values are set later via a promotion plan."""
    with open_runtime() as rt:
        try:
            created = flags_mod.create_flag(
                rt.client, name=name, feature_type=feature_type, description=description,
                initial_value=initial_value, tags=list(tag) or None, is_archived=archived)
        except (FlagError, TagError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        tags_s = f" tags={created['tags']}" if created.get("tags") else ""
        typer.echo(f"created flag {created['name']!r} (id {created['id']}, {created['type']}){tags_s}")


@flag_app.command("update", epilog="Example: fp flag update demo_banner-copy --description 'holiday copy'")
def flag_update(
    flag: str = typer.Argument(..., help="flag name or numeric id"),
    description: Optional[str] = typer.Option(None, "--description", help="new description"),
    archived: Optional[bool] = typer.Option(None, "--archived/--unarchived", help="set archive state"),
    rename: Optional[str] = typer.Option(None, "--rename", help="new name (changes the SDK key!)"),
) -> None:
    """Update a flag's definition metadata (description / archive / name). Not its env values."""
    with open_runtime() as rt:
        try:
            out = flags_mod.update_flag(rt.client, flag, description=description,
                                        is_archived=archived, new_name=rename)
        except (FlagError, TagError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        typer.echo(f"updated flag {out['name']!r} (id {out['id']})")
        for w in out.get("warnings", []):
            typer.echo(f"  warning: {w}", err=True)


@flag_app.command("delete", epilog="Example: fp flag delete old_flag --reason 'cleanup'")
def flag_delete(
    feature: list[str] = typer.Argument(..., help="one or more flag names to delete"),
    reason: str = typer.Option(..., "--reason", help="why these flags should be deleted"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Propose a GOVERNED deletion: creates an approvable plan. Nothing is deleted until another
    Flagsmith account with approve permission approves it (`fp approve`) and it is applied
    (`fp apply`). Flags enabled in prod, with segment overrides, or carrying a governance tag
    are refused. A restore snapshot is saved for `fp flag recreate`."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        try:
            res = flags_mod.build_delete_plan(
                rt.client, rt.store, feature_names=list(feature), requester=rt.who(),
                reason=reason, prod_env=rt.target, batch_cap=rt.settings.batch_cap,
                ttl_hours=rt.settings.plan_ttl_hours)
        except FlagError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        if as_json:
            typer.echo(_json.dumps({
                "delete_plan_id": res.plan_id, "deletable": res.deletable,
                "blocked": res.refusals, "message": res.message}, indent=2, default=str))
            raise typer.Exit(0 if res.plan_id else 2)
        for r in res.refusals:
            typer.echo(f"  blocked {r['name']}: {'; '.join(r['reasons'])}", err=True)
        if res.plan_id:
            typer.echo(f"delete plan {res.plan_id} created for: {', '.join(res.deletable)}")
            typer.echo(f"  next: another account with approve permission (not {rt.who().principal}) runs "
                       f"`fp approve {res.plan_id}`, then `fp apply {res.plan_id}`")
        else:
            typer.echo(res.message or "no flags eligible to delete", err=True)
        raise typer.Exit(0 if res.plan_id else 2)


@flag_app.command("recreate", epilog="Example: fp flag recreate <delete_plan_id>")
def flag_recreate(
    delete_plan_id: str = typer.Argument(..., help="an APPLIED delete plan ID to restore"),
    legacy_as: Optional[str] = _legacy_as(),
) -> None:
    """Undo an applied deletion: rebuild the flags from the plan's restore snapshot. The
    recreated flags get NEW ids; pre-deletion history/analytics are not restored."""
    _no_legacy_identity(**{"--as": legacy_as})
    with open_runtime() as rt:
        try:
            res = flags_mod.recreate_deleted_flags(rt.client, rt.store, delete_plan_id, rt.who())
        except FlagError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        if not res["recreated"]:
            typer.echo("nothing recreated", err=True)
        for r in res["recreated"]:
            typer.echo(f"recreated {r['name']!r} (new id {r['new_feature_id']})")
        for w in res.get("warnings", []):
            typer.echo(f"  warning: {w}", err=True)
        raise typer.Exit(0 if res["recreated"] else 1)


def _resolve_env_cli(rt, env: Optional[str]) -> tuple[str, int, str]:
    """Map --env ('source'/'target', default 'target') to the configured key + id."""
    e = (env or "target").strip().lower()
    if e in ("target", "prod", "production"):
        return rt.settings.target_env_key, rt.settings.target_env_id, "target"
    if e in ("source", "staging", "dev", "development"):
        return rt.settings.source_env_key, rt.settings.source_env_id, "source"
    typer.echo("error: --env must be 'source' or 'target'", err=True)
    raise typer.Exit(1)


def _parse_traits(items: Optional[list[str]]) -> Optional[dict]:
    """Parse repeated `--trait key=value` options into a dict (None if none given)."""
    if not items:
        return None
    out: dict[str, str] = {}
    for it in items:
        if "=" not in it:
            typer.echo(f"error: --trait must be key=value, got {it!r}", err=True)
            raise typer.Exit(1)
        k, v = it.split("=", 1)
        out[k.strip()] = v.strip()
    return out


@app.command(epilog="Example: fp activity --env target --limit 10")
def activity(
    env: Optional[str] = typer.Option(None, "--env", help="scope to 'source'/'target' (default: project-wide)"),
    search: Optional[str] = typer.Option(None, "--search", help="free-text filter over the log"),
    limit: int = typer.Option(20, "--limit", help="max rows (newest first, max 100)"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """Show recent Flagsmith audit-log activity (who changed what, when)."""
    with open_runtime() as rt:
        env_id = None
        if env is not None:
            _, env_id, _ = _resolve_env_cli(rt, env)
        try:
            rows = insights_mod.activity(rt.client, environment_id=env_id, search=search, limit=limit)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith request failed: {e}", err=True); raise typer.Exit(1)
        if as_json:
            typer.echo(_json.dumps(rows, indent=2, default=str))
        elif not rows:
            typer.echo("(no activity recorded)")
        else:
            for r in rows:
                sys_ = " [system]" if r["system_event"] else ""
                where = f" @{r['environment']}" if r.get("environment") else ""
                typer.echo(f"{r['at']}  {r['author']}{where}{sys_}: {r['log']}")


@app.command(epilog="Example: fp flags --tag release-42 --enabled-only")
def flags(
    tag: Optional[str] = typer.Option(None, "--tag", help="only flags carrying this tag (label or id)"),
    env: Optional[str] = typer.Option(None, "--env", help="'source'/'target' (default: target)"),
    enabled_only: bool = typer.Option(False, "--enabled-only", help="only flags that are ON"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """List flags with their enabled state + value in an environment, optionally by tag."""
    with open_runtime() as rt:
        _, env_id, scope = _resolve_env_cli(rt, env)
        try:
            rows = insights_mod.list_flags(rt.client, env_id, tag=tag, enabled_only=enabled_only)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith request failed: {e}", err=True); raise typer.Exit(1)
        if as_json:
            typer.echo(_json.dumps({"environment": scope, "flags": rows}, indent=2, default=str))
        elif not rows:
            typer.echo(f"(no flags in {scope}" + (f" with tag {tag!r})" if tag else ")"))
        else:
            for r in rows:
                mark = "●" if r["enabled"] else "○"
                tagstr = f"  [{', '.join(r['tags'])}]" if r["tags"] else ""
                val = "" if r["value"] in (None, "") else f"  = {r['value']}"
                typer.echo(f"{mark} {r['flag']}{val}{tagstr}")


@app.command("user-flags", epilog="Example: fp user-flags u0   |   fp user-flags --trait plan=premium")
def user_flags(
    identifier: Optional[str] = typer.Argument(None, help="real stored identity to look up"),
    trait: Optional[list[str]] = typer.Option(None, "--trait", help="simulate: key=value (repeatable)"),
    env: Optional[str] = typer.Option(None, "--env", help="'source'/'target' (default: target)"),
    enabled_only: bool = typer.Option(False, "--enabled-only", help="only flags that are ON"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """Show the flags one user evaluates to: a REAL stored identity (pass its identifier) or
    a SIMULATED one (pass --trait key=value, optionally with an identifier label)."""
    traits = _parse_traits(trait)
    with open_runtime() as rt:
        env_key, _, scope = _resolve_env_cli(rt, env)
        try:
            out = insights_mod.user_flags(rt.client, env_key, identifier=identifier,
                                          traits=traits, enabled_only=enabled_only)
        except InsightError as e:
            typer.echo(f"error: {e}", err=True); raise typer.Exit(1)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith request failed: {e}", err=True); raise typer.Exit(1)
        out["environment"] = scope
        if as_json:
            typer.echo(_json.dumps(out, indent=2, default=str))
        else:
            typer.echo(f"{out['identifier']} ({out['mode']}) @{scope}  traits={out['traits']}")
            if not out["flags"]:
                typer.echo("  (no flags)")
            for r in out["flags"]:
                mark = "●" if r["enabled"] else "○"
                val = "" if r["value"] in (None, "") else f"  = {r['value']}"
                typer.echo(f"  {mark} {r['flag']}{val}  ({r['reason']})")


@app.command(epilog="Example: fp users --search u1 --limit 20")
def users(
    env: Optional[str] = typer.Option(None, "--env", help="'source'/'target' (default: target)"),
    search: Optional[str] = typer.Option(None, "--search", help="match on identifier substring"),
    limit: int = typer.Option(50, "--limit", help="max rows (newest first, max 100)"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable JSON output"),
) -> None:
    """List persisted identities (users) in an environment. Feed an identifier to `user-flags`."""
    with open_runtime() as rt:
        env_key, _, scope = _resolve_env_cli(rt, env)
        try:
            rows = insights_mod.list_users(rt.client, env_key, search=search, limit=limit)
        except (FlagsmithError, httpx.HTTPError) as e:
            typer.echo(f"error: Flagsmith request failed: {e}", err=True); raise typer.Exit(1)
        if as_json:
            typer.echo(_json.dumps(rows, indent=2, default=str))
        elif not rows:
            typer.echo(f"(no identities in {scope})")
        else:
            for r in rows:
                typer.echo(f"{r['identifier']}  (id {r['id']})")


if __name__ == "__main__":
    app()
