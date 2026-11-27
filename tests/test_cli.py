"""CLI smoke tests: drive the real verbs through Typer's runner against live Flagsmith,
sharing one store across invocations (as separate processes would via the db file).
Also asserts the CI exit-code convention (0 none / 2 changes / 1 error)."""
import contextlib
import json

import pytest
from typer.testing import CliRunner

from flagpromote import cli
from flagpromote.runtime import Runtime
from flagpromote.store import Store

runner = CliRunner()


@pytest.fixture
def cli_env(world, tmp_path, monkeypatch):
    store = Store(str(tmp_path / "cli.db"))
    rt = Runtime(settings=world.client.s, client=world.client, store=store,
                 source=world.source, target=world.target)

    @contextlib.contextmanager
    def fake_open_runtime(settings=None):
        yield rt

    monkeypatch.setattr(cli, "open_runtime", fake_open_runtime)
    try:
        yield world, rt
    finally:
        store.close()


def test_cli_version():
    r = runner.invoke(cli.app, ["version"])
    assert r.exit_code == 0 and "flagpromote" in r.stdout


def test_cli_diff_exit_codes(cli_env):
    world, _ = cli_env
    same = world.seed("clisame", source={"enabled": True, "value": "x"},
                      target={"enabled": True, "value": "x"})
    r = runner.invoke(cli.app, ["diff", "-f", same.name])
    assert r.exit_code == 0            # no differences

    diff = world.seed("clidiff", source={"enabled": True, "value": "a"},
                      target={"enabled": False, "value": "b"})
    r = runner.invoke(cli.app, ["diff", "-f", diff.name, "--json"])
    assert r.exit_code == 2            # differences found
    payload = json.loads(r.stdout)
    assert payload["summary"]["changing"] == 1


def test_cli_full_lifecycle(cli_env):
    world, _ = cli_env
    f = world.seed("clilife", source={"enabled": True, "value": "promoted"},
                   target={"enabled": False, "value": "stale"})

    r = runner.invoke(cli.app, ["plan", "-r", "mann", "--reason", "ship", "-f", f.name, "--json"])
    assert r.exit_code == 2, r.stdout
    plan_id = json.loads(r.stdout)["plan_id"]
    assert plan_id

    # requester cannot approve their own plan
    r = runner.invoke(cli.app, ["approve", plan_id, "--as", "mann"])
    assert r.exit_code == 1

    r = runner.invoke(cli.app, ["approve", plan_id, "--as", "siddhesh"])
    assert r.exit_code == 0 and "APPROVED" in r.stdout

    r = runner.invoke(cli.app, ["apply", plan_id, "--as", "siddhesh"])
    assert r.exit_code == 0 and "APPLIED" in r.stdout

    r = runner.invoke(cli.app, ["verify", plan_id])
    assert r.exit_code == 0 and "VERIFIED" in r.stdout

    r = runner.invoke(cli.app, ["ledger"])
    assert r.exit_code == 0 and plan_id in r.stdout

    live = world.client.get_flag(world.target.key, f.id, f.name)
    assert live.enabled is True and live.value.value == "promoted"
