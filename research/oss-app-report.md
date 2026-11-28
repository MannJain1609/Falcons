# OSS-app testing — findings and results

Flag Promote exercised end-to-end against a **real** open-source web app
(Miguel Grinberg's *microblog*, Flask/Jinja, MIT), instrumented with the Flagsmith
server-side SDK and run as two live instances — `:3001` (staging / Source key) and
`:3002` (prod / Target key). Every pass/fail below comes from a committed script
(`research/oss-app/scenarios/run_scenarios.py` + `harness.py`) that drives the real `fp`
CLI and asserts the rendered HTML with Playwright. Setup is in
`research/oss-app/setup.md`; this is **Phase 1** (fully agentic — agent-performed
approvals, with approver ≠ requester). Phase 2 (human validation) is the checklist at the
end and has **not** been performed.

- **Result: 8/8 scenarios PASS, 60/60 checks.**
- Flag Promote code was **not modified** — it was tested, not refactored.
- Full product test suite after the campaign: **253 passed, 3 skipped** (`uv run pytest`).
- One **confirmed pre-existing finding** (Flow-14 recency false-positive) is reported
  below; it was deliberately **not** fixed because a decision on it is already pending.

## Scenarios

| # | Scenario | Checks | What it proves | Screenshot(s) |
|---|----------|:------:|----------------|---------------|
| 1 | Baseline | 13/13 | Staging renders the new features, prod the old; integer typing (10 vs 3 feed items) survives the SDK; segment-gated premium banner; MV = 100% A in prod; the secret flag is read server-side and never appears in either page's HTML. | `s1_staging.png`, `s1_prod.png` |
| 2 | Basic promote (editor-v2 + premium-banner, incl. segment override) | 10/10 | Requester cannot self-approve (separation of duties); a different allowlisted actor approves; apply + verify; prod then shows the editor banner and the premium banner **for `plan=premium` only** (a fresh anon identity still sees nothing — the segment override promoted, not a blanket enable). | `s2_prod_after.png` |
| 3 | Batch promote by tag + kill-switch | 5/5 | `--tag oss-batch` scopes all six flags; the `do-not-promote`-tagged `app_comments` is **refused** by design (PARTIAL banner: 1 excluded, 5 included); `--include app_comments` force-promotes it and it leaves the refusals list. | — (plan-time, no app change) |
| 4 | Undo | 7/7 | Promote + apply editor-v2, then build an undo plan as a **different** requester, approve, apply; prod reverts exactly from the pre-apply snapshot and the original plan flips to `UNDONE`. | `s4_prod_after_undo.png` |
| 5 | Drift refusal | 4/4 | After approving a page-size promotion, a racing out-of-band edit changes prod (→7); apply re-reads both sides and **VOIDS** rather than clobbering — prod keeps the out-of-band value (feed shows 7 items, not 10). | `s5_prod_voided.png` |
| 6 | Secret masking | 6/6 | Promoting `app_api-token`: the `sk_live_…` value is **masked** in the plan JSON (`(sensitive value) #…`) and absent from `fp ledger` output; the real value still lands in prod yet is never rendered by the app. | `s6_prod_after.png` |
| 7 | Value + multivariate promote | 6/6 | page-size (integer round-trip → prod feed resizes to 10) and onboarding (MV weights) promoted together; behavioural sampling of 60 prod identities shows the distribution shift from 100% A to the Source ~20/40/40 split (all three variants served, A in the minority). | `s7_prod_after.png` |
| 8 | Scheduled apply | 9/9 | Early manual apply is refused (`scheduled: not before`) and `run-due` skips a not-yet-due plan; once `--not-before` passes, `run-due` fires it unattended (prod goes live); a second plan whose target drifted before its due time **VOIDS** at fire time instead of clobbering; re-running `run-due` is idempotent (nothing left due). | `s8_prod_after_due.png` |

Actors used (seeded allowlist): requester `mann`, approver/applier `siddhesh`,
undo-requester `vedang` — the approver always differs from the requester.

## Findings

### F1 — Flow-14 "target is newer" recency warning is a false-positive on every flag (CONFIRMED; fix deferred)

**What:** On a freshly seeded project, `fp diff --tag oss-batch` (and every `fp plan`)
emits the `target_newer` hotfix warning for **all** changing flags
(`app_editor-v2`, `app_premium-banner`, `app_page-size`, `app_onboarding`,
`app_api-token`), even though the Source feature-states were written *after* the Target
ones. The warning claims "target was updated more recently than source (possible hotfix)"
when it was not.

**Root cause:** `planner._target_is_newer` (`src/flagpromote/planner.py:66`) compares
`client.feature_state_meta(...).get("updated_at")` for source vs target
(`src/flagpromote/planner.py:204-206`). Flagsmith's `__future__` writes (the path Flag
Promote and the seed use) do **not** bump the `updated_at` on the *default* feature-state
row that `feature_state_meta` reads, so the comparison reflects feature-creation ordering
rather than the actual edits — producing a spurious "target newer" verdict.

**Impact:** advisory only. The warning is collapsed to a single plan-level
`warnings.target_newer` block (`src/flagpromote/render.py:82`) and does **not** block
approval or apply, so no scenario failed because of it. But it cries wolf on every
promotion, which erodes the signal it exists to give (a genuine prod hotfix).

**Why not fixed here:** a decision on this exact behavior is already pending with the
owner (it is a judgment call — e.g. switch to a version/`updated_at` source that
`__future__` writes actually bump, compare feature-state versions instead, or drop the
check). Per the campaign rule to record rather than improvise, and to avoid editing frozen
product code on a contested call, it is reported, not patched.

**Suggested failing-test-first (for whoever takes the fix):** seed Target then Source via
the `__future__` path and assert `build_plan(...)` yields **no** `TARGET_NEWER_WARNING`;
today that test would fail.

### N1 — Client API differs between branches (process note, not a product bug)

The seed/harness were first written against the `feature/tag-management` branch, whose
`FlagsmithClient` has `list_project_features()` / `list_tags()`. `origin/main` (the branch
under test, which carries scheduled apply) exposes only `list_features(env_id)` + the
generic `api()`. The **test scripts** were adapted to `origin/main`; no product change.
Flagged so the two client surfaces are reconciled when the branches merge.

## What did the real app catch that the 250-test suite didn't?

The unit/integration suite proves Flag Promote's internals in isolation — hashing, the
state machine, drift/void logic, masking, the scheduler — against mocked or fixture
Flagsmith data. Running a **real SDK-driven app on both sides** closed the loop the suite
can't: it proved the promoted config is the config an application actually *observes*.
Concretely, the live app surfaced things a self-contained suite structurally cannot:

- **Type fidelity through the SDK.** The suite checks that an integer flag's *value*
  round-trips in Flag Promote's own models; the app proved the Flagsmith **SDK** hands the
  server back an `int`, so `app_page-size` actually renders 10 vs 3 feed `<li>`s. A value
  that promoted "correctly" but deserialized as the string `"10"` would have passed the
  suite and broken the page.
- **Segment overrides are evaluated, not just copied.** The suite asserts the override
  object is written to Target. The app proved it **evaluates** as intended: a
  `plan=premium` identity sees the banner and a fresh anonymous identity does not — i.e.
  the promotion moved a *conditional* override, not a blanket enable.
- **Multivariate weights produce the intended distribution.** The suite compares weight
  numbers; sampling 60 real identities against the prod SDK proved the promoted weights
  actually redistribute traffic from 100% A to ~20/40/40 across A/B/C.
- **Masking holds at the boundary that matters.** The suite proves Flag Promote masks the
  secret in its own output. The app proved the end-to-end property teams care about: the
  real secret lands in prod and is used server-side, yet never reaches rendered HTML —
  masking in the tool and non-exposure in the consumer are two different guarantees, and
  only the app exercises the second.
- **Flagsmith persists identity traits.** Not a Flag Promote bug, but a real-world gotcha
  the live app forced us to confront: an identifier that was once given `plan=premium`
  keeps matching the segment on later trait-less requests. A mocked suite never sees this;
  it changes how you *verify* a segment promotion (use a fresh identity), and it is exactly
  the kind of surprise that makes humans distrust a "verified" banner.
- **Unattended go-live is real wall-clock.** Scenario 8 ran against the actual clock —
  early apply refused, `run-due` a no-op until the minute arrived, then an unattended
  prod flip — with a second scheduled plan **voiding** because prod drifted in the wait.
  The suite can fast-forward a fake clock; the app proved the cron-shaped trigger behaves
  under real time with a real drifting Target.

## Phase 2 — human validation checklist (NOT performed)

Reserved for a human; the agent performed the approvals in Phase 1.

- [ ] Re-run `run_scenarios.py all` on a clean seed; confirm 8/8, eyeball the 8 screenshots.
- [ ] In the Flagsmith UI, watch a promotion land (editor-v2) and confirm the audit log /
      versioning matches the `fp ledger` entry.
- [ ] Perform a **human** approval via the CLI as each of `siddhesh` / `mann` / `vedang`;
      confirm the separation-of-duties refusal when requester == approver.
- [ ] Decide F1 (recency warning): pick the fix direction, then fix it failing-test-first.
- [ ] Try a genuine hotfix scenario: edit Target in the UI *after* Source, confirm a
      *legitimate* "target newer" warning is distinguishable once F1 is resolved.
- [ ] Confirm no real secrets/keys appear in any committed artifact or screenshot.
- [ ] Review the draft PR; decide on merge (campaign branch is not to be merged by the agent).
