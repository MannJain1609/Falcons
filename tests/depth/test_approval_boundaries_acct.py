"""T3(b): Approval-boundary abuse tests.

Tests:
  (1. retired: --as case/whitespace/Unicode name variants. Identity is a Flagsmith user id, so
     there is no name to vary; same-account-under-another-email is covered in tests/auth.)
  2. SQLite row tampering (plan_items.after_json, snapshots, approved_hash, item deletion)
     is caught by hash verification in approve() and apply_plan() (both promote & undo).
  3. Regression: MCP server exposes no approval path; no MCP call sequence reaches APPROVED.
"""
from __future__ import annotations

import asyncio
import json

import pytest
from mcp.client import Client

from flagpromote import apply as apply_mod
from flagpromote import server
from flagpromote.approval import ApprovalError, approve
from flagpromote.hashing import plan_hash
from flagpromote.models import FlagConfig, PlanState
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")



def _seed_plan(store: Store, *, requester=acct("mann"), kind: str = "promote") -> tuple[str, dict, dict]:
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
# 2. SQLite row tampering caught by hash verification
# ---------------------------------------------------------------------------

def test_tamper_planned_item_refused_on_approve(tmp_path):
    s = Store(str(tmp_path / "tamper_planned.db"))
    try:
        pid, desired, _ = _seed_plan(s, requester=acct("mann"))
        tampered = {**desired, "environment_default": {"enabled": True, "value": {"type": "string", "value": "EVIL"}}}
        s._c.execute("UPDATE plan_items SET after_json=? WHERE plan_id=?", (json.dumps(tampered), pid))
        s._c.commit()

        with pytest.raises(ApprovalError, match="hash|tamper|mismatch"):
            approve(s, pid, acct("siddhesh"))
        assert s.get_plan(pid)["state"] == PlanState.PLANNED.value
    finally:
        s.close()


def test_tamper_approved_promote_item_with_matching_source_caught_on_apply(tmp_path):
    s = Store(str(tmp_path / "tamper_promote.db"))
    try:
        pid, desired, snap = _seed_plan(s, requester=acct("mann"), kind="promote")
        approve(s, pid, acct("siddhesh"))

        evil = {**desired, "environment_default": {"enabled": True, "value": {"type": "string", "value": "EVIL"}}}
        s._c.execute("UPDATE plan_items SET after_json=? WHERE plan_id=?", (json.dumps(evil), pid))
        s._c.commit()

        # Even if source in Flagsmith also matches EVIL (attacker edited both DB and source!),
        # approved_hash still binds the plan to what siddhesh actually reviewed.
        client = _StubFlagsmith(evil, snap)
        with pytest.raises(apply_mod.ApplyError, match="hash|integrity|tamper|mismatch"):
            apply_mod.apply_plan(client, s, pid, actor=acct("siddhesh"))
        assert client.writes == []
    finally:
        s.close()


def test_tamper_approved_undo_item_caught_on_apply(tmp_path):
    s = Store(str(tmp_path / "tamper_undo.db"))
    try:
        pid, desired, snap = _seed_plan(s, requester=acct("mann"), kind="undo")
        approve(s, pid, acct("siddhesh"))

        evil = {**desired, "environment_default": {"enabled": True, "value": {"type": "string", "value": "EVIL-UNDO"}}}
        s._c.execute("UPDATE plan_items SET after_json=? WHERE plan_id=?", (json.dumps(evil), pid))
        s._c.commit()

        client = _StubFlagsmith(desired, snap)
        with pytest.raises(apply_mod.ApplyError, match="hash|integrity|tamper|mismatch"):
            apply_mod.apply_plan(client, s, pid, actor=acct("siddhesh"))
        assert client.writes == []
    finally:
        s.close()


def test_tamper_approved_hash_mismatch_or_null_caught_on_apply(tmp_path):
    s = Store(str(tmp_path / "tamper_hash.db"))
    try:
        for bad_hash in (None, "000000000000", "different-plan-hash"):
            pid, desired, snap = _seed_plan(s, requester=acct("mann"), kind="promote")
            approve(s, pid, acct("siddhesh"))
            s._c.execute("UPDATE plans SET approved_hash=? WHERE id=?", (bad_hash, pid))
            s._c.commit()

            client = _StubFlagsmith(desired, snap)
            with pytest.raises(apply_mod.ApplyError, match="hash|integrity|tamper|mismatch"):
                apply_mod.apply_plan(client, s, pid, actor=acct("siddhesh"))
            assert client.writes == []
    finally:
        s.close()


def test_tamper_deleted_snapshot_caught_on_apply(tmp_path):
    s = Store(str(tmp_path / "tamper_snap.db"))
    try:
        pid, desired, snap = _seed_plan(s, requester=acct("mann"), kind="promote")
        approve(s, pid, acct("siddhesh"))
        s._c.execute("DELETE FROM snapshots WHERE plan_id=?", (pid,))
        s._c.commit()

        client = _StubFlagsmith(desired, snap)
        with pytest.raises(apply_mod.ApplyError, match="snapshot|hash|integrity|mismatch"):
            apply_mod.apply_plan(client, s, pid, actor=acct("siddhesh"))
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
            await c.call_tool("health", mcp_args({}))
            await c.call_tool("diff", mcp_args({"feature": [f.name]}))
            r_plan = await c.call_tool("plan", mcp_args({"requester": "mann", "reason": "r", "feature": [f.name]}))
            pid = json.loads("".join(x.text for x in r_plan.content))["plan_id"]
            r_apply = await c.call_tool("apply", mcp_args({"plan_id": pid, "actor": "siddhesh"}))
            assert r_apply.is_error is True
            r_verify = await c.call_tool("verify", mcp_args({"plan_id": pid}))
            assert r_verify.is_error is True
            r_undo = await c.call_tool("undo", mcp_args({"plan_id": pid, "requester": "siddhesh"}))
            assert r_undo.is_error is True
            return pid

    pid = asyncio.run(probe())
    st = Store(db)
    try:
        assert st.get_plan(pid)["state"] == PlanState.PLANNED.value
        assert st.approvals(pid) == []
    finally:
        st.close()
