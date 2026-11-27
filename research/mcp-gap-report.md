# MCP gap report (hunt on 490dd41, fixes through 4ce003d)

Method: real stdio handshake (`python -m flagpromote.server`, health OK) plus the SDK in-memory Client for the rest, against live local Flagsmith; approvals done via `fp approve --as ...` (requester always differed). Suite: 81 -> 90 passing.

## Tool-list snapshot
Before: health, diff, plan, plan_status, apply, verify, ledger (all with NO annotations). There is no approve/reject tool and nothing mutates approval state; self-approval is only possible via the CLI, where it is refused.
After: + withdraw, undo; annotations: health/diff/plan_status/ledger readOnlyHint; apply destructiveHint; plan/undo/withdraw/verify non-destructive.

## Findings
| # | Finding | Class | Root cause | Fix commit |
|---|---|---|---|---|
| 1 | apply/verify errors reached the agent as bare "Error executing tool apply"; plan/diff errors returned `{"error":..}` with isError=false | degrades usability | server.py apply/verify did not catch ApplyError/VerifyError; plan/diff returned dicts | 7080ebf |
| 2 | no-op / all-refused plan said "awaiting out-of-band approval" with plan_id null (flow 25) | cosmetic/misleading | server.py plan always set next_step | 8997e6d |
| 3 | no MCP path to withdraw (flow 7; clash block 28 unclearable) or request undo (16) | breaks flow via MCP | tools missing in server.py | f1e4667 |
| 4 | tools unannotated | usability | no ToolAnnotations | 484ae47 |
| 5 | `plan(prune=true)` persisted removals with no typed confirm (flow 22/30) | breaks flow (safety) | server.py plan skipped CLI `_confirm_prune` | 982319d |
| 6 | secret inside a segment-override value printed in clear in MCP and CLI plan (flow 33) | safety | render.py aspect_to_dict masked only aspect=="value" | 4ce003d |

Verified OK end to end: flow 1 (plan -> CLI approve -> apply -> verify naming the matched segment -> undo plan -> approve -> apply -> ledger), reject with reason (REJECTED), withdraw via MCP (WITHDRAWN; stranger refused), approve after reject refused, self-approval refused, clash block links existing plan id, kill-switch refusal + `include`, partial banner, no-op, apply twice idempotent, apply-before-approval refused, stale/unknown ids.
Not-confirmed: none dropped. Not reached: live MCP exercise of flows 4/11/12/13/14 refusals (need seeds absent from the demo data; covered by existing tests at the shared planner level), hash-staleness 8/23 via MCP (covered by existing tests).

## Reported only (not fixed)
- Requester can REJECT their own plan via CLI (`fp reject f4b.. --as mann` by the requester succeeded -> REJECTED); that should be WITHDRAWN. approval.py reject() lacks a requester check (approval semantics: out of my scope).
- Undo plan result carries only a message, no diff (flow 16 expects an undo diff); undo.py build_undo_plan, CLI and MCP.
- "target was updated more recently" warning fires on every flag (known, README documents it); adds ~25 tokens per flag.
- Token efficiency: plan/diff JSON is pretty-printed with null fields (refused_reason, note, variants); plan_status dumps whole journal; ledger has no limit/pagination. Suggest compact JSON and a `limit` param.
- MCP `requester`/`actor` are caller-supplied strings (not authenticated); inherent to stdio design, document it.

## Handed to cleanup
- docs/demo.md / README: mention MCP tools withdraw and undo and that prune over MCP needs `confirm_prune`; README still lacks admin bootstrap and the `demo_seed.py` step (see research/verification-run.md items 1-5).
- src/flagpromote/approval.py `reject`: refuse when actor is the requester/editor (suggest: raise ApprovalError "requester cannot reject; use withdraw").
- src/flagpromote/undo.py + cli.py `undo`: render an undo diff (restore vs live) in the result.
- src/flagpromote/cli.py: `apply` prints only state; consider `--json`. plan_to_dict: drop null keys for token efficiency.
