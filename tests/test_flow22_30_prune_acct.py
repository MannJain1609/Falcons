"""Flows 22 and 30 — destructive-prune safety, driven through the real CLI.

  * flow 22 — `--prune` lists target-only overrides as removals with their own count and
    requires an Argo-style typed confirm; the right token proceeds, a wrong one aborts
    and persists no plan.
  * flow 30 — a plan that removes ALL of a flag's overrides demands a stronger typed
    confirm that names the count.
"""
from typer.testing import CliRunner

from flagpromote import cli
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

runner = CliRunner()


def _seed_target_only_override(world):
    sid = world.segment("prune_seg", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "premium"}]}])
    f = world.seed("prunable", source={"enabled": True, "value": "new"})
    # target: a default plus one override the source never mentions
    world.set(world.target.key, f.id, enabled=False, value="old",
              overrides=[{"segment": {"id": sid}, "priority": 1, "enabled": True,
                          "value": {"type": "string", "value": "vip"}}])
    return f


# --- flow 22: wrong confirm token aborts, persists nothing -------------------
def test_flow22_prune_wrong_token_aborts(cli_env):
    world, rt = cli_env
    f = _seed_target_only_override(world)
    r = acct_invoke(runner, cli.app,
                      ["plan", "-r", "mann", "--reason", "x", "-f", f.name, "--prune"],
                      input="nope\n")
    assert r.exit_code == 1
    assert "remove 1 target-only override" in r.stdout
    assert "aborted" in (r.stdout + r.stderr)
    # nothing persisted
    assert rt.store.ledger() == []


# --- flow 30: removing ALL overrides needs the count-naming token ------------
def test_flow30_prune_all_overrides_needs_count_token(cli_env):
    world, rt = cli_env
    f = _seed_target_only_override(world)   # flag loses its only (==all) override
    # the plain "prune" token is NOT enough when a flag loses all overrides
    r = acct_invoke(runner, cli.app,
                      ["plan", "-r", "mann", "--reason", "x", "-f", f.name, "--prune"],
                      input="prune\n")
    assert r.exit_code == 1
    assert "will lose ALL 1 of its override" in r.stdout
    assert rt.store.ledger() == []

    # the count-naming token ("prune 1") proceeds and persists the plan
    r = acct_invoke(runner, cli.app,
                      ["plan", "-r", "mann", "--reason", "x", "-f", f.name, "--prune"],
                      input="prune 1\n")
    assert r.exit_code == 2, r.stdout + r.stderr
    rows = rt.store.ledger()
    assert len(rows) == 1 and rows[0]["state"] == "PLANNED"


# --- flow 22: --yes bypasses the prompt for CI ------------------------------
def test_flow22_prune_yes_bypasses_prompt(cli_env):
    world, rt = cli_env
    f = _seed_target_only_override(world)
    r = acct_invoke(runner, cli.app,
                      ["plan", "-r", "mann", "--reason", "x", "-f", f.name, "--prune", "--yes"])
    assert r.exit_code == 2, r.stdout + r.stderr
    assert len(rt.store.ledger()) == 1
