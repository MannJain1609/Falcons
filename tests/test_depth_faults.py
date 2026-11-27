"""T4 fault injection, Flagsmith-free part (the live toxiproxy / docker-pause twins are in
tests/depth/test_faults_live.py).

  * lost reply: the Nth PATCH of a batch LANDS but its response is severed (transport
    error). Apply must read the flag back before deciding, never blind-retry the write,
    and the journal must state what really happened;
  * Flagsmith unreachable mid-batch: clean FAILED/unknown, resumable;
  * kill -9 at every journal write point, then `resume` (flow 24);
  * disk full during a journal write: clean failure, DB not corrupted.
"""
import json
import multiprocessing as mp
import os
import signal
import sqlite3

import httpx
import pytest

from fake_flagsmith import SRC_KEY, TGT_KEY, FakeFlagsmith, body
from flagpromote import apply as apply_mod
from flagpromote.approval import approve
from flagpromote.client import FlagsmithClient
from flagpromote.planner import EnvRef, build_plan
from flagpromote.store import Store
from fake_flagsmith import fake_settings

APV = ("siddhesh", "mann", "vedang")
SRC, TGT = EnvRef(SRC_KEY, 101), EnvRef(TGT_KEY, 202)


def _world(tmp_path, n=4):
    fs = FakeFlagsmith()
    fids = [fs.add_feature(f"f{i}", source=body(True, f"N{i}"), target=body(False, f"o{i}")) for i in range(n)]
    st = Store(str(tmp_path / "f.db"))
    p = build_plan(fs, st, source=SRC, target=TGT, requester="mann", reason="r",
                   feature_names=[f"f{i}" for i in range(n)])
    approve(st, p.plan_id, "siddhesh", approvers=APV)
    return fs, st, p.plan_id, fids


def _tgt_val(fs, fid):
    return fs.state[TGT_KEY][fid]["environment_default"]["value"]["value"]


class LostReply:
    """Wrap fake.patch_flag: the Nth call is applied, then the reply is lost."""
    def __init__(self, fs, nth, exc=httpx.ReadTimeout("reply lost")):
        self.fs, self.nth, self.exc, self.calls = fs, nth, exc, 0
        self.real = fs.patch_flag

    def __call__(self, env, fid, b, **kw):
        self.calls += 1
        self.real(env, fid, b, **kw)          # the write LANDS
        if self.calls == self.nth:
            raise self.exc                    # ...but the response never arrives


@pytest.mark.parametrize("nth", [1, 2, 4])
def test_lost_reply_on_nth_patch_is_confirmed_by_read_back(tmp_path, monkeypatch, nth):
    fs, st, pid, fids = _world(tmp_path)
    lr = LostReply(fs, nth)
    monkeypatch.setattr(fs, "patch_flag", lr)
    res = apply_mod.apply_plan(fs, st, pid, actor="siddhesh")   # must not raise a transport error
    # every write landed, so the truthful outcome is APPLIED with all four flags
    assert [_tgt_val(fs, f) for f in fids] == ["N0", "N1", "N2", "N3"]
    assert res.state == "APPLIED", res.message
    j = st.journal(pid)
    applied = [e["feature_id"] for e in j if e["status"] == "FLAG_APPLIED"]
    assert sorted(applied) == sorted(fids)                       # journal matches reality
    assert any("reply lost" in (e["detail"] or "") for e in j)   # and says how it knows
    assert lr.calls == 4                                          # no blind re-PATCH
    assert st.get_lock(TGT.id) is None


def test_lost_reply_where_write_did_not_land_is_failed_not_applied(tmp_path, monkeypatch):
    fs, st, pid, fids = _world(tmp_path)
    real = fs.patch_flag
    calls = {"n": 0}

    def dropped(env, fid, b, **kw):
        calls["n"] += 1
        if calls["n"] == 2:
            raise httpx.ConnectError("connection refused")         # never reached Flagsmith
        return real(env, fid, b, **kw)

    monkeypatch.setattr(fs, "patch_flag", dropped)
    res = apply_mod.apply_plan(fs, st, pid, actor="siddhesh")
    assert res.state == "FAILED"
    j = st.journal(pid)
    assert [e["feature_id"] for e in j if e["status"] == "FLAG_APPLIED"] == [fids[0]]
    assert _tgt_val(fs, fids[1]) == "o1"
    # resume finishes the batch
    monkeypatch.setattr(fs, "patch_flag", real)
    assert apply_mod.resume_plan(fs, st, pid, actor="siddhesh").state == "APPLIED"
    assert [_tgt_val(fs, f) for f in fids] == ["N0", "N1", "N2", "N3"]


def test_flagsmith_unreachable_for_reads_mid_batch_is_clean_and_resumable(tmp_path, monkeypatch):
    fs, st, pid, fids = _world(tmp_path)
    real_get, real_patch = fs.get_flag_raw, fs.patch_flag
    state = {"down": False, "patches": 0}

    def get(env, fid, **kw):
        if state["down"]:
            raise httpx.ConnectError("flagsmith down")
        return real_get(env, fid, **kw)

    def patch(env, fid, b, **kw):
        state["patches"] += 1
        r = real_patch(env, fid, b, **kw)
        if state["patches"] == 2:
            state["down"] = True                                   # API dies after write 2
        return r

    monkeypatch.setattr(fs, "get_flag_raw", get)
    monkeypatch.setattr(fs, "patch_flag", patch)
    res = apply_mod.apply_plan(fs, st, pid, actor="siddhesh")
    assert res.state == "FAILED"
    assert st.get_lock(TGT.id) is None
    applied = [e["feature_id"] for e in st.journal(pid) if e["status"] == "FLAG_APPLIED"]
    assert applied == fids[:2] and [_tgt_val(fs, f) for f in fids] == ["N0", "N1", "o2", "o3"]
    state["down"] = False
    assert apply_mod.resume_plan(fs, st, pid, actor="siddhesh").state == "APPLIED"


def test_real_client_does_not_blind_retry_writes_on_transport_errors(monkeypatch):
    """client.py _request retried every method on httpx errors: a PATCH whose reply was
    lost was re-sent without reading first (flow 37 says read first)."""
    c = FlagsmithClient(fake_settings(), sleep=lambda s: None)
    sent = []

    def fake_request(method, url, json=None, headers=None):
        sent.append(method)
        raise httpx.ReadTimeout("lost")

    monkeypatch.setattr(c._http, "request", fake_request)
    with pytest.raises(httpx.HTTPError):
        c.patch_flag("k", 1, {"environment_default": {"enabled": True}})
    assert sent == ["PATCH"]
    sent.clear()
    with pytest.raises(httpx.HTTPError):
        c.get_flag_raw("k", 1)
    assert sent == ["GET"] * 4                     # reads still retry (bounded)


# --------------------------------------------------------------- kill -9 matrix
def _apply_and_die(db, state_json, kill_at, out_path):
    fs = FakeFlagsmith()
    fs.state = {k: {int(f): v for f, v in d.items()} for k, d in json.loads(state_json)["state"].items()}
    fs.features = {int(k): v for k, v in json.loads(state_json)["features"].items()}
    st = Store(db)
    real = st.add_journal
    n = {"i": 0}

    def journal(*a, **kw):
        n["i"] += 1
        if n["i"] == kill_at:
            with open(out_path, "w") as fh:             # what Flagsmith holds at death
                fh.write(json.dumps(fs.state)); fh.flush(); os.fsync(fh.fileno())
            os.kill(os.getpid(), signal.SIGKILL)
        return real(*a, **kw)

    st.add_journal = journal
    apply_mod.apply_plan(fs, st, json.loads(state_json)["pid"], actor="siddhesh")
    with open(out_path, "w") as fh:
        fh.write("FINISHED")


def test_kill9_at_every_journal_write_point_then_resume(tmp_path):
    fs, st, pid, fids = _world(tmp_path, n=3)
    st.close()
    base = json.dumps({"state": fs.state, "features": fs.features, "pid": pid})
    # journal writes in a 3-flag apply: APPLY_START, FLAG_APPLIED x3, APPLY_DONE = 5 points
    outcomes = []
    for kill_at in range(1, 6):
        db = str(tmp_path / f"k{kill_at}.db")
        sqlite3.connect(str(tmp_path / "f.db")).backup(sqlite3.connect(db))
        out = str(tmp_path / f"k{kill_at}.json")
        p = mp.Process(target=_apply_and_die, args=(db, base, kill_at, out))
        p.start(); p.join(30)
        assert p.exitcode == -signal.SIGKILL
        flagsmith_state = json.loads(open(out).read())
        fs2 = FakeFlagsmith()
        fs2.features = {int(k): v for k, v in json.loads(base)["features"].items()}
        fs2.state = {k: {int(f): v for f, v in d.items()} for k, d in flagsmith_state.items()}
        st2 = Store(db)
        plan = st2.get_plan(pid)
        assert plan["state"] in ("APPROVED", "APPLYING", "APPLIED")
        assert st2._c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        # a crashed process leaves its lock row: operator breaks it (flow 27), then resumes
        st2.release_lock(TGT.id)
        if plan["state"] in ("APPROVED", "APPLIED"):
            res = apply_mod.apply_plan(fs2, st2, pid, actor="siddhesh")
        else:
            res = apply_mod.resume_plan(fs2, st2, pid, actor="siddhesh")
        assert res.state == "APPLIED", (kill_at, res.message)
        assert [fs2.state[TGT_KEY][f]["environment_default"]["value"]["value"] for f in fids] == ["N0", "N1", "N2"]
        applied = [e["feature_id"] for e in st2.journal(pid) if e["status"] == "FLAG_APPLIED"]
        assert sorted(set(applied)) == sorted(fids), (kill_at, applied)
        outcomes.append((kill_at, plan["state"]))
        st2.close()
    assert len(outcomes) == 5


# ------------------------------------------------------------------ disk full
def test_disk_full_during_journal_write_fails_cleanly_without_corruption(tmp_path):
    fs, st, pid, fids = _world(tmp_path)
    pages = st._c.execute("PRAGMA page_count").fetchone()[0]
    st._c.execute(f"PRAGMA max_page_count={pages}")     # the volume is now full
    big = "x" * 20000
    with pytest.raises(sqlite3.OperationalError, match="full"):
        st.add_journal(pid, "FLAG_APPLIED", detail=big)
    st._c.execute("PRAGMA max_page_count=1073741823")
    assert st._c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert st.get_plan(pid)["state"] == "APPROVED"
    assert all(e["detail"] != big for e in st.journal(pid))
    st.add_journal(pid, "NOTE", detail="space freed")    # store usable again
    st.close()
