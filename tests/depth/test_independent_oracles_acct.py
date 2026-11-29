"""Independent-state oracle tests (raw HTTP REST + SDK endpoints, zero FlagsmithClient reads)
covering every flow flagged in T1 as own-output, smoke, or self-confirming.
"""
from __future__ import annotations

import json
import time

from typer.testing import CliRunner

from flagpromote import apply as apply_mod
from flagpromote import cli
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import approve, reject, withdraw
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
import pytest
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
runner = CliRunner()


def test_oracle_flow01_and_37_promote_verify_undo_and_idempotent_replay(world, store, raw_oracle):
    seg_id = world.segment(
        "prem_oracle",
        rules=[{"type": "ALL", "rules": [], "conditions": [
            {"operator": "EQUAL", "property": "tier", "value": "gold"},
        ]}],
    )
    f = world.seed(
        "oracle_f1",
        source={"enabled": True, "value": "new-v2", "overrides": [
            {"segment": {"id": seg_id}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "vip-v2"}},
        ]},
        target={"enabled": False, "value": "old-v1"},
    )

    plan = build_plan(
        world.client, store, source=world.source, target=world.target,
        requester=acct("mann"), reason="flow1 oracle", feature_names=[f.name],
    )
    assert plan.plan_id is not None
    approve(store, plan.plan_id, acct("siddhesh"))
    res = apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.APPLIED.value

    # Raw REST + SDK oracle (default + segment evaluation via transient identity)
    raw_oracle.assert_target_state(
        f.id, f.name, enabled=True, value="new-v2",
        expected_segments={seg_id: (True, "vip-v2")},
    )
    ident_default = raw_oracle.eval_transient(world.target.key, traits=[], identifier="oracle-def-1")
    assert ident_default[f.name]["enabled"] is True and ident_default[f.name]["feature_state_value"] == "new-v2"
    ident_seg = raw_oracle.eval_transient(
        world.target.key,
        traits=[{"trait_key": "tier", "trait_value": "gold"}],
        identifier="oracle-seg-1",
    )
    assert ident_seg[f.name]["enabled"] is True and ident_seg[f.name]["feature_state_value"] == "vip-v2"

    # Flow 37: idempotent replay after apply writes nothing / preserves state
    again = apply_mod.apply_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert again.idempotent is True
    raw_oracle.assert_target_state(
        f.id, f.name, enabled=True, value="new-v2",
        expected_segments={seg_id: (True, "vip-v2")},
    )

    vr = verify_mod.verify_plan(world.client, store, plan.plan_id)
    assert vr.ok and store.get_plan(plan.plan_id)["state"] == PlanState.VERIFIED.value

    # Flow 16 / 36: undo restores exact pre-apply state (default & removes added override)
    uplan = undo_mod.build_undo_plan(world.client, store, plan.plan_id, requester=acct("mann"), reason="revert")
    approve(store, uplan.plan_id, acct("vedang"))
    ures = apply_mod.apply_plan(world.client, store, uplan.plan_id, actor=acct("vedang"))
    assert ures.state == PlanState.APPLIED.value
    raw_oracle.assert_target_state(
        f.id, f.name, enabled=False, value="old-v1",
        absent_segments={seg_id},
    )


def test_oracle_flow02_and_10_tag_batch_and_kill_switch_include(world, store, raw_oracle):
    rel = world.tag("rel-oracle")
    ks = world.tag("kill-switch")
    a = world.seed("tb_a", source={"enabled": True, "value": "A2"}, target={"enabled": False, "value": "A1"}, tags=[rel])
    b = world.seed("tb_b", source={"enabled": True, "value": "B2"}, target={"enabled": False, "value": "B1"}, tags=[rel])
    noop = world.seed("tb_noop", source={"enabled": True, "value": "N"}, target={"enabled": True, "value": "N"}, tags=[rel])
    killed = world.seed("tb_ks", source={"enabled": True, "value": "K2"}, target={"enabled": False, "value": "K1"}, tags=[rel, ks])

    p = build_plan(world.client, store, source=world.source, target=world.target, requester=acct("mann"), reason="batch", tag="rel-oracle")
    approve(store, p.plan_id, acct("siddhesh"))
    res = apply_mod.apply_plan(world.client, store, p.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.APPLIED.value

    raw_oracle.assert_target_state(a.id, a.name, enabled=True, value="A2")
    raw_oracle.assert_target_state(b.id, b.name, enabled=True, value="B2")
    raw_oracle.assert_target_state(noop.id, noop.name, enabled=True, value="N")
    # Refused kill-switch flag MUST remain untouched on target
    raw_oracle.assert_target_state(killed.id, killed.name, enabled=False, value="K1")

    # Flow 10: --include brings kill-switch flag into plan and promotes it
    p2 = build_plan(
        world.client, store, source=world.source, target=world.target,
        requester=acct("mann"), reason="override ks", feature_names=[killed.name], include=(killed.name,),
    )
    approve(store, p2.plan_id, acct("siddhesh"))
    res2 = apply_mod.apply_plan(world.client, store, p2.plan_id, actor=acct("siddhesh"))
    assert res2.state == PlanState.APPLIED.value
    raw_oracle.assert_target_state(killed.id, killed.name, enabled=True, value="K2")


def test_oracle_flow04_mv_weights_applied_and_mismatch_untouched(world, store, raw_oracle, monkeypatch):
    mv = world.seed(
        "mv_oracle",
        mv_options=[
            {"type": "unicode", "string_value": "A", "default_percentage_allocation": 60},
            {"type": "unicode", "string_value": "B", "default_percentage_allocation": 40},
        ],
    )
    src_raw = raw_oracle.get_future(world.source.key, mv.id)
    variants = src_raw["environment_default"]["variants"]
    assert len(variants) == 2
    v0, v1 = int(variants[0]["id"]), int(variants[1]["id"])
    world.client.patch_flag(
        world.source.key, mv.id,
        {"environment_default": {"enabled": True, "value": None, "variants": [
            {"id": v0, "weight": 85.0}, {"id": v1, "weight": 15.0},
        ]}},
    )
    p = build_plan(world.client, store, source=world.source, target=world.target,
                   requester=acct("mann"), reason="mv apply", feature_names=[mv.name])
    approve(store, p.plan_id, acct("siddhesh"))
    res = apply_mod.apply_plan(world.client, store, p.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.APPLIED.value
    raw_oracle.assert_target_state(
        mv.id, mv.name, enabled=True, value=None,
        expected_variants={v0: 85.0, v1: 15.0}, check_sdk_default=False,
    )

    # Mismatch blocked -> target weights remain unchanged
    mv_bad = world.seed(
        "mv_bad_oracle",
        mv_options=[
            {"type": "unicode", "string_value": "X", "default_percentage_allocation": 50},
            {"type": "unicode", "string_value": "Y", "default_percentage_allocation": 50},
        ],
    )
    bad_before = raw_oracle.get_future(world.target.key, mv_bad.id)
    world.mismatch_mv_options(monkeypatch)
    p_bad = build_plan(world.client, store, source=world.source, target=world.target,
                       requester=acct("mann"), reason="blocked", feature_names=[mv_bad.name], persist=False)
    assert p_bad.refusals and not p_bad.diffs
    assert raw_oracle.get_future(world.target.key, mv_bad.id) == bad_before


def test_oracle_flow07_08_11_23_25_refused_voided_and_unrelated_edit(world, store, raw_oracle):
    # Flow 7 (reject & withdraw) leave target untouched
    f7 = world.seed("rej_oracle", source={"enabled": True, "value": "s"}, target={"enabled": False, "value": "t"})
    p_rej = build_plan(world.client, store, source=world.source, target=world.target, requester=acct("mann"), reason="r", feature_names=[f7.name])
    reject(store, p_rej.plan_id, acct("siddhesh"), reason="nope")
    raw_oracle.assert_target_state(f7.id, f7.name, enabled=False, value="t")

    p_wd = build_plan(world.client, store, source=world.source, target=world.target, requester=acct("mann"), reason="w", feature_names=[f7.name])
    withdraw(store, p_wd.plan_id, acct("mann"))
    raw_oracle.assert_target_state(f7.id, f7.name, enabled=False, value="t")

    # Flow 8 target drift -> VOIDED, drifted target value preserved
    approve(store, build_plan(world.client, store, source=world.source, target=world.target, requester=acct("mann"), reason="d", feature_names=[f7.name]).plan_id, acct("siddhesh"))
    # Grab active approved plan id
    pid_td = store.ledger(target_env_id=world.target.id)[0]["id"]
    world.set(world.target.key, f7.id, enabled=True, value="HOTFIX-DRIFT")
    r_td = apply_mod.apply_plan(world.client, store, pid_td, actor=acct("siddhesh"))
    assert r_td.state == PlanState.VOIDED.value
    raw_oracle.assert_target_state(f7.id, f7.name, enabled=True, value="HOTFIX-DRIFT")

    # Flow 8 source drift -> VOIDED, target untouched
    f_sd = world.seed("sd_oracle", source={"enabled": True, "value": "s1"}, target={"enabled": False, "value": "t1"})
    p_sd = build_plan(world.client, store, source=world.source, target=world.target, requester=acct("mann"), reason="sd", feature_names=[f_sd.name])
    approve(store, p_sd.plan_id, acct("siddhesh"))
    world.set(world.source.key, f_sd.id, enabled=True, value="s2")
    r_sd = apply_mod.apply_plan(world.client, store, p_sd.plan_id, actor=acct("siddhesh"))
    assert r_sd.state == PlanState.VOIDED.value
    raw_oracle.assert_target_state(f_sd.id, f_sd.name, enabled=False, value="t1")

    # Flow 11 running experiment -> target untouched
    exp = world.tag("running-experiment")
    f_exp = world.seed("exp_oracle", source={"enabled": True, "value": "s"}, target={"enabled": False, "value": "keep-exp"}, tags=[exp])
    p_exp = build_plan(world.client, store, source=world.source, target=world.target, requester=acct("mann"), reason="exp", feature_names=[f_exp.name])
    assert p_exp.plan_id is None and p_exp.refusals
    raw_oracle.assert_target_state(f_exp.id, f_exp.name, enabled=False, value="keep-exp")

    # Flow 23 unrelated edit on B does not block A, and B's edit stays intact in Flagsmith
    f_a = world.seed("relA", source={"enabled": True, "value": "newA"}, target={"enabled": False, "value": "oldA"})
    f_b = world.seed("relB", target={"enabled": False, "value": "oldB"})
    p_a = build_plan(world.client, store, source=world.source, target=world.target, requester=acct("mann"), reason="a", feature_names=[f_a.name])
    approve(store, p_a.plan_id, acct("siddhesh"))
    world.set(world.target.key, f_b.id, enabled=True, value="edited-B")
    r_a = apply_mod.apply_plan(world.client, store, p_a.plan_id, actor=acct("siddhesh"))
    assert r_a.state == PlanState.APPLIED.value
    raw_oracle.assert_target_state(f_a.id, f_a.name, enabled=True, value="newA")
    raw_oracle.assert_target_state(f_b.id, f_b.name, enabled=True, value="edited-B")

    # Flow 25 becomes no-op after approval -> still verifies and target stays desired
    f25 = world.seed("noop25", source={"enabled": True, "value": "fin"}, target={"enabled": False, "value": "init"})
    p25 = build_plan(world.client, store, source=world.source, target=world.target, requester=acct("mann"), reason="25", feature_names=[f25.name])
    approve(store, p25.plan_id, acct("siddhesh"))
    world.set(world.target.key, f25.id, enabled=True, value="fin")
    r25 = apply_mod.apply_plan(world.client, store, p25.plan_id, actor=acct("siddhesh"))
    assert r25.state == PlanState.APPLIED.value and f25.name in r25.noop
    vr25 = verify_mod.verify_plan(world.client, store, p25.plan_id)
    assert vr25.ok
    raw_oracle.assert_target_state(f25.id, f25.name, enabled=True, value="fin")


def test_oracle_flow12_and_15_pipeline_and_target_only_overrides_on_apply(world, store, raw_oracle):
    # Flow 12: source has pipeline: override (must NOT be copied), target has pipeline: override (must survive),
    # and target also has a non-pipeline override (flow 15: must survive without --prune).
    pipe_src = world.segment(f"pipeline:src-{world.uid}", raw=True)
    pipe_tgt = world.segment(f"pipeline:tgt-{world.uid}", raw=True)
    kept_tgt = world.segment("kept_tgt")

    f = world.seed("pipe12", target={"enabled": False, "value": "base", "overrides": [
        {"segment": {"id": pipe_tgt}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "tgt-pipe"}},
        {"segment": {"id": kept_tgt}, "priority": 2, "enabled": True, "value": {"type": "string", "value": "tgt-kept"}},
    ]})
    world.set(world.source.key, f.id, enabled=True, value="promoted", overrides=[
        {"segment": {"id": pipe_src}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "src-pipe"}},
    ])

    p = build_plan(world.client, store, source=world.source, target=world.target,
                   requester=acct("mann"), reason="pipe+upsert", feature_names=[f.name])
    approve(store, p.plan_id, acct("siddhesh"))
    res = apply_mod.apply_plan(world.client, store, p.plan_id, actor=acct("siddhesh"))
    assert res.state == PlanState.APPLIED.value

    raw_oracle.assert_target_state(
        f.id, f.name, enabled=True, value="promoted",
        expected_segments={pipe_tgt: (True, "tgt-pipe"), kept_tgt: (True, "tgt-kept")},
        absent_segments={pipe_src},
    )


def test_oracle_flow17_18_24_32_35_failure_abort_resume_and_race(world, store, raw_oracle, monkeypatch):
    # Flows 18 + 17: mid-batch failure leaves 1st applied, 2nd untouched; partial undo restores only 1st
    f1 = world.seed("mb1", source={"enabled": True, "value": "new1"}, target={"enabled": False, "value": "old1"})
    f2 = world.seed("mb2", source={"enabled": True, "value": "new2"}, target={"enabled": False, "value": "old2"})
    p = build_plan(world.client, store, source=world.source, target=world.target,
                   requester=acct("mann"), reason="midbatch", feature_names=[f1.name, f2.name])
    approve(store, p.plan_id, acct("siddhesh"))

    real_patch = world.client.patch_flag
    calls = {"n": 0}

    def fail_on_second(env_key, fid, body, **kw):
        calls["n"] += 1
        if calls["n"] == 2:
            from flagpromote.client import FlagsmithError
            raise FlagsmithError(500, "boom", "PATCH", "/x")
        return real_patch(env_key, fid, body, **kw)

    monkeypatch.setattr(world.client, "patch_flag", fail_on_second)
    r_fail = apply_mod.apply_plan(world.client, store, p.plan_id, actor=acct("siddhesh"))
    assert r_fail.state == PlanState.FAILED.value and r_fail.applied == [f1.name] and r_fail.failed == f2.name
    monkeypatch.undo()

    raw_oracle.assert_target_state(f1.id, f1.name, enabled=True, value="new1")
    raw_oracle.assert_target_state(f2.id, f2.name, enabled=False, value="old2")

    # Partial undo restores f1 without touching f2
    u = undo_mod.build_undo_plan(world.client, store, p.plan_id, requester=acct("mann"), reason="undo partial")
    approve(store, u.plan_id, acct("vedang"))
    r_u = apply_mod.apply_plan(world.client, store, u.plan_id, actor=acct("vedang"))
    assert r_u.state == PlanState.APPLIED.value
    raw_oracle.assert_target_state(f1.id, f1.name, enabled=False, value="old1")
    raw_oracle.assert_target_state(f2.id, f2.name, enabled=False, value="old2")

    # Flow 32: cooperative abort mid-batch leaves 2nd flag untouched
    a1 = world.seed("ab1", source={"enabled": True, "value": "n1"}, target={"enabled": False, "value": "o1"})
    a2 = world.seed("ab2", source={"enabled": True, "value": "n2"}, target={"enabled": False, "value": "o2"})
    pa = build_plan(world.client, store, source=world.source, target=world.target,
                    requester=acct("mann"), reason="abort", feature_names=[a1.name, a2.name])
    approve(store, pa.plan_id, acct("siddhesh"))
    store.request_abort(pa.plan_id, requested_by=acct("vedang"))
    ra = apply_mod.apply_plan(world.client, store, pa.plan_id, actor=acct("siddhesh"))
    assert ra.state == PlanState.FAILED.value and ra.applied == [a1.name]
    raw_oracle.assert_target_state(a1.id, a1.name, enabled=True, value="n1")
    raw_oracle.assert_target_state(a2.id, a2.name, enabled=False, value="o2")

    # Flow 24: resume finishes a2 and brings both flags to desired state
    rr = apply_mod.resume_plan(world.client, store, pa.plan_id, actor=acct("siddhesh"))
    assert rr.state == PlanState.APPLIED.value
    raw_oracle.assert_target_state(a1.id, a1.name, enabled=True, value="n1")
    raw_oracle.assert_target_state(a2.id, a2.name, enabled=True, value="n2")

    # Flow 35: write-window drift halts and preserves live "RACED" value in Flagsmith
    f35 = world.seed("race35_o", source={"enabled": True, "value": "new35"}, target={"enabled": False, "value": "old35"})
    p35 = build_plan(world.client, store, source=world.source, target=world.target,
                     requester=acct("mann"), reason="race", feature_names=[f35.name])
    approve(store, p35.plan_id, acct("siddhesh"))
    real_raw = world.client.get_flag_raw
    reads = {"n": 0}

    def write_race(env_key, fid, **kw):
        if env_key == world.target.key and fid == f35.id:
            reads["n"] += 1
            if reads["n"] == 2:
                # Actually mutate live Flagsmith right inside the per-flag pre-write window!
                world.set(world.target.key, f35.id, enabled=True, value="RACED-LIVE")
        return real_raw(env_key, fid, **kw)

    monkeypatch.setattr(world.client, "get_flag_raw", write_race)
    r35 = apply_mod.apply_plan(world.client, store, p35.plan_id, actor=acct("siddhesh"))
    assert r35.state == PlanState.FAILED.value
    monkeypatch.undo()
    raw_oracle.assert_target_state(f35.id, f35.name, enabled=True, value="RACED-LIVE")


def test_oracle_flow22_30_prune_plan_approve_apply_removes_target_only_override(cli_env, raw_oracle):
    """Flows 22 & 30 end-to-end: --prune plan -> approve -> apply MUST actually delete
    the target-only override from live Flagsmith (while keeping pipeline: overrides),
    verify cleanly, and undo must restore the pruned override."""
    world, rt = cli_env
    sid = world.segment("prune_oracle_seg")
    pipe_tgt = world.segment(f"pipeline:keep_on_prune-{world.uid}", raw=True)
    f = world.seed("prunable_o", source={"enabled": True, "value": "new"})
    world.set(
        world.target.key, f.id, enabled=False, value="old",
        overrides=[
            {"segment": {"id": sid}, "priority": 1, "enabled": True, "value": {"type": "string", "value": "vip"}},
            {"segment": {"id": pipe_tgt}, "priority": 2, "enabled": True, "value": {"type": "string", "value": "pipe-kept"}},
        ],
    )
    r_plan = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "prune-it", "-f", f.name, "--prune", "--json"], input="prune 1\n")
    assert r_plan.exit_code == 2, r_plan.stdout + r_plan.stderr
    plan_id = rt.store.ledger(target_env_id=world.target.id)[0]["id"]
    r_app = acct_invoke(runner, cli.app, ["approve", plan_id, "--as", "siddhesh"])
    assert r_app.exit_code == 0, r_app.stdout + r_app.stderr
    r_apply = acct_invoke(runner, cli.app, ["apply", plan_id, "--as", "siddhesh"])
    assert r_apply.exit_code == 0, r_apply.stdout + r_apply.stderr

    raw_oracle.assert_target_state(
        f.id, f.name, enabled=True, value="new",
        expected_segments={pipe_tgt: (True, "pipe-kept")},
        absent_segments={sid},
    )

    r_ver = acct_invoke(runner, cli.app, ["verify", plan_id])
    assert r_ver.exit_code == 0, r_ver.stdout + r_ver.stderr
    assert rt.store.get_plan(plan_id)["state"] == PlanState.VERIFIED.value

    # Undo restores the pruned override cleanly
    uplan = undo_mod.build_undo_plan(world.client, rt.store, plan_id, requester=acct("mann"), reason="restore pruned")
    approve(rt.store, uplan.plan_id, acct("vedang"))
    ures = apply_mod.apply_plan(world.client, rt.store, uplan.plan_id, actor=acct("vedang"))
    assert ures.state == PlanState.APPLIED.value
    raw_oracle.assert_target_state(
        f.id, f.name, enabled=False, value="old",
        expected_segments={sid: (True, "vip"), pipe_tgt: (True, "pipe-kept")},
    )


def test_oracle_flow38_cli_exit_codes_and_json_oracle(cli_env, raw_oracle):
    world, rt = cli_env
    same = world.seed("cli_same", source={"enabled": True, "value": "s"}, target={"enabled": True, "value": "s"})
    diff_f = world.seed("cli_diff", source={"enabled": True, "value": "new"}, target={"enabled": False, "value": "old"})

    r0 = acct_invoke(runner, cli.app, ["diff", "-f", same.name, "--json"])
    assert r0.exit_code == 0
    assert json.loads(r0.stdout)["summary"]["changing"] == 0

    r2 = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "38", "-f", diff_f.name, "--json"])
    assert r2.exit_code == 2
    payload = json.loads(r2.stdout)
    pid = payload["plan_id"]
    assert payload["summary"]["changing"] == 1 and pid is not None
    # Before approve/apply, target Flagsmith is unchanged
    raw_oracle.assert_target_state(diff_f.id, diff_f.name, enabled=False, value="old")

    r1 = acct_invoke(runner, cli.app, ["plan", "-r", "mann", "--reason", "38", "-f", world.ns("missing")])
    assert r1.exit_code == 1
