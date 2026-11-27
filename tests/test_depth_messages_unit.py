"""Exact refusal texts (T2 mutant-killers). These strings are the agent-facing surface:
they travel verbatim into CLI stderr and MCP isError text, so a change is a behaviour
change and must be deliberate. Flagsmith-free."""
from datetime import datetime, timedelta, timezone

import pytest

from flagpromote.approval import ApprovalError, approve, reject, withdraw
from flagpromote.models import PlanState
from flagpromote.statemachine import IllegalTransition, next_state
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")
T0 = datetime(2026, 11, 27, tzinfo=timezone.utc)


@pytest.fixture
def st(tmp_path):
    clock = {"t": T0}
    s = Store(str(tmp_path / "m.db"), clock=lambda: clock["t"])
    s.tick = lambda h: clock.__setitem__("t", clock["t"] + timedelta(hours=h))
    yield s
    s.close()


def _p(st):
    return st.create_plan(source_env_id=1, source_env_key="s", target_env_id=2, target_env_key="t",
                          plan_hash="h", reason="r", requester="mann", ttl_hours=1)


def _msg(fn, *a, **kw):
    with pytest.raises((ApprovalError, IllegalTransition)) as e:
        fn(*a, **kw)
    return str(e.value)


def test_exact_messages(st):
    pid = _p(st)
    st.add_editor(pid, "vedang")
    assert _msg(approve, st, "zz", "siddhesh", approvers=APV) == "plan zz not found"
    assert _msg(approve, st, pid, "eve", approvers=APV) == \
        "'eve' is not on the approver allowlist ['siddhesh', 'mann', 'vedang']"
    assert _msg(approve, st, pid, "mann", approvers=APV) == \
        "separation of duties: the requester cannot approve their own plan"
    assert _msg(approve, st, pid, "vedang", approvers=APV) == \
        "separation of duties: an editor of the plan cannot approve it"
    assert _msg(reject, st, pid, "siddhesh", approvers=APV, reason=" ") == "rejection requires a reason (flow 7)"
    assert _msg(reject, st, pid, "eve", approvers=APV, reason="x") == \
        "'eve' is not on the approver allowlist ['siddhesh', 'mann', 'vedang']"
    assert _msg(reject, st, pid, "mann", approvers=APV, reason="x") == (
        "the requester/an editor cannot reject their own plan (reject is a reviewer decision); "
        "use `withdraw` to cancel it")
    assert _msg(withdraw, st, pid, "siddhesh") == "only the requester or an editor may withdraw a plan"
    st.tick(2)
    assert _msg(approve, st, pid, "siddhesh", approvers=APV) == "plan has expired; re-plan to refresh the hash"
    st.set_state(pid, "REJECTED")
    assert _msg(approve, st, pid, "siddhesh", approvers=APV) == \
        "cannot approve a plan in state REJECTED (decided plans are immutable)"
    assert _msg(reject, st, pid, "siddhesh", approvers=APV, reason="x") == "cannot reject a plan in state REJECTED"
    assert _msg(withdraw, st, pid, "mann") == "cannot withdraw a plan in state REJECTED"
    assert _msg(next_state, PlanState.PLANNED, "teleport") == "unknown event 'teleport'"
    assert _msg(next_state, PlanState.PLANNED, "applied") == "cannot applied from PLANNED"
