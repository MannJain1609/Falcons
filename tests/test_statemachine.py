"""Pure tests for the plan state machine (flow 23 graph)."""
import pytest

from flagpromote.models import PlanState
from flagpromote.statemachine import IllegalTransition, can, is_terminal, next_state


def test_happy_path_promote():
    s = PlanState.PLANNED
    s = next_state(s, "approve"); assert s is PlanState.APPROVED
    s = next_state(s, "start_apply"); assert s is PlanState.APPLYING
    s = next_state(s, "applied"); assert s is PlanState.APPLIED
    s = next_state(s, "verified"); assert s is PlanState.VERIFIED
    assert is_terminal(s)


def test_edit_voids_approval_path():
    assert next_state(PlanState.APPROVED, "edit") is PlanState.PLANNED
    assert next_state(PlanState.PLANNED, "edit") is PlanState.PLANNED


@pytest.mark.parametrize("event", ["reject", "withdraw", "void"])
def test_terminal_or_void_from_planned(event):
    assert can(PlanState.PLANNED, event)


def test_cannot_apply_unapproved():
    assert not can(PlanState.PLANNED, "start_apply")
    with pytest.raises(IllegalTransition):
        next_state(PlanState.PLANNED, "start_apply")


def test_cannot_approve_twice():
    with pytest.raises(IllegalTransition):
        next_state(PlanState.APPROVED, "approve")


def test_apply_failure_and_undo():
    assert next_state(PlanState.APPLYING, "failed") is PlanState.FAILED
    assert next_state(PlanState.FAILED, "undone") is PlanState.UNDONE
    assert next_state(PlanState.APPLIED, "undone") is PlanState.UNDONE


def test_terminal_states_reject_all_events():
    for term in (PlanState.REJECTED, PlanState.WITHDRAWN, PlanState.VOIDED,
                 PlanState.VERIFIED, PlanState.UNDONE):
        assert is_terminal(term)
        for event in ("approve", "start_apply", "applied", "verified"):
            assert not can(term, event)


def test_unknown_event_raises():
    with pytest.raises(IllegalTransition):
        next_state(PlanState.PLANNED, "teleport")
