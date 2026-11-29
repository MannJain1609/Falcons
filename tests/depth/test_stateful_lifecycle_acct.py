"""Hypothesis RuleBasedStateMachine over the full Flag Promote plan lifecycle.

Drives real Store, planner, approval, apply, verify, and undo code against a faithful
in-memory Flagsmith fake client (for high-throughput 300-example stateful exploration).
"""
from __future__ import annotations

import copy
import tempfile
from datetime import datetime, timedelta, timezone
from typing import Any

from hypothesis import settings
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, precondition, rule
from hypothesis import strategies as st

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import ApprovalError, approve, reject, withdraw
from flagpromote.client import EnvInfo, FlagsmithError
from flagpromote.models import TERMINAL_STATES, PlanState
from flagpromote.planner import EnvRef, PlanError, build_plan
from flagpromote.store import Store
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

UTC = timezone.utc
APPROVERS = ("siddhesh", "mann", "vedang")
ALL_ACTORS = ("siddhesh", "mann", "vedang", "alice_wrong_env", "outsider")
FEATURES = ("feat_alpha", "feat_beta", "feat_gamma")


class _InMemFlagsmith:
    """Minimal faithful Flagsmith double implementing the FlagsmithClient surface used by
    planner, apply, verify, and undo (PATCH merges segment overrides, PUT replaces)."""

    def __init__(self) -> None:
        self.src_key = "src-key"
        self.tgt_key = "tgt-key"
        self.src_id = 1
        self.tgt_id = 2
        self.segments = [
            {"id": 10, "name": "vip", "rules": [{"type": "ALL", "rules": [], "conditions": [
                {"operator": "EQUAL", "property": "tier", "value": "gold"}
            ]}]},
            {"id": 11, "name": "pipeline:canary", "rules": []},
        ]
        self.features = [
            {"id": 1, "name": "feat_alpha", "tags": []},
            {"id": 2, "name": "feat_beta", "tags": []},
            {"id": 3, "name": "feat_gamma", "tags": []},
        ]
        self.state: dict[str, dict[int, dict[str, Any]]] = {
            self.src_key: {
                1: {"environment_default": {"enabled": True, "value": {"type": "string", "value": "sA"}}, "segment_overrides": []},
                2: {"environment_default": {"enabled": False, "value": {"type": "string", "value": "sB"}}, "segment_overrides": []},
                3: {"environment_default": {"enabled": True, "value": {"type": "string", "value": "sC"}}, "segment_overrides": []},
            },
            self.tgt_key: {
                1: {"environment_default": {"enabled": False, "value": {"type": "string", "value": "tA"}}, "segment_overrides": []},
                2: {"environment_default": {"enabled": True, "value": {"type": "string", "value": "tB"}}, "segment_overrides": []},
                3: {"environment_default": {"enabled": True, "value": {"type": "string", "value": "sC"}}, "segment_overrides": []},
            },
        }
        self.s = type("S", (), {"project_id": 1})()

    def list_features(self, env_id: int) -> list[dict[str, Any]]:
        return copy.deepcopy(self.features)

    def list_segments(self, include_feature_specific: bool = True) -> list[dict[str, Any]]:
        return copy.deepcopy(self.segments)

    def get_environment(self, env_key: str) -> EnvInfo:
        return EnvInfo(
            api_key=env_key,
            id=self.src_id if env_key == self.src_key else self.tgt_id,
            name="Source" if env_key == self.src_key else "Target",
            minimum_change_request_approvals=None,
            use_v2_feature_versioning=False,
        )

    def api(self, method: str, path: str, **kw: Any) -> Any:
        if path.endswith("/tags/"):
            return {"results": []}
        raise FlagsmithError(404, {}, method, path)

    def feature_state_meta(self, env_key: str, feature_id: int) -> dict[str, Any]:
        return {"updated_at": "2026-11-27T10:00:00Z"}

    def get_flag_raw(self, env_key: str, feature_id: int, **kw: Any) -> dict[str, Any]:
        return copy.deepcopy(self.state[env_key][feature_id])

    def get_flag(self, env_key: str, feature_id: int, feature_name: str, **kw: Any):
        from flagpromote.models import FlagConfig
        return FlagConfig.from_future(feature_id, feature_name, self.get_flag_raw(env_key, feature_id))

    def patch_flag(self, env_key: str, feature_id: int, body: dict[str, Any], **kw: Any) -> dict[str, Any]:
        cur = self.state[env_key][feature_id]
        merged_ov = {int(o["segment"]["id"]): copy.deepcopy(o) for o in cur.get("segment_overrides", [])}
        for o in body.get("segment_overrides", []):
            merged_ov[int(o["segment"]["id"])] = copy.deepcopy(o)
        self.state[env_key][feature_id] = {
            "environment_default": copy.deepcopy(body["environment_default"]),
            "segment_overrides": list(merged_ov.values()),
        }
        return copy.deepcopy(self.state[env_key][feature_id])

    def put_flag(self, env_key: str, feature_id: int, body: dict[str, Any], **kw: Any) -> dict[str, Any]:
        self.state[env_key][feature_id] = {
            "environment_default": copy.deepcopy(body["environment_default"]),
            "segment_overrides": copy.deepcopy(body.get("segment_overrides", [])),
        }
        return copy.deepcopy(self.state[env_key][feature_id])

    def evaluate_transient(self, env_key: str, traits: list[dict[str, Any]], identifier: str = "x") -> list[dict[str, Any]]:
        out = []
        for f in self.features:
            raw = self.state[env_key][f["id"]]
            enabled = bool(raw["environment_default"]["enabled"])
            if traits and any(t.get("trait_key") == "tier" and t.get("trait_value") == "gold" for t in traits):
                for o in raw.get("segment_overrides", []):
                    if int(o["segment"]["id"]) == 10:
                        enabled = bool(o["enabled"])
            out.append({"feature": {"id": f["id"], "name": f["name"]}, "enabled": enabled})
        return out


class PlanLifecycleMachine(RuleBasedStateMachine):
    def __init__(self) -> None:
        super().__init__()
        self._tmp = tempfile.TemporaryDirectory()
        self.clock_t = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
        self.store = Store(f"{self._tmp.name}/lifecycle.db", clock=lambda: self.clock_t)
        self.client = _InMemFlagsmith()
        self.source = EnvRef(key=self.client.src_key, id=self.client.src_id)
        self.target = EnvRef(key=self.client.tgt_key, id=self.client.tgt_id)
        self.known_plans: list[str] = []
        self.terminal_seen: dict[str, str] = {}
        self.journal_prefix: dict[str, list[tuple[int, str, int | None, str | None]]] = {}
        self.prev_journal_ts: dict[str, str] = {}
        self.flag_snapshot_on_approve: dict[str, dict[int, tuple[dict, dict]]] = {}

    def teardown(self) -> None:
        self.store.close()
        self._tmp.cleanup()

    @initialize()
    def seed_state(self) -> None:
        pass

    def _pick_plan(self, idx: int) -> str | None:
        if not self.known_plans:
            return None
        return self.known_plans[idx % len(self.known_plans)]

    @rule(
        requester=st.sampled_from(APPROVERS),
        feat_subset=st.lists(st.sampled_from(FEATURES), min_size=1, max_size=3, unique=True),
        prune=st.booleans(),
    )
    def op_plan(self, requester: str, feat_subset: list[str], prune: bool) -> None:
        try:
            res = build_plan(
                self.client, self.store, source=self.source, target=self.target,
                requester=acct(requester), reason="stateful", feature_names=feat_subset,
                prune=prune, ttl_hours=24,
            )
            if res.plan_id:
                self.known_plans.append(res.plan_id)
        except PlanError as e:
            assert "authenticated Flagsmith account" not in str(e)

    @rule(
        env_side=st.sampled_from(["src-key", "tgt-key"]),
        fid=st.sampled_from([1, 2, 3]),
        enabled=st.booleans(),
        val=st.sampled_from(["v1", "v2", "v3", "hotfix"]),
        with_override=st.booleans(),
    )
    def op_mutate_flag(self, env_side: str, fid: int, enabled: bool, val: str, with_override: bool) -> None:
        ov = [{"segment": {"id": 10}, "priority": 1, "enabled": not enabled, "value": {"type": "string", "value": f"ov-{val}"}}] if with_override else []
        self.client.state[env_side][fid] = {
            "environment_default": {"enabled": enabled, "value": {"type": "string", "value": val}},
            "segment_overrides": ov,
        }

    @precondition(lambda self: bool(self.known_plans))
    @rule(idx=st.integers(min_value=0, max_value=100), editor=st.sampled_from(APPROVERS))
    def op_record_editor(self, idx: int, editor: str) -> None:
        pid = self._pick_plan(idx)
        assert pid is not None
        p = self.store.get_plan(pid)
        if p and p["state"] == PlanState.PLANNED.value:
            self.store.add_editor(pid, acct(editor))

    @precondition(lambda self: bool(self.known_plans))
    @rule(idx=st.integers(min_value=0, max_value=100), actor=st.sampled_from(ALL_ACTORS))
    def op_approve(self, idx: int, actor: str) -> None:
        pid = self._pick_plan(idx)
        assert pid is not None
        p = self.store.get_plan(pid)
        assert p is not None
        pre_state = PlanState(p["state"])
        should_succeed = (
            pre_state == PlanState.APPROVED
            or (
                pre_state == PlanState.PLANNED
                and not self.store.is_expired(pid)
                and acct(actor).user_id != p["requester_id"]
                and acct(actor).user_id not in self.store.editor_ids(pid)
            )
        )
        try:
            d = approve(self.store, pid, acct(actor))
            assert should_succeed, f"unexpected approve success for {actor} on {p}"
            assert d.state == PlanState.APPROVED.value
            if pid not in self.flag_snapshot_on_approve:
                self.flag_snapshot_on_approve[pid] = {
                    it["feature_id"]: (
                        self.client.get_flag_raw(self.client.src_key, it["feature_id"]),
                        self.client.get_flag_raw(self.client.tgt_key, it["feature_id"]),
                    )
                    for it in self.store.items(pid) if it["action"] != "refused"
                }
        except ApprovalError:
            assert not should_succeed or pre_state == PlanState.APPROVED

    @precondition(lambda self: bool(self.known_plans))
    @rule(
        idx=st.integers(min_value=0, max_value=100),
        actor=st.sampled_from(ALL_ACTORS),
        reason=st.sampled_from(["not ready", "   ", ""]),
    )
    def op_reject(self, idx: int, actor: str, reason: str) -> None:
        pid = self._pick_plan(idx)
        assert pid is not None
        try:
            reject(self.store, pid, acct(actor), reason=reason)
        except ApprovalError:
            pass

    @precondition(lambda self: bool(self.known_plans))
    @rule(idx=st.integers(min_value=0, max_value=100), actor=st.sampled_from(ALL_ACTORS))
    def op_withdraw(self, idx: int, actor: str) -> None:
        pid = self._pick_plan(idx)
        assert pid is not None
        try:
            withdraw(self.store, pid, acct(actor))
        except ApprovalError:
            pass

    @precondition(lambda self: bool(self.known_plans))
    @rule(idx=st.integers(min_value=0, max_value=100), actor=st.sampled_from(APPROVERS))
    def op_apply(self, idx: int, actor: str) -> None:
        pid = self._pick_plan(idx)
        assert pid is not None
        p = self.store.get_plan(pid)
        was_approved = p and p["state"] == PlanState.APPROVED.value and not self.store.is_expired(pid)
        pre_tgt = {fid: self.client.get_flag_raw(self.client.tgt_key, fid) for fid in (1, 2, 3)}
        try:
            res = apply_mod.apply_plan(self.client, self.store, pid, actor=acct(actor))
            if res.state == PlanState.VOIDED.value and was_approved:
                # Voided plan must NOT write anything to target Flagsmith and must show voided_approval
                assert {fid: self.client.get_flag_raw(self.client.tgt_key, fid) for fid in (1, 2, 3)} == pre_tgt
                row = next(r for r in self.store.ledger() if r["id"] == pid)
                assert row["voided_approval"] is True
        except apply_mod.ApplyError:
            pass

    @precondition(lambda self: bool(self.known_plans))
    @rule(idx=st.integers(min_value=0, max_value=100))
    def op_verify(self, idx: int) -> None:
        pid = self._pick_plan(idx)
        assert pid is not None
        try:
            verify_mod.verify_plan(self.client, self.store, pid)
        except verify_mod.VerifyError:
            pass

    @precondition(lambda self: bool(self.known_plans))
    @rule(idx=st.integers(min_value=0, max_value=100), requester=st.sampled_from(APPROVERS))
    def op_undo(self, idx: int, requester: str) -> None:
        pid = self._pick_plan(idx)
        assert pid is not None
        try:
            res = undo_mod.build_undo_plan(self.client, self.store, pid, requester=acct(requester), reason="revert")
            if res.plan_id:
                self.known_plans.append(res.plan_id)
        except PlanError:
            pass

    @rule(hours=st.integers(min_value=0, max_value=26))
    def op_advance_clock(self, hours: int) -> None:
        self.clock_t += timedelta(hours=hours)

    @invariant()
    def check_all_invariants(self) -> None:
        # 1. No dangling apply lock outside apply_plan
        assert self.store.get_lock(self.target.id) is None

        # 2. One pending plan per (target_env_id, feature_id)
        active_by_fid: dict[int, list[str]] = {}
        for pid in self.known_plans:
            p = self.store.get_plan(pid)
            assert p is not None
            st_enum = PlanState(p["state"])

            # 3. Terminal immutability
            if pid in self.terminal_seen:
                assert p["state"] == self.terminal_seen[pid], (
                    f"terminal state {self.terminal_seen[pid]} mutated to {p['state']} on {pid}"
                )
            elif st_enum in TERMINAL_STATES:
                self.terminal_seen[pid] = p["state"]

            # 4. Separation of duties (by Flagsmith user id) across every APPROVED record
            editor_ids = set(self.store.editor_ids(pid))
            approved_rows = [a for a in self.store.approvals(pid) if a["decision"] == "APPROVED"]
            for ap in approved_rows:
                assert ap["actor_id"] is not None
                assert ap["actor_id"] != p["requester_id"]
                assert ap["actor_id"] not in editor_ids
                assert ap["bound_hash"] == p["plan_hash"]

            # 5. Executed states require prior approval + hash match
            if st_enum in (
                PlanState.APPLYING, PlanState.APPLIED,
                PlanState.VERIFIED, PlanState.CONTRADICTED, PlanState.UNDONE,
            ):
                assert approved_rows, f"plan {pid} in {st_enum.value} without approval!"
                assert p["approved_hash"] == p["plan_hash"]

            if st_enum in (PlanState.PLANNED, PlanState.APPROVED, PlanState.APPLYING):
                for it in self.store.items(pid):
                    if it["action"] != "refused":
                        active_by_fid.setdefault(it["feature_id"], []).append(pid)

            # 6. Journal append-only & monotonic
            rows = self.store.journal(pid)
            cur_tuples = [(j["id"], j["status"], j["feature_id"], j["detail"]) for j in rows]
            prev = self.journal_prefix.get(pid, [])
            assert cur_tuples[: len(prev)] == prev, f"journal shrunk or mutated on {pid}"
            for i in range(1, len(rows)):
                assert rows[i]["id"] > rows[i - 1]["id"]
                assert rows[i]["at"] >= rows[i - 1]["at"]
            self.journal_prefix[pid] = cur_tuples

        for fid, pids in active_by_fid.items():
            assert len(pids) <= 1, f"feature {fid} has >1 pending plan: {pids}"


TestPlanLifecycle = PlanLifecycleMachine.TestCase
TestPlanLifecycle.settings = settings(max_examples=300, stateful_step_count=20, deadline=None)
