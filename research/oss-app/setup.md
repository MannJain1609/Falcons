# OSS-app testing — environment setup

How to reproduce the Flag Promote OSS-app test campaign: a real open-source web app
(Miguel Grinberg's **microblog**, MIT) instrumented with the Flagsmith server-side SDK,
run as two instances (staging/Source and prod/Target), driven end-to-end through Flag
Promote and asserted with Playwright.

Nothing from the app is vendored into this repo. The only committed artifacts are in
`research/oss-app/`: this doc, `instrumentation.patch`, `seed_app_flags.py`,
`requirements-microblog.txt`, `scenarios/`, `screenshots/`, and the report at
`research/oss-app-report.md`.

## 1. Prerequisites

- Local Flagsmith OSS (2.295.x) on `http://localhost:8000` (Docker), with the project +
  Source/Target environments already configured in the Falcons repo `.env`
  (`SOURCE_ENV_KEY` / `TARGET_ENV_KEY` etc.). Flag Promote reads the same `.env`.
- Python 3.12 and `uv` for the Falcons repo (Flag Promote + Playwright run in this venv).
- The Falcons repo checked out on branch `oss-app-testing`.

## 2. Clone and instrument the app (outside this repo)

```bash
# side-by-side with the Falcons repo, NOT inside it
git clone https://github.com/miguelgrinberg/microblog ~/oss-microblog
cd ~/oss-microblog
python3 -m venv .venv && . .venv/bin/activate
pip install -r /path/to/falcons/research/oss-app/requirements-microblog.txt
# (requirements-microblog.txt = microblog's reqs with multidict unpinned for py3.12,
#  plus the `flagsmith` SDK)

# apply the instrumentation (adds a public, flag-driven /promo page)
git apply /path/to/falcons/research/oss-app/instrumentation.patch
flask db upgrade            # microblog's normal first-run step
```

The instrumentation adds:
- `app/flagsmith_ext.py` — a lazy Flagsmith SDK client keyed by `FLAGSMITH_ENVIRONMENT_KEY`.
- `app/promo/` + `app/templates/promo.html` — a login-free `/promo` page whose entire
  content is driven by six flags, each node carrying a stable `data-testid`.
- a 3-line blueprint registration in `app/__init__.py`.

The `app_api-token` flag is read server-side and **never** rendered — the page shows only a
`(hidden)`/`(none)` marker — so masking can be proven end to end.

## 3. Seed the six flags

From the Falcons repo (Source=new, Target=old so promotion has something to move):

```bash
uv run python research/oss-app/seed_app_flags.py
```

| flag | type | Source (new) | Target (old) | exercises |
|------|------|--------------|--------------|-----------|
| `app_editor-v2` | bool+string | on, "Editor v2 …" | off, "(coming soon)" | basic promote |
| `app_comments` | bool (do-not-promote) | on | off | kill-switch refusal |
| `app_premium-banner` | bool+segment | seg `plan=premium` on | none | segment-override promote |
| `app_page-size` | integer | 10 | 3 | value typing round-trip |
| `app_onboarding` | multivariate | A/B/C = 20/40/40 | 100/0/0 | MV weight promote |
| `app_api-token` | secret string | `sk_live_…_FAKEKEY` | "disabled" | masking |

`seed_app_flags.py` is idempotent (deletes and recreates the `app_`-prefixed flags +
`app_premium` segment each run); every scenario reseeds first, so they are independent and
rerunnable in any order.

> The only secret-looking literal committed anywhere is the synthetic, non-functional
> `sk_live_…_FAKEKEY` fixture in `seed_app_flags.py`; it exists solely to drive the masking
> test. No real Flagsmith keys or real secret values are committed or screenshotted.

## 4. Run the two app instances

Keys are read from the Falcons `.env` at launch — never hard-coded:

```bash
cd ~/oss-microblog
# staging / Source
FLAGSMITH_API_URL=<...> FLAGSMITH_ENVIRONMENT_KEY=<SOURCE_ENV_KEY> APP_ENV_LABEL=staging \
  .venv/bin/python -m flask --app microblog run --port 3001 --no-reload &
# prod / Target
FLAGSMITH_API_URL=<...> FLAGSMITH_ENVIRONMENT_KEY=<TARGET_ENV_KEY> APP_ENV_LABEL=prod \
  .venv/bin/python -m flask --app microblog run --port 3002 --no-reload &
```

`http://localhost:3001/promo` renders the Source state, `http://localhost:3002/promo` the
Target state.

## 5. Run the scenarios

From the Falcons repo venv (Playwright chromium installed via `uv run playwright install`):

```bash
uv run python research/oss-app/scenarios/run_scenarios.py all   # or: 1  /  2,3,4
```

Each scenario prints per-check PASS/FAIL and the process exits non-zero if any check
failed. Screenshots land in `research/oss-app/screenshots/`. Scenario 8 (scheduled apply)
sleeps ~75 s waiting for a `--not-before` time to pass, then fires `fp run-due`; run it on
its own if you don't want to wait inside an `all` run.

See `research/oss-app-report.md` for results and findings.
