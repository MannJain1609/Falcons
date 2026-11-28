# OSS-app testing of Flag Promote — teammate handoff

Written 2026-11-28. Goal: the most *real* test we can run — take an actual open-source application, put its features behind Flagsmith flags in two environments, and operate releases purely through Flag Promote (plan → approve → apply → verify → undo), proving the promotion is visible in a running product, not just in API reads. Deliverables feed the demo and the README's evidence section.

Submission deadline: Sat 29 Nov, 20:00 IST. This whole exercise is sized at roughly 4–6 hours. If it runs long, the cut line is after Scenario 4.

## Rules (binding, same as CONTEXT.md)

- Clone the OSS app **OUTSIDE our repo** (side-by-side directory). Do NOT vendor its code into Falcons — commit only: your instrumentation as a patch file (`research/oss-app/instrumentation.patch`), a short setup doc, the test report, and (optional) a screen recording link. Respect the app's licence (pick MIT/Apache).
- Never commit or echo Flagsmith keys; app configs read them from env vars.
- Flag Promote code is frozen for this exercise: you test, you don't refactor. REAL bugs found → verify on main (file:line), fix failing-test-first, own commit, push (never modify existing tests).
- Run your own local Flagsmith (README quickstart) — don't point at anyone's shared instance.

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

Run the app **twice**: port 3001 with the Source env key ("staging app") and port 3002 with the Target env key ("prod app"). Same code, two environments — promotion visibility is just two browser tabs.

## Scenarios (in order; each = observed app behaviour, not API reads)

1. **Baseline:** staging app shows editor-v2 + premium banner; prod app shows old everything. Screenshot both.
2. **The money shot:** request promotion of `app_editor-v2` + `app_premium-banner` via MCP (agent requester) → approver (different person/identity) runs `fp approve` → apply → **refresh prod tab: features appear**. Premium check: a `plan=premium` user sees the banner in prod; a free user doesn't. Compare with `verify`'s claims — they must agree with what the browser shows.
3. **Kill-switch:** batch-promote everything → `app_comments` is refused; prod comments stay as they were. Then `--include` it with explicit approval → it moves.
4. **Undo:** `undo` the scenario-2 plan, second approver, apply → **prod tab reverts** on refresh. (Cut line if time is short.)
5. **Drift refusal:** hand-edit `app_page-size` in the prod dashboard, then try applying a pre-drift plan → VOIDED "target changed"; re-plan shows the drift.
6. **Masking:** plan touching `app_api-token` shows `(sensitive value)` in CLI, MCP and ledger; the browser app still works (real value served by Flagsmith).
7. **Value/MV integrity:** promote `app_page-size` and `app_onboarding`; prod app's page size changes; variant distribution roughly matches weights over ~50 fresh identities.

## Acceptance criteria

Every scenario: (a) app behaviour matches the plan's promise, (b) `verify`'s verdict matches the browser truth, (c) ledger row complete (hash, approver, undo link). Any mismatch between verify and the browser is a **finding** — that's the whole point of using a real app.

## Report back (commit to Falcons)

`research/oss-app-report.md`: app + commit SHA used, the patch, per-scenario PASS/FAIL with screenshots, every finding with severity, and one paragraph: "what did the real app catch that the 250-test suite didn't?" — even if the honest answer is "nothing", that's a strong claim for the README.

## Paste-ready kickoff prompt for your Claude session

> Read research/oss-app-testing.md in https://github.com/MannJain1609/Falcons and execute it exactly. Set up your own prerequisites (clone Falcons, gh auth, Docker, local Flagsmith per README, uv sync, suite green baseline). Clone the chosen OSS app OUTSIDE the repo. Follow the rules section strictly: no vendoring, no keys in git, no Flag Promote refactors; real bugs get verified on main and fixed failing-test-first. Work scenarios 1→7 in order, screenshot app states, and write research/oss-app-report.md with per-scenario results and findings. Commit and push only the allowed artifacts. If a scenario cannot run, record why rather than improvising around it. Ask me (the human driving) to click through the browser checks and to act as the second approver where needed.
