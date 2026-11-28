# T6 — verified real-client MCP run (Claude Code)

Date: 2026-11-28. Client: Claude Code (claude-fable-5) connected to the `flag-promote` stdio MCP server; local open-source Flagsmith 2.295.2 in Docker; demo seed. Requester identity: `claude-code`. Approvals performed out-of-band via `fp approve --as <name>` (lead-authorized). This file is the committed evidence the depth report's earlier T6 entry (Cursor run, transcripts not retained) lacked; outcomes below were confirmed in Flagsmith state and the ledger, not transcript wording.

| # | Step (tool) | Outcome |
|---|---|---|
| 1 | `health` | ok, server 0.1.0 |
| 2 | `diff` (all) | PARTIAL banner (1 excluded, 2 included); kill-switch `demo_payouts` refused with `--include` hint; no-op listed; target-newer warning once with flag list; masked types rendered |
| 3 | `plan` (2 features, reason) | plan `391bb406bdb7`; hash matches diff's; `target_environment` banner names both envs and that keys came from .env; next_step states this agent cannot approve |
| 4 | `apply` before approval | **REFUSED** — isError with state PLANNED, exact CLI command to approve, pointer to `plan_status` |
| 5 | (no approve tool exists on MCP) | structurally confirmed — tool list has no approve/reject |
| 6 | CLI `fp approve 391bb406bdb7 --as siddhesh` | APPROVED, hash-bound |
| 7 | `apply` as claude-code | APPLIED, 2 flags, per-flag atomic, idempotent flag false |
| 8 | `verify` | VERIFIED, ok=true; behavioural: default evaluates ON for both; premium-segment identity evaluates ON ✓ (transient identities) |
| 9 | `undo` (requester claude-code) | undo plan `cbec1c1d095e` with full restore diff AND honesty statement (cannot restore audit rows, fired webhooks, served evaluations); segment override removal shown as `-` |
| 10 | CLI `fp approve cbec1c1d095e --as mann` | APPROVED (second approver ≠ requester) |
| 11 | `apply` undo | APPLIED — target restored to pre-promotion state |
| 12 | `plan` + `withdraw` (flow 7) | fresh plan `1c0aac7dea01` → WITHDRAWN by its requester |
| 13 | `ledger` (limit 6) | all of the above present with plan hashes, approvers, undo linkage, voided_after_approval=false; total=11 includes prior rehearsals |

Result: **13/13 intended outcomes correct**, including both negative checks (pre-approval apply refusal; no approve surface). End state: Target environment restored to seed; demo-ready.

Caveats: single run, one scenario family, same machine as development; the depth report's broader task set (refusal classes, clash) was exercised earlier by in-memory tests and the Cursor run, which remains labelled reported-not-verified. Token footprint of the 9-tool catalog and outputs was small (compact JSON observed).
