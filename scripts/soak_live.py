#!/usr/bin/env python
"""Standalone multi-hour live soak for Flag Promote (not collected by `pytest -q`).

Repeats plan -> approve -> apply -> verify -> undo -> approve -> apply cycles against the
live local Flagsmith for a wall-clock duration, with periodic lock-heartbeat probes
(a deliberately slow real apply that outlives lock_stale_seconds), and samples at a fixed
interval: open fds, TCP connections to Flagsmith (lsof), RSS, SQLite db/wal/shm sizes,
Flagsmith container memory and Postgres connection count.

Outputs (under --out-dir, default research/soak/):
  soak_timeline.jsonl   one JSON line per sample / event
  soak_summary.json     final aggregate numbers

Usage:
  uv run python scripts/soak_live.py --hours 2.1 --sample-seconds 300
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import approve
from flagpromote.client import FlagsmithClient
from flagpromote.config import REPO_ROOT, Settings
from flagpromote.models import PlanState
from flagpromote.planner import build_plan
from flagpromote.runtime import open_runtime
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def proc_stats(pid: int, port: int) -> dict:
    fd_dir = Path(f"/proc/{pid}/fd")
    fds = len(list(fd_dir.iterdir())) if fd_dir.exists() else -1
    r = subprocess.run(["lsof", "-a", "-nP", "-p", str(pid), "-i", f"TCP:{port}"],
                       capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines()[1:] if ln.strip()] if r.returncode == 0 else []
    states: dict[str, int] = {}
    for ln in lines:
        st = ln.rsplit("(", 1)[-1].rstrip(")") if "(" in ln else "?"
        states[st] = states.get(st, 0) + 1
    rss_kb = 0
    try:
        for ln in Path(f"/proc/{pid}/status").read_text().splitlines():
            if ln.startswith("VmRSS:"):
                rss_kb = int(ln.split()[1])
    except OSError:
        pass
    return {"fds": fds, "tcp_to_flagsmith": len(lines), "tcp_states": states, "rss_kb": rss_kb}


def db_sizes(db: Path) -> dict:
    def sz(p: Path) -> int:
        return p.stat().st_size if p.exists() else 0
    return {"db": sz(db), "wal": sz(Path(f"{db}-wal")), "shm": sz(Path(f"{db}-shm"))}


def docker_stats() -> dict:
    out: dict = {}
    try:
        r = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.MemUsage}}"],
                           capture_output=True, text=True, timeout=30)
        for ln in r.stdout.splitlines():
            name, mem = ln.split("|", 1)
            out[name] = mem.split("/")[0].strip()
        p = subprocess.run(
            ["docker", "exec", "flagsmith_postgres", "psql", "-U", "postgres", "-d", "flagsmith", "-Atc",
             "select count(*) from pg_stat_activity where datname='flagsmith'"],
            capture_output=True, text=True, timeout=30)
        out["pg_connections"] = int(p.stdout.strip() or -1)
    except Exception as e:  # sampling must never kill the soak
        out["error"] = repr(e)
    return out


class Timeline:
    def __init__(self, path: Path):
        self._f = path.open("a", buffering=1)
        self._lock = threading.Lock()

    def write(self, kind: str, **kw) -> None:
        with self._lock:
            self._f.write(json.dumps({"t": now_iso(), "kind": kind, **kw}) + "\n")


def seed_features(client: FlagsmithClient, s: Settings, uid: str) -> list[tuple[str, int]]:
    out = []
    for i, (name, on, off) in enumerate([("a", "on_1", "off_1"), ("b", "on_2", "off_2"), ("c", "on_3", "off_3")]):
        feat = client.create_feature(s.project_id, f"fp_soak_{uid}_{name}")
        fid = feat["id"]
        client.patch_flag(s.source_env_key, fid,
                          {"environment_default": {"enabled": True, "value": {"type": "string", "value": on}}})
        client.patch_flag(s.target_env_key, fid,
                          {"environment_default": {"enabled": False, "value": {"type": "string", "value": off}}})
        out.append((feat["name"], fid))
    return out


def one_cycle(settings: Settings, feats: list[str], i: int) -> None:
    with open_runtime(settings) as rt:
        p = build_plan(rt.client, rt.store, source=rt.source, target=rt.target,
                       requester="mann", reason=f"soak-promote-{i}", feature_names=feats)
        approve(rt.store, p.plan_id, "siddhesh", approvers=APV)
        ar = apply_mod.apply_plan(rt.client, rt.store, p.plan_id, actor="siddhesh")
        assert ar.state == PlanState.APPLIED.value, ar.state
        assert verify_mod.verify_plan(rt.client, rt.store, p.plan_id).ok
        assert rt.store.get_lock(rt.target.id) is None
        up = undo_mod.build_undo_plan(rt.client, rt.store, p.plan_id, requester="vedang", reason=f"soak-undo-{i}")
        approve(rt.store, up.plan_id, "siddhesh", approvers=APV)
        uar = apply_mod.apply_plan(rt.client, rt.store, up.plan_id, actor="siddhesh")
        assert uar.state == PlanState.APPLIED.value, uar.state
        assert rt.store.get_plan(p.plan_id)["state"] == PlanState.VERIFIED.value
        assert rt.store.get_lock(rt.target.id) is None


def heartbeat_probe(settings: Settings, feats: list[str], i: int, per_flag_sleep: float) -> dict:
    """Real wall-clock apply that holds the target lock longer than lock_stale_seconds.
    A watcher thread samples lock age; heartbeat must keep it below the stale threshold."""
    ages: list[float] = []
    stop = threading.Event()
    with open_runtime(settings) as rt:

        def watch() -> None:
            watcher_store = Store(settings.db_path)
            try:
                while not stop.is_set():
                    a = watcher_store.lock_age_seconds(rt.target.id)
                    if a is not None:
                        ages.append(a)
                    stop.wait(1.0)
            finally:
                watcher_store.close()

        # make the plan non-noop: previous cycle's undo restored target, so it is already promotable
        p = build_plan(rt.client, rt.store, source=rt.source, target=rt.target,
                       requester="mann", reason=f"soak-heartbeat-{i}", feature_names=feats)
        approve(rt.store, p.plan_id, "siddhesh", approvers=APV)
        real_patch = rt.client.patch_flag

        def slow_patch(env_key, fid, body, **kw):
            time.sleep(per_flag_sleep)
            return real_patch(env_key, fid, body, **kw)

        rt.client.patch_flag = slow_patch  # type: ignore[method-assign]
        th = threading.Thread(target=watch, daemon=True)
        t0 = time.monotonic()
        th.start()
        try:
            ar = apply_mod.apply_plan(rt.client, rt.store, p.plan_id, actor="siddhesh")
        finally:
            stop.set()
            th.join(timeout=5)
        held = time.monotonic() - t0
        assert ar.state == PlanState.APPLIED.value, ar.state
        rt.client.patch_flag = real_patch  # type: ignore[method-assign]
        assert rt.store.get_lock(rt.target.id) is None
        up = undo_mod.build_undo_plan(rt.client, rt.store, p.plan_id, requester="vedang", reason=f"soak-hb-undo-{i}")
        approve(rt.store, up.plan_id, "siddhesh", approvers=APV)
        uar = apply_mod.apply_plan(rt.client, rt.store, up.plan_id, actor="siddhesh")
        assert uar.state == PlanState.APPLIED.value
    return {"held_seconds": round(held, 1), "max_lock_age": round(max(ages), 1) if ages else None,
            "samples": len(ages), "stale_threshold": settings.lock_stale_seconds}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=2.1)
    ap.add_argument("--sample-seconds", type=float, default=300.0)
    ap.add_argument("--cycle-seconds", type=float, default=8.0, help="target start-to-start cycle period")
    ap.add_argument("--heartbeat-every-seconds", type=float, default=600.0)
    ap.add_argument("--heartbeat-per-flag-sleep", type=float, default=25.0)
    ap.add_argument("--out-dir", default=str(REPO_ROOT / "research" / "soak"))
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tl_path = out_dir / "soak_timeline.jsonl"
    tl_path.write_text("")
    tl = Timeline(tl_path)

    work = Path(tempfile.mkdtemp(prefix="fp_soak_"))
    db_file = work / "soak.db"
    Store(str(db_file)).close()

    base = Settings.from_env()
    settings = Settings(**{**base.__dict__, "db_path": str(db_file)})
    port = int(settings.api_url.split("//", 1)[1].split("/", 1)[0].rsplit(":", 1)[-1])
    uid = uuid.uuid4().hex[:8]

    seed_client = FlagsmithClient(settings, auth="token")
    seeded = seed_features(seed_client, settings, uid)
    feats = [n for n, _ in seeded]
    pid = os.getpid()

    base_proc = proc_stats(pid, port)
    base_db = db_sizes(db_file)
    base_docker = docker_stats()
    t_start = time.monotonic()
    t_end = t_start + args.hours * 3600
    tl.write("start", pid=pid, hours=args.hours, sample_seconds=args.sample_seconds,
             cycle_seconds=args.cycle_seconds, features=feats, base_proc=base_proc,
             base_db=base_db, base_docker=base_docker)
    print(f"[soak] start {now_iso()} pid={pid} hours={args.hours} db={db_file}", flush=True)

    cycles = failures = hb_probes = 0
    hb_results: list[dict] = []
    cycle_lat: list[float] = []
    samples: list[dict] = []
    next_sample = t_start + args.sample_seconds
    next_hb = t_start + args.heartbeat_every_seconds
    consecutive_fail = 0
    exit_code = 0

    def take_sample() -> None:
        st = {"elapsed_min": round((time.monotonic() - t_start) / 60, 1), "cycles": cycles,
              "failures": failures, **proc_stats(pid, port), "db": db_sizes(db_file),
              "docker": docker_stats(),
              "ru_maxrss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        samples.append(st)
        tl.write("sample", **st)
        print(f"[soak] sample {st['elapsed_min']}min cycles={cycles} fds={st['fds']} "
              f"tcp={st['tcp_to_flagsmith']} rss_kb={st['rss_kb']} db={st['db']['db']} "
              f"wal={st['db']['wal']} pg={st['docker'].get('pg_connections')}", flush=True)

    try:
        while time.monotonic() < t_end:
            c0 = time.monotonic()
            if c0 >= next_hb:
                try:
                    r = heartbeat_probe(settings, feats, cycles, args.heartbeat_per_flag_sleep)
                    ok = r["max_lock_age"] is not None and r["max_lock_age"] < r["stale_threshold"] \
                        and r["held_seconds"] > r["stale_threshold"]
                    r["ok"] = ok
                    hb_results.append(r)
                    hb_probes += 1
                    tl.write("heartbeat_probe", **r)
                    print(f"[soak] heartbeat probe {r}", flush=True)
                    if not ok:
                        failures += 1
                except Exception as e:
                    failures += 1
                    tl.write("heartbeat_error", error=repr(e))
                    print(f"[soak] heartbeat probe ERROR {e!r}", flush=True)
                next_hb = time.monotonic() + args.heartbeat_every_seconds
            try:
                one_cycle(settings, feats, cycles)
                cycles += 1
                consecutive_fail = 0
                cycle_lat.append(time.monotonic() - c0)
            except Exception as e:
                failures += 1
                consecutive_fail += 1
                tl.write("cycle_error", cycle=cycles, error=repr(e))
                print(f"[soak] cycle {cycles} ERROR {e!r}", flush=True)
                if consecutive_fail >= 5:
                    print("[soak] 5 consecutive failures; aborting", flush=True)
                    exit_code = 2
                    break
                time.sleep(5)
            if time.monotonic() >= next_sample:
                take_sample()
                next_sample += args.sample_seconds
            sleep_for = args.cycle_seconds - (time.monotonic() - c0)
            if sleep_for > 0:
                time.sleep(min(sleep_for, max(0.0, t_end - time.monotonic())))
    except KeyboardInterrupt:
        exit_code = 130
    finally:
        take_sample()
        elapsed = time.monotonic() - t_start

    chk = Store(str(db_file))
    try:
        integrity = chk._c.execute("PRAGMA integrity_check").fetchone()[0]
        plans = chk._c.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
        locks_left = chk._c.execute("SELECT COUNT(*) FROM locks").fetchone()[0]
        states = dict(chk._c.execute("SELECT state, COUNT(*) FROM plans GROUP BY state").fetchall())
        chk._c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        chk.close()
    end_proc = proc_stats(pid, port)
    end_db = db_sizes(db_file)

    for _, fid in seeded:
        try:
            seed_client.api("DELETE", f"/projects/{settings.project_id}/features/{fid}/")
        except Exception as e:
            tl.write("cleanup_error", feature_id=fid, error=repr(e))
    seed_client.close()

    lat_sorted = sorted(cycle_lat)
    def pct(p: float) -> float:
        return round(lat_sorted[min(len(lat_sorted) - 1, int(p * len(lat_sorted)))], 3) if lat_sorted else 0.0
    fds = [s["fds"] for s in samples]
    tcp = [s["tcp_to_flagsmith"] for s in samples]
    rss = [s["rss_kb"] for s in samples]
    summary = {
        "started_utc": json.loads(tl_path.read_text().splitlines()[0])["t"],
        "ended_utc": now_iso(),
        "elapsed_seconds": round(elapsed, 1),
        "elapsed_hours": round(elapsed / 3600, 3),
        "full_cycles": cycles,
        "flagsmith_lifecycles": cycles * 2 * len(feats),
        "failures": failures,
        "heartbeat_probes": hb_probes,
        "heartbeat_results": hb_results,
        "cycle_latency_s": {"p50": pct(0.5), "p95": pct(0.95), "max": round(max(cycle_lat), 3) if cycle_lat else 0},
        "samples": len(samples),
        "fds": {"base": base_proc["fds"], "end": end_proc["fds"], "min": min(fds), "max": max(fds)},
        "tcp_to_flagsmith": {"base": base_proc["tcp_to_flagsmith"], "end": end_proc["tcp_to_flagsmith"],
                             "min": min(tcp), "max": max(tcp)},
        "rss_kb": {"base": base_proc["rss_kb"], "end": end_proc["rss_kb"], "min": min(rss), "max": max(rss)},
        "db_bytes": {"base": base_db, "end_before_checkpoint": samples[-1]["db"], "end_after_checkpoint": end_db},
        "docker_base": base_docker,
        "docker_end": samples[-1]["docker"],
        "sqlite": {"integrity_check": integrity, "plans": plans, "locks_left": locks_left, "plan_states": states},
        "exit_code": exit_code,
    }
    (out_dir / "soak_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    tl.write("end", **{k: v for k, v in summary.items() if k != "heartbeat_results"})
    print(json.dumps(summary, indent=2), flush=True)
    ok = (exit_code == 0 and failures == 0 and integrity == "ok" and locks_left == 0
          and summary["fds"]["end"] - summary["fds"]["base"] <= 2)
    return 0 if ok else (exit_code or 1)


if __name__ == "__main__":
    sys.exit(main())
