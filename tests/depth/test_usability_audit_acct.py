"""T10: CLI usability & consumability tests — `--help` completeness, zero secret flags,
and 3-part error-message rubric (rule + object + exact next command) across 20 errors.
"""
from __future__ import annotations

import json
import re

from typer.main import get_command
from typer.testing import CliRunner

from flagpromote import cli
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

runner = CliRunner()

_COMMANDS = [
    "version", "diff", "plan", "approve", "reject", "withdraw",
    "apply", "resume", "unlock", "abort", "verify", "undo", "status", "ledger",
]


def test_cli_help_completeness_and_no_secret_flags():
    click_root = get_command(cli.app)

    r_root = acct_invoke(runner, cli.app, ["--help"])
    assert r_root.exit_code == 0 and "Quick flow:" in r_root.stdout

    for name in _COMMANDS:
        cmd = click_root.commands[name]
        assert cmd.help and cmd.help.strip(), f"{name} missing command help"
        for p in cmd.params:
            if p.name == "help":
                continue
            assert p.help and p.help.strip(), f"fp {name} param `{p.name}` missing help text"
            for opt in p.opts:
                assert not re.search(r"(token|secret|password|api[-_]?key)", opt, re.I), (
                    f"Secret-bearing CLI flag disallowed (clig.dev): {name} {opt}"
                )

        r = acct_invoke(runner, cli.app, [name, "--help"])
        assert r.exit_code == 0, f"fp {name} --help failed: {r.output}"
        assert "Example:" in r.stdout, f"fp {name} --help missing Example"


def test_error_message_rubric_across_20_paths(cli_env):
    """Every error/refusal must state (1) the rule, (2) the object, and (3) the next command."""
    world, rt = cli_env
    st = rt.store
    f1 = world.seed("usa_f1", source={"enabled": True, "value": "new"},
                    target={"enabled": False, "value": "old"})
    f2 = world.seed("usa_f2", source={"enabled": True, "value": "a"},
                    target={"enabled": False, "value": "b"})

    def _err(*args: str) -> str:
        r = acct_invoke(runner, cli.app, list(args))
        assert r.exit_code == 1, f"expected exit 1 for {args}, got {r.exit_code}: {r.stdout}"
        return (r.stderr + "\n" + r.stdout).strip()

    # 1. Missing feature
    m1 = _err("diff", "-f", "no_such_feature_usa")
    assert "no_such_feature_usa" in m1 and "fp diff" in m1

    # 2. Missing tag (must fail loudly, not silent exit 0 "No changes")
    m2 = _err("diff", "--tag", "no_such_tag_usa")
    assert "no_such_tag_usa" in m2 and "--tag" in m2

    # 3. Missing tag on plan
    m3 = _err("plan", "-r", "mann", "--reason", "r", "--tag", "no_such_tag_usa")
    assert "no_such_tag_usa" in m3 and "--tag" in m3

    # 4. Create valid plan pid1
    r_p1 = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "r", "-f", f1.name, "--json"])
    assert r_p1.exit_code == 2
    pid1 = json.loads(r_p1.stdout)["plan_id"]

    # 5. Pending plan clash
    m5 = _err("plan", "-r", "vedang", "--reason", "r2", "-f", f1.name)
    assert f1.name in m5 and pid1 in m5 and f"fp withdraw {pid1}" in m5

    # 6. SoD self-approve
    m6 = _err("approve", pid1, "--as", "mann")
    assert pid1 in m6 and "separation of duties" in m6 and f"fp approve {pid1}" in m6

    # 7. Approve by an account without APPROVE_CHANGE_REQUEST on the target
    from flagpromote import authz
    from flagpromote.identity import EnvPermissions
    real_perms = authz.env_permissions
    authz.env_permissions = lambda client, key: EnvPermissions(admin=False, permissions=frozenset())
    try:
        m7 = _err("approve", pid1, "--as", "mallory")
    finally:
        authz.env_permissions = real_perms
    assert pid1 in m7 and "lacks APPROVE_CHANGE_REQUEST" in m7 and "fp whoami" in m7

    # 8. Reject blank reason
    m8 = _err("reject", pid1, "--as", "siddhesh", "--reason", "   ")
    assert pid1 in m8 and "reason" in m8 and f"fp reject {pid1}" in m8

    # 9. Self-reject by requester
    m9 = _err("reject", pid1, "--as", "mann", "--reason", "nope")
    assert pid1 in m9 and f"fp withdraw {pid1}" in m9

    # 10. Withdraw by non-requester/editor
    m10 = _err("withdraw", pid1, "--as", "siddhesh")
    assert pid1 in m10 and f"fp withdraw {pid1}" in m10 and "only that account" in m10

    # 11. Apply PLANNED plan
    m11 = _err("apply", pid1, "--as", "siddhesh")
    assert pid1 in m11 and "APPROVED" in m11 and f"fp approve {pid1}" in m11

    # 12. Verify PLANNED plan
    m12 = _err("verify", pid1)
    assert pid1 in m12 and "APPLIED" in m12 and f"fp apply {pid1}" in m12

    # 13. Undo PLANNED plan
    m13 = _err("undo", pid1, "--as", "mann")
    assert pid1 in m13 and f"fp status {pid1}" in m13

    # 14. Resume PLANNED plan
    m14 = _err("resume", pid1, "--as", "siddhesh")
    assert pid1 in m14 and "APPLYING" in m14 and f"fp status {pid1}" in m14

    # 15-17. Missing plan ID on approve / status / verify
    for cmd_args in (
        ("approve", "deadbeef0000", "--as", "siddhesh"),
        ("status", "deadbeef0000"),
        ("verify", "deadbeef0000"),
    ):
        m = _err(*cmd_args)
        assert "deadbeef0000" in m and "fp ledger" in m

    # 18-19. Lock held on apply + unlock fresh lock without --force
    assert acct_invoke(runner, cli.app, ["approve", pid1, "--as", "siddhesh"]).exit_code == 0
    st.acquire_lock(world.target.id, holder="vedang", plan_id="other123")
    try:
        m18 = _err("apply", pid1, "--as", "siddhesh")
        assert "other123" in m18 and f"fp unlock {world.target.id}" in m18

        m19 = _err("unlock", str(world.target.id))
        assert "other123" in m19 and f"fp unlock {world.target.id} --force" in m19
    finally:
        st.release_lock(world.target.id)

    # 20. Expired plan on approve
    r_p2 = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "r", "-f", f2.name, "--json"])
    pid2 = json.loads(r_p2.stdout)["plan_id"]
    st._c.execute("UPDATE plans SET expires_at='2020-01-01T00:00:00+00:00' WHERE id=?", (pid2,))
    st._c.commit()
    m20 = _err("approve", pid2, "--as", "siddhesh")
    assert pid2 in m20 and "expired" in m20 and "fp plan" in m20
