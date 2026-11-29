"""Scheduled apply (unattended fire of due plans).

A plan may carry a `not_before` time (set at `fp plan --not-before ...`). Approval still
happens up front, with a human reviewer; this module only executes the already-approved
write once its scheduled moment has arrived. `apply_plan` re-hashes both source and target
at fire time, so a drift between approval and execution VOIDS the plan rather than shipping
something unreviewed — the property that makes "approve now, apply later" safe.

`run_due` is idempotent: it applies every due approved plan once and is safe to call on a
loop (cron/launchd, or the `fp scheduler` foreground loop). There is no agent trigger here;
an agent can propose a scheduled plan but a human must still approve it before it can fire.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .apply import ApplyError, ApplyResult, apply_plan
from .client import FlagsmithClient, FlagsmithError
from .identity import Identity
from .store import Store
import httpx


@dataclass
class DueOutcome:
    plan_id: str
    state: str                 # resulting plan state, or "ERROR" if the apply raised
    message: str | None = None


def run_due(client: FlagsmithClient, store: Store, *, actor: Identity,
            target_env_id: int | None = None,
            precheck: Callable[[str], None] | None = None) -> list[DueOutcome]:
    """Apply every APPROVED plan whose `not_before` has passed. One pass, oldest first.
    Each apply still re-hashes both sides and may VOID on drift; a transport/apply error on
    one plan is recorded and does not stop the others. `precheck(plan_id)` (the account
    gate's apply check) may raise ApplyError to skip a plan the caller may not apply."""
    outcomes: list[DueOutcome] = []
    for p in store.due_plans(target_env_id=target_env_id):
        pid = p["id"]
        try:
            if precheck is not None:
                precheck(pid)
            res: ApplyResult = apply_plan(client, store, pid, actor=actor)
            outcomes.append(DueOutcome(plan_id=pid, state=res.state, message=res.message))
        except ApplyError as e:
            outcomes.append(DueOutcome(plan_id=pid, state="ERROR", message=str(e)))
        except (FlagsmithError, httpx.HTTPError) as e:
            outcomes.append(DueOutcome(plan_id=pid, state="ERROR",
                                       message=f"Flagsmith request failed: {e}"))
    return outcomes
