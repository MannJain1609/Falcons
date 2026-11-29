"""Lead-decided refinement of flow 2: an unknown --tag is an ERROR (exit 1, nothing planned),
never a silent exit-0 "No changes" -- a typo must not report success."""
from __future__ import annotations

import pytest
from typer.testing import CliRunner

from flagpromote import cli
from flagpromote.planner import PlanError, build_plan
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

runner = CliRunner()


def test_unknown_tag_raises_and_plans_nothing(world, store):
    with pytest.raises(PlanError, match="no_such_tag_fc"):
        build_plan(world.client, store, source=world.source, target=world.target,
                   requester=acct("mann"), reason="r", tag="no_such_tag_fc")
    assert store.ledger() == []


def test_cli_unknown_tag_exits_1_not_0(world, monkeypatch, tmp_path):
    import contextlib
    from flagpromote.runtime import Runtime
    from flagpromote.store import Store

    @contextlib.contextmanager
    def rt(settings=None):
        st = Store(str(tmp_path / "t.db"))
        try:
            yield Runtime(settings=world.client.s, client=world.client, store=st,
                          source=world.source, target=world.target)
        finally:
            st.close()
    monkeypatch.setattr("flagpromote.cli.open_runtime", rt)
    for args in (["diff", "--tag", "no_such_tag_fc"], ["plan", "-r", "mann", "--reason", "r", "--tag", "no_such_tag_fc"]):
        r = acct_invoke(runner, cli.app, args)
        assert r.exit_code == 1, (args, r.exit_code)
