"""Cleanup: an author's reject must not masquerade as review (flow 7)."""
import pytest
from typer.testing import CliRunner

from flagpromote import cli
from flagpromote.approval import ApprovalError, reject
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
runner = CliRunner()


def test_requester_cannot_reject_own_plan(world, store):
    f = world.seed("selfrej", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="x", feature_names=[f.name])
    with pytest.raises(ApprovalError, match="withdraw"):
        reject(store, plan.plan_id, acct("mann"), reason="changed my mind")
    assert store.get_plan(plan.plan_id)["state"] == PlanState.PLANNED.value
    # a different reviewer can still reject
    assert reject(store, plan.plan_id, acct("siddhesh"), reason="no").state == "REJECTED"


def test_editor_cannot_reject_and_cli_points_to_withdraw(cli_env):
    world, rt = cli_env
    f = world.seed("edrej", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    plan = build_plan(world.client, rt.store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="x", feature_names=[f.name])
    rt.store.add_editor(plan.plan_id, acct("vedang"))
    for who in ("mann", "vedang"):
        r = acct_invoke(runner, cli.app, ["reject", plan.plan_id, "--as", who, "--reason", "nah"])
        assert r.exit_code == 1
        assert "withdraw" in (r.stdout + r.stderr).lower()
    assert rt.store.get_plan(plan.plan_id)["state"] == "PLANNED"
