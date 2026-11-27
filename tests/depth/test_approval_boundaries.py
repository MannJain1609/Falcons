"""T3(b): Approval-boundary abuse tests.

Tests:
  1. --as case / whitespace / Unicode lookalike variants cannot bypass allowlist OR self-approval.
  2. SQLite row tampering (plan_items.after_json, snapshots, approved_hash, item deletion)
     is caught by hash verification in approve() and apply_plan() (both promote & undo).
  3. Regression: MCP server exposes no approval path; no MCP call sequence reaches APPROVED.
"""
from __future__ import annotations

import asyncio
import json

import pytest
from mcp.client import Client
from typer.testing import CliRunner

from flagpromote import apply as apply_mod
from flagpromote import cli, server
from flagpromote.approval import ApprovalError, approve, reject
from flagpromote.hashing import plan_hash
from flagpromote.models import FlagConfig, PlanState
from flagpromote.planner import build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")
runner = CliRunner()


def _seed_plan(store: Store, *, requester: str = "mann", kind: str = "promote") -> tuple[str, dict, dict]:
    desired = {
        "environment_default": {"enabled": True, "value": {"type": "string", "value": "promoted"}},
        "segment_overrides": [],
    }
    snap = {
        "environment_default": {"enabled": False, "value": {"type": "string", "value": "stale"}},
        "segment_overrides": [],
    }
    src_cfg = FlagConfig.from_future(10, "flag_a", desired)
    tgt_cfg = FlagConfig.from_future(10, "flag_a", snap)
    ph = plan_hash([(src_cfg, tgt_cfg)])
    pid = store.create_plan(
        source_env_id=1, source_env_key="src",
        target_env_id=2, target_env_key="tgt",
        plan_hash=ph, reason="ship", requester=requester, kind=kind,
    )
    action = "restore" if kind == "undo" else "change"
    store.add_item(pid, 10, "flag_a", action, before=[], after=desired)
    store.save_snapshot(pid, 10, snap)
    return pid, desired, snap


class _StubFlagsmith:
    def __init__(self, desired: dict, snap: dict):
        self.desired = desired
        self.snap = snap
        self.writes: list[tuple[str, int, dict]] = []

    def list_segments(self):
        return []

    def get_flag(self, env_key: str, fid: int, name: str) -> FlagConfig:
        return FlagConfig.from_future(fid, name, self.get_flag_raw(env_key, fid))

    def get_flag_raw(self, env_key: str, fid: int) -> dict:
        return self.desired if env_key == "src" else self.snap

    def patch_flag(self, env_key: str, fid: int, body: dict) -> dict:
        self.writes.append(("PATCH", fid, body))
        return body

    def put_flag(self, env_key: str, fid: int, body: dict) -> dict:
        self.writes.append(("PUT", fid, body))
        return body


# ---------------------------------------------------------------------------
# 1. --as / requester / editor case, whitespace, Unicode variants
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bad_approver",
    [
        "Siddhesh",
        "SIDDHESH",
        "siddhesh ",
        " siddhesh",
        "siddhesh\n",
        "siddhesh\u00a0",      # NBSP
        "\uff53iddhesh",       # fullwidth 's'
        "\u0455iddhesh",       # Cyrillic 'ѕ' lookalike
    ],
)
def test_allowlist_rejects_case_whitespace_unicode_variants(tmp_path, bad_approver):
    s = Store(str(tmp_path / "apv.db"))
    try:
        pid, _, _ = _seed_plan(s, requester="mann")
        with pytest.raises(ApprovalError, match="allowlist"):
            approve(s, pid, bad_approver, approvers=APV)
        assert s.get_plan(pid)["state"] == PlanState.PLANNED.value
    finally:
        s.close()


@pytest.mark.parametrize(
    "spoofed_requester",
    [
        "Mann",
        "MANN",
        "mann ",
        " mann",
        "mann\n",
        "mann\u00a0",
        "\uff4d\uff41\uff4e\uff4e",  # fullwidth 'mann' (NFKC -> 'mann')
    ],
)
def test_requester_case_whitespace_unicode_cannot_self_approve_or_reject(tmp_path, spoofed_requester):
    s = Store(str(tmp_path / "self.db"))
    try:
        pid, _, _ = _seed_plan(s, requester=spoofed_requester)
        with pytest.raises(ApprovalError, match="requester"):
            approve(s, pid, "mann", approvers=APV)
        with pytest.raises(ApprovalError, match="withdraw"):
            reject(s, pid, "mann", approvers=APV, reason="nope")
        assert s.get_plan(pid)["state"] == PlanState.PLANNED.value
    finally:
        s.close()


@pytest.mark.parametrize("spoofed_editor", ["Vedang", "vedang ", "vedang\n", "\uff56edang"])
def test_editor_case_whitespace_unicode_cannot_approve(tmp_path, spoofed_editor):
    s = Store(str(tmp_path / "editor.db"))
    try:
        pid, _, _ = _seed_plan(s, requester="mann")
        s.add_editor(pid, spoofed_editor)
        with pytest.raises(ApprovalError, match="editor"):
            approve(s, pid, "vedang", approvers=APV)
        assert s.get_plan(pid)["state"] == PlanState.PLANNED.value
    finally:
        s.close()


def test_cli_approve_rejects_case_and_whitespace_variants(cli_env):
    world, rt = cli_env
    f = world.seed("ab_cli", source={"enabled": True, "value": "a"},
                   target={"enabled": False, "value": "b"})
    plan = build_plan(world.client, rt.store, source=world.source, target=world.target,
                      requester="Mann", reason="check", feature_names=[f.name])
    for bad in ("Siddhesh", "siddhesh ", "mann"):
        r = runner.invoke(cli.app, ["approve", plan.plan_id, "--as", bad])
        assert r.exit_code == 1, f"expected refusal for --as {bad!r}: {r.stdout}"
    assert rt.store.get_plan(plan.plan_id)["state"] == PlanState.PLANNED.value


# ---------------------------------------------------------------------------
# 2. SQLite row tampering caught by hash verification
# ---------------------------------------------------------------------------

def test_tamper_planned_item_refused_on_approve(tmp_path):
    s = Store(str(tmp_path / "tamper_planned.db"))
    try:
        pid, desired, _ = _seed_plan(s, requester="mann")
        tampered = {**desired, "environment_default": {"enabled": True, "value": {"type": "string", "value": "EVIL"}}}
        s._c.execute("UPDATE plan_items SET after_json=? WHERE plan_id=?", (json.dumps(tampered), pid))
        s._c.commit()

        with pytest.raises(ApprovalError, match="hash|tamper|mismatch"):
            approve(s, pid, "siddhesh", approvers=APV)
        assert s.get_plan(pid)["state"] == PlanState.PLANNED.value
    finally:
        s.close()


def test_tamper_approved_promote_item_with_matching_source_caught_on_apply(tmp_path):
    s = Store(str(tmp_path / "tamper_promote.db"))
    try:
        pid, desired, snap = _seed_plan(s, requester="mann", kind="promote")
        approve(s, pid, "siddhesh", approvers=APV)

        evil = {**desired, "environment_default": {"enabled": True, "value": {"type": "string", "value": "EVIL"}}}
        s._c.execute("UPDATE plan_items SET after_json=? WHERE plan_id=?", (json.dumps(evil), pid))
        s._c.commit()

        # Even if source in Flagsmith also matches EVIL (attacker edited both DB and source!),
        # approved_hash still binds the plan to what siddhesh actually reviewed.
        client = _StubFlagsmith(evil, snap)
        with pytest.raises(apply_mod.ApplyError, match="hash|integrity|tamper|mismatch"):
            apply_mod.apply_plan(client, s, pid, actor="siddhesh")
        assert client.writes == []
    finally:
        s.close()


def test_tamper_approved_undo_item_caught_on_apply(tmp_path):
    s = Store(str(tmp_path / "tamper_undo.db"))
    try:
        pid, desired, snap = _seed_plan(s, requester="mann", kind="undo")
        approve(s, pid, "siddhesh", approvers=APV)

        evil = {**desired, "environment_default": {"enabled": True, "value": {"type": "string", "value": "EVIL-UNDO"}}}
        s._c.execute("UPDATE plan_items SET after_json=? WHERE plan_id=?", (json.dumps(evil), pid))
        s._c.commit()

        client = _StubFlagsmith(desired, snap)
        with pytest.raises(apply_mod.ApplyError, match="hash|integrity|tamper|mismatch"):
            apply_mod.apply_plan(client, s, pid, actor="siddhesh")
        assert client.writes == []
    finally:
        s.close()


def test_tamper_approved_hash_mismatch_or_null_caught_on_apply(tmp_path):
    s = Store(str(tmp_path / "tamper_hash.db"))
    try:
        for bad_hash in (None, "000000000000", "different-plan-hash"):
            pid, desired, snap = _seed_plan(s, requester="mann", kind="promote")
            approve(s, pid, "siddhesh", approvers=APV)
            s._c.execute("UPDATE plans SET approved_hash=? WHERE id=?", (bad_hash, pid))
            s._c.commit()

            client = _StubFlagsmith(desired, snap)
            with pytest.raises(apply_mod.ApplyError, match="hash|integrity|tamper|mismatch"):
                apply_mod.apply_plan(client, s, pid, actor="siddhesh")
            assert client.writes == []
    finally:
        s.close()


def test_tamper_deleted_snapshot_caught_on_apply(tmp_path):
    s = Store(str(tmp_path / "tamper_snap.db"))
    try:
        pid, desired, snap = _seed_plan(s, requester="mann", kind="promote")
        approve(s, pid, "siddhesh", approvers=APV)
        s._c.execute("DELETE FROM snapshots WHERE plan_id=?", (pid,))
        s._c.commit()

        client = _StubFlagsmith(desired, snap)
        with pytest.raises(apply_mod.ApplyError, match="snapshot|hash|integrity|mismatch"):
            apply_mod.apply_plan(client, s, pid, actor="siddhesh")
        assert client.writes == []
    finally:
        s.close()


# ---------------------------------------------------------------------------
# 3. MCP-cannot-approve regression
# ---------------------------------------------------------------------------

def test_mcp_exposes_no_approve_tool_and_cannot_reach_approved(world, tmp_path, monkeypatch):
    import contextlib
    from flagpromote.runtime import Runtime

    db = str(tmp_path / "mcp_noapv.db")
    f = world.seed("noapv", source={"enabled": True, "value": "on"},
                   target={"enabled": False, "value": "off"})

    @contextlib.contextmanager
    def fake(settings=None):
        st = Store(db)
        try:
            yield Runtime(settings=world.client.s, client=world.client, store=st,
                          source=world.source, target=world.target)
        finally:
            st.close()

    monkeypatch.setattr(server, "open_runtime", fake)

    async def probe():
        async with Client(server.mcp) as c:
            tool_list = (await c.list_tools()).tools
            names = {t.name for t in tool_list}
            assert "approve" not in names and "reject" not in names
            for t in tool_list:
                # No tool input schema may accept an approval decision
                props = (t.input_schema or {}).get("properties", {})
                assert "decision" not in props
                assert "approver" not in props

            # Exercise MCP sequence and prove state never reaches APPROVED
            await c.call_tool("health", {})
            await c.call_tool("diff", {"feature": [f.name]})
            r_plan = await c.call_tool("plan", {"requester": "mann", "reason": "r", "feature": [f.name]})
            pid = json.loads("".join(x.text for x in r_plan.content))["plan_id"]
            r_apply = await c.call_tool("apply", {"plan_id": pid, "actor": "siddhesh"})
            assert r_apply.is_error is True
            r_verify = await c.call_tool("verify", {"plan_id": pid})
            assert r_verify.is_error is True
            r_undo = await c.call_tool("undo", {"plan_id": pid, "requester": "siddhesh"})
            assert r_undo.is_error is True
            return pid

    pid = asyncio.run(probe())
    st = Store(db)
    try:
        assert st.get_plan(pid)["state"] == PlanState.PLANNED.value
        assert st.approvals(pid) == []
    finally:
        st.close()
