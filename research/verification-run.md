# Verification run — Flag Promote @ 490dd41

Independent, read-only verification (no source/test/doc edits). Date: 2026-11-27.

## Verdict: GREEN WITH CAVEATS
81/81 tests pass from a clean DB; demo runbook rehearsal matches. Caveats are README gaps (admin bootstrap) and cosmetic runbook drift (see below).

## Environment
- macOS (Darwin 24.6.0), Docker 28.5.1 (Desktop), 3.3 GiB free disk at start (images used ~0.9 GB).
- Images: docker.flagsmith.com/flagsmith/flagsmith:latest (544 MB, unpinned tag), postgres:15.5-alpine (350 MB).
- Python 3.12.12 (uv-managed, python3.12 not on PATH; `uv sync` handled it), mcp 2.3.0.
- Compose: `infra/flagsmith/docker-compose.yml`; api, task-processor, postgres all healthy.
- Fresh local creds minted (admin pw random, org/master key/envs created by setup_admin.py); .env is mode 600 and git-ignored. No secret values recorded here.

## Setup deviations / README gaps
1. **Admin user is never created by any documented step.** README says setup_admin.py "expects a one-time admin-user/password step" but gives no command. Required: write the password to the hard-coded `/tmp/fp_admin_pw.txt`, and register `admin@flagpromote.local` via `POST /api/v1/auth/users/` (works because ALLOW_REGISTRATION_WITHOUT_INVITE=true). I did this with a random password.
2. setup_admin.py hard-codes `/tmp/fp_admin_pw.txt` (password left on disk; delete after setup).
3. README quickstart omits `uv run python scripts/demo_seed.py` (only in docs/demo.md) and never mentions the demo needs it.
4. setup_admin.py names envs "Source"/"Target", while docs speak of staging/production (cosmetic; the seed works against them).
5. README says `python -I setup_admin.py`; used `python3 -I` (no `python` alias on macOS). Flagsmith image uses `:latest` (reproducibility risk).
6. Health: `/health` ready ~20s after `compose up`.

## Pytest (`uv run pytest -q`, clean DB, live Flagsmith)
| passed | failed | skipped | errors | runtime |
|---|---|---|---|---|
| 81 | 0 | 0 | 0 | 32.7 s |

No failures. No skips (live tests really ran against Flagsmith).

## Demo rehearsal (docs/demo.md, seeded via scripts/demo_seed.py)
Beat 1 `fp diff --tag release-42` (exit 2 confirmed):
```
PARTIAL: 1 excluded, 2 included
  ● demo_checkout-v2
      ~ enabled: False → True
      ~ value: string:'v1-flow' → string:'v2-flow'
      ＋ segment:demo_premium: None → {'priority': 1, 'enabled': True, 'value': "string:'v2-premium'", ...}
      ⚠ target was updated more recently than source (possible hotfix) ...
  ● demo_banner-copy  (~ enabled, ~ value, same ⚠)
  ⊘ demo_payouts: REFUSED — excluded: tagged ['do-not-promote'] (use --include to promote)
  = 1 flag(s) identical (no change): demo_pricing-tiers
summary: 2 changing · 1 no-op · 1 refused
```
Beat 2:
```
$ fp plan -r mann --reason "ship release-42 to prod" --tag release-42   -> plan 943d5a7837d5 (hash 34e8f1ead037)
$ fp approve 943d5a7837d5 --as mann      -> refused: separation of duties: the requester cannot approve their own plan
$ fp approve 943d5a7837d5 --as siddhesh  -> 943d5a7837d5: APPROVED by siddhesh (hash 34e8f1ead037)
```
Beat 3 (drift simulated by PATCHing demo_checkout-v2 on target via the API client):
```
$ fp apply 943d5a7837d5 --as siddhesh
943d5a7837d5: VOIDED
  aborted (target changed: ['demo_checkout-v2']); re-plan to pick up the delta
$ fp plan ... --tag release-42 -> 61be84c57f7d ; approve --as siddhesh -> APPROVED
$ fp apply 61be84c57f7d --as siddhesh
61be84c57f7d: APPLIED
  applied: demo_checkout-v2, demo_banner-copy
```
Beat 4:
```
$ fp verify 61be84c57f7d
61be84c57f7d: VERIFIED
  ✓ demo_checkout-v2 [confirmed]
      - default evaluates enabled=True
      - segment demo_premium: matching identity evaluates enabled=True ✓
  ✓ demo_banner-copy [confirmed]
      - default evaluates enabled=True
```
Beat 5:
```
$ fp undo 61be84c57f7d --as mann
undo plan 164c3bca56fa created for 2 flag(s); approve to restore. restores environment default, segment overrides and MV weights from the pre-apply snapshot. Cannot restore: audit-log rows, already-fired webhooks, or evaluations already served to end users.
$ fp approve 164c3bca56fa --as vedang -> APPROVED ; fp apply ... --as vedang -> APPLIED (demo_checkout-v2, demo_banner-copy)
```
Beat 6: `fp ledger --actor siddhesh` listed 61be84c57f7d VERIFIED (undo=164c3bca56fa) and 943d5a7837d5 VOIDED ... VOIDED-AFTER-APPROVAL.

Matches the runbook. Observations (not failures):
- Undo restores the pre-apply snapshot, i.e. the drifted `v1-hotfix` value (not the original seed `v1-flow`) — correct behaviour, but the narration "production restored exactly" holds only relative to the snapshot. Re-running `fp verify` on the original plan after undo reports `contradicted` (expected).
- The "target updated more recently (possible hotfix)" warning fires on every changing flag (documented limitation in README); it will be visible in the demo.
- The runbook's Beat 3 "in another shell" drift step has no concrete command; I used the client's `patch_flag`.
- Ledger `--actor siddhesh` does not show the undo plan (approved by vedang, requested by mann) — expected by actor filter.

## State left behind / reset
Containers left RUNNING; demo data re-seeded to a clean pre-demo state afterwards (`demo_seed.py` is idempotent; plans from this run remain in `flagpromote.db`, which is untracked—delete it for a fresh ledger).
Full reset: `docker compose -f infra/flagsmith/docker-compose.yml down -v`, `rm flagpromote.db .env /tmp/fp_admin_pw.txt`, then repeat setup (register admin, setup_admin.py, `uv sync`, `demo_seed.py`).
