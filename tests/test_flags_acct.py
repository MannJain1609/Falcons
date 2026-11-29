"""Pure/offline tests for the flag-lifecycle core (flagpromote.flags).

A FakeClient models Flagsmith's project features + per-environment `__future__` state +
environments + tags in memory. The Store is the real SQLite store (temp file), so the
governed delete path (build_delete_plan -> approve -> apply_plan -> recreate) is exercised
end-to-end with no network.
"""
from __future__ import annotations

import types

import pytest

from flagpromote import flags as F
from flagpromote import apply as apply_mod
from flagpromote.client import FlagsmithError
from flagpromote.flags import FlagError
from flagpromote.models import PlanState
from flagpromote.planner import EnvRef
from flagpromote.store import Store
from flagpromote.tags import TagError
from flagpromote.undo import build_undo_plan
from flagpromote.planner import PlanError
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

PROD = EnvRef(key="prodkey", id=2)


def _state(enabled=False, value=None, overrides=None):
    return {"environment_default": {"enabled": enabled, "value": value},
            "segment_overrides": list(overrides or [])}


class FakeClient:
    def __init__(self):
        self.s = types.SimpleNamespace(project_id=7)
        self.max_retries = 0
        self._sleep = lambda *_: None
        self._tags: list[dict] = []
        self._features: list[dict] = []
        self._states: dict[tuple[str, int], dict] = {}
        self._envs = [{"api_key": "stagingkey", "id": 1, "name": "staging"},
                      {"api_key": "prodkey", "id": 2, "name": "production"}]
        self._next = 1000

    # -- tags
    def list_tags(self, project_id):
        return [dict(t) for t in self._tags]

    def create_tag(self, project_id, label, color="#3d4db6", description=None):
        self._next += 1
        t = {"id": self._next, "label": label, "color": color, "description": description}
        self._tags.append(t)
        return dict(t)

    # -- environments
    def list_environments(self):
        return [dict(e) for e in self._envs]

    def list_segments(self, *a, **k):
        return []

    # -- features
    def list_project_features(self):
        return [dict(f) for f in self._features]

    def get_feature(self, fid):
        for f in self._features:
            if f["id"] == fid:
                return dict(f)
        raise FlagsmithError(404, "not found", "GET", f"/projects/7/features/{fid}/")

    def create_feature(self, project_id, name, ftype="STANDARD", initial_value=None,
                       mv_options=None, tags=None):
        self._next += 1
        f = {"id": self._next, "name": name, "type": ftype, "initial_value": initial_value,
             "multivariate_options": mv_options or [], "tags": list(tags or []),
             "description": None, "is_archived": False}
        self._features.append(f)
        return dict(f)

    def update_feature(self, fid, fields):
        for f in self._features:
            if f["id"] == fid:
                f.update(fields)
                return dict(f)
        raise AssertionError("no such feature")

    def delete_feature(self, fid):
        self._features = [f for f in self._features if f["id"] != fid]
        self._states = {k: v for k, v in self._states.items() if k[1] != fid}

    # -- per-env state
    def get_flag_raw(self, env_key, fid, **kw):
        return self._states.get((env_key, fid), _state())

    def put_flag(self, env_key, fid, body, **kw):
        self._states[(env_key, fid)] = body
        return body

    # -- test helpers
    def seed_flag(self, name, *, tags=None, prod_enabled=False, overrides_env=None):
        f = self.create_feature(7, name, tags=list(tags or []))
        fid = f["id"]
        self._states[("prodkey", fid)] = _state(enabled=prod_enabled)
        self._states[("stagingkey", fid)] = _state(
            overrides=[{"segment": {"id": 9}, "priority": 0, "enabled": True, "value": None}]
            if overrides_env == "staging" else None)
        return f


@pytest.fixture
def c():
    cl = FakeClient()
    cl.create_tag(7, "do-not-promote")
    return cl


@pytest.fixture
def store(tmp_path):
    s = Store(str(tmp_path / "fp.db"))
    yield s
    s.close()


# -- create / update ------------------------------------------------------

def test_create_flag_rejects_duplicate_and_blank(c):
    c.seed_flag("checkout")
    with pytest.raises(FlagError, match="already exists"):
        F.create_flag(c, name="checkout")
    with pytest.raises(FlagError, match="non-empty"):
        F.create_flag(c, name="   ")


def test_create_flag_type_validation(c):
    with pytest.raises(FlagError, match="STANDARD or MULTIVARIATE"):
        F.create_flag(c, name="x", feature_type="WEIRD")
    with pytest.raises(FlagError, match="MULTIVARIATE flag needs"):
        F.create_flag(c, name="y", feature_type="MULTIVARIATE")


def test_create_flag_resolves_tags_and_description(c):
    out = F.create_flag(c, name="new_one", description="hi", tags=["do-not-promote"])
    assert out["created"] is True
    assert out["tags"] == ["do-not-promote"]
    assert out["description"] == "hi"


def test_create_flag_unknown_tag_fails_closed(c):
    with pytest.raises(TagError, match="no tag labelled"):
        F.create_flag(c, name="z", tags=["ghost"])


def test_update_flag_metadata_and_rename_warns(c):
    c.seed_flag("banner")
    out = F.update_flag(c, "banner", description="holiday", new_name="banner_v2")
    assert out["name"] == "banner_v2"
    assert any("SDK" in w for w in out["warnings"])


def test_update_flag_nothing_to_update(c):
    c.seed_flag("banner")
    with pytest.raises(FlagError, match="nothing to update"):
        F.update_flag(c, "banner")


# -- governed delete: guards ----------------------------------------------

def test_delete_plan_refuses_enabled_in_prod(c, store):
    c.seed_flag("live_flag", prod_enabled=True)
    res = F.build_delete_plan(c, store, feature_names=["live_flag"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    assert res.plan_id is None
    assert "enabled in production" in res.refusals[0]["reasons"][0]


def test_delete_plan_refuses_segment_overrides(c, store):
    c.seed_flag("seg_flag", overrides_env="staging")
    res = F.build_delete_plan(c, store, feature_names=["seg_flag"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    assert res.plan_id is None
    assert any("segment overrides" in r for r in res.refusals[0]["reasons"])


def test_delete_plan_refuses_governance_tag(c, store):
    kid = c._tags[0]["id"]
    c.seed_flag("kill_flag", tags=[kid])
    res = F.build_delete_plan(c, store, feature_names=["kill_flag"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    assert res.plan_id is None
    assert any("governance tag" in r for r in res.refusals[0]["reasons"])


def test_delete_plan_refuses_missing_flag(c, store):
    res = F.build_delete_plan(c, store, feature_names=["ghost"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    assert res.plan_id is None
    assert res.refusals[0]["reasons"] == ["no such flag in the project"]


# -- governed delete: full apply + recreate -------------------------------

def _approve(store, plan_id):
    p = store.get_plan(plan_id)
    store.set_approved_hash(plan_id, p["plan_hash"])
    store.set_state(plan_id, PlanState.APPROVED.value)


def test_delete_plan_then_apply_deletes_feature(c, store):
    f = c.seed_flag("dead_flag")
    res = F.build_delete_plan(c, store, feature_names=["dead_flag"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    assert res.plan_id and res.deletable == ["dead_flag"]
    # snapshot captured for restore
    assert res.plan_id in {p["id"] for p in store.ledger()}
    _approve(store, res.plan_id)
    out = apply_mod.apply_plan(c, store, res.plan_id, actor=acct("siddhesh"))
    assert out.state == "APPLIED" and out.applied == ["dead_flag"]
    assert all(ft["name"] != "dead_flag" for ft in c.list_project_features())


def test_apply_voids_on_drift(c, store):
    c.seed_flag("drifting")
    res = F.build_delete_plan(c, store, feature_names=["drifting"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    _approve(store, res.plan_id)
    # someone enables it in prod after approval
    fid = c._features[0]["id"]
    c._states[("prodkey", fid)] = _state(enabled=True)
    out = apply_mod.apply_plan(c, store, res.plan_id, actor=acct("siddhesh"))
    assert out.state == "VOIDED"
    assert any(ft["name"] == "drifting" for ft in c.list_project_features())  # not deleted


def test_recreate_restores_flag_with_new_id(c, store):
    f = c.seed_flag("restore_me", tags=[], prod_enabled=False)
    old_id = f["id"]
    res = F.build_delete_plan(c, store, feature_names=["restore_me"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    _approve(store, res.plan_id)
    apply_mod.apply_plan(c, store, res.plan_id, actor=acct("siddhesh"))
    assert all(ft["name"] != "restore_me" for ft in c.list_project_features())

    rec = F.recreate_deleted_flags(c, store, res.plan_id, actor=acct("mann"))
    assert len(rec["recreated"]) == 1
    new = rec["recreated"][0]
    assert new["name"] == "restore_me" and new["new_feature_id"] != old_id
    assert store.get_plan(res.plan_id)["state"] == PlanState.UNDONE.value


def test_recreate_requires_applied_delete_plan(c, store):
    c.seed_flag("x")
    res = F.build_delete_plan(c, store, feature_names=["x"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    with pytest.raises(FlagError, match="APPLIED delete plan"):
        F.recreate_deleted_flags(c, store, res.plan_id, actor=acct("mann"))


def test_undo_rejects_delete_plan(c, store):
    c.seed_flag("y")
    res = F.build_delete_plan(c, store, feature_names=["y"], requester=acct("mann"),
                              reason="cleanup", prod_env=PROD)
    _approve(store, res.plan_id)
    apply_mod.apply_plan(c, store, res.plan_id, actor=acct("siddhesh"))
    with pytest.raises(PlanError, match="recreate"):
        build_undo_plan(c, store, res.plan_id, requester=acct("mann"), reason="oops")
