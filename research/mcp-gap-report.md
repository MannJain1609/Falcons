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

## Handed to cleanup (all CLOSED)
- CLOSED 9946f06: README/demo docs mention withdraw, undo, annotations, `confirm_prune`; admin bootstrap, `demo_seed.py` step, pinned image 2.295.2, `python3 -I`, Source/Target naming, CI exit codes; setup_admin.py reads `FP_ADMIN_PASSWORD` or prompts (no /tmp file).
- CLOSED 17f58ef: `approval.reject` refuses the requester/an editor and points to `withdraw` (CLI path; MCP deliberately has no reject tool).
- CLOSED dcd5388: undo plans carry the restore diff; CLI prints it, MCP returns `changes`.
- CLOSED 28e940d: token efficiency - compact JSON (no whitespace, nulls omitted, no duplicate structuredContent), `plan_status` summary with `include_journal`, `ledger` `limit` (default 20) + `total`, one "target newer" warning per plan with a flag list.
- CLOSED e1f7f32: MCP-level tests for flow 4 (MV mismatch blocks), flows 8/23 (target edit voids apply; unrelated edit still applies).
- Known-limitations consolidation (identities are seeded names; recency warning): CLOSED 9946f06.
- `apply --json` for the CLI: not done (CLI prints state lines; MCP already structured); not a flow requirement.

## Flows deliberately not covered at MCP level
- Flow 11 (running experiment): needs a Flagsmith Experimentation setup; covered by planner-level tag-based test.
- Flow 12 (pipeline-managed overrides): needs release pipelines (closed beta); covered by planner-level `pipeline:` prefix test.
- Flow 13 (change-request-protected target): needs a CR-enabled environment; covered by planner-level test with a stubbed environment.
