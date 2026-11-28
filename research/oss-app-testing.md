# OSS-app testing of Flag Promote — teammate handoff

Written 2026-11-28, revised same day: the campaign is now **two phases — agentic first, human last**. Phase 1 runs fully autonomously (browser automation included, no human in the loop); bugs get fixed; only after Phase 1's report is committed and green does Phase 2 (human click-through + human approvers) happen, as final validation and demo material.

Goal: the most *real* test we can run — take an actual open-source application, put its features behind Flagsmith flags in two environments, and operate releases purely through Flag Promote (plan → approve → apply → verify → undo), proving the promotion is visible in a running product, not just in API reads.

Submission deadline: Sat 29 Nov, 20:00 IST. Phase 1 ≈ 4–6 h agentic; Phase 2 ≈ 30 min human. Cut line if long: after Scenario 4.

## Rules (binding, same as CONTEXT.md)

- Clone the OSS app **OUTSIDE our repo** (side-by-side directory). Do NOT vendor its code into Falcons — commit only: your instrumentation as a patch file (`research/oss-app/instrumentation.patch`), a short setup doc, Playwright check scripts, screenshots, and the test report. Respect the app's licence (pick MIT/Apache).
- Never commit or echo Flagsmith keys; app configs read them from env vars.
- **Everything this campaign produces goes on its own branch, never main**: at the start, create `oss-app-testing` off the latest `origin/main`; all commits (instrumentation patch, Playwright scripts, screenshots, the report, and every bug fix) land there; push the branch and open a **draft PR** to main titled "OSS-app testing: findings and fixes". Do not push to main; do not merge the PR — it gets reviewed like PR #1 was.
- Flag Promote code is frozen for this exercise: you test, you don't refactor. REAL bugs found → verify on main (file:line), fix failing-test-first on the branch, own commit (never modify existing tests).
- Run your own local Flagsmith (README quickstart) — don't point at anyone's shared instance.
- **Browser automation is permitted and expected in Phase 1**: prefer scripted Playwright checks (assertable, repeatable, screenshot artifacts) over interactive browsing; an interactive browser tool is fine for exploration but every scenario's pass/fail must come from a committed script.
- **Agent-performed approvals are permitted in Phase 1 only** (lead-authorized for testing): the session may run `fp approve/reject --as <seeded identity>` itself, always with approver ≠ requester/editor. In Phase 2, approvals are performed by actual humans.

## Pick of app (choose one; recommendation first)

| App | Stack | Why / cost |
|---|---|---|
| **RealWorld "Conduit" (recommended)** — any maintained Python or Node implementation of the RealWorld spec | Flask/FastAPI/Express + provided frontend | A famous, genuinely real Medium-clone (auth, articles, comments, feeds) that's still small; MIT; features map perfectly onto flags; ~minutes to run |
| Miguel Grinberg's microblog | Flask | Tiniest credible option; SDK wiring in ~30 min; fewer visible features |
| Excalidraw | React/TS | Flashiest demo; bigger install, client-side SDK only |

Avoid cal.com / Medusa / Saleor class apps: multi-GB, hours of setup, no extra proof value.

## Instrumentation (the one code task)

Wire the Flagsmith SDK (server-side where possible) reading these flags — create them in **Source** env first via the dashboard or CLI, leave **Target** at safe defaults, so promotion has something real to move:

| Flag | Type | Gates | Exercises |
|---|---|---|---|
| `app_editor-v2` | bool + string value | New article editor banner/behaviour | Basic promote (flow 1) |
| `app_comments` | bool, tag `do-not-promote` | Comments on/off | Kill-switch refusal (flow 10) |
| `app_premium-banner` | bool + segment override `plan=premium` | Banner only for premium users | Segment copy + behavioural verify |
| `app_page-size` | int value | Feed page size | Value typing round-trip |
| `app_onboarding` | multivariate (A/B/C weights) | Signup variant | MV weight copy (flow 4) |
| `app_api-token` | string that LOOKS secret | (read, never shown) | Masking in plan/ledger (flow 33) |

Run the app **twice**: port 3001 with the Source env key ("staging app") and port 3002 with the Target env key ("prod app"). Same code, two environments — promotion visibility is just two rendered pages.

## Phase 1 — agentic scenarios (in order; pass/fail decided by Playwright assertions + screenshots, no human)

1. **Baseline:** staging app shows editor-v2 + premium banner; prod app shows old everything. Screenshot both.
2. **The money shot:** request promotion of `app_editor-v2` + `app_premium-banner` via MCP (agent requester) → agent approves via CLI as a different seeded identity → apply → **Playwright reloads the prod app: features assert present**. Premium check: a `plan=premium` session sees the banner in prod; a free session doesn't. `verify`'s claims must agree with the rendered truth.
3. **Kill-switch:** batch-promote everything → `app_comments` is refused; prod comments unchanged in the browser. Then `--include` with explicit (agent) approval → it moves.
4. **Undo:** `undo` the scenario-2 plan, different approver identity, apply → **prod page reverts** on reload. (Cut line if time is short.)
5. **Drift refusal:** edit `app_page-size` in the prod dashboard via API, then try applying a pre-drift plan → VOIDED "target changed"; re-plan shows the drift.
6. **Masking:** plan touching `app_api-token` shows `(sensitive value)` in CLI, MCP and ledger; the app still works (real value served by Flagsmith); the real value appears in NO committed artifact or screenshot.
7. **Value/MV integrity:** promote `app_page-size` and `app_onboarding`; prod page size changes; variant distribution roughly matches weights over ~50 fresh identities.

8. **Scheduled go-live (new, PR #2):** plan `app_banner-copy`-class change with `not_before` a couple of minutes out → approve → confirm apply refuses to run early → run `fp run-due --as scheduler` after the time passes (or let `fp scheduler` fire) → **prod page changes with nobody touching apply**. Also assert: `run-due` is idempotent on re-run, and a drift introduced between approval and due time VOIDs instead of applying.

**Then fix:** every finding verified against main's code (file:line) and fixed failing-test-first **on the `oss-app-testing` branch** before the report is finalized. Phase 1 ends with the report committed on the branch, the draft PR open, and the full suite green on the branch.

## Acceptance criteria

Every scenario: (a) rendered app behaviour matches the plan's promise (Playwright assertion), (b) `verify`'s verdict matches the rendered truth, (c) ledger row complete (hash, approver, undo link). Any mismatch between verify and the browser is a **finding** — that's the whole point of using a real app.

## Phase 2 — human validation (ONLY after Phase 1 report is committed and bugs fixed)

Humans re-run scenarios 2 and 4 by hand: a teammate clicks through both app tabs, and real people perform the approvals (requester ≠ approver). Purpose: final confidence plus demo footage — this is the take to record for the video. Checklist lives in the Phase 1 report's last section; do not start it earlier.

## Report back (commit to Falcons)

`research/oss-app-report.md`: app + commit SHA used, the patch, per-scenario PASS/FAIL with screenshot paths, every finding with severity and its fix commit, the paragraph "what did the real app catch that the 250-test suite didn't?" (an honest "nothing" is itself a strong claim), and the Phase 2 human checklist at the end.

## Paste-ready kickoff prompt

> Read research/oss-app-testing.md in https://github.com/MannJain1609/Falcons and execute its Phase 1 exactly and fully autonomously — do not wait for a human at any step. Set up your own prerequisites (clone Falcons, gh auth, Docker, local Flagsmith per README, uv sync, suite green baseline). FIRST create the branch `oss-app-testing` off the latest origin/main — every commit this campaign makes (instrumentation patch, Playwright scripts, screenshots, bug fixes, the report) goes on that branch; NEVER push to main, never merge. Push the branch early and open a draft PR to main titled "OSS-app testing: findings and fixes". Clone the chosen OSS app OUTSIDE the repo and instrument it per the flag table. Browser automation is permitted and expected: write Playwright scripts for every scenario's checks, saving screenshots as artifacts. You may perform approvals yourself via `fp approve/reject --as <seeded identity>` with approver ≠ requester (Phase 1 authorization). Work scenarios 1→8 in order (8 covers the newly merged scheduled apply: early-run refusal, due-time go-live via `fp run-due`, idempotent re-run, drift-voids-before-due); every REAL bug found gets verified against main's code (file:line), fixed failing-test-first on the branch, with the full suite green before each push. Follow the rules section strictly: no vendoring, no keys or secret values in any committed artifact or screenshot, no Flag Promote refactors beyond bug fixes. Finish by committing research/oss-app-report.md on the branch (per-scenario results, findings with fix commits, the "what did the real app catch" paragraph, and the Phase 2 human checklist) and updating the draft PR description with the summary. Do NOT perform Phase 2 — it is explicitly reserved for humans after your report lands. If a scenario cannot run, record why rather than improvising around it.
