"""T5 short soak + backup/restore drill against the live Flagsmith.

Runs full lifecycles (plan → approve → apply → verify → undo → approve → apply) for
`--minutes`, tracking per-cycle latency, open file descriptors, max RSS and DB/WAL size;
then takes an online backup (sqlite3 backup API, safe with WAL) WHILE a writer is active,
restores it and checks integrity + row counts. Prints a summary only (no secrets).
Usage: uv run python scripts/soak.py --minutes 10
"""
from __future__ import annotations

import argparse
import os
import resource
import sqlite3
import statistics
import tempfile
import threading
import time
import uuid
from pathlib import Path

from flagpromote import apply as apply_mod
from flagpromote import undo as undo_mod
from flagpromote import verify as verify_mod
from flagpromote.approval import approve
from flagpromote.client import FlagsmithClient
from flagpromote.config import Settings
from flagpromote.planner import EnvRef, build_plan
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")


def fds() -> int:
    return len(os.listdir("/dev/fd"))


def sizes(db: Path) -> tuple[int, int]:
    wal = Path(str(db) + "-wal")
    return db.stat().st_size, (wal.stat().st_size if wal.exists() else 0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=10)
    ap.add_argument("--flags", type=int, default=3)
    a = ap.parse_args()
    s = Settings.from_env()
    tmp = Path(tempfile.mkdtemp(prefix="fp-soak-"))
    db = tmp / "soak.db"
    store = Store(str(db))
    c = FlagsmithClient(s, auth="token")
    src, tgt = EnvRef(key=s.source_env_key, id=s.source_env_id), EnvRef(key=s.target_env_key, id=s.target_env_id)
    uid = uuid.uuid4().hex[:6]
    feats = []
    try:
        for i in range(a.flags):
            f = c.create_feature(s.project_id, f"fp_soak_{uid}_{i}")
            feats.append(f)
            c.patch_flag(s.target_env_key, f["id"], {"environment_default": {"enabled": False,
                         "value": {"type": "string", "value": "base"}}})
        names = [f["name"] for f in feats]
        lat, fd_series, errors, cycles = [], [], [], 0
        fd0, t_end = fds(), time.time() + a.minutes * 60
        while time.time() < t_end:
            cycles += 1
            t0 = time.time()
            try:
                for f in feats:   # new source value each cycle so every plan has work
                    c.patch_flag(s.source_env_key, f["id"], {"environment_default": {"enabled": True,
                                 "value": {"type": "string", "value": f"c{cycles}"}}})
                p = build_plan(c, store, source=src, target=tgt, requester="mann", reason="soak",
                               feature_names=names)
                approve(store, p.plan_id, "siddhesh", approvers=APV)
                r = apply_mod.apply_plan(c, store, p.plan_id, actor="siddhesh")
                assert r.state == "APPLIED", r.message
                v = verify_mod.verify_plan(c, store, p.plan_id)
                assert v.state == "VERIFIED", v
                u = undo_mod.build_undo_plan(c, store, p.plan_id, requester="mann", reason="soak")
                approve(store, u.plan_id, "vedang", approvers=APV)
                assert apply_mod.apply_plan(c, store, u.plan_id, actor="vedang").state == "APPLIED"
            except Exception as e:
                errors.append(f"cycle {cycles}: {type(e).__name__}: {str(e)[:120]}")
            lat.append(time.time() - t0)
            fd_series.append(fds())
        db_sz, wal_sz = sizes(db)
        rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024)  # macOS: bytes
        q = statistics.quantiles(lat, n=20) if len(lat) >= 20 else [max(lat)] * 19
        print(f"SOAK minutes={a.minutes} cycles={cycles} errors={len(errors)}")
        print(f"  latency/cycle s: p50={statistics.median(lat):.2f} p95={q[18]:.2f} max={max(lat):.2f}"
              f" first10={statistics.mean(lat[:10]):.2f} last10={statistics.mean(lat[-10:]):.2f}")
        print(f"  fds: start={fd0} end={fd_series[-1]} max={max(fd_series)}")
        print(f"  maxrss={rss_mb:.0f}MB db={db_sz/1024:.0f}KB wal={wal_sz/1024:.0f}KB "
              f"plans={store._c.execute('select count(*) from plans').fetchone()[0]}")
        for e in errors[:5]:
            print("  ERR", e)

        # --- backup / restore drill with a concurrent writer ---
        stop = threading.Event()

        def writer():
            w = Store(str(db))
            n = 0
            while not stop.is_set():
                w.add_journal(p.plan_id, "NOTE", detail=f"drill {n}")
                n += 1

        th = threading.Thread(target=writer)
        th.start()
        time.sleep(0.5)
        bak = tmp / "backup.db"
        with sqlite3.connect(bak) as dst:
            sqlite3.connect(db).backup(dst)
        stop.set()
        th.join()
        r = sqlite3.connect(bak)
        ok = r.execute("pragma integrity_check").fetchone()[0]
        counts = {t: r.execute(f"select count(*) from {t}").fetchone()[0]
                  for t in ("plans", "plan_items", "snapshots", "approvals", "journal")}
        restored = Store(str(bak))
        st = restored.get_plan(p.plan_id)["state"]
        print(f"BACKUP integrity={ok} counts={counts} restored_plan_state={st}")
    finally:
        for f in feats:
            try:
                c.api("DELETE", f"/projects/{s.project_id}/features/{f['id']}/")
            except Exception:
                pass
        c.close()


if __name__ == "__main__":
    main()
