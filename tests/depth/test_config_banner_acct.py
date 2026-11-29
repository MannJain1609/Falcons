"""Lead decision 1: env var still beats .env, but every plan/approve/apply (CLI and MCP)
must announce the resolved target environment AND where it came from, so a stray exported
TARGET_ENV_KEY can never redirect a promotion silently."""
from __future__ import annotations

import asyncio
import json

from mcp.client import Client
from typer.testing import CliRunner

from flagpromote import cli, config, server
from flagpromote.config import Settings
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

runner = CliRunner()


def _dotenv(tmp_path, monkeypatch, body: str):
    p = tmp_path / "dot.env"
    p.write_text(body)
    monkeypatch.setattr(config, "DEFAULT_ENV", p)
    return p


def test_settings_record_env_var_vs_dotenv_source(tmp_path, monkeypatch):
    _dotenv(tmp_path, monkeypatch, "TARGET_ENV_KEY=from_file_key\nTARGET_ENV_ID=11\n"
                                   "SOURCE_ENV_KEY=src_file_key\nSOURCE_ENV_ID=10\n")
    monkeypatch.setenv("TARGET_ENV_KEY", "exported_key")
    monkeypatch.delenv("TARGET_ENV_ID", raising=False)
    monkeypatch.delenv("SOURCE_ENV_KEY", raising=False)
    monkeypatch.delenv("SOURCE_ENV_ID", raising=False)
    s = Settings.from_env()
    assert s.target_env_key == "exported_key"           # precedence unchanged: env var wins
    banner = s.environment_banner()
    assert "TARGET_ENV_KEY" in banner and "exported_key" in banner
    assert "from env var TARGET_ENV_KEY" in banner
    assert "OVERRIDES" in banner and "from_file_key" in banner   # names the silent redirect
    assert "from .env" in banner                                  # source env came from the file
    assert "src_file_key" in banner


def test_banner_without_conflict_has_no_override_warning(tmp_path, monkeypatch):
    _dotenv(tmp_path, monkeypatch, "TARGET_ENV_KEY=k\nTARGET_ENV_ID=2\nSOURCE_ENV_KEY=s\nSOURCE_ENV_ID=1\n")
    for k in ("TARGET_ENV_KEY", "TARGET_ENV_ID", "SOURCE_ENV_KEY", "SOURCE_ENV_ID"):
        monkeypatch.delenv(k, raising=False)
    banner = Settings.from_env().environment_banner()
    assert "from .env" in banner and "OVERRIDES" not in banner


def _redirect(world, monkeypatch, tmp_path):
    """Process env redirects the target away from whatever the repo .env says."""
    cs = world.client.s
    for k, v in (("FLAGSMITH_API_URL", cs.api_url), ("FLAGSMITH_API_TOKEN", cs.api_token),
                 ("FLAGSMITH_MASTER_API_KEY", cs.master_api_key), ("FLAGSMITH_PROJECT_ID", str(cs.project_id)),
                 ("TARGET_ENV_KEY", world.target.key), ("TARGET_ENV_ID", str(world.target.id)),
                 ("SOURCE_ENV_KEY", world.source.key), ("SOURCE_ENV_ID", str(world.source.id)),
                 ("FLAGPROMOTE_DB_PATH", str(tmp_path / "b.db")), ("FP_USER_TOKEN", cs.api_token)):
        monkeypatch.setenv(k, v)


def test_cli_plan_approve_apply_print_banner_naming_the_override(world, monkeypatch, tmp_path):
    f = world.seed("banner_flag", source={"enabled": True, "value": "v2"},
                   target={"enabled": False, "value": "v1"})
    _dotenv(tmp_path, monkeypatch, "TARGET_ENV_KEY=stale_dotenv_target\nTARGET_ENV_ID=999999\n")
    _redirect(world, monkeypatch, tmp_path)

    r = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "b", "-f", f.name, "--json"])
    out = r.stdout + r.stderr
    assert "from env var TARGET_ENV_KEY" in out and world.target.key in out
    assert "OVERRIDES" in out and "stale_dotenv_target" in out
    # stdout must stay machine-parseable JSON: the banner goes to stderr
    assert json.loads(r.stdout)["plan_id"], r.stderr[-300:]
    pid = json.loads(r.stdout)["plan_id"]

    r = acct_invoke(runner, cli.app, ["approve", pid, "--as", "siddhesh"])
    assert "from env var TARGET_ENV_KEY" in r.stdout + r.stderr
    r = acct_invoke(runner, cli.app, ["apply", pid, "--as", "siddhesh", "--json"])
    assert "from env var TARGET_ENV_KEY" in r.stdout + r.stderr
    assert json.loads(r.stdout)["state"] == "APPLIED"


def test_mcp_plan_and_apply_results_carry_the_banner(world, monkeypatch, tmp_path):
    f = world.seed("banner_mcp", source={"enabled": True, "value": "v2"},
                   target={"enabled": False, "value": "v1"})
    _dotenv(tmp_path, monkeypatch, "TARGET_ENV_KEY=stale_dotenv_target\nTARGET_ENV_ID=999999\n")
    _redirect(world, monkeypatch, tmp_path)

    async def go():
        async with Client(server.mcp) as c:
            res = await c.call_tool("plan", mcp_args({"requester": "mann", "reason": "b", "feature": [f.name]}))
            plan = json.loads("".join(x.text for x in res.content))
            return plan

    plan = asyncio.run(go())
    env = plan["target_environment"]
    assert world.target.key in env and "from env var TARGET_ENV_KEY" in env
    assert "OVERRIDES" in env
