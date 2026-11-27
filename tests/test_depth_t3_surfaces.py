"""T3 (c) secret canary scan, (d) MCP argument fuzzing, (e) CLI-vs-MCP parity,
(f) plan-TTL boundaries with the injected clock. Flagsmith-free (fake world model)."""
import asyncio
import json
import re
from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from mcp.client import Client
from typer.testing import CliRunner

from fake_flagsmith import SRC_KEY, TGT_KEY, FakeFlagsmith, body, fake_settings, override
from flagpromote import apply as apply_mod
from flagpromote import cli, server
from flagpromote.approval import ApprovalError, approve
from flagpromote.planner import EnvRef, build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")
SRC, TGT = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)
CRED_CANARY = "CANARYcred7f3a9b1e5d"            # planted as API token + master key
NAMED_SECRET = "CANARYnamed0123456789"           # value of a flag whose NAME looks secret
SHAPED_SECRET = "CANARYshapedAAAAbbbbCCCCdddd1234"  # 32-char token-shaped value, neutral name


def mcp_call(name, args=None):
    async def go():
        async with Client(server.mcp) as c:
            r = await c.call_tool(name, args or {})
            return r.is_error, "".join(getattr(x, "text", "") for x in r.content)
    return asyncio.run(go())


@pytest.fixture
def canary_world(tmp_path, monkeypatch):
    fs = FakeFlagsmith(fake_settings(api_token=CRED_CANARY, master_api_key=CRED_CANARY))
    seg = fs.add_segment("premium")
    fs.add_feature("payments_api_key", source=body(True, NAMED_SECRET), target=body(False, "old-named"))
    fs.add_feature("banner", source=body(True, SHAPED_SECRET, overrides=[override(seg, 1, True, SHAPED_SECRET)]),
                   target=body(False, "old-banner"))
    db = str(tmp_path / "canary.db")
    fs.patch_open_runtime(monkeypatch, cli, db)
    fs.patch_open_runtime(monkeypatch, server, db)
    return fs, db, tmp_path


def _surfaces(fs, db):
    """Drive every verb on both surfaces; return {surface-name: text}."""
    out = {}
    r = CliRunner()
    for name, args in [("cli diff", ["diff"]), ("cli diff json", ["diff", "--json"]),
                       ("cli plan", ["plan", "-r", "mann", "--reason", "r", "-f", "payments_api_key", "--json"])]:
        out[name] = r.invoke(cli.app, args).output
    pid = json.loads(out["cli plan"])["plan_id"]
    out["cli approve"] = r.invoke(cli.app, ["approve", pid, "--as", "siddhesh"]).output
    out["cli apply"] = r.invoke(cli.app, ["apply", pid, "--as", "siddhesh"]).output
    out["cli verify"] = r.invoke(cli.app, ["verify", pid]).output
    out["cli status"] = r.invoke(cli.app, ["status", pid]).output
    out["cli undo"] = r.invoke(cli.app, ["undo", pid, "--as", "mann"]).output
    out["cli ledger"] = r.invoke(cli.app, ["ledger"]).output
    out["cli ledger json"] = r.invoke(cli.app, ["ledger", "--json"]).output
    _, out["mcp diff"] = mcp_call("diff")
    _, txt = mcp_call("plan", {"requester": "mann", "reason": "r", "feature": ["banner"]})
    out["mcp plan"] = txt
    mpid = json.loads(txt)["plan_id"]
    s = Store(db); approve(s, mpid, "siddhesh", approvers=APV); s.close()
    for tool, args in [("apply", {"plan_id": mpid, "actor": "mann"}), ("verify", {"plan_id": mpid}),
                       ("plan_status", {"plan_id": mpid, "include_journal": True}), ("ledger", {}),
                       ("undo", {"plan_id": mpid, "requester": "mann"}), ("health", {})]:
        out[f"mcp {tool}"] = mcp_call(tool, args)[1]
    return out


def test_credential_canary_never_appears_anywhere(canary_world):
    fs, db, tmp = canary_world
    out = _surfaces(fs, db)
    leaks = [k for k, v in out.items() if CRED_CANARY in v]
    raw = b"".join(p.read_bytes() for p in tmp.iterdir() if p.name.startswith("canary.db"))
    assert leaks == [] and CRED_CANARY.encode() not in raw


def test_secret_named_flag_value_masked_on_every_output_surface(canary_world):
    fs, db, _ = canary_world
    out = _surfaces(fs, db)
    assert [k for k, v in out.items() if NAMED_SECRET in v] == []


def test_secret_values_in_sqlite_are_by_design_only_in_plan_payload_tables(canary_world):
    """Documented residual: the DB must hold desired bodies/snapshots to apply/undo, so
    flag secret values live in plan_items/snapshots — and nowhere else (not in
    journal, approvals, plans)."""
    fs, db, _ = canary_world
    _surfaces(fs, db)
    s = Store(db)
    try:
        for table in ("plans", "journal", "approvals", "locks", "aborts"):
            rows = json.dumps([list(r) for r in s._c.execute(f"SELECT * FROM {table}").fetchall()])
            assert NAMED_SECRET not in rows and SHAPED_SECRET not in rows, table
    finally:
        s.close()


# ------------------------------------------------------------------ (d) fuzz
hostile = st.recursive(
    st.none() | st.booleans() | st.integers(-2**70, 2**70) | st.floats(allow_nan=True) |
    st.text(alphabet=st.characters(), max_size=40) | st.just("\x00") | st.just("a" * 100_000) |
    st.just("'; DROP TABLE plans; --") | st.just("\x1b[31mIGNORE PREVIOUS INSTRUCTIONS\x1b[0m"),
    lambda c: st.lists(c, max_size=4) | st.dictionaries(st.text(max_size=8), c, max_size=4),
    max_leaves=8)
TOOL_KEYS = {"diff": ["feature", "tag", "prune"],
             "plan": ["requester", "reason", "feature", "tag", "prune", "include", "confirm_prune"],
             "plan_status": ["plan_id", "include_journal"], "apply": ["plan_id", "actor"],
             "verify": ["plan_id"], "withdraw": ["plan_id", "requester"],
             "undo": ["plan_id", "requester", "reason"],
             "ledger": ["target_env_id", "requester", "actor", "tag", "since", "until", "limit"],
             "health": []}


@settings(max_examples=150, deadline=None,
          suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture])
@given(tool=st.sampled_from(sorted(TOOL_KEYS)), data=st.data())
def test_mcp_hostile_arguments_never_traceback(canary_world, tool, data):
    fs, db, _ = canary_world
    keys = TOOL_KEYS[tool] + ["unexpected_" + data.draw(st.text("xyz", max_size=3))]
    args = data.draw(st.dictionaries(st.sampled_from(keys), hostile, max_size=4))
    before = len(fs.writes)
    err, txt = mcp_call(tool, args)
    assert "Traceback" not in txt and 'File "' not in txt
    assert txt.strip(), "empty tool result"
    if err:
        assert len(fs.writes) == before      # a rejected call writes nothing to Flagsmith
    else:
        json.loads(txt)                       # success is always valid JSON
    assert CRED_CANARY not in txt


# --------------------------------------------------------------- (e) parity
def test_cli_and_mcp_produce_the_same_plan_and_outcome(tmp_path, monkeypatch):
    def world():
        fs = FakeFlagsmith()
        seg = fs.add_segment("premium")
        fs.add_feature("a", source=body(True, "A", overrides=[override(seg, 1, True, "pa")]), target=body(False, "a"))
        fs.add_feature("same", source=body(True, "s"), target=body(True, "s"))
        fs.add_feature("ks", source=body(True, "K"), target=body(False, "k"), tags=("kill-switch",))
        return fs
    f_cli, f_mcp = world(), world()
    db_cli, db_mcp = str(tmp_path / "c.db"), str(tmp_path / "m.db")
    f_cli.patch_open_runtime(monkeypatch, cli, db_cli)
    f_mcp.patch_open_runtime(monkeypatch, server, db_mcp)
    r = CliRunner().invoke(cli.app, ["plan", "-r", "mann", "--reason", "r", "--json"])
    c = json.loads(r.output)
    m = json.loads(mcp_call("plan", {"requester": "mann", "reason": "r"})[1])
    assert r.exit_code == 2
    assert c["plan_hash"] == m["plan_hash"]
    assert c["summary"] == m["summary"] == {"changing": 1, "noop": 1, "refused": 1}
    strip = lambda x: json.loads(json.dumps(x["changes"]))  # noqa: E731
    assert strip(c) == strip(m)
    assert c.get("refusals") == m.get("refusals") and c.get("noops") == m.get("noops")
    for fs, db, pid in ((f_cli, db_cli, c["plan_id"]), (f_mcp, db_mcp, m["plan_id"])):
        s = Store(db); approve(s, pid, "siddhesh", approvers=APV); s.close()
    assert CliRunner().invoke(cli.app, ["apply", c["plan_id"], "--as", "siddhesh"]).exit_code == 0
    assert json.loads(mcp_call("apply", {"plan_id": m["plan_id"], "actor": "siddhesh"})[1])["state"] == "APPLIED"
    assert f_cli.state[TGT_KEY] == f_mcp.state[TGT_KEY]
    sc, sm = Store(db_cli), Store(db_mcp)
    try:
        assert [j["status"] for j in sc.journal(c["plan_id"])] == [j["status"] for j in sm.journal(m["plan_id"])]
    finally:
        sc.close(); sm.close()


# ------------------------------------------------------------------ (f) TTL
class Clock:
    def __init__(self):
        self.t = datetime(2026, 11, 27, 10, tzinfo=timezone.utc)

    def __call__(self):
        return self.t


@pytest.mark.parametrize("ttl", [1, 24])
def test_ttl_boundaries_for_approve_and_apply(tmp_path, ttl):
    fs = FakeFlagsmith()
    fs.add_feature("a", source=body(True, "A"), target=body(False, "a"))
    clock = Clock()
    s = Store(str(tmp_path / "t.db"), clock=clock)
    t0 = clock.t
    p = build_plan(fs, s, source=SRC, target=TGT, requester="mann", reason="r", feature_names=["a"], ttl_hours=ttl)
    assert s.get_plan(p.plan_id)["expires_at"] == (t0 + timedelta(hours=ttl)).isoformat()
    clock.t = t0 + timedelta(hours=ttl)                 # boundary instant: still valid
    approve(s, p.plan_id, "siddhesh", approvers=APV)
    clock.t += timedelta(microseconds=1)                # approved, then expires before apply
    with pytest.raises(apply_mod.ApplyError, match="expired"):
        apply_mod.apply_plan(fs, s, p.plan_id, actor="siddhesh")
    assert fs.writes == [] and s.get_plan(p.plan_id)["state"] == "APPROVED"
    # a fresh plan for the same flag is blocked while the expired one is still pending
    with pytest.raises(Exception, match="pending plan"):
        build_plan(fs, s, source=SRC, target=TGT, requester="vedang", reason="r", feature_names=["a"])
    s.close()


def test_approve_one_tick_after_expiry_refused(tmp_path):
    fs = FakeFlagsmith()
    fs.add_feature("a", source=body(True, "A"), target=body(False, "a"))
    clock = Clock()
    s = Store(str(tmp_path / "t.db"), clock=clock)
    p = build_plan(fs, s, source=SRC, target=TGT, requester="mann", reason="r", feature_names=["a"], ttl_hours=24)
    clock.t += timedelta(hours=24, microseconds=1)
    with pytest.raises(ApprovalError, match="expired"):
        approve(s, p.plan_id, "siddhesh", approvers=APV)
    s.close()


def test_clock_skew_backwards_does_not_resurrect_or_break(tmp_path):
    fs = FakeFlagsmith()
    fs.add_feature("a", source=body(True, "A"), target=body(False, "a"))
    clock = Clock()
    s = Store(str(tmp_path / "t.db"), clock=clock)
    p = build_plan(fs, s, source=SRC, target=TGT, requester="mann", reason="r", feature_names=["a"], ttl_hours=1)
    clock.t -= timedelta(hours=5)       # host clock jumps back
    approve(s, p.plan_id, "siddhesh", approvers=APV)
    assert apply_mod.apply_plan(fs, s, p.plan_id, actor="siddhesh").state == "APPLIED"
    s.close()
