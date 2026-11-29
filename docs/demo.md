# Flag Promote — demo runbook (≤3 minutes)

A tight narration that hits every Track 02 beat: **Flagsmith core · an AI agent drives it ·
a human approves · clear output · real impact**. Two speaking parts — the **agent** (MCP, e.g.
in Claude Code) proposes; the **human** (CLI) approves. Record against local OSS Flagsmith.

> Target length **≤ 3:00**. Beat budget below sums to ~2:55. Record, then jump-cut the one
> unavoidable wait (the scheduler firing in Beat 4). Optional/longer-cut beats are at the end —
> use them only if the submission allows more time.

## Setup (before recording)

```bash
docker compose -f infra/flagsmith/docker-compose.yml up -d   # Flagsmith up
uv sync
uv run python scripts/demo_seed.py                           # seed — RE-RUN right before recording to reset
```

Seeds four `release-42`-tagged flags for Source → Target (`staging` → `production`):
`demo_checkout-v2` (value + segment override), `demo_banner-copy` (value), `demo_pricing-tiers`
(identical — a no-op), `demo_payouts` (tagged `do-not-promote`, a kill-switch).

Have the **MCP server connected in advance** (`.mcp.json`) so the agent beats are instant.

---

## Beat 0 — the problem (~12s)

> "Copying flags from staging to production is done by hand in a dashboard — no diff, no
> approval, no undo, and it's easy to miss a segment override. We made it a governed pipeline an
> **AI agent can drive but never rubber-stamp**."

## Beat 1 — the agent proposes the batch (clear output, Flagsmith core) ~35s

**Agent (MCP):** *"Diff the release-42 batch from staging to production."* It calls `diff`. Point at:

- a **PARTIAL** banner — `demo_payouts` **excluded** (kill-switch tagged);
- `demo_pricing-tiers` as a **no-op** (identical);
- `demo_checkout-v2` showing `~ value` **and** a `+ segment:…premium` override — nothing missed.

> "One agent, the whole release — it caught the segment override the dashboard hides and refused
> to touch the kill-switch."

## Beat 2 — the agent CANNOT approve; a human does (separation of duties) ~35s

**Agent:** *"Create and apply the plan."* It calls `plan`, gets an id, tries to apply → **refused,
not approved.**

> "Look at the agent's toolbox — there is no `approve` tool. What proposes a change can't bless it."

**Human (CLI):**

```bash
uv run fp approve <plan_id> --as mann        # ❌ requester cannot approve their own plan
uv run fp approve <plan_id> --as siddhesh    # ✅ APPROVED, bound to the plan hash
```

## Beat 3 — apply + verify (real impact, clear output) ~30s

```bash
uv run fp apply  <plan_id> --as siddhesh     # ✅ APPLIED — per-flag results (re-hashes both sides first)
uv run fp verify <plan_id>                   # ✅ VERIFIED
```

> "Apply re-hashes both environments first — if production had drifted, it voids instead of
> overwriting. Then verify evaluates through throwaway identities and confirms the real
> behaviour, naming the matched segment."

## Beat 4 — scheduled promote: approve now, go live later, unattended ~35s

The headline feature. A regional banner that must go live at a set time.

```bash
uv run fp plan    -r mann --reason "india banner go-live" -f demo_banner-copy \
                  --not-before "$(date -v+45S -u +%Y-%m-%dT%H:%M:%SZ)"   # ~45s out
uv run fp approve <id> --as siddhesh          # reviewed up front, by a human
uv run fp apply   <id> --as siddhesh          # ❌ "scheduled: not before … (in 44s)"
uv run fp scheduler --as scheduler --interval 15   # watch it fire when due  ── JUMP-CUT the wait here
```

> "Approved now by a human, but the *write* is deferred to go-live. When it fires it re-hashes
> both sides again — so if production drifted in the meantime, it's **voided, not shipped**.
> That's what makes 'approve now, apply later' safe. In production, a cron line runs `fp run-due`."

## Beat 5 — undo + the audit trail ~20s

```bash
uv run fp undo    <plan_id> --as mann         # restore plan (through approval too)
uv run fp approve <undo_id> --as vedang
uv run fp apply   <undo_id> --as vedang       # production restored from the snapshot
uv run fp ledger  --actor siddhesh            # every plan hash, approver, undo link, drift event
```

> "Undo is itself an approved plan, restored from the pre-apply snapshot — and every action is in
> a queryable ledger."

## Beat 6 — criteria card (~8s)

**Flagsmith CLI + API + MCP ✔ · an AI agent drives it ✔ · a human approves ✔ · saves real time
(one batch, one approval, verified) ✔ · clear output ✔ · original safety no competitor ships ✔.**

---

## Optional beats (longer cut only — skip for the 3-minute version)

### Live drift refusal (if you have ~30s to spare)
Before Beat 3's apply, edit `demo_checkout-v2` on **Target** in the dashboard (set value
`v1-hotfix`), then `uv run fp apply <plan_id> --as siddhesh` → **VOIDED: "target changed:
[demo_checkout-v2]"**. Visceral, but needs a second window and a manual edit — the same
drift-safety point is already narrated in Beats 3 and 4.

### Insight views — prove it landed, per environment and per user (~30s)
Read-only, live data (reliable on camera):

```bash
uv run fp flags --env target --tag release-42     # each flag's enabled + value in production
uv run fp user-flags --trait plan=premium         # what a PREMIUM identity actually evaluates to
uv run fp users --env target                        # persisted identities
```

> "I can show production's exact state — and what a premium customer *segment* sees: the override
> we just promoted is live for them. Secrets are masked automatically."
>
> On-camera note: `fp activity` shows Flagsmith's native audit log, but it stays empty on this
> local OSS instance — so lean on `fp ledger` for audit and `fp flags`/`fp user-flags` for
> live-state proof.

### More ideas
- **Kill-switch in seconds** — `fp set-flag demo_payouts --disable --as siddhesh`: governance for
  planned promotions, an instant lever for incidents (still journaled, drift-checked, undoable).
- **Governed delete + recreate** — even destroying a flag takes two-person review + a restore snapshot.
- **`--json` on any verb** — the whole surface is machine-readable, not just pretty output.
- **The refusal reel** — a 10s montage of everything it *won't* do (kill-switch, running experiment,
  Change-Request-protected target, self-approval): safety as a feature.
