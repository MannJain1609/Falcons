# Flag Promote — 3-minute demo runbook

A tight narration that hits every Track 02 judging beat: Flagsmith core, a human
approves, clear output, real impact. Record against local OSS Flagsmith.

## Setup (before recording)

```bash
docker compose -f infra/flagsmith/docker-compose.yml up -d   # Flagsmith up
uv sync
uv run python scripts/demo_seed.py                           # seed the scenario
```

This seeds four `release-42`-tagged flags from `staging` → `production`:
`demo_checkout-v2` (value + segment override), `demo_banner-copy` (value),
`demo_pricing-tiers` (identical — a no-op), and `demo_payouts` (tagged
`do-not-promote`, a kill-switch).

---

## Beat 1 — the batch diff (clear output, Flagsmith core)  ~40s

> "I want to ship the `release-42` batch from staging to production. One command."

```bash
uv run fp diff --tag release-42
```

Point at the output:
- a **PARTIAL** banner — `demo_payouts` is **excluded** because it's kill-switch tagged;
- `demo_pricing-tiers` listed under **no-op** (identical), separate from the changes;
- `demo_checkout-v2` shows `~ value` **and** a `+ segment:…premium` override line — nothing is missed;
- a summary count. Exit code `2` (changes found).

## Beat 2 — propose a plan, then separation of duties (a human approves)  ~45s

```bash
uv run fp plan -r mann --reason "ship release-42 to prod" --tag release-42
# copy the plan id it prints
uv run fp approve <plan_id> --as mann        # ❌ refused: requester cannot approve
uv run fp approve <plan_id> --as siddhesh    # ✅ APPROVED, bound to the plan hash
```

> "An agent can propose this. It can never approve it. A *different* human does, out-of-band."

## Beat 3 — drift refusal (safety)  ~30s

Before applying, simulate someone editing production:

```bash
# in another shell: edit demo_checkout-v2 on the Target env in the Flagsmith dashboard,
# or make the same edit through the API client:
uv run python - <<'PY'
from flagpromote.client import FlagsmithClient
from flagpromote.config import Settings
s = Settings.from_env(); c = FlagsmithClient(s, auth="token")
f = next(x for x in c.list_features(s.target_env_id) if x["name"] == "demo_checkout-v2")
c.patch_flag(s.target_env_key, f["id"], {"environment_default": {"enabled": True, "value": {"type": "string", "value": "v1-hotfix"}}})
PY
# then:
uv run fp apply <plan_id> --as siddhesh      # ❌ VOIDED: "target changed: [demo_checkout-v2]"
```

> "We hash both environments at approval. If production moved, we refuse and name the flag — never silently overwrite."

Re-plan to pick up the new delta, approve again, then apply for real:

```bash
uv run fp plan -r mann --reason "re-plan after drift" --tag release-42
uv run fp approve <new_id> --as siddhesh
uv run fp apply   <new_id> --as siddhesh     # ✅ APPLIED, per-flag results
```

## Beat 4 — verify (real impact, clear output)  ~25s

```bash
uv run fp verify <new_id>
```

> "Structural re-diff says the config matches. Then we evaluate through throwaway
> transient identities and confirm the real behaviour — naming the matched segment."
VERIFIED.

## Beat 5 — undo restores production  ~25s

```bash
uv run fp undo <new_id> --as mann            # builds a restore plan (+ honesty statement)
uv run fp approve <undo_id> --as vedang
uv run fp apply   <undo_id> --as vedang      # production restored exactly
```

Note: undo restores the **pre-apply snapshot**, so after the Beat 3 drift production returns to the drifted `v1-hotfix` value (shown in the undo diff), not the original seed value.

> "Undo is itself an approved plan. It restores config from the snapshot — and tells
> you honestly what it can't undo: audit rows, fired webhooks, evaluations already served."

## Beat 6 — the audit trail + criteria card  ~15s

```bash
uv run fp ledger --actor siddhesh
```

> "Every plan hash, approver, undo link and drift event is queryable."

**Criteria card:** uses Flagsmith CLI + API + MCP ✔ · a human approves ✔ · saves real time
(batch, one approval, verified) ✔ · clear output ✔ · original safety no competitor ships ✔.
