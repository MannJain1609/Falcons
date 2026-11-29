"""Account gate: what an authenticated Flagsmith account may do, decided by Flagsmith.

The CLI and MCP server route every human or agent step through here. The caller is the
`Identity` resolved from the same client's token (`identity.resolve_identity`), and every
permission is read live from Flagsmith with that token
(`GET /environments/{key}/my-permissions/`):

  * approve / reject — not the requester or an editor (by user id), and
    APPROVE_CHANGE_REQUEST (or environment admin) on the plan's target environment;
  * apply / resume / scheduled apply — UPDATE_FEATURE_STATE (or admin) on the target, a
    binding approval that was itself made by an account, and — when
    FP_APPLY_REQUIRES_APPROVER is on — the applying account must be the approving one.
    Flagsmith independently enforces UPDATE_FEATURE_STATE on the write (404 otherwise);
  * an organisation API key is never accepted for any of these steps.
"""
from __future__ import annotations

from .approval import ApprovalError, Decision, approve, reject, separation_violation
from .client import FlagsmithClient
from .identity import APPROVE, UPDATE, Identity, env_permissions
from .models import PlanState
from .store import Store


class AuthzError(ApprovalError):
    pass


_NEEDS_APPLY_CHECK = {PlanState.APPROVED, PlanState.APPLYING, PlanState.FAILED}


def _account(client: FlagsmithClient, who: object) -> Identity:
    if getattr(client, "auth", None) != "token":
        raise AuthzError("organisation API keys cannot approve, reject or apply; "
                         "log in with a personal Flagsmith account (`fp login`)")
    if not isinstance(who, Identity):
        raise AuthzError("an authenticated Flagsmith account is required (`fp login`)")
    return who


def _plan(store: Store, plan_id: str) -> dict:
    plan = store.get_plan(plan_id)
    if plan is None:
        raise AuthzError(f"plan {plan_id} not found; run `fp ledger` to list recent plan IDs")
    return plan


def _require_perm(client: FlagsmithClient, plan: dict, who: Identity, perm: str, action: str) -> None:
    env_key = plan["target_env_key"]
    perms = env_permissions(client, env_key)
    if not perms.has(perm):
        raise AuthzError(
            f"{who.principal} (Flagsmith user id {who.user_id}) lacks {perm} on target environment "
            f"{env_key} (env id {plan['target_env_id']}), required to {action} plan {plan['id']}; "
            f"ask an organisation admin to grant it via a Flagsmith group (`fp whoami` shows "
            f"your permissions)")


def approve_as(client: FlagsmithClient, store: Store, plan_id: str, who: Identity, *,
               reason: str | None = None) -> Decision:
    who = _account(client, who)
    plan = _plan(store, plan_id)
    if PlanState(plan["state"]) == PlanState.PLANNED:
        why = separation_violation(store, plan, who, "approve")
        if why:
            raise AuthzError(why)
    _require_perm(client, plan, who, APPROVE, "approve")
    return approve(store, plan_id, who, reason=reason)


def reject_as(client: FlagsmithClient, store: Store, plan_id: str, who: Identity, *,
              reason: str | None) -> Decision:
    who = _account(client, who)
    plan = _plan(store, plan_id)
    _require_perm(client, plan, who, APPROVE, "reject")
    return reject(store, plan_id, who, reason=reason)


def check_can_apply(client: FlagsmithClient, store: Store, plan_id: str, who: Identity, *,
                    require_approver: bool = False) -> None:
    """Raise AuthzError unless `who` may apply/resume `plan_id` now. Plans that are already
    applied (idempotent replay) or not yet approved are left to the apply engine."""
    who = _account(client, who)
    plan = _plan(store, plan_id)
    if PlanState(plan["state"]) not in _NEEDS_APPLY_CHECK:
        return
    binding = store.binding_approval(plan_id)
    if binding is None or binding.get("actor_id") is None:
        raise AuthzError(
            f"plan {plan_id} has no approval by a Flagsmith account (approved before account "
            f"auth); re-plan it and have an approver with permission approve it")
    if require_approver and binding["actor_id"] != who.user_id:
        raise AuthzError(
            f"FP_APPLY_REQUIRES_APPROVER is on: only the approving account "
            f"({binding['actor']}, user id {binding['actor_id']}) may apply plan {plan_id}; "
            f"you are user id {who.user_id}")
    if plan["kind"] != "delete":
        _require_perm(client, plan, who, UPDATE, "apply")
