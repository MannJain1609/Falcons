"""Flagsmith-free unit tests closing surviving & untested mutants in pure modules:
  - flagpromote.statemachine (and models.TERMINAL_STATES)
  - flagpromote.hashing
  - flagpromote.diff
  - flagpromote.approval
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest

from flagpromote.approval import ApprovalError, Decision, approve, reject, withdraw
from flagpromote.diff import _override_signature, _override_summary, _value_repr, diff_flag
from flagpromote.hashing import flag_fingerprint, flag_hash, plan_hash
from flagpromote.models import TERMINAL_STATES, AspectChange, FlagConfig, PlanState, SegmentOverride, Value, Variant
from flagpromote.statemachine import IllegalTransition, can, is_terminal, next_state
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

UTC = timezone.utc
APV = ("siddhesh", "mann", "vedang")


# ---------------------------------------------------------------------------
# statemachine.py (+ models.TERMINAL_STATES)
# ---------------------------------------------------------------------------

EXPECTED_TRANSITIONS: dict[tuple[PlanState, str], PlanState] = {
    (PlanState.PLANNED, "approve"): PlanState.APPROVED,
    (PlanState.PLANNED, "reject"): PlanState.REJECTED,
    (PlanState.PLANNED, "withdraw"): PlanState.WITHDRAWN,
    (PlanState.PLANNED, "edit"): PlanState.PLANNED,
    (PlanState.APPROVED, "edit"): PlanState.PLANNED,
    (PlanState.PLANNED, "void"): PlanState.VOIDED,
    (PlanState.APPROVED, "void"): PlanState.VOIDED,
    (PlanState.APPROVED, "start_apply"): PlanState.APPLYING,
    (PlanState.APPLYING, "applied"): PlanState.APPLIED,
    (PlanState.APPLYING, "failed"): PlanState.FAILED,
    (PlanState.APPLIED, "verified"): PlanState.VERIFIED,
    (PlanState.APPLIED, "contradicted"): PlanState.CONTRADICTED,
    (PlanState.APPLIED, "undone"): PlanState.UNDONE,
    (PlanState.FAILED, "undone"): PlanState.UNDONE,
}

ALL_EVENTS = (
    "approve", "reject", "withdraw", "edit", "void",
    "start_apply", "applied", "failed", "verified", "contradicted", "undone",
)


def test_exhaustive_state_transition_matrix():
    for state in PlanState:
        for event in ALL_EVENTS:
            expected = EXPECTED_TRANSITIONS.get((state, event))
            if expected is not None:
                assert can(state, event) is True
                assert next_state(state, event) is expected
            else:
                assert can(state, event) is False
                with pytest.raises(IllegalTransition) as ei:
                    next_state(state, event)
                msg = str(ei.value)
                assert "cannot" in msg and event in msg and state.value in msg


def test_terminal_states_complete_and_immutable():
    expected_terminal = {
        PlanState.REJECTED, PlanState.WITHDRAWN, PlanState.VOIDED,
        PlanState.VERIFIED, PlanState.CONTRADICTED, PlanState.UNDONE,
    }
    assert set(TERMINAL_STATES) == expected_terminal
    for s in PlanState:
        assert is_terminal(s) is (s in expected_terminal)
    for term in expected_terminal:
        for event in ALL_EVENTS:
            assert not can(term, event)
            with pytest.raises(IllegalTransition):
                next_state(term, event)


def test_unknown_event_error_message_and_can():
    assert can(PlanState.PLANNED, "teleport") is False
    with pytest.raises(IllegalTransition) as ei:
        next_state(PlanState.PLANNED, "teleport")
    assert "unknown event" in str(ei.value) and "teleport" in str(ei.value)


# ---------------------------------------------------------------------------
# hashing.py
# ---------------------------------------------------------------------------

def test_flag_fingerprint_exact_structure_and_override_value_sensitivity():
    o1 = SegmentOverride(
        segment_id=7, priority=2, enabled=True,
        value=Value("string", "vip"), variants=(Variant(11, 25.0),),
        segment_name="ignored-name",
    )
    o2 = SegmentOverride(segment_id=3, priority=1, enabled=False, value=None)
    f = FlagConfig(
        feature_id=99, feature_name="checkout", enabled=True,
        value=Value("integer", "42"),
        variants=(Variant(2, 60.0), Variant(1, 40.0)),
        segment_overrides=(o1, o2),
    )
    fp = flag_fingerprint(f)
    assert list(fp.keys()) == ["feature_name", "enabled", "value", "variants", "segment_overrides"]
    assert fp["feature_name"] == "checkout"
    assert fp["enabled"] is True
    assert fp["value"] == ["integer", "42"]
    assert fp["variants"] == [[1, 40.0], [2, 60.0]]
    assert len(fp["segment_overrides"]) == 2
    assert list(fp["segment_overrides"][0].keys()) == [
        "segment_id", "priority", "enabled", "value", "variants"
    ]
    assert fp["segment_overrides"][0]["segment_id"] == 3
    assert fp["segment_overrides"][0]["value"] is None
    assert fp["segment_overrides"][1]["segment_id"] == 7
    assert fp["segment_overrides"][1]["value"] == ["string", "vip"]
    assert fp["segment_overrides"][1]["variants"] == [[11, 25.0]]

    # Override value change MUST change flag_hash (kills _value_key(None) mutation)
    f_changed_ov = FlagConfig(
        feature_id=99, feature_name="checkout", enabled=True,
        value=Value("integer", "42"),
        variants=(Variant(2, 60.0), Variant(1, 40.0)),
        segment_overrides=(
            SegmentOverride(segment_id=7, priority=2, enabled=True, value=Value("string", "other"), variants=(Variant(11, 25.0),)),
            o2,
        ),
    )
    assert flag_hash(f) != flag_hash(f_changed_ov)


def test_variant_weight_6_decimal_precision_not_integer_rounded():
    # Difference of 2e-6 (> 1e-6) must NOT collapse under integer rounding
    a = FlagConfig(1, "mv", True, None, variants=(Variant(10, 33.333333), Variant(11, 66.666667)))
    b = FlagConfig(1, "mv", True, None, variants=(Variant(10, 33.333335), Variant(11, 66.666665)))
    assert flag_fingerprint(a) != flag_fingerprint(b)
    assert flag_hash(a) != flag_hash(b)


def test_digest_matches_canonical_sha256_and_plan_hash_sides():
    s1 = FlagConfig(1, "a", True, Value("string", "s1"))
    t1 = FlagConfig(1, "a", False, Value("string", "t1"))
    s2 = FlagConfig(1, "a", True, Value("string", "s1"))
    t2 = FlagConfig(1, "a", False, Value("string", "t2"))

    expected_fp_blob = json.dumps(flag_fingerprint(s1), sort_keys=True, separators=(",", ":")).encode()
    assert flag_hash(s1) == hashlib.sha256(expected_fp_blob).hexdigest()

    # Swapping source and target changes plan_hash
    assert plan_hash([(s1, t1)]) != plan_hash([(t1, s1)])

    # Canonical sort inside plan_hash matches explicit JSON spec regardless of input order
    items = [(s1, t1), (s2, t2)]
    payload = sorted(
        [{"source": flag_fingerprint(s), "target": flag_fingerprint(t)} for s, t in items],
        key=lambda d: json.dumps(d, sort_keys=True),
    )
    expected_ph = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert plan_hash(items) == expected_ph
    assert plan_hash(list(reversed(items))) == expected_ph


# ---------------------------------------------------------------------------
# diff.py
# ---------------------------------------------------------------------------

def test_diff_override_signature_and_same_vs_modified_override():
    o_base = SegmentOverride(
        segment_id=5, priority=1, enabled=True,
        value=Value("string", "vip"), variants=(Variant(1, 100.0),),
        segment_name="premium",
    )
    o_same = SegmentOverride(
        segment_id=5, priority=1, enabled=True,
        value=Value("string", "vip"), variants=(Variant(1, 100.0),),
        segment_name="premium",
    )
    assert _override_signature(o_base) == (True, ("string", "vip"), ((1, 100.0),), 1)
    assert _override_summary(o_base) == {
        "priority": 1, "enabled": True, "value": "string:'vip'", "variants": {1: 100.0}
    }

    src_same = FlagConfig(7, "feat_x", True, Value("string", "on"), segment_overrides=(o_base,))
    tgt_same = FlagConfig(7, "feat_x", True, Value("string", "on"), segment_overrides=(o_same,))
    d_same = diff_flag(src_same, tgt_same)
    assert d_same.feature_id == 7 and d_same.feature_name == "feat_x"
    assert d_same.is_noop
    seg_eq = next(c for c in d_same.changes if c.aspect == "segment:premium")
    assert seg_eq.kind == "="
    assert seg_eq.before == seg_eq.after == {
        "priority": 1, "enabled": True, "value": "string:'vip'", "variants": {1: 100.0}
    }

    # Overrides with value=None on both sides exercise _override_signature(o.value is None)
    o_none = SegmentOverride(segment_id=8, priority=0, enabled=True, value=None, segment_name="noval")
    assert _override_signature(o_none) == (True, None, (), 0)
    d_none_ov = diff_flag(
        FlagConfig(7, "feat_x", True, None, segment_overrides=(o_none,)),
        FlagConfig(7, "feat_x", True, None, segment_overrides=(o_none,)),
    )
    assert next(c for c in d_none_ov.changes if c.aspect == "segment:noval").kind == "="

    # Mutate each override field independently -> must produce kind="~" with exact before/after
    variants_to_mutate = [
        SegmentOverride(segment_id=5, priority=1, enabled=False, value=Value("string", "vip"), variants=(Variant(1, 100.0),), segment_name="premium"),
        SegmentOverride(segment_id=5, priority=1, enabled=True, value=Value("string", "gold"), variants=(Variant(1, 100.0),), segment_name="premium"),
        SegmentOverride(segment_id=5, priority=3, enabled=True, value=Value("string", "vip"), variants=(Variant(1, 100.0),), segment_name="premium"),
        SegmentOverride(segment_id=5, priority=1, enabled=True, value=Value("string", "vip"), variants=(Variant(1, 50.0),), segment_name="premium"),
    ]
    for mutated in variants_to_mutate:
        d_mod = diff_flag(
            FlagConfig(7, "feat_x", True, Value("string", "on"), segment_overrides=(mutated,)),
            tgt_same,
        )
        assert d_mod.has_changes
        sc = next(c for c in d_mod.changes if c.aspect == "segment:premium")
        assert sc.kind == "~"
        assert sc.before == _override_summary(o_same)
        assert sc.after == _override_summary(mutated)


def test_diff_exact_before_after_note_and_onesided_cases():
    assert _value_repr(None) == "∅"
    assert _value_repr(Value("integer", "7")) == "integer:'7'"

    # One-sided None values must not collide with type mismatch or skip change
    d1 = diff_flag(
        FlagConfig(3, "one_val", True, Value("string", "x")),
        FlagConfig(3, "one_val", True, None),
    )
    assert d1.refused_reason is None
    vc1 = next(c for c in d1.changes if c.aspect == "value")
    assert vc1 == AspectChange("value", "~", "∅", "string:'x'")

    d2 = diff_flag(
        FlagConfig(3, "one_val", True, None),
        FlagConfig(3, "one_val", True, Value("string", "x")),
    )
    vc2 = next(c for c in d2.changes if c.aspect == "value")
    assert vc2 == AspectChange("value", "~", "string:'x'", "∅")

    # Both Value objects with one having inner value=None and different type -> NOT refused
    d_inner_none = diff_flag(
        FlagConfig(3, "inner_none", True, Value("integer", None)),
        FlagConfig(3, "inner_none", True, Value("string", "abc")),
    )
    assert d_inner_none.refused_reason is None
    assert next(c for c in d_inner_none.changes if c.aspect == "value").kind == "~"

    # Both equal value -> exact before/after representations
    d_eq_val = diff_flag(
        FlagConfig(3, "eq_val", True, Value("string", "same")),
        FlagConfig(3, "eq_val", True, Value("string", "same")),
    )
    assert next(c for c in d_eq_val.changes if c.aspect == "value") == AspectChange(
        "value", "=", "string:'same'", "string:'same'"
    )

    # One-sided variants: NOT refused, produces variants change
    d_mv_one = diff_flag(
        FlagConfig(4, "mv1", True, None, variants=(Variant(10, 100.0),)),
        FlagConfig(4, "mv1", True, None, variants=()),
    )
    assert d_mv_one.refused_reason is None
    assert next(c for c in d_mv_one.changes if c.aspect == "variants") == AspectChange(
        "variants", "~", {}, {10: 100.0}
    )

    # Identical variants -> exact before/after
    d_mv_eq = diff_flag(
        FlagConfig(4, "mveq", True, None, variants=(Variant(10, 60.0), Variant(11, 40.0))),
        FlagConfig(4, "mveq", True, None, variants=(Variant(10, 60.0), Variant(11, 40.0))),
    )
    assert next(c for c in d_mv_eq.changes if c.aspect == "variants") == AspectChange(
        "variants", "=", {10: 60.0, 11: 40.0}, {10: 60.0, 11: 40.0}
    )

    # Segment add (+) & prune remove (-) without segment_name (falls back to id)
    o_add = SegmentOverride(segment_id=9, priority=2, enabled=True, value=Value("string", "a"))
    o_rem = SegmentOverride(segment_id=12, priority=1, enabled=False, value=None)
    d_seg = diff_flag(
        FlagConfig(5, "segs", True, None, segment_overrides=(o_add,)),
        FlagConfig(5, "segs", True, None, segment_overrides=(o_rem,)),
        prune=True,
    )
    add_c = next(c for c in d_seg.changes if c.aspect == "segment:9")
    rem_c = next(c for c in d_seg.changes if c.aspect == "segment:12")
    assert add_c.kind == "+" and add_c.before is None and add_c.after == _override_summary(o_add)
    assert rem_c.kind == "-" and rem_c.after is None and rem_c.before == _override_summary(o_rem)
    assert rem_c.note == "removed by --prune"

    # Refused messages contain exact env details
    d_tmiss = diff_flag(
        FlagConfig(6, "tm", True, Value("integer", "5")),
        FlagConfig(6, "tm", True, Value("string", "5")),
    )
    assert d_tmiss.refused_reason == "value type mismatch (source=integer, target=string); promotion blocked"
    d_mvmiss = diff_flag(
        FlagConfig(6, "mvm", True, None, variants=(Variant(1, 50.0),)),
        FlagConfig(6, "mvm", True, None, variants=(Variant(2, 50.0),)),
    )
    assert d_mvmiss.refused_reason == (
        "multivariate option sets differ between environments (source=[1], target=[2]); promotion blocked"
    )


# ---------------------------------------------------------------------------
# approval.py (Flagsmith-free, kills all 230 'no tests' mutants)
# ---------------------------------------------------------------------------

def _mk_store(tmp_path, start=datetime(2026, 11, 27, 12, 0, tzinfo=UTC)):
    clock = {"now": start}
    s = Store(str(tmp_path / "approval.db"), clock=lambda: clock["now"])
    return s, clock


def _new_plan(s: Store, *, requester=acct("mann"), ttl_hours: int = 24, plan_hash: str = "abc123") -> str:
    return s.create_plan(
        source_env_id=1, source_env_key="src_k",
        target_env_id=2, target_env_key="tgt_k",
        plan_hash=plan_hash, reason="ship it", requester=requester, ttl_hours=ttl_hours,
    )


def test_approval_missing_plan_raises(tmp_path):
    s, _ = _mk_store(tmp_path)
    try:
        for fn in (
            lambda: approve(s, "missing", acct("siddhesh")),
            lambda: reject(s, "missing", acct("siddhesh"), reason="nope"),
            lambda: withdraw(s, "missing", acct("mann")),
        ):
            with pytest.raises(ApprovalError, match="not found"):
                fn()
    finally:
        s.close()


def test_approve_happy_idempotent_and_guards(tmp_path):
    s, clock = _mk_store(tmp_path)
    mann, sid, ved = acct("mann"), acct("siddhesh"), acct("vedang")
    try:
        pid = _new_plan(s, requester=mann, ttl_hours=10, plan_hash="hash-xyz")

        # Exact TTL boundary (clock == expires_at) is NOT expired (store uses >)
        clock["now"] += timedelta(hours=10)
        assert not s.is_expired(pid)

        # Past TTL -> refused
        clock["now"] += timedelta(seconds=1)
        with pytest.raises(ApprovalError) as ei_exp:
            approve(s, pid, sid)
        assert str(ei_exp.value) == f"plan {pid} has expired; run `fp plan` again to refresh the hash"

        # Reset clock back inside TTL
        clock["now"] -= timedelta(hours=5)

        # Requester self-approval -> refused (by account id)
        with pytest.raises(ApprovalError) as ei_req:
            approve(s, pid, mann)
        assert str(ei_req.value) == (
            f"separation of duties: the requester cannot approve their own plan {pid} "
            f"(same Flagsmith account, user id {mann.user_id}); another account with approve "
            f"permission on the target environment must run `fp approve {pid}`"
        )

        # Editor -> refused
        s.add_editor(pid, ved)
        with pytest.raises(ApprovalError) as ei_ed:
            approve(s, pid, ved)
        assert str(ei_ed.value) == (
            f"separation of duties: an editor of plan {pid} cannot approve it "
            f"(Flagsmith user id {ved.user_id}); another account with approve permission must run "
            f"`fp approve {pid}`"
        )

        # Happy path approve
        d1 = approve(s, pid, sid, reason="LGTM")
        assert d1 == Decision(plan_id=pid, state="APPROVED", actor=sid.principal, bound_hash="hash-xyz",
                              actor_id=sid.user_id)
        p = s.get_plan(pid)
        assert p["state"] == "APPROVED" and p["approved_hash"] == "hash-xyz"
        apvs = s.approvals(pid)
        assert len(apvs) == 1
        assert apvs[0]["actor"] == sid.principal and apvs[0]["actor_id"] == sid.user_id
        assert apvs[0]["decision"] == "APPROVED"
        assert apvs[0]["reason"] == "LGTM" and apvs[0]["bound_hash"] == "hash-xyz"
        assert s.journal(pid)[-1]["status"] == "APPROVED"
        assert s.journal(pid)[-1]["detail"] == f"approved by {sid.principal} (user {sid.user_id})"

        # Idempotent second approve even by another account returns prior actor & writes no duplicate row
        d2 = approve(s, pid, ved)
        assert d2 == Decision(plan_id=pid, state="APPROVED", actor=sid.principal, bound_hash="hash-xyz",
                              actor_id=sid.user_id)
        assert len(s.approvals(pid)) == 1

        # Edge fallback: APPROVED state with no prior approvals row falls back to caller actor
        pid_no_apv = _new_plan(s, requester=mann, plan_hash="hash-fallback")
        s.set_state(pid_no_apv, "APPROVED")
        d_fb = approve(s, pid_no_apv, ved)
        assert d_fb == Decision(plan_id=pid_no_apv, state="APPROVED", actor=ved.principal, bound_hash=None)

        # Cannot approve a terminal/non-PLANNED plan
        for bad_state in ("REJECTED", "WITHDRAWN", "VOIDED", "APPLIED", "VERIFIED", "CONTRADICTED", "UNDONE"):
            pid2 = _new_plan(s)
            s.set_state(pid2, bad_state)
            with pytest.raises(ApprovalError) as ei_imm:
                approve(s, pid2, sid)
            assert str(ei_imm.value) == (
                f"cannot approve plan {pid2} in state {bad_state} "
                f"(decided plans are immutable); inspect with `fp status {pid2}`"
            )
    finally:
        s.close()


def test_reject_happy_and_all_guards(tmp_path):
    s, _ = _mk_store(tmp_path)
    mann, sid, ved = acct("mann"), acct("siddhesh"), acct("vedang")
    try:
        pid = _new_plan(s, requester=mann, plan_hash="hash-rej")

        # Missing or whitespace reason -> refused
        for bad_reason in (None, "", "   \t\n  "):
            with pytest.raises(ApprovalError) as ei_r:
                reject(s, pid, sid, reason=bad_reason)
            assert str(ei_r.value) == (
                f"rejection of plan {pid} requires a reason (flow 7); "
                f"run `fp reject {pid} --reason \"...\"`"
            )

        # Requester & editor -> refused pointing to withdraw
        with pytest.raises(ApprovalError) as ei_sr:
            reject(s, pid, mann, reason="bad")
        assert str(ei_sr.value) == (
            f"separation of duties: the requester cannot reject their own plan {pid} "
            f"(same Flagsmith account, user id {mann.user_id}); another account with approve "
            f"permission on the target environment must run `fp reject {pid} --reason \"...\"`; "
            f"to cancel your own plan run `fp withdraw {pid}`"
        )
        s.add_editor(pid, ved)
        with pytest.raises(ApprovalError) as ei_er:
            reject(s, pid, ved, reason="bad")
        assert str(ei_er.value) == (
            f"separation of duties: an editor of plan {pid} cannot reject it "
            f"(Flagsmith user id {ved.user_id}); another account with approve permission must run "
            f"`fp reject {pid} --reason \"...\"`; to cancel your own plan run `fp withdraw {pid}`"
        )

        # Happy path reject
        d = reject(s, pid, sid, reason="risky rollout")
        assert d == Decision(plan_id=pid, state="REJECTED", actor=sid.principal, actor_id=sid.user_id)
        assert s.get_plan(pid)["state"] == "REJECTED"
        apvs = s.approvals(pid)
        assert len(apvs) == 1 and apvs[0]["decision"] == "REJECTED"
        assert apvs[0]["reason"] == "risky rollout" and apvs[0]["bound_hash"] == "hash-rej"
        j = s.journal(pid)[-1]
        assert j["status"] == "REJECTED"
        assert j["detail"] == f"rejected by {sid.principal} (user {sid.user_id}): risky rollout"

        # Rejecting non-PLANNED plan -> refused
        with pytest.raises(ApprovalError, match="cannot reject"):
            reject(s, pid, sid, reason="again")
    finally:
        s.close()


def test_withdraw_happy_editor_and_guards(tmp_path):
    s, _ = _mk_store(tmp_path)
    mann, sid, ved = acct("mann"), acct("siddhesh"), acct("vedang")
    try:
        pid = _new_plan(s, requester=mann)
        # Stranger -> refused
        with pytest.raises(ApprovalError) as ei_ws:
            withdraw(s, pid, sid)
        assert str(ei_ws.value) == (
            f"only the requester or an editor may withdraw plan {pid} "
            f"(requester {mann.principal!r}, Flagsmith user id {mann.user_id}); "
            f"you are user id {sid.user_id}; only that account can run `fp withdraw {pid}` "
            f"(reviewers use `fp reject {pid} --reason \"...\"`)"
        )
        # Requester -> ok
        d = withdraw(s, pid, mann, reason="rethink")
        assert d == Decision(plan_id=pid, state="WITHDRAWN", actor=mann.principal, actor_id=mann.user_id)
        assert s.get_plan(pid)["state"] == "WITHDRAWN"
        j = s.journal(pid)[-1]
        assert j["status"] == "WITHDRAWN"
        assert j["detail"] == f"withdrawn by {mann.principal} (user {mann.user_id}): rethink"

        # Non-PLANNED -> refused
        with pytest.raises(ApprovalError, match="cannot withdraw"):
            withdraw(s, pid, mann)

        # Editor can withdraw with reason=None (clean empty suffix)
        pid2 = _new_plan(s, requester=mann)
        s.add_editor(pid2, ved)
        d2 = withdraw(s, pid2, ved)
        assert d2 == Decision(plan_id=pid2, state="WITHDRAWN", actor=ved.principal, actor_id=ved.user_id)
        assert s.journal(pid2)[-1]["detail"] == f"withdrawn by {ved.principal} (user {ved.user_id}): "
    finally:
        s.close()
