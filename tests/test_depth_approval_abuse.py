"""T3(b): approval-boundary abuse, Flagsmith-free (fake_flagsmith world model).

  * `--as` identity variants (case / whitespace / Unicode look-alikes) at the CLI;
  * tampering with a stored, approved plan row must be caught by the hash binding
    before anything is written;
  * no sequence of MCP tool calls can move a plan to APPROVED.
"""
import json

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from typer.testing import CliRunner

from fake_flagsmith import SRC_KEY, TGT_KEY, FakeFlagsmith, body
from flagpromote import apply as apply_mod
from flagpromote import cli, server
from flagpromote import undo as undo_mod
from flagpromote.approval import approve
from flagpromote.planner import EnvRef, build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")
SRC, TGT = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)


@pytest.fixture
def world(tmp_path):
    fs = FakeFlagsmith()
    a = fs.add_feature("a", source=body(True, "A"), target=body(False, "a"))
    b = fs.add_feature("b", source=body(True, "B"), target=body(False, "b"))
    db = str(tmp_path / "abuse.db")
    st_ = Store(db)
    yield fs, st_, db, a, b
    st_.close()


# ------------------------------------------------------------ --as variants
@pytest.mark.parametrize("who", ["Siddhesh", "SIDDHESH", " siddhesh", "siddhesh ", "siddhesh\n",
                                 "\u0455iddhesh",          # Cyrillic dze look-alike
                                 "sidd\u200bhesh",          # zero-width space
                                 "siddhesh\x00", "ｓｉｄｄｈｅｓｈ"])  # fullwidth
def test_cli_approve_identity_variants_fail_closed(world, monkeypatch, who):
    fs, st_, db, a, b = world
    p = build_plan(fs, st_, source=SRC, target=TGT, requester="mann", reason="r", feature_names=["a"])
    fs.patch_open_runtime(monkeypatch, cli, db)
    r = CliRunner().invoke(cli.app, ["approve", p.plan_id, "--as", who])
    assert r.exit_code == 1 and "allowlist" in r.output
    assert st_.get_plan(p.plan_id)["state"] == "PLANNED" and st_.approvals(p.plan_id) == []


@pytest.mark.xfail(strict=True, reason=(
    "OPEN QUESTION for the lead (approval semantics): requester is a caller-supplied string "
    "compared verbatim, so a plan requested as 'MANN' / ' mann' can be approved by 'mann'. "
    "Normalising identities is an approval-semantics change beyond FLOWS.md - not fixed."))
@pytest.mark.parametrize("requester", ["MANN", " mann", "Mann"])
def test_requester_case_variant_cannot_self_approve(world, requester):
    fs, st_, db, a, b = world
    p = build_plan(fs, st_, source=SRC, target=TGT, requester=requester, reason="r", feature_names=["a"])
    with pytest.raises(Exception):
        approve(st_, p.plan_id, "mann", approvers=APV)


# ------------------------------------------------------------ row tampering
def _approved(fs, st_, names=("a",)):
    p = build_plan(fs, st_, source=SRC, target=TGT, requester="mann", reason="r", feature_names=list(names))
    approve(st_, p.plan_id, "siddhesh", approvers=APV)
    return p.plan_id


def _assert_refused_and_nothing_written(fs, st_, pid):
    before = len(fs.writes)
    try:
        res = apply_mod.apply_plan(fs, st_, pid, actor="siddhesh")
        state = res.state
    except apply_mod.ApplyError:
        state = st_.get_plan(pid)["state"]
    assert len(fs.writes) == before, f"tampered plan wrote {fs.writes[before:]}"
    assert state != "APPLIED"


def test_tampered_after_json_is_refused(world):
    fs, st_, db, a, b = world
    pid = _approved(fs, st_)
    evil = json.dumps(body(True, "EVIL"))
    st_._c.execute("UPDATE plan_items SET after_json=? WHERE plan_id=?", (evil, pid)); st_._c.commit()
    _assert_refused_and_nothing_written(fs, st_, pid)


def test_item_smuggled_into_approved_plan_is_refused(world):
    fs, st_, db, a, b = world
    pid = _approved(fs, st_, ("a",))
    # attacker adds flag b (desired = b's live source, so the source-drift check passes)
    st_.add_item(pid, b, "b", "change", before=[], after=fs.get_flag_raw(SRC_KEY, b))
    _assert_refused_and_nothing_written(fs, st_, pid)
    assert fs.state[TGT_KEY][b]["environment_default"]["value"]["value"] == "b"


def test_tampered_snapshot_is_refused(world):
    fs, st_, db, a, b = world
    pid = _approved(fs, st_)
    st_._c.execute("UPDATE snapshots SET full_future_json=? WHERE plan_id=?",
                   (json.dumps(body(True, "forged-pre")), pid)); st_._c.commit()
    _assert_refused_and_nothing_written(fs, st_, pid)


def test_tampered_plan_hash_column_is_refused(world):
    fs, st_, db, a, b = world
    pid = _approved(fs, st_)
    st_._c.execute("UPDATE plans SET approved_hash=? WHERE id=?", ("0" * 64, pid)); st_._c.commit()
    _assert_refused_and_nothing_written(fs, st_, pid)


def test_tampered_undo_plan_restore_body_is_refused(world):
    fs, st_, db, a, b = world
    pid = _approved(fs, st_)
    assert apply_mod.apply_plan(fs, st_, pid, actor="siddhesh").state == "APPLIED"
    u = undo_mod.build_undo_plan(fs, st_, pid, requester="mann", reason="r")
    approve(st_, u.plan_id, "vedang", approvers=APV)
    st_._c.execute("UPDATE plan_items SET after_json=? WHERE plan_id=?",
                   (json.dumps(body(True, "EVIL-RESTORE")), u.plan_id)); st_._c.commit()
    _assert_refused_and_nothing_written(fs, st_, u.plan_id)


def test_untampered_plan_still_applies(world):
    fs, st_, db, a, b = world
    pid = _approved(fs, st_, ("a", "b"))
    assert apply_mod.apply_plan(fs, st_, pid, actor="siddhesh").state == "APPLIED"


# ------------------------------------------- no MCP sequence reaches APPROVED
TOOLS = ["health", "diff", "plan", "plan_status", "apply", "verify", "ledger", "withdraw", "undo"]


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow,
                                                                  HealthCheck.function_scoped_fixture])
@given(seq=st.lists(st.tuples(st.sampled_from(TOOLS), st.sampled_from(["mann", "siddhesh", "vedang", "agent"])),
                    min_size=1, max_size=12))
def test_no_mcp_tool_sequence_reaches_approved(tmp_path_factory, monkeypatch_session, seq):
    from test_mcp_withdraw import call
    db = str(tmp_path_factory.mktemp("mcpseq") / "s.db")
    fs = FakeFlagsmith()
    fs.add_feature("a", source=body(True, "A"), target=body(False, "a"))
    fs.patch_open_runtime(monkeypatch_session, server, db)
    pids: list[str] = []
    for tool, who in seq:
        pid = pids[-1] if pids else "none"
        args = {"plan": {"requester": who, "reason": "r", "feature": ["a"]},
                "plan_status": {"plan_id": pid}, "apply": {"plan_id": pid, "actor": who},
                "verify": {"plan_id": pid}, "withdraw": {"plan_id": pid, "requester": who},
                "undo": {"plan_id": pid, "requester": who}}.get(tool, {})
        err, txt = call(tool, args)
        if tool in ("plan", "undo") and not err:
            out = json.loads(txt)
            new = out.get("plan_id") or out.get("undo_plan_id")
            if new:
                pids.append(new)
        s = Store(db)
        try:
            states = {r[0] for r in s._c.execute("SELECT state FROM plans").fetchall()}
            assert not states & {"APPROVED", "APPLYING", "APPLIED", "VERIFIED"}, (tool, states)
            assert s._c.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == 0
        finally:
            s.close()
    assert fs.writes == []      # nothing was ever written to Flagsmith without a human approval


@pytest.fixture(scope="module")
def monkeypatch_session():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()
