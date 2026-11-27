"""Plan state machine (FLOWS.md). Explicit transition table + guard validation.

Pure: operates on a current PlanState and an event, returns the next state or raises
`IllegalTransition`. Guards (approver identity, hash match, TTL) live in the callers
(approval.py, apply.py) which hold the data; this module enforces the shape of the graph.
"""
from __future__ import annotations

from .models import TERMINAL_STATES, PlanState


class IllegalTransition(RuntimeError):
    pass


# event -> {from_state: to_state}
_TABLE: dict[str, dict[PlanState, PlanState]] = {
    "approve": {PlanState.PLANNED: PlanState.APPROVED},
    "reject": {PlanState.PLANNED: PlanState.REJECTED},
    "withdraw": {PlanState.PLANNED: PlanState.WITHDRAWN},
    "edit": {PlanState.PLANNED: PlanState.PLANNED, PlanState.APPROVED: PlanState.PLANNED},
    "void": {PlanState.PLANNED: PlanState.VOIDED, PlanState.APPROVED: PlanState.VOIDED},
    "start_apply": {PlanState.APPROVED: PlanState.APPLYING},
    "applied": {PlanState.APPLYING: PlanState.APPLIED},
    "failed": {PlanState.APPLYING: PlanState.FAILED},
    "verified": {PlanState.APPLIED: PlanState.VERIFIED},
    "contradicted": {PlanState.APPLIED: PlanState.CONTRADICTED},
    "undone": {PlanState.APPLIED: PlanState.UNDONE, PlanState.FAILED: PlanState.UNDONE},
}


def next_state(current: PlanState, event: str) -> PlanState:
    if event not in _TABLE:
        raise IllegalTransition(f"unknown event {event!r}")
    table = _TABLE[event]
    if current not in table:
        raise IllegalTransition(f"cannot {event} from {current.value}")
    return table[current]


def can(current: PlanState, event: str) -> bool:
    return event in _TABLE and current in _TABLE[event]


def is_terminal(state: PlanState) -> bool:
    return state in TERMINAL_STATES
