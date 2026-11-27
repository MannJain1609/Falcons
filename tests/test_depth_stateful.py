"""Hypothesis stateful machine over the plan lifecycle (T2), Flagsmith-free.

Drives the REAL planner / approval / apply / undo / verify code against the in-memory
Flagsmith world model (fake_flagsmith.py) with random interleavings of:
plan, edit (add editor), approve-as-various, reject, withdraw, apply, undo, verify,
out-of-band drift, and clock advance. Invariants checked after every step:

  * terminal immutability — a plan that reached a terminal state never changes state;
  * every observed state change is an edge of the FLOWS.md state machine;
  * requester/editor != approver for every APPROVED decision row;
  * approvals bind the hash: approved_hash == plan_hash for every approved plan;
  * one pending plan (PLANNED/APPROVED/APPLYING) per flag+target;
  * journal monotonic — ids strictly increase, timestamps never go back, rows never vanish;
  * no MCP-reachable/agent path produced APPROVED: every APPROVED plan has an approval row.

"edit": the product has no edit-after-approval path (FLOWS flow 9); the only edit hook is
recording an editor on a PLANNED plan, so that is what the machine exercises.
"""
from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

from fake_flagsmith import SRC_KEY, TGT_KEY, FakeFlagsmith, body, override
from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import ApprovalError, approve, reject, withdraw
from flagpromote.planner import EnvRef, PlanError, build_plan
from flagpromote.store import Store
from test_depth_core_unit import SPEC

PEOPLE = ["siddhesh", "mann", "vedang", "eve"]
APV = ("siddhesh", "mann", "vedang")
TERMINAL = {"REJECTED", "WITHDRAWN", "VOIDED", "VERIFIED", "CONTRADICTED", "UNDONE"}
PENDING = ("PLANNED", "APPROVED", "APPLYING")
EDGES = {(f.value, t.value) for (e, f), t in SPEC.items()}


def _reachable(a, b):
    """b reachable from a over FLOWS edges (one tool call may take several edges,
    e.g. apply goes APPROVED -> APPLYING -> APPLIED)."""
    seen, todo = set(), [a]
    while todo:
        x = todo.pop()
        for f, t in EDGES:
            if f == x and t not in seen:
                seen.add(t); todo.append(t)
    return b in seen


class Clock:
    def __init__(self):
        self.t = datetime(2026, 11, 27, tzinfo=timezone.utc)

    def __call__(self):
        return self.t


class Lifecycle(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        import tempfile, os
        self.dir = tempfile.mkdtemp()
        self.clock = Clock()
        self.store = Store(os.path.join(self.dir, "s.db"), clock=self.clock)
        self.fs = FakeFlagsmith()
        seg = self.fs.add_segment("premium")
        self.flags = []
        for i in range(3):
            fid = self.fs.add_feature(f"f{i}", source=body(True, f"new{i}", overrides=[override(seg, 1, True, "vip")]),
                                      target=body(False, f"old{i}"))
            self.flags.append((fid, f"f{i}"))
        self.src, self.tgt = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)
        self.seen_state: dict[str, str] = {}
        self.terminal_at: dict[str, str] = {}
        self.journal_len: dict[str, int] = {}
        self.violations: list[str] = []

    def teardown(self):
        self.store.close()

    def _plans(self):
        return [dict(r) for r in self.store._c.execute("SELECT * FROM plans").fetchall()]

    def _pick(self, data, states=None):
        ps = [p["id"] for p in self._plans() if states is None or p["state"] in states]
        return data.draw(st.sampled_from(ps)) if ps else None

    # ------------------------------------------------------------------ rules
    @rule(data=st.data(), who=st.sampled_from(PEOPLE))
    def plan(self, data, who):
        names = data.draw(st.lists(st.sampled_from([n for _, n in self.flags]), min_size=1,
                                   max_size=3, unique=True))
        try:
            build_plan(self.fs, self.store, source=self.src, target=self.tgt, requester=who,
                       reason="r", feature_names=names)
        except PlanError:
            pass

    @rule(data=st.data(), who=st.sampled_from(PEOPLE))
    def edit(self, data, who):
        pid = self._pick(data, {"PLANNED"})
        if pid:
            self.store.add_editor(pid, who)

    @rule(data=st.data(), who=st.sampled_from(PEOPLE))
    def approve_as(self, data, who):
        pid = self._pick(data)
        if pid:
            try:
                approve(self.store, pid, who, approvers=APV)
            except ApprovalError:
                pass

    @rule(data=st.data(), who=st.sampled_from(PEOPLE), reason=st.sampled_from(["", "no", None]))
    def reject_as(self, data, who, reason):
        pid = self._pick(data)
        if pid:
            try:
                reject(self.store, pid, who, approvers=APV, reason=reason)
            except ApprovalError:
                pass

    @rule(data=st.data(), who=st.sampled_from(PEOPLE))
    def withdraw_as(self, data, who):
        pid = self._pick(data)
        if pid:
            try:
                withdraw(self.store, pid, who)
            except ApprovalError:
                pass

    @rule(data=st.data(), who=st.sampled_from(PEOPLE))
    def apply(self, data, who):
        pid = self._pick(data)
        if pid:
            try:
                apply_mod.apply_plan(self.fs, self.store, pid, actor=who)
            except apply_mod.ApplyError:
                pass

    @rule(data=st.data(), who=st.sampled_from(PEOPLE))
    def undo(self, data, who):
        pid = self._pick(data)
        if pid:
            try:
                undo_mod.build_undo_plan(self.fs, self.store, pid, requester=who, reason="r")
            except PlanError:
                pass

    @rule(data=st.data())
    def verify(self, data):
        pid = self._pick(data)
        if pid:
            try:
                verify_mod.verify_plan(self.fs, self.store, pid)
            except verify_mod.VerifyError:
                pass

    @rule(i=st.integers(0, 2), side=st.sampled_from([SRC_KEY, TGT_KEY]), v=st.text("abc", max_size=3))
    def drift(self, i, side, v):
        fid, _ = self.flags[i]
        self.fs.state[side][fid]["environment_default"]["value"] = {"type": "string", "value": v}

    @rule(h=st.sampled_from([0, 1, 23, 25]))
    def tick(self, h):
        self.clock.t += timedelta(hours=h, seconds=1)

    # ------------------------------------------------------------- invariants
    @invariant()
    def lifecycle_invariants(self):
        plans = self._plans()
        for p in plans:
            pid, s = p["id"], p["state"]
            prev = self.seen_state.get(pid)
            if prev is not None and prev != s:
                assert pid not in self.terminal_at, f"terminal plan {pid} moved {prev}->{s}"
                assert _reachable(prev, s), \
                    f"illegal transition {prev}->{s} on {pid}"
            self.seen_state[pid] = s
            if s in TERMINAL:
                self.terminal_at.setdefault(pid, s)
            approvals = self.store.approvals(pid)
            editors = set(self.store.editors(pid))
            for a in approvals:
                if a["decision"] == "APPROVED":
                    assert a["actor"] != p["requester"], f"self-approval on {pid}"
                    assert a["actor"] not in editors or a["id"] < 0, f"editor approved {pid}"
            if s == "APPROVED":
                assert any(a["decision"] == "APPROVED" for a in approvals), "APPROVED without decision row"
                assert p["approved_hash"] == p["plan_hash"]
            j = self.store.journal(pid)
            ids = [r["id"] for r in j]
            assert ids == sorted(ids) and len(set(ids)) == len(ids)
            ats = [r["at"] for r in j]
            assert ats == sorted(ats), f"journal time went backwards on {pid}"
            assert len(j) >= self.journal_len.get(pid, 0), f"journal rows vanished on {pid}"
            self.journal_len[pid] = len(j)
        # one pending plan per flag + target
        for fid, name in self.flags:
            pending = [p["id"] for p in plans if p["state"] in PENDING and any(
                i["feature_id"] == fid and i["action"] != "refused" for i in self.store.items(p["id"]))]
            assert len(pending) <= 1, f"flag {name} has {len(pending)} pending plans: {pending}"


TestLifecycle = Lifecycle.TestCase
TestLifecycle.settings = settings(max_examples=300, deadline=None, stateful_step_count=30,
                                  suppress_health_check=[HealthCheck.too_slow])
