"""The account gate (authz.py) against a respx-faked Flagsmith: who may approve, reject and
apply is decided by the caller's own token, `/auth/users/me/` and `my-permissions`."""
from __future__ import annotations

import dataclasses

import pytest

from flagpromote import authz
from flagpromote.approval import ApprovalError, approve
from flagpromote.client import FlagsmithClient
from flagpromote.identity import Identity, resolve_identity
from flagpromote.store import Store

from authfakes import (APV_TOKEN, ADMIN_TOKEN, ORG_KEY, REQ_TOKEN, SRC_ID, SRC_KEY, TGT_ID,
                       TGT_KEY, VIEWER_TOKEN)

H = "0" * 64


@pytest.fixture
def client_for(unit_settings, fake_fs):
    made = []

    def make(token: str, auth: str = "token") -> FlagsmithClient:
        c = FlagsmithClient(dataclasses.replace(unit_settings, api_token=token, master_api_key=token),
                            auth=auth, sleep=lambda _s: None)
        made.append(c)
        return c
    yield make
    for c in made:
        c.close()


def _who(client) -> Identity:
    return resolve_identity(client)


def _plan(store: Store, requester: Identity, *, kind: str = "promote") -> str:
    return store.create_plan(source_env_id=SRC_ID, source_env_key=SRC_KEY, target_env_id=TGT_ID,
                             target_env_key=TGT_KEY, plan_hash=H, reason="r", requester=requester,
                             expected_items=0, kind=kind)


def test_distinct_account_with_approve_permission_approves(store, client_for, fake_fs):
    req, apv = client_for(REQ_TOKEN), client_for(APV_TOKEN)
    pid = _plan(store, _who(req))
    d = authz.approve_as(apv, store, pid, _who(apv), reason="ok")
    assert (d.state, d.actor_id) == ("APPROVED", 22)
    assert f"my-permissions:{TGT_KEY}" in fake_fs.calls


def test_self_approval_is_refused_before_any_permission_lookup(store, client_for, fake_fs):
    req = client_for(REQ_TOKEN)
    pid = _plan(store, _who(req))
    fake_fs.calls.clear()
    with pytest.raises(authz.AuthzError, match="separation of duties"):
        authz.approve_as(req, store, pid, _who(req))
    assert not any(c.startswith("my-permissions") for c in fake_fs.calls)
    assert store.get_plan(pid)["state"] == "PLANNED"


def test_account_without_approve_permission_is_refused(store, client_for):
    req, viewer = client_for(REQ_TOKEN), client_for(VIEWER_TOKEN)
    pid = _plan(store, _who(req))
    with pytest.raises(authz.AuthzError, match=rf"lacks APPROVE_CHANGE_REQUEST on target environment {TGT_KEY}"):
        authz.approve_as(viewer, store, pid, _who(viewer))
    assert store.get_plan(pid)["state"] == "PLANNED" and store.approvals(pid) == []


def test_environment_admin_may_approve(store, client_for):
    req, adm = client_for(REQ_TOKEN), client_for(ADMIN_TOKEN)
    pid = _plan(store, _who(req))
    assert authz.approve_as(adm, store, pid, _who(adm)).state == "APPROVED"


def test_no_access_to_target_at_all_is_refused(store, client_for, fake_fs):
    fake_fs.users["viewer"].perms.pop(TGT_KEY)
    req, viewer = client_for(REQ_TOKEN), client_for(VIEWER_TOKEN)
    pid = _plan(store, _who(req))
    with pytest.raises(authz.AuthzError, match="lacks APPROVE"):
        authz.approve_as(viewer, store, pid, _who(viewer))


@pytest.mark.parametrize("auth", ["master", "none"])
def test_non_token_credentials_are_refused_for_every_human_step(store, client_for, auth):
    req = client_for(REQ_TOKEN)
    pid = _plan(store, _who(req))
    org = client_for(ORG_KEY, auth=auth)
    someone = Identity(22, "approver@flagpromote.local")
    for call in (lambda: authz.approve_as(org, store, pid, someone),
                 lambda: authz.reject_as(org, store, pid, someone, reason="x"),
                 lambda: authz.check_can_apply(org, store, pid, someone)):
        with pytest.raises(authz.AuthzError, match="organisation API keys"):
            call()


def test_gate_refuses_a_non_identity_caller(store, client_for):
    req = client_for(REQ_TOKEN)
    pid = _plan(store, _who(req))
    with pytest.raises(authz.AuthzError, match="authenticated Flagsmith account"):
        authz.approve_as(client_for(APV_TOKEN), store, pid, "siddhesh")


def test_unknown_plan_is_reported(store, client_for):
    apv = client_for(APV_TOKEN)
    with pytest.raises(authz.AuthzError, match="not found"):
        authz.approve_as(apv, store, "nope", _who(apv))


def test_reject_needs_the_same_permission_as_approve(store, client_for):
    req, viewer, apv = client_for(REQ_TOKEN), client_for(VIEWER_TOKEN), client_for(APV_TOKEN)
    pid = _plan(store, _who(req))
    with pytest.raises(authz.AuthzError, match="required to reject"):
        authz.reject_as(viewer, store, pid, _who(viewer), reason="no")
    assert authz.reject_as(apv, store, pid, _who(apv), reason="no").state == "REJECTED"


def test_reject_by_requester_with_permission_still_hits_separation_of_duties(store, client_for, fake_fs):
    fake_fs.users["requester"].perms[TGT_KEY].append("APPROVE_CHANGE_REQUEST")
    req = client_for(REQ_TOKEN)
    pid = _plan(store, _who(req))
    with pytest.raises(ApprovalError, match="separation of duties"):
        authz.reject_as(req, store, pid, _who(req), reason="no")


def test_requester_without_permission_rejecting_own_plan_gets_the_withdraw_hint(store, client_for):
    """Separation of duties is checked before the permission lookup for reject, as for approve,
    so a requester gets the actionable `fp withdraw` hint rather than a permission error."""
    req = client_for(REQ_TOKEN)
    pid = _plan(store, _who(req))
    with pytest.raises(ApprovalError, match=r"separation of duties.*fp withdraw"):
        authz.reject_as(req, store, pid, _who(req), reason="no")


def test_requester_holding_approve_permission_still_cannot_self_approve(store, client_for, fake_fs):
    fake_fs.users["requester"].perms[TGT_KEY].append("APPROVE_CHANGE_REQUEST")
    req = client_for(REQ_TOKEN)
    pid = _plan(store, _who(req))
    with pytest.raises(authz.AuthzError, match="separation of duties"):
        authz.approve_as(req, store, pid, _who(req))


# -- apply gate --------------------------------------------------------------

def _approved(store, client_for) -> tuple[str, FlagsmithClient, FlagsmithClient]:
    req, apv = client_for(REQ_TOKEN), client_for(APV_TOKEN)
    pid = _plan(store, _who(req))
    authz.approve_as(apv, store, pid, _who(apv))
    return pid, req, apv


def test_apply_needs_update_permission_on_target(store, client_for):
    pid, req, apv = _approved(store, client_for)
    with pytest.raises(authz.AuthzError, match="lacks UPDATE_FEATURE_STATE.*required to apply"):
        authz.check_can_apply(req, store, pid, _who(req))
    authz.check_can_apply(apv, store, pid, _who(apv))


def test_require_approver_applies_restricts_apply_to_the_approving_account(store, client_for):
    pid, _req, apv = _approved(store, client_for)
    adm = client_for(ADMIN_TOKEN)
    with pytest.raises(authz.AuthzError, match=r"FP_APPLY_REQUIRES_APPROVER.*user id 22"):
        authz.check_can_apply(adm, store, pid, _who(adm), require_approver=True)
    authz.check_can_apply(adm, store, pid, _who(adm), require_approver=False)
    authz.check_can_apply(apv, store, pid, _who(apv), require_approver=True)


def test_apply_refuses_an_approval_without_an_account_id(store, client_for):
    pid, _req, apv = _approved(store, client_for)
    store._c.execute("UPDATE approvals SET actor_id=NULL WHERE plan_id=?", (pid,))
    with pytest.raises(authz.AuthzError, match="no approval by a Flagsmith account"):
        authz.check_can_apply(apv, store, pid, _who(apv))


def test_apply_gate_leaves_unapproved_and_finished_plans_to_the_engine(store, client_for, fake_fs):
    req, viewer = client_for(REQ_TOKEN), client_for(VIEWER_TOKEN)
    pid = _plan(store, _who(req))
    fake_fs.calls.clear()
    authz.check_can_apply(viewer, store, pid, _who(viewer))       # PLANNED: engine refuses later
    store.set_state(pid, "APPLIED")
    authz.check_can_apply(viewer, store, pid, _who(viewer))       # idempotent replay
    assert not any(c.startswith("my-permissions") for c in fake_fs.calls)


@pytest.mark.parametrize("state", ["APPLYING", "FAILED"])
def test_resume_states_are_gated_like_apply(store, client_for, state):
    pid, req, _apv = _approved(store, client_for)
    store.set_state(pid, state)
    with pytest.raises(authz.AuthzError, match="lacks UPDATE_FEATURE_STATE"):
        authz.check_can_apply(req, store, pid, _who(req))


def test_delete_plans_skip_the_update_lookup_flagsmith_enforces_it(store, client_for, fake_fs):
    req, apv = client_for(REQ_TOKEN), client_for(APV_TOKEN)
    pid = _plan(store, _who(req), kind="delete")
    approve(store, pid, _who(apv))
    fake_fs.calls.clear()
    authz.check_can_apply(req, store, pid, _who(req))
    assert not any(c.startswith("my-permissions") for c in fake_fs.calls)


def _plan_with_override_item(store: Store, requester: Identity) -> str:
    after = {"environment_default": {"enabled": True, "value": None},
             "segment_overrides": [{"segment": {"id": 7}, "priority": 1, "enabled": True, "value": None}]}
    snap = {"environment_default": {"enabled": False, "value": None}, "segment_overrides": []}
    pid = store.create_plan(source_env_id=SRC_ID, source_env_key=SRC_KEY, target_env_id=TGT_ID,
                            target_env_key=TGT_KEY, plan_hash=H, reason="r", requester=requester)
    store.add_item(pid, 5, "f", "change", before=[], after=after)
    store.save_snapshot(pid, 5, snap)
    store.record_approval(pid, Identity(22, "approver@flagpromote.local"), "APPROVED", bound_hash=H)
    store.set_state(pid, "APPROVED")
    return pid


def test_apply_writing_segment_overrides_needs_manage_segment_overrides(store, client_for, fake_fs):
    req, apv = client_for(REQ_TOKEN), client_for(APV_TOKEN)
    pid = _plan_with_override_item(store, _who(req))
    with pytest.raises(authz.AuthzError, match="lacks MANAGE_SEGMENT_OVERRIDES.*writes segment overrides"):
        authz.check_can_apply(apv, store, pid, _who(apv))
    fake_fs.users["approver"].perms[TGT_KEY].append("MANAGE_SEGMENT_OVERRIDES")
    authz.check_can_apply(apv, store, pid, _who(apv))


def test_removing_target_overrides_also_needs_manage_segment_overrides(store, client_for):
    req, apv = client_for(REQ_TOKEN), client_for(APV_TOKEN)
    pid = store.create_plan(source_env_id=SRC_ID, source_env_key=SRC_KEY, target_env_id=TGT_ID,
                            target_env_key=TGT_KEY, plan_hash=H, reason="r", requester=_who(req))
    store.add_item(pid, 5, "f", "change", before=[], after={"environment_default": {"enabled": True}})
    store.save_snapshot(pid, 5, {"environment_default": {"enabled": False},
                                 "segment_overrides": [{"segment": {"id": 7}, "priority": 1}]})
    store.record_approval(pid, Identity(22, "approver@flagpromote.local"), "APPROVED", bound_hash=H)
    store.set_state(pid, "APPROVED")
    with pytest.raises(authz.AuthzError, match="MANAGE_SEGMENT_OVERRIDES"):
        authz.check_can_apply(apv, store, pid, _who(apv))


def test_environment_admin_satisfies_every_apply_permission(store, client_for):
    req, adm = client_for(REQ_TOKEN), client_for(ADMIN_TOKEN)
    pid = _plan_with_override_item(store, _who(req))
    authz.check_can_apply(adm, store, pid, _who(adm))
