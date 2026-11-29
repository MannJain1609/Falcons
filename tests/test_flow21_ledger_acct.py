"""Flow 21 — the ledger is queryable by env / actor / tag / date and every row carries
plan hash, binding approver, undo link, retry count and voided-after-approval events.

Uses a fixed clock so date-range filtering is deterministic; one live seed drives a full
promote+undo so the enrichment has real approver/undo data to report."""
import datetime as dt

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote.approval import approve
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from flagpromote.store import Store
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
UTC = dt.timezone.utc


def test_flow21_ledger_filters_and_enrichment(world, tmp_path):
    clock = {"t": dt.datetime(2026, 6, 1, 12, 0, tzinfo=UTC)}
    store = Store(str(tmp_path / "ledger.db"), clock=lambda: clock["t"])
    try:
        rel = world.tag("ledger-rel")
        f = world.seed("led", source={"enabled": True, "value": "new"},
                       target={"enabled": False, "value": "old"}, tags=[rel])

        # a promote plan built from a tag, by mann, approved by siddhesh, then undone
        plan = build_plan(world.client, store, source=world.source, target=world.target,
                          requester=acct("mann"), reason="ship", tag="ledger-rel")
        approve(store, plan.plan_id, acct("siddhesh"))
        apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
        undo_plan = undo_mod.build_undo_plan(world.client, store, plan.plan_id,
                                             requester=acct("mann"), reason="revert")
        approve(store, undo_plan.plan_id, acct("vedang"))
        apply_mod.apply_plan(world.client, store, undo_plan.plan_id, actor=acct("vedang"))

        # a second, later plan by a different requester for date/actor filtering
        clock["t"] = dt.datetime(2026, 6, 2, 12, 0, tzinfo=UTC)
        g = world.seed("led2", source={"enabled": True, "value": "x"},
                       target={"enabled": False, "value": "y"})
        plan2 = build_plan(world.client, store, source=world.source, target=world.target,
                           requester=acct("vedang"), reason="other", feature_names=[g.name])

        # --- enrichment on the first (promote) plan ---
        all_rows = {r["id"]: r for r in store.ledger()}
        row = all_rows[plan.plan_id]
        assert row["plan_hash"] == plan.plan_hash
        assert row["approver"] == who("siddhesh")
        assert row["undo_plan_id"] == undo_plan.plan_id
        assert row["scope_tag"] == "ledger-rel"
        assert row["retries"] == 0

        # --- filter by scope tag ---
        by_tag = store.ledger(tag="ledger-rel")
        assert {r["id"] for r in by_tag} == {plan.plan_id}

        # --- filter by actor: siddhesh only approved, never requested, yet appears ---
        by_actor = {r["id"] for r in store.ledger(actor=who("siddhesh"))}
        assert plan.plan_id in by_actor and plan2.plan_id not in by_actor

        # --- filter by requester ---
        by_req = {r["id"] for r in store.ledger(requester=who("vedang"))}
        assert plan2.plan_id in by_req and plan.plan_id not in by_req

        # --- filter by date range (June 2 only) ---
        day2 = store.ledger(since="2026-06-02T00:00:00+00:00")
        assert {r["id"] for r in day2} == {plan2.plan_id}
    finally:
        store.close()


def test_flow21_voided_after_approval_is_flagged(world, tmp_path):
    store = Store(str(tmp_path / "void.db"))
    try:
        f = world.seed("ledvoid", source={"enabled": True, "value": "new"},
                       target={"enabled": False, "value": "old"})
        plan = build_plan(world.client, store, source=world.source, target=world.target,
                          requester=acct("mann"), reason="ship", feature_names=[f.name])
        approve(store, plan.plan_id, acct("siddhesh"))
        # drift the target so apply voids the approved plan
        world.set(world.target.key, f.id, enabled=True, value="DRIFT")
        res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
        assert res.state == PlanState.VOIDED.value

        row = {r["id"]: r for r in store.ledger()}[plan.plan_id]
        assert row["voided_approval"] is True
        assert row["approver"] == who("siddhesh")
    finally:
        store.close()
