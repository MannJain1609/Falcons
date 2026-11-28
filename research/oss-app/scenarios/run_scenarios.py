#!/usr/bin/env python
"""OSS-app (microblog) test scenarios for Flag Promote.

Each scenario reseeds both environments to the known baseline (Source=new, Target=old),
drives Flag Promote through the real `fp` CLI, and asserts the result against the two
running app instances (:3001 staging / Source key, :3002 prod / Target key) using
Playwright, plus stdlib HTTP sampling for multivariate distribution. Pass/fail is printed
per check; the process exit code is 0 only if every check in the selected scenario passed.

    uv run python research/oss-app/scenarios/run_scenarios.py <1..8|all>

Actors (seeded approver allowlist): requester=mann, approver/applier=siddhesh,
undo-requester=vedang — approver always differs from requester (separation of duties).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))                 # scenarios/ (harness)
sys.path.insert(0, str(HERE.parents[1]))             # research/oss-app/ (seed_app_flags)

import harness as h                                   # noqa: E402
import seed_app_flags                                 # noqa: E402

REQ, APP, UNDO = "mann", "siddhesh", "vedang"
SECRET_LITERAL = "sk_live_4eC39HqLyjWDarjtT1zdp7dc_FAKEKEY"   # synthetic fixture, never real


def reseed() -> None:
    print("  · reseeding baseline (Source=new, Target=old) ...")
    seed_app_flags.main()


def _newest_plan(kind: str | None = None, requester: str | None = None) -> dict | None:
    rows = sorted(
        (r for r in h.fp_rows("ledger")
         if (kind is None or r["kind"] == kind)
         and (requester is None or r["requester"] == requester)),
        key=lambda r: r["created_at"])
    return rows[-1] if rows else None


# ---------------------------------------------------------------------------
def s1(c: h.Checks) -> int:
    """Baseline: staging shows the new features, prod shows the old ones; the secret
    flag is read server-side and never rendered."""
    reseed()
    with h.Browser() as b:
        st = b.load(h.STAGING + "?plan=premium")
        pr = b.load(h.PROD + "?plan=premium")
        st.shot("s1_staging.png"); pr.shot("s1_prod.png")

        c.check(st.testid("env-label") == "Environment: staging", "staging env label")
        c.check(pr.testid("env-label") == "Environment: prod", "prod env label")

        c.check(st.present("editor-v2") and "Editor v2" in (st.testid("editor-v2") or ""),
                "staging: editor-v2 banner on (new)")
        c.check(not pr.present("editor-v2"), "prod: editor-v2 banner off (old)")

        c.check(st.present("comments"), "staging: comments on (new)")
        c.check(not pr.present("comments"), "prod: comments off (old)")

        c.check(st.present("premium-banner"), "staging: premium banner on for plan=premium (new seg)")
        c.check(not pr.present("premium-banner"), "prod: premium banner off even for premium (old)")

        c.check(st.testid("page-size") == "10" and st.count("feed-item") == 10,
                "staging: page-size 10 -> 10 feed items (int typing)")
        c.check(pr.testid("page-size") == "3" and pr.count("feed-item") == 3,
                "prod: page-size 3 -> 3 feed items (int typing)")

        c.check(st.testid("api-token") == "(hidden)", "staging: api-token present but hidden")
        c.check(SECRET_LITERAL not in st.html() and SECRET_LITERAL not in pr.html(),
                "secret flag value never rendered in either app")

    prod_mv = h.sample_onboarding(h.PROD, 40)
    c.check(set(prod_mv) == {"A"}, f"prod MV baseline: everyone variant A (got {dict(prod_mv)})")
    return c.done()


def s2(c: h.Checks) -> int:
    """Basic promote: editor-v2 + premium-banner (incl. its segment override) from a
    requester plan, out-of-band approval by a different actor, apply, verify; prod then
    matches staging for those two flags."""
    reseed()
    pid, payload = h.plan_id_of("-r", REQ, "--reason", "ship editor-v2 + premium banner",
                                "-f", "app_editor-v2", "-f", "app_premium-banner")
    c.check(pid is not None, "plan created")
    c.check(payload["summary"]["changing"] == 2, f"2 flags changing (got {payload['summary']})")
    feats = {ch["feature"] for ch in payload["changes"]}
    c.check(feats == {"app_editor-v2", "app_premium-banner"}, f"both flags in changes ({feats})")

    # separation of duties: the requester cannot approve their own (still-PLANNED) plan
    self_appr = h.fp("approve", pid, "--as", REQ)
    c.check(self_appr.returncode != 0 and "separation of duties" in self_appr.stderr,
            "requester cannot self-approve (separation of duties)")

    appr = h.fp("approve", pid, "--as", APP)
    c.check(appr.returncode == 0 and "APPROVED" in appr.stdout, f"approved by {APP}")

    ap = h.fp_json("apply", pid, "--as", APP)
    c.check(ap["state"] == "APPLIED", f"applied (state={ap['state']})")

    vr = h.fp("verify", pid)
    c.check(vr.returncode == 0, "verify passes")

    with h.Browser() as b:
        pr = b.load(h.PROD + "?plan=premium")
        pr.shot("s2_prod_after.png")
        c.check(pr.present("editor-v2") and "Editor v2" in (pr.testid("editor-v2") or ""),
                "prod now shows editor-v2 (promoted)")
        c.check(pr.present("premium-banner"), "prod now shows premium banner for plan=premium (seg promoted)")
        # fresh identifier (no persisted plan trait) must not match the premium segment
        anon = b.load(h.PROD + "?uid=s2-anon-fresh")
        c.check(not anon.present("premium-banner"), "prod premium banner still gated (anon sees nothing)")
    return c.done()


def s3(c: h.Checks) -> int:
    """Batch promote by tag: `--tag oss-batch` pulls every app_ flag; the do-not-promote
    comments flag is refused by design; `--include` force-promotes it."""
    reseed()
    pid1, payload = h.plan_id_of("-r", REQ, "--reason", "batch promote oss-batch", "--tag", "oss-batch")
    refused = {r["feature"] for r in payload.get("refusals", [])}
    c.check("app_comments" in refused, f"comments refused (do-not-promote): refusals={refused}")
    c.check(payload.get("partial", "").startswith("PARTIAL"), f"partial banner shown ({payload.get('partial')})")
    # free the flags so the second (overlapping) plan does not clash
    c.check(h.fp("withdraw", pid1, "--as", REQ).returncode == 0, "first batch plan withdrawn")

    pid2, inc = h.plan_id_of("-r", REQ, "--reason", "batch incl comments",
                             "--tag", "oss-batch", "--include", "app_comments")
    inc_feats = {ch["feature"] for ch in inc["changes"]}
    c.check("app_comments" in inc_feats, f"--include force-promotes comments ({inc_feats})")
    c.check("app_comments" not in {r["feature"] for r in inc.get("refusals", [])},
            "comments no longer in refusals once included")
    h.fp("withdraw", pid2, "--as", REQ)   # cleanup: leave no pending plan behind
    return c.done()


def s4(c: h.Checks) -> int:
    """Undo: promote editor-v2, apply/verify, then build+approve+apply an undo plan
    (different requester) that restores prod exactly from the pre-apply snapshot."""
    reseed()
    pid, _ = h.plan_id_of("-r", REQ, "--reason", "promote editor-v2 to undo", "-f", "app_editor-v2")
    h.fp("approve", pid, "--as", APP)
    ap = h.fp_json("apply", pid, "--as", APP)
    c.check(ap["state"] == "APPLIED", "editor-v2 promoted")
    with h.Browser() as b:
        c.check(b.load(h.PROD).present("editor-v2"), "prod shows editor-v2 before undo")

    u = h.fp("undo", pid, "--as", UNDO, "--reason", "rollback editor-v2")
    c.check(u.returncode == 0, "undo plan built")
    undo_row = _newest_plan(kind="undo", requester=UNDO)
    c.check(undo_row is not None, "undo plan found in ledger")
    uid = undo_row["id"]
    h.fp("approve", uid, "--as", APP)
    uap = h.fp_json("apply", uid, "--as", APP)
    c.check(uap["state"] == "APPLIED", f"undo applied (state={uap['state']})")

    orig_state = next((r["state"] for r in h.fp_rows("ledger") if r["id"] == pid), None)
    c.check(orig_state == "UNDONE", f"original plan flipped to UNDONE (got {orig_state})")

    with h.Browser() as b:
        pr = b.load(h.PROD)
        pr.shot("s4_prod_after_undo.png")
        c.check(not pr.present("editor-v2"), "prod editor-v2 reverted after undo")
    return c.done()


def s5(c: h.Checks) -> int:
    """Drift refusal: plan page-size, then a racing dashboard edit changes prod out of
    band; apply re-reads both sides and VOIDS rather than clobbering the change."""
    reseed()
    pid, _ = h.plan_id_of("-r", REQ, "--reason", "promote page-size 3->10", "-f", "app_page-size")
    h.fp("approve", pid, "--as", APP)
    h.drift_target("app_page-size", enabled=True, value="7", vtype="integer")   # out-of-band edit
    with h.Browser() as b:
        c.check(b.load(h.PROD).testid("page-size") == "7", "out-of-band drift visible in prod (7)")

    ap = h.fp_json("apply", pid, "--as", APP)
    c.check(ap["state"] == "VOIDED", f"apply VOIDED on target drift (state={ap['state']})")
    with h.Browser() as b:
        pr = b.load(h.PROD); pr.shot("s5_prod_voided.png")
        c.check(pr.testid("page-size") == "7", "prod drift NOT clobbered (still 7, not 10)")
        c.check(pr.count("feed-item") == 7, "feed reflects the preserved out-of-band value")
    return c.done()


def s6(c: h.Checks) -> int:
    """Secret masking: promote the api-token flag; the secret-looking value is masked in
    the plan JSON and absent from the ledger, yet the real value lands in prod and is
    still never rendered by the app."""
    reseed()
    pid, payload = h.plan_id_of("-r", REQ, "--reason", "promote api-token", "-f", "app_api-token")
    import json as _json
    blob = _json.dumps(payload)
    c.check(SECRET_LITERAL not in blob, "raw secret absent from plan JSON")
    c.check("(sensitive value)" in blob, "secret value masked in plan JSON")

    led = h.fp("ledger", "--json")
    c.check(SECRET_LITERAL not in led.stdout, "raw secret absent from ledger output")

    h.fp("approve", pid, "--as", APP)
    ap = h.fp_json("apply", pid, "--as", APP)
    c.check(ap["state"] == "APPLIED", "api-token promoted")
    with h.Browser() as b:
        pr = b.load(h.PROD); pr.shot("s6_prod_after.png")
        c.check(pr.testid("api-token") == "(hidden)", "prod api-token present but hidden")
        c.check(SECRET_LITERAL not in pr.html(), "real secret never rendered by app after promote")
    return c.done()


def s7(c: h.Checks) -> int:
    """Value + MV promote: page-size (integer round-trip) and onboarding (multivariate
    weights) together; prod feed resizes to 10 and the MV distribution shifts from 100% A
    to the Source ~20/40/40 split."""
    reseed()
    pid, payload = h.plan_id_of("-r", REQ, "--reason", "promote page-size + onboarding",
                                "-f", "app_page-size", "-f", "app_onboarding")
    c.check(payload["summary"]["changing"] == 2, f"2 flags changing ({payload['summary']})")
    h.fp("approve", pid, "--as", APP)
    ap = h.fp_json("apply", pid, "--as", APP)
    c.check(ap["state"] == "APPLIED", "promoted page-size + onboarding")

    with h.Browser() as b:
        pr = b.load(h.PROD); pr.shot("s7_prod_after.png")
        c.check(pr.testid("page-size") == "10" and pr.count("feed-item") == 10,
                "prod page-size now 10 -> 10 feed items")
        c.check(pr.present("onboarding"), "prod renders an onboarding variant")

    mv = h.sample_onboarding(h.PROD, 60)
    c.check({"A", "B", "C"} <= set(mv), f"all three MV variants now served in prod ({dict(mv)})")
    c.check(mv["A"] < mv["B"] + mv["C"], f"A is the minority after promote ({dict(mv)})")
    return c.done()


def s8(c: h.Checks) -> int:
    """Scheduled apply: early apply is refused and run-due skips a not-yet-due plan; once
    the --not-before time passes, run-due fires it unattended (idempotent on re-run); a
    plan whose target drifts before its due time VOIDS instead of clobbering."""
    reseed()
    LEAD = 75
    nb = h.iso_in(LEAD)
    # B: will fire cleanly at due time. C: target will drift before due -> must VOID.
    pidB, payB = h.plan_id_of("-r", REQ, "--reason", "scheduled editor-v2",
                              "-f", "app_editor-v2", "--not-before", nb)
    pidC, payC = h.plan_id_of("-r", REQ, "--reason", "scheduled page-size",
                              "-f", "app_page-size", "--not-before", nb)
    c.check(payB.get("not_before") and payC.get("not_before"), "both plans carry a not_before")
    h.fp("approve", pidB, "--as", APP)
    h.fp("approve", pidC, "--as", APP)

    early = h.fp("apply", pidB, "--as", APP)
    c.check(early.returncode != 0 and "scheduled" in (early.stderr + early.stdout),
            "early manual apply refused (scheduled: not before)")
    rd_early = h.fp("run-due", "--as", "scheduler")
    c.check("no scheduled plans are due" in rd_early.stdout, "run-due skips not-yet-due plans")
    with h.Browser() as b:
        c.check(not b.load(h.PROD).present("editor-v2"), "prod unchanged before due time")

    h.drift_target("app_page-size", enabled=True, value="7", vtype="integer")  # drift C before it fires

    waited = 0
    while waited < LEAD + 20:
        if h.datetime.now(h.timezone.utc) >= h.datetime.fromisoformat(nb):
            break
        time.sleep(5); waited += 5
    time.sleep(3)  # cushion past the boundary

    rd = h.fp("run-due", "--as", "scheduler")
    out = rd.stdout
    c.check(f"{pidB}: APPLIED" in out, f"due plan B fired via run-due ({out.strip()!r})")
    c.check(f"{pidC}: VOIDED" in out, f"drifted plan C voided at fire time ({out.strip()!r})")
    with h.Browser() as b:
        pr = b.load(h.PROD); pr.shot("s8_prod_after_due.png")
        c.check(pr.present("editor-v2"), "prod shows editor-v2 after unattended go-live")
        c.check(pr.testid("page-size") == "7", "voided plan did not clobber the drifted page-size")

    rd2 = h.fp("run-due", "--as", "scheduler")
    c.check("no scheduled plans are due" in rd2.stdout,
            "idempotent: re-running run-due fires nothing (B applied, C voided)")
    return c.done()


SCENARIOS = {1: s1, 2: s2, 3: s3, 4: s4, 5: s5, 6: s6, 7: s7, 8: s8}


def main() -> int:
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    which = list(SCENARIOS) if arg == "all" else [int(x) for x in arg.split(",")]
    rc = 0
    for n in which:
        print(f"\n### Scenario {n} ###")
        rc |= SCENARIOS[n](h.Checks(str(n)))
    print(f"\n==== OVERALL: {'PASS' if rc == 0 else 'FAIL'} ====")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
