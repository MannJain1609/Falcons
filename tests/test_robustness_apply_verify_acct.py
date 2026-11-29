"""Core-robustness acceptance tests on the apply/verify/undo path:

  * flow 13 — change-request pre-flight refusal (stubbed env)
  * flow 17 — undo of a partially-applied (FAILED) plan restores only what was written
  * flow 18 — a mid-batch write failure halts, records partial state, leaves plan FAILED
  * flow 19 — bounded retries on transient errors; change-request 409 is not retried (unit)
  * flow 20 — post-apply drift makes verify CONTRADICTED
  * flow 29 — verify tolerates a deliberately-kept target-only override
  * flow 31 — verify names the specific planned aspect that still diverges (accuracy bug)
  * flow 39 — behavioural inconclusiveness never downgrades a structural pass

Flows 13/17/18/20/29/31/39 run live against Flagsmith; flow 19 is a pure unit test.
"""
import pytest

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import approve
from flagpromote.client import EnvInfo, FlagsmithClient, FlagsmithError
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")


def _plan(world, store, *names, requester=acct("mann")):
    return build_plan(world.client, store, source=world.source, target=world.target,
                      requester=requester, reason="promote", feature_names=list(names))


# --- flow 13: change requests enabled on the target -> refuse to plan --------
def test_flow13_change_requests_block_planning(world, store, monkeypatch):
    f = world.seed("cr", source={"enabled": True, "value": "n"},
                   target={"enabled": False, "value": "o"})
    real_env = world.client.get_environment

    def cr_on(env_key):
        info = real_env(env_key)
        if env_key == world.target.key:
            return EnvInfo(api_key=info.api_key, id=info.id, name=info.name,
                           minimum_change_request_approvals=1,
                           use_v2_feature_versioning=info.use_v2_feature_versioning)
        return info

    monkeypatch.setattr(world.client, "get_environment", cr_on)
    res = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="x", feature_names=[f.name])
    assert res.can_write_target is False
    assert res.plan_id is None
    assert "change requests" in res.message
    # nothing was written and no plan persisted
    live = world.client.get_flag(world.target.key, f.id, f.name)
    assert live.enabled is False and live.value.value == "o"


# --- flow 18: mid-batch failure halts, partial state recorded ----------------
def test_flow18_mid_batch_failure_halts_and_records(world, store, monkeypatch):
    a = world.seed("mb_a", source={"enabled": True, "value": "A"},
                   target={"enabled": False, "value": "a"})
    b = world.seed("mb_b", source={"enabled": True, "value": "B"},
                   target={"enabled": False, "value": "b"})
    plan = _plan(world, store, a.name, b.name)
    approve(store, plan.plan_id, acct("siddhesh"))

    real_patch = world.client.patch_flag

    def flaky(env_key, fid, body, **kw):
        if fid == b.id:
            raise FlagsmithError(500, {"detail": "boom"}, "PATCH", "x")
        return real_patch(env_key, fid, body, **kw)

    monkeypatch.setattr(world.client, "patch_flag", flaky)
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))

    assert res.state == PlanState.FAILED.value
    assert res.failed == b.name
    assert res.applied == [a.name]
    # first flag really written, second untouched
    assert world.client.get_flag(world.target.key, a.id, a.name).value.value == "A"
    assert world.client.get_flag(world.target.key, b.id, b.name).value.value == "b"
    # partial state journalled, not lost
    statuses = {j["status"] for j in store.journal(plan.plan_id)}
    assert {"FLAG_APPLIED", "FLAG_FAILED"} <= statuses


# --- flow 17: undo of a partial failure restores only the applied flag -------
def test_flow17_undo_of_partial_failure_restores_only_applied(world, store, monkeypatch):
    a = world.seed("u17a", source={"enabled": True, "value": "A"},
                   target={"enabled": False, "value": "a"})
    b = world.seed("u17b", source={"enabled": True, "value": "B"},
                   target={"enabled": False, "value": "b"})
    plan = _plan(world, store, a.name, b.name)
    approve(store, plan.plan_id, acct("siddhesh"))

    real_patch = world.client.patch_flag

    def flaky(env_key, fid, body, **kw):
        if fid == b.id:
            raise FlagsmithError(500, {"detail": "boom"}, "PATCH", "x")
        return real_patch(env_key, fid, body, **kw)

    monkeypatch.setattr(world.client, "patch_flag", flaky)
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.FAILED.value and res.applied == [a.name]

    # undo uses PUT (not the patched path); restores only the one applied flag
    undo_plan = undo_mod.build_undo_plan(world.client, store, plan.plan_id,
                                         requester=acct("mann"), reason="revert")
    restores = [i for i in store.items(undo_plan.plan_id) if i["action"] == "restore"]
    assert len(restores) == 1 and restores[0]["feature_id"] == a.id

    approve(store, undo_plan.plan_id, acct("vedang"))
    ures = apply_mod.apply_plan(world.client, store, undo_plan.plan_id, actor=acct("vedang"))
    assert ures.state == PlanState.APPLIED.value, ures.message

    # a rolled back to pre-apply; b was never changed
    assert world.client.get_flag(world.target.key, a.id, a.name).value.value == "a"
    assert world.client.get_flag(world.target.key, b.id, b.name).value.value == "b"
    # the parent FAILED plan flips to UNDONE
    assert store.get_plan(plan.plan_id)["state"] == PlanState.UNDONE.value


# --- flow 20: post-apply drift -> CONTRADICTED -------------------------------
def test_flow20_verify_contradicted_on_post_apply_drift(world, store):
    f = world.seed("v20", source={"enabled": True, "value": "new"},
                   target={"enabled": False, "value": "old"})
    plan = _plan(world, store, f.name)
    approve(store, plan.plan_id, acct("siddhesh"))
    assert apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh")).state \
        == PlanState.APPLIED.value

    # someone tampers with the target after apply, away from the intended config
    world.set(world.target.key, f.id, enabled=False, value="tampered")
    vr = verify_mod.verify_plan(world.client, store, plan.plan_id)
    assert not vr.ok
    assert store.get_plan(plan.plan_id)["state"] == PlanState.CONTRADICTED.value
    assert any("structural mismatch" in n for v in vr.verdicts for n in v.notes)


# --- flow 29: verify tolerates a kept target-only override -------------------
def test_flow29_verify_tolerates_kept_target_only_override(world, store):
    sid = world.segment("keep29", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "EQUAL", "property": "plan", "value": "premium"}]}])
    f = world.seed("v29", source={"enabled": False, "value": "new"})
    world.set(world.target.key, f.id, enabled=False, value="old",
              overrides=[{"segment": {"id": sid}, "priority": 1, "enabled": True,
                          "value": {"type": "string", "value": "vip"}}])
    plan = _plan(world, store, f.name)
    approve(store, plan.plan_id, acct("siddhesh"))
    assert apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh")).state \
        == PlanState.APPLIED.value

    vr = verify_mod.verify_plan(world.client, store, plan.plan_id)
    assert vr.ok, [v.notes for v in vr.verdicts]
    assert store.get_plan(plan.plan_id)["state"] == PlanState.VERIFIED.value
    notes = " ".join(n for v in vr.verdicts for n in v.notes)
    assert "informational" in notes and "target-only" in notes


# --- flow 31: verify names the planned aspect that still diverges ------------
def test_flow31_verify_names_divergent_aspect(world, store):
    # the plan's only change is `enabled` (value identical on both sides)
    f = world.seed("v31", source={"enabled": True, "value": "same"},
                   target={"enabled": False, "value": "same"})
    plan = _plan(world, store, f.name)
    approve(store, plan.plan_id, acct("siddhesh"))
    apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))

    # post-apply, only `enabled` is pushed back off-target
    world.set(world.target.key, f.id, enabled=False, value="same")
    vr = verify_mod.verify_plan(world.client, store, plan.plan_id)
    assert not vr.ok
    notes = " ".join(n for v in vr.verdicts for n in v.notes)
    assert "enabled" in notes and "intended" in notes


# --- flow 39: behavioural inconclusive never fails a structural pass ---------
def test_flow39_behavioural_inconclusive_does_not_fail(world, store):
    # a non-EQUAL rule yields no derivable trait -> behavioural is inconclusive
    sid = world.segment("gt39", rules=[{"type": "ALL", "rules": [], "conditions": [
        {"operator": "GREATER_THAN", "property": "age", "value": "18"}]}])
    f = world.seed("v39", target={"enabled": False, "value": "base"})
    world.set(world.source.key, f.id, enabled=True, value="promo",
              overrides=[{"segment": {"id": sid}, "priority": 1, "enabled": True,
                          "value": {"type": "string", "value": "x"}}])
    plan = _plan(world, store, f.name)
    approve(store, plan.plan_id, acct("siddhesh"))
    assert apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh")).state \
        == PlanState.APPLIED.value

    vr = verify_mod.verify_plan(world.client, store, plan.plan_id)
    assert vr.ok, [v.notes for v in vr.verdicts]          # structural pass stands
    assert store.get_plan(plan.plan_id)["state"] == PlanState.VERIFIED.value
    notes = " ".join(n for v in vr.verdicts for n in v.notes)
    assert "no concrete trait derivable" in notes


# --- flow 19: bounded retries (unit; no live server needed) ------------------
class _Resp:
    def __init__(self, code, payload=None):
        self.status_code = code
        self._payload = payload if payload is not None else {}
        self.content = b"{}"
        self.text = "{}"

    def json(self):
        return self._payload


def test_flow19_retries_transient_then_succeeds(base_settings):
    client = FlagsmithClient(base_settings, max_retries=3, sleep=lambda _s: None)
    calls = {"n": 0}

    def fake(method, url, json=None, headers=None):
        calls["n"] += 1
        return _Resp(503) if calls["n"] < 3 else _Resp(200, {"ok": True})

    client._http.request = fake
    try:
        assert client.api("GET", "/anything") == {"ok": True}
        assert calls["n"] == 3        # two 503s retried, third succeeds
    finally:
        client.close()


def test_flow19_change_request_409_not_retried(base_settings):
    client = FlagsmithClient(base_settings, max_retries=3, sleep=lambda _s: None)
    calls = {"n": 0}

    def fake(method, url, json=None, headers=None):
        calls["n"] += 1
        return _Resp(409, {"detail": "change_requests_enabled"})

    client._http.request = fake
    try:
        with pytest.raises(FlagsmithError) as ei:
            client.api("GET", "/x")
        assert ei.value.status == 409
        assert calls["n"] == 1        # 409 is terminal, never retried
    finally:
        client.close()
