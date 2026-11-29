"""T4: Fault injection and chaos drills against real Flagsmith and SQLite.

Covers:
  1. Toxiproxy between app and Flagsmith:
     (a) Lost-reply on PATCH #3 where the write LANDS on Flagsmith, reply is severed
         once, and retry reads-first instead of blindly re-PATCHing (journal truthful).
     (b) Persistent lost-reply on PATCH #3 -> FLAG_UNKNOWN + FAILED -> resume_plan
         recovers #3 without rewriting and finishes #4.
     (c) Latency / timeout injection on apply (clean failure, no hang) and verify
         (behavioural inconclusive vs structural VerifyError).
  2. `docker pause flagsmith_api` mid-batch -> clean halt -> unpause -> resume_plan.
  3. `kill -9` (SIGKILL) matrix across all 4 crash windows (before PATCH, after PATCH
     before journal, after journal before next flag, before lock release) + unlock/resume.
  4. SQLite disk-full on a tiny tmpfs mount during plan/journal write -> clean error,
     zero corruption (PRAGMA integrity_check == ok).
"""
from __future__ import annotations

import dataclasses
import multiprocessing as mp
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from flagpromote import apply as apply_mod
from flagpromote import cli
from flagpromote import verify as verify_mod
from flagpromote.approval import approve
from flagpromote.client import FlagsmithClient
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from flagpromote.store import Store
from fp_accounts import acct, acct_invoke, acct_runtime, mcp_args, who  # noqa: F401

pytestmark = pytest.mark.usefixtures("acct_runtime")

APV = ("siddhesh", "mann", "vedang")
_CTX = mp.get_context("spawn")
runner = CliRunner()


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def toxiproxy():
    admin_port = _free_port()
    proxy_port = _free_port()
    cname = f"fp-toxiproxy-{os.getpid()}"
    subprocess.run(["docker", "rm", "-f", cname], capture_output=True)
    # Linux: --network=host. Docker Desktop (macOS/Windows) has no host networking, so publish
    # the two ports instead and point the proxy at host.docker.internal.
    host_net = sys.platform.startswith("linux")
    if host_net:
        net = ["--network=host"]
        bind, upstream = "127.0.0.1", "127.0.0.1:8000"
    else:
        net = ["-p", f"127.0.0.1:{admin_port}:{admin_port}", "-p", f"127.0.0.1:{proxy_port}:{proxy_port}"]
        bind, upstream = "0.0.0.0", "host.docker.internal:8000"
    cmd = ["docker", "run", "-d", "--rm", "--name", cname, *net,
           "ghcr.io/shopify/toxiproxy:2.11.0", f"-host={bind}", f"-port={admin_port}"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        pytest.skip("docker CLI not installed; toxiproxy fault injection not runnable")
    if proc.returncode != 0:
        pytest.skip(f"toxiproxy container unavailable (docker run failed): {proc.stderr.strip()[:200]}")
    admin_url = f"http://127.0.0.1:{admin_port}"
    try:
        for _ in range(40):
            try:
                r = httpx.get(f"{admin_url}/version", timeout=0.5)
                if r.status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(0.2)
        else:
            pytest.fail("toxiproxy admin API did not come ready")

        r = httpx.post(
            f"{admin_url}/proxies",
            json={
                "name": "flagsmith",
                "listen": f"{bind}:{proxy_port}",
                "upstream": upstream,
                "enabled": True,
            },
            timeout=2.0,
        )
        r.raise_for_status()
        yield {"admin": admin_url, "proxy_port": proxy_port, "api_url": f"http://127.0.0.1:{proxy_port}/api/v1"}
    finally:
        subprocess.run(["docker", "rm", "-f", cname], capture_output=True)


def _clear_toxics(admin_url: str) -> None:
    r = httpx.get(f"{admin_url}/proxies/flagsmith/toxics", timeout=2.0)
    if r.status_code == 200:
        for t in r.json():
            httpx.delete(f"{admin_url}/proxies/flagsmith/toxics/{t['name']}", timeout=2.0)


def _add_toxic(admin_url: str, name: str, ttype: str, stream: str, attrs: dict) -> None:
    httpx.post(
        f"{admin_url}/proxies/flagsmith/toxics",
        json={"name": name, "type": ttype, "stream": stream, "toxicity": 1.0, "attributes": attrs},
        timeout=2.0,
    ).raise_for_status()


def _seed_4_flags(world, prefix: str):
    return [
        world.seed(f"{prefix}_{i}", source={"enabled": True, "value": f"new-{i}"},
                   target={"enabled": False, "value": f"old-{i}"})
        for i in range(1, 5)
    ]


# ---------------------------------------------------------------------------
# 1. Toxiproxy: lost-reply & latency/timeout
# ---------------------------------------------------------------------------

def test_toxiproxy_lost_reply_transient_read_first_retry(world, store, raw_oracle, toxiproxy):
    _clear_toxics(toxiproxy["admin"])
    flags = _seed_4_flags(world, "tp_trans")
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="tp1", feature_names=[f.name for f in flags])
    approve(store, plan.plan_id, acct("siddhesh"))

    proxied_settings = dataclasses.replace(world.client.s, api_url=toxiproxy["api_url"])
    pclient = FlagsmithClient(proxied_settings, max_retries=2, sleep=lambda _s: None)
    patch_counts = {f.id: 0 for f in flags}

    def on_request(req: httpx.Request):
        if req.method == "PATCH":
            for f in flags:
                if f"/features/{f.id}/" in str(req.url):
                    patch_counts[f.id] += 1
                    if f.id == flags[2].id and patch_counts[f.id] == 1:
                        # Sever downstream reply after 5 bytes so PATCH lands on Flagsmith
                        # while client sees RemoteProtocolError.
                        _add_toxic(toxiproxy["admin"], "drop_reply", "limit_data",
                                   "downstream", {"bytes": 5})

    def on_response(resp: httpx.Response):
        # Clear toxic right after a broken response or failed attempt
        pass

    pclient._http.event_hooks["request"].append(on_request)
    # Remove toxic right after first failed response is observed via a tiny wrapper on sleep
    def _clear_on_retry(_s):
        _clear_toxics(toxiproxy["admin"])

    pclient._sleep = _clear_on_retry
    try:
        res = apply_mod.apply_plan(pclient, store, plan.plan_id, actor=acct("siddhesh"))
        assert res.state == PlanState.APPLIED.value, res.message
        assert set(res.applied) == {f.name for f in flags}
        # Read-first retry must NOT send a second PATCH for flags[2] because Flagsmith already applied it!
        assert patch_counts[flags[2].id] == 1, f"expected 1 PATCH (read-first skipped retry write), got {patch_counts}"
        statuses = [j["status"] for j in store.journal(plan.plan_id)]
        assert "RETRY_READ" in statuses
        for i, f in enumerate(flags, 1):
            raw_oracle.assert_target_state(f.id, f.name, enabled=True, value=f"new-{i}")
    finally:
        _clear_toxics(toxiproxy["admin"])
        pclient.close()


def test_toxiproxy_lost_reply_persistent_marks_unknown_then_resume_recovers(
    world, store, raw_oracle, toxiproxy
):
    _clear_toxics(toxiproxy["admin"])
    flags = _seed_4_flags(world, "tp_unk")
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="tp2", feature_names=[f.name for f in flags])
    approve(store, plan.plan_id, acct("siddhesh"))

    proxied_settings = dataclasses.replace(world.client.s, api_url=toxiproxy["api_url"])
    pclient = FlagsmithClient(proxied_settings, max_retries=1, sleep=lambda _s: None)

    def on_request(req: httpx.Request):
        if req.method == "PATCH" and f"/features/{flags[2].id}/" in str(req.url):
            _clear_toxics(toxiproxy["admin"])
            _add_toxic(toxiproxy["admin"], "drop_all", "limit_data", "downstream", {"bytes": 5})

    pclient._http.event_hooks["request"].append(on_request)
    try:
        res = apply_mod.apply_plan(pclient, store, plan.plan_id, actor=acct("siddhesh"))
        assert res.state == PlanState.FAILED.value
        assert res.failed == flags[2].name
        assert res.applied == [flags[0].name, flags[1].name]
        assert store.get_lock(world.target.id) is None

        jr = store.journal(plan.plan_id)
        f3_events = [j["status"] for j in jr if j["feature_id"] == flags[2].id]
        assert "FLAG_UNKNOWN" in f3_events, f"expected FLAG_UNKNOWN in journal: {jr}"
        assert "FLAG_APPLIED" not in f3_events

        # Wait briefly so Flagsmith finishes committing PATCH #3, verify #3 landed and #4 untouched
        time.sleep(0.2)
        raw_oracle.assert_target_state(flags[2].id, flags[2].name, enabled=True, value="new-3")
        raw_oracle.assert_target_state(flags[3].id, flags[3].name, enabled=False, value="old-4")

        # Network recovers -> resume_plan reads #3 (already desired, zero duplicate PATCH) and applies #4
        _clear_toxics(toxiproxy["admin"])
        patch_calls_on_resume: list[int] = []
        pclient._http.event_hooks["request"].clear()
        pclient._http.event_hooks["request"].append(
            lambda req: patch_calls_on_resume.append(1)
            if req.method == "PATCH" and f"/features/{flags[2].id}/" in str(req.url)
            else None
        )
        res2 = apply_mod.resume_plan(pclient, store, plan.plan_id, actor=acct("siddhesh"))
        assert res2.state == PlanState.APPLIED.value, res2.message
        assert patch_calls_on_resume == [], "resume rewrote an already-landed FLAG_UNKNOWN flag!"
        for i, f in enumerate(flags, 1):
            raw_oracle.assert_target_state(f.id, f.name, enabled=True, value=f"new-{i}")
    finally:
        _clear_toxics(toxiproxy["admin"])
        pclient.close()


def test_toxiproxy_latency_timeout_on_apply_and_verify(world, store, toxiproxy):
    _clear_toxics(toxiproxy["admin"])
    f = world.seed("tp_slow", source={"enabled": True, "value": "fast"},
                   target={"enabled": False, "value": "slow"})
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="tp3", feature_names=[f.name])
    approve(store, plan.plan_id, acct("siddhesh"))

    proxied_settings = dataclasses.replace(world.client.s, api_url=toxiproxy["api_url"])
    slow_client = FlagsmithClient(proxied_settings, timeout=0.4, max_retries=0)
    try:
        _add_toxic(toxiproxy["admin"], "lag", "latency", "downstream", {"latency": 1000})
        t0 = time.monotonic()
        with pytest.raises(apply_mod.ApplyError, match="unreadable"):
            apply_mod.apply_plan(slow_client, store, plan.plan_id, actor=acct("siddhesh"))
        assert time.monotonic() - t0 < 5.0
        assert store.get_lock(world.target.id) is None

        # Clear latency -> apply succeeds
        _clear_toxics(toxiproxy["admin"])
        res = apply_mod.apply_plan(slow_client, store, plan.plan_id, actor=acct("siddhesh"))
        assert res.state == PlanState.APPLIED.value

        # Timeout on verify structural read -> clean VerifyError (no raw ReadTimeout)
        _add_toxic(toxiproxy["admin"], "lag_ver", "latency", "downstream", {"latency": 1000})
        with pytest.raises(verify_mod.VerifyError, match="unreadable"):
            verify_mod.verify_plan(slow_client, store, plan.plan_id)

        # Timeout ONLY on behavioural evaluation -> inconclusive (not fatal), structural still verifies
        _clear_toxics(toxiproxy["admin"])
        def slow_on_identities(req: httpx.Request):
            if "/identities/" in str(req.url):
                _add_toxic(toxiproxy["admin"], "lag_eval", "latency", "downstream", {"latency": 1000})
        slow_client._http.event_hooks["request"].append(slow_on_identities)
        vr = verify_mod.verify_plan(slow_client, store, plan.plan_id)
        assert vr.ok and vr.verdicts[0].behavioural == "inconclusive"
    finally:
        _clear_toxics(toxiproxy["admin"])
        slow_client.close()


# ---------------------------------------------------------------------------
# 2. docker pause flagsmith_api mid-batch + resume
# ---------------------------------------------------------------------------

def test_docker_pause_flagsmith_mid_batch_and_resume(world, store, raw_oracle):
    flags = _seed_4_flags(world, "dpause")
    plan = build_plan(world.client, store, source=world.source, target=world.target,
                      requester=acct("mann"), reason="pause", feature_names=[f.name for f in flags])
    approve(store, plan.plan_id, acct("siddhesh"))

    pclient = FlagsmithClient(world.client.s, timeout=1.5, max_retries=0)
    paused = {"done": False}
    real_patch = pclient.patch_flag

    def pause_before_third(env_key, fid, body, **kw):
        if fid == flags[2].id and not paused["done"]:
            paused["done"] = True
            subprocess.run(["docker", "pause", "flagsmith_api"], check=True)
        return real_patch(env_key, fid, body, **kw)

    pclient.patch_flag = pause_before_third
    try:
        res = apply_mod.apply_plan(pclient, store, plan.plan_id, actor=acct("siddhesh"))
        assert res.state == PlanState.FAILED.value
        assert res.applied == [flags[0].name, flags[1].name]
        assert res.failed == flags[2].name
        assert store.get_lock(world.target.id) is None
    finally:
        subprocess.run(["docker", "unpause", "flagsmith_api"], check=False)
        pclient.close()

    # Wait for unpaused flagsmith_api health
    for _ in range(30):
        try:
            if httpx.get("http://localhost:8000/health", timeout=1.0).status_code == 200:
                break
        except Exception:
            pass
        time.sleep(0.25)

    res2 = apply_mod.resume_plan(world.client, store, plan.plan_id, actor=acct("siddhesh"))
    assert res2.state == PlanState.APPLIED.value, res2.message
    for i, f in enumerate(flags, 1):
        raw_oracle.assert_target_state(f.id, f.name, enabled=True, value=f"new-{i}")


# ---------------------------------------------------------------------------
# 3. kill -9 (SIGKILL) matrix at every journal write point
# ---------------------------------------------------------------------------

def _kill9_worker(settings_dict: dict, db_path: str, plan_id: str, f2_id: int, crash_point: str) -> None:
    from flagpromote.config import Settings
    s = Settings(**settings_dict)
    client = FlagsmithClient(s, max_retries=0)
    store = Store(db_path)

    real_patch = client.patch_flag
    real_add_journal = store.add_journal
    real_release = store.release_lock

    def patched_patch(env_key, fid, body, **kw):
        if fid == f2_id and crash_point == "before_patch":
            os.kill(os.getpid(), signal.SIGKILL)
        out = real_patch(env_key, fid, body, **kw)
        if fid == f2_id and crash_point == "after_patch_before_journal":
            os.kill(os.getpid(), signal.SIGKILL)
        return out

    def patched_journal(pid, status, feature_id=None, detail=None):
        real_add_journal(pid, status, feature_id=feature_id, detail=detail)
        if feature_id == f2_id and status == "FLAG_APPLIED" and crash_point == "after_journal_before_next":
            os.kill(os.getpid(), signal.SIGKILL)

    def patched_release(target_env_id, **kw):
        if crash_point == "before_lock_release":
            os.kill(os.getpid(), signal.SIGKILL)
        return real_release(target_env_id, **kw)

    client.patch_flag = patched_patch
    store.add_journal = patched_journal
    store.release_lock = patched_release
    apply_mod.apply_plan(client, store, plan_id, actor=acct("siddhesh"))


@pytest.mark.parametrize(
    "crash_point",
    [
        "before_patch",
        "after_patch_before_journal",
        "after_journal_before_next",
        "before_lock_release",
    ],
)
def test_kill9_matrix_at_every_journal_point_then_unlock_and_resume(
    world, tmp_path, raw_oracle, monkeypatch, crash_point
):
    db = str(tmp_path / f"kill9_{crash_point}.db")
    st = Store(db)
    flags = _seed_4_flags(world, f"k9_{crash_point[:8]}")
    plan = build_plan(world.client, st, source=world.source, target=world.target,
                      requester=acct("mann"), reason="k9", feature_names=[f.name for f in flags])
    approve(st, plan.plan_id, acct("siddhesh"))
    st.close()

    s_dict = dataclasses.asdict(world.client.s)
    s_dict["db_path"] = db
    p = _CTX.Process(
        target=_kill9_worker,
        args=(s_dict, db, plan.plan_id, flags[1].id, crash_point),
    )
    p.start()
    p.join(timeout=30)
    assert p.exitcode == -signal.SIGKILL, f"expected SIGKILL (-9), got {p.exitcode}"

    # Verify DB is intact, lock was orphaned by SIGKILL, and unlock + resume recover cleanly
    con = sqlite3.connect(db)
    try:
        assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        con.close()

    import contextlib
    from flagpromote.runtime import Runtime

    @contextlib.contextmanager
    def rt_for_cli(settings=None):
        s_cli = Store(db)
        try:
            yield Runtime(settings=world.client.s, client=world.client, store=s_cli,
                          source=world.source, target=world.target)
        finally:
            s_cli.close()

    monkeypatch.setattr("flagpromote.cli.open_runtime", rt_for_cli)

    st2 = Store(db)
    try:
        assert st2.get_lock(world.target.id) is not None
        # Fresh lock refuses unlock without --force
        r_no_force = acct_invoke(runner, cli.app, ["unlock", str(world.target.id)], input="unlock\n")
        assert r_no_force.exit_code == 1
        # Forced unlock clears it and ledgers LOCK_BROKEN
        r_force = acct_invoke(runner, cli.app, ["unlock", str(world.target.id), "--force", "--yes"])
        assert r_force.exit_code == 0, r_force.stdout
        assert st2.get_lock(world.target.id) is None

        if crash_point == "before_lock_release":
            assert st2.get_plan(plan.plan_id)["state"] == PlanState.APPLIED.value
            res = apply_mod.apply_plan(world.client, st2, plan.plan_id, actor=acct("siddhesh"))
            assert res.idempotent is True
        else:
            assert st2.get_plan(plan.plan_id)["state"] == PlanState.APPLYING.value
            res = apply_mod.resume_plan(world.client, st2, plan.plan_id, actor=acct("siddhesh"))
            assert res.state == PlanState.APPLIED.value, res.message
            assert set(res.applied) == {f.name for f in flags}

        for i, f in enumerate(flags, 1):
            raw_oracle.assert_target_state(f.id, f.name, enabled=True, value=f"new-{i}")
    finally:
        st2.close()


# ---------------------------------------------------------------------------
# 4. SQLite disk-full on tiny tmpfs -> clean failure, zero corruption
# ---------------------------------------------------------------------------

def test_sqlite_disk_full_tmpfs_clean_failure_no_corruption(tmp_path):
    if not sys.platform.startswith("linux"):
        pytest.skip(f"tmpfs ENOSPC drill needs Linux `mount -t tmpfs` (platform is {sys.platform}); not runnable here")
    mnt = tmp_path / "tinyfs"
    mnt.mkdir()
    # genuinely privileged: non-interactive sudo (-n) so a password prompt can never hang/fail the run
    mounted = subprocess.run(
        ["sudo", "-n", "mount", "-t", "tmpfs", "-o", "size=512k", "tmpfs", str(mnt)],
        capture_output=True, text=True,
    )
    if mounted.returncode != 0:
        pytest.skip(f"tmpfs mount needs root/passwordless sudo, unavailable: {mounted.stderr.strip()[:150]}")

    db = str(mnt / "diskfull.db")
    filler = mnt / "filler.bin"
    try:
        s = Store(db)
        pid = s.create_plan(
            source_env_id=1, source_env_key="src",
            target_env_id=2, target_env_key="tgt",
            plan_hash="h_full", reason="base", requester=acct("mann"),
        )
        s.add_journal(pid, "PLANNED", detail="before-full")

        # Fill remaining tmpfs space until writes hit ENOSPC
        try:
            with open(filler, "wb") as fh:
                while True:
                    fh.write(b"A" * 2048)
                    fh.flush()
        except OSError:
            pass

        with pytest.raises(sqlite3.OperationalError):
            for i in range(400):
                s.add_journal(pid, "EXTRA", detail="X" * 1024 + str(i))
        s.close()

        # Reclaim space and prove DB integrity + prior committed rows remain completely intact
        filler.unlink(missing_ok=True)
        s2 = Store(db)
        try:
            assert s2._c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert s2.get_plan(pid)["plan_hash"] == "h_full"
            assert s2.journal(pid)[0]["detail"] == "before-full"
            s2.add_journal(pid, "RECOVERED_AFTER_ENOSPC", detail="ok")
            assert s2.journal(pid)[-1]["status"] == "RECOVERED_AFTER_ENOSPC"
        finally:
            s2.close()
    finally:
        filler.unlink(missing_ok=True)
        subprocess.run(["sudo", "-n", "umount", "-l", str(mnt)], capture_output=True)
