# Flag Promote — Product Design

*Toggle Wars (WeMakeDevs × Flagsmith), Track 02 — AI Agents + Feature Flags. Team: Siddhesh (lead), Mann, Vedang. Deadline: Sat 29 Nov 2026, 20:00 IST.*

Sources for every claim below: `CONTEXT.md`, `research/phase1/FLOWS.md`, `research/phase1/S-C-promotion-shapes.md`, `research/phase0-results.md`. Flagsmith issue numbers link to real, open, first-hand GitHub issues.

## Press release

**Flag Promote lets teams move a Flagsmith flag's full configuration between environments the way they ship code: plan, approve, apply, verify, undo.** You ask — in plain English through an MCP client like Claude Code, or on the CLI — to promote `checkout-v2` from staging to production. Flag Promote reads both environments, shows a Terraform-style diff of every aspect (on/off, value, multivariate weights, segment overrides), and waits. A *second* named teammate approves from their own machine; the agent can never approve its own request. Apply writes each flag atomically, verify confirms the change against live evaluations, and a one-command undo restores the previous state from a full snapshot. No more hand-copying flags between environments and hoping one typo didn't break prod.

## The problem

Promotion is the most-asked unmet Flagsmith need of 2026. These are open, first-hand issues:

- **#542** — "Compare environments: Apply feature(s) from 1 environment to another" (open since 2021; assigned to two maintainers, no PR/milestone as of 27 Nov 2026).
- **#7072** — export/import single feature configs for cross-environment migration.
- **#1472, #5231, #6303** — repeated requests for copy/promote between environments.

What exists in Flagsmith today does not close the gap (verified in source, `S-C`/`research/phase0-results.md`):

- The **Compare** page is **read-only** — it shows differences but cannot apply them.
- **Bulk import** omits segment overrides, and its overwrite mode *deletes* the target's overrides.
- **Release Pipelines** (closed beta) never reads source state and has no diff, no approval, no undo.
- **Change Requests** cannot be authored via API keys (they fail), do not span environments, and — confirmed in Phase 0 — cannot even be enabled on open-source Flagsmith (`minimum_change_request_approvals` is silently ignored).

So teams copy flag config between environments by hand. One wrong value, one missed segment override, and production behaves differently than the review promised.

## What we're building

A governed promotion pipeline with an **MCP server front door** (requesters type plain English) and a **CLI** for every verb, over a shared core library. Verbs:

- **`diff`** — read-only comparison of two environments (exit 0 none / 2 differences / 1 error).
- **`plan`** — build a promotion plan: a two-column current-vs-proposed diff per aspect (`+`/`~`/`-`), a "value after applied" column, a "can write target" pre-flight line, and a summary count. Supports a single flag, a `--tag` batch (cap 50), and refusal lines for excluded flags.
- **`approve` / `reject` / `withdraw`** — out-of-band decisions by a named person.
- **`apply`** — execute exactly the approved plan, one atomic write per flag, with a journal.
- **`verify`** — confirm the applied state via live evaluations using transient identities.
- **`undo`** — a new, reviewed plan that restores the pre-apply snapshot.
- **`ledger`** — query past promotions by env/tag/date/actor.

## FAQ

**Doesn't Flagsmith already have Change Requests / approvals?** Even with Change Requests, promotion *between environments* has no diff, no approval that spans source→target, and no undo; API-key actors can't use CRs at all; and CRs can't be enabled on OSS. Flag Promote closes that on every plan, including the free tier.

**What stops the AI from approving its own change?** There is no agent-callable approve tool. Approval happens out-of-band from the approver's own CLI identity, drawn from an allowlist; the server rejects any attempt where requester (or anyone who edited the plan, or an API key acting for them) equals the approver.

**What if two people promote the same flag at once?** One pending plan per flag+target. The second requester is blocked and shown a link to the first; the first author may `withdraw` to free it.

**What if the target changed after approval?** Plans are bound to a content hash of *both* source and target. If either drifts in-scope, apply refuses and offers a re-plan — approval never applies to a surface the approver didn't see.

**Will apply leave flags half-promoted?** Each flag is one atomic Flagsmith write. A mid-batch failure halts and journals what was applied / failed / untouched, offering resume or undo. (Flagsmith has no cross-flag transaction; per-flag atomicity is the strongest honest guarantee — see `research/phase0-results.md`.)

**What can't undo restore?** It restores default/overrides/variants from the snapshot and plainly lists what it cannot: audit rows, already-fired webhooks, already-served evaluations.

**Does it handle multivariate and segment overrides?** Yes — weights copy by option id; segment overrides diff and merge by segment id. If the two environments have *different* multivariate option sets, the plan **blocks** with an explanation (an edge case no competitor handles).

## Separation of duties

Flag Promote enforces **NIST SP 800-53 AC-5 (Separation of Duties)**: the person who requests or edits a change may not be the one who approves it. This is server-enforced and includes API-key actors, so automation cannot launder an approval.

## Appetite

One build session, finishing before the Sat 29 Nov 2026 20:00 IST deadline (public repo + README + demo video). If time slips, we cut in this order: scheduled-apply → Slack → robustness flows 17–20 → batch → mutation testing. **Never cut:** the plan→approve→apply→verify→undo spine, the approval integrity rules, undo, and the diff.

## Rabbit holes & explicit no-gos (not built this session)

- **No Slack approval** — CLI/MCP approval only this session.
- **No scheduler / scheduled apply** — no background worker in core.
- **No cross-project copy** — same-project environments only (multivariate option ids are shared per project).
- **No dashboard / web UI** — MCP + CLI only.
- **No grants, expiry, or customer-facing overrides** — an earlier "customer flag desk" scope was removed on the lead's instruction; it is out of scope and will not be reintroduced.
