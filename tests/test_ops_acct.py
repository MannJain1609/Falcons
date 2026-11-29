"""Unit tests for the direct operational toggle (flagpromote.ops.set_flag_enabled).

A real in-memory Store exercises the journaling / lock / snapshot wiring; a FakeClient
models the Flagsmith __future__ read/write so the test covers the toggle semantics:
flip, no-op, pending-plan refusal, drift refusal, and undo-ability.
"""
from __future__ import annotations

import copy
import types

import pytest

from flagpromote import ops, undo
from flagpromote.models import PlanState
from flagpromote.ops import OpsError
from flagpromote.planner import EnvRef
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

ENV = EnvRef(key="env-key", id=2)


class FakeClient:
    def __init__(self, enabled: bool = False, tags=None):
        self.s = types.SimpleNamespace(project_id=7)
        self.state = {"environment_default": {"enabled": enabled, "value": None},
                      "segment_overrides": []}
        self.tags = tags or []
        self.patched: list[dict] = []
        self._mutate_after_read = None   # scripted drift: next read mutates live state

    def list_project_features(self):
        return [{"id": 10, "name": "checkout", "tags": self.tags}]

    def list_tags(self, project_id):
        return [{"id": 1, "label": "kill-switch"}, {"id": 2, "label": "release-42"}]

    def list_segments(self):
        return []

    def get_flag_raw(self, env_key, fid):
        snap = copy.deepcopy(self.state)
        if self._mutate_after_read is not None:
            self.state = self._mutate_after_read
            self._mutate_after_read = None
        return snap

    def patch_flag(self, env_key, fid, body):
        self.patched.append(body)
        self.state.setdefault("environment_default", {}).update(body.get("environment_default", {}))
        return {}


def _store():
    return Store(":memory:")


def test_toggle_enables_and_journals():
    c, s = FakeClient(enabled=False), _store()
    res = ops.set_flag_enabled(c, s, flag="checkout", enabled=True, env=ENV,
                               env_label="target", actor=acct("alice"))
    assert res.changed is True
    assert res.enabled_before is False and res.enabled_after is True
    # `enabled` flipped; value preserved; no empty variants; overrides carried through
    assert c.patched == [{"environment_default": {"enabled": True, "value": None},
                          "segment_overrides": []}]
    assert c.state["environment_default"]["enabled"] is True
    plan = s.get_plan(res.plan_id)
    assert plan["kind"] == "toggle" and plan["state"] == PlanState.APPLIED.value
    assert plan["requester"] == who("alice")
    statuses = [j["status"] for j in s.journal(res.plan_id)]
    assert "FLAG_APPLIED" in statuses and "APPLY_DONE" in statuses
    assert s.snapshots(res.plan_id)[10]["environment_default"]["enabled"] is False
    assert s.get_lock(ENV.id) is None   # lock released


def test_toggle_noop_when_already_desired():
    c, s = FakeClient(enabled=True), _store()
    res = ops.set_flag_enabled(c, s, flag="checkout", enabled=True, env=ENV,
                               env_label="target", actor=acct("alice"))
    assert res.changed is False and res.plan_id is None
    assert c.patched == []
    assert s.ledger() == []   # no plan row created


def test_toggle_refuses_when_governed_plan_pending():
    c, s = FakeClient(enabled=False), _store()
    pid = s.create_plan(source_env_id=1, source_env_key="src", target_env_id=ENV.id,
                        target_env_key=ENV.key, plan_hash="h", reason="r", requester=acct("bob"))
    s.add_item(pid, 10, "checkout", "update", before=None, after=None)   # PLANNED + has item
    with pytest.raises(OpsError, match="pending governed plan"):
        ops.set_flag_enabled(c, s, flag="checkout", enabled=True, env=ENV,
                             env_label="target", actor=acct("alice"))
    assert c.patched == []


def test_toggle_refuses_on_live_drift():
    c, s = FakeClient(enabled=False), _store()
    # after the first read (the pre-check), live state changes to a different value
    c._mutate_after_read = {"environment_default": {"enabled": False,
                                                    "value": {"type": "unicode", "value": "x"}},
                            "segment_overrides": []}
    with pytest.raises(OpsError, match="changed .* between read and write"):
        ops.set_flag_enabled(c, s, flag="checkout", enabled=True, env=ENV,
                             env_label="target", actor=acct("alice"))
    assert c.patched == []                       # nothing written
    assert s.get_lock(ENV.id) is None            # lock released
    # the toggle plan was created then VOIDED, not APPLIED
    rows = s.ledger()
    assert rows and rows[0]["state"] == PlanState.VOIDED.value


def test_toggle_is_undoable():
    c, s = FakeClient(enabled=False), _store()
    res = ops.set_flag_enabled(c, s, flag="checkout", enabled=True, env=ENV,
                               env_label="target", actor=acct("alice"))
    undo_res = undo.build_undo_plan(c, s, res.plan_id, requester=acct("alice"), reason="revert")
    assert undo_res.plan_id is not None
    undo_plan = s.get_plan(undo_res.plan_id)
    assert undo_plan["kind"] == "undo" and undo_plan["parent_plan_id"] == res.plan_id


def test_toggle_surfaces_governance_tag_but_still_flips():
    c, s = FakeClient(enabled=False, tags=[1]), _store()   # kill-switch
    res = ops.set_flag_enabled(c, s, flag="checkout", enabled=True, env=ENV,
                               env_label="target", actor=acct("alice"))
    assert res.changed is True
    assert res.governance_tags == ["kill-switch"]
    assert "kill-switch" in res.message
