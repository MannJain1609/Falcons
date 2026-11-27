# Test-depth report — Flag Promote (branch `test-depth`)

Campaign brief: CONTEXT.md "Testing kickoff prompt" (T1–T11). Run 27 Nov 2026 (IST) on macOS 15.7 x86_64,
Docker Desktop, local Flagsmith OSS 2.295.2, Python 3.12 (uv). Mutation runs on the pure modules only,
using only Flagsmith-free tests (never against the live suite).

## Baseline (before any change)
`uv run pytest -q` on `main` @ 9620843, clean DB, live Flagsmith: **101 passed, 0 failed, 0 skipped, 580.6 s**
(the brief said ~3 min; on this machine it is ~9.7 min).

## T1 — depth measurement

### Verdict: the lead's suspicion is CONFIRMED — the suite is shallow on the oracle axis
* **0 of 99 test functions (101 collected) use an independent-state oracle.** Every live test that reads
  Flagsmith back does it through `FlagsmithClient` + `FlagConfig` (the same `__future__` path and parser
  the product writes through) — the self-confirmation pattern.
* 70 of 99 are live; of those **56 assert only our own outputs** (ApplyResult/CLI/MCP text/store rows) and
  14 read state back through our own client.
* The fast (Flagsmith-free) suite gave **approval.py 0 % mutation coverage** (0/76 killed): every
  separation-of-duties rule was tested only through live tests.
* Mutation score over the four pure modules: **72/190 = 37.9 %**.
* The shallowness was not theoretical — the first independent-oracle test written found that an
  approved `--prune` plan never removed anything in Flagsmith while apply said APPLIED and verify said
  VERIFIED (bug B4 below). No existing test applied a prune plan.

### (1) Oracle audit (static AST classification of each test's strongest assertion, spot-checked by hand)
Classes: *independent* = raw HTTP/environment document, no Flag Promote code on the read path;
*own-client read-back* = real Flagsmith state but via `FlagsmithClient.get_flag[_raw]`/`evaluate_transient`;
*own-output* = our CLI/MCP/ApplyResult/store values only; *unit (literal)* = pure function vs literal expectation;
*smoke* = exit code / no crash. Script: `scripts/oracle_audit.py`.

| file | test fns | independent | own-client read-back | own-output | unit (literal) | smoke |
|---|---|---|---|---|---|---|
| test_cleanup_reject.py | 2 | 0 | 0 | 2 | 0 | 0 |
| test_cleanup_token_efficiency.py | 4 | 0 | 0 | 4 | 0 | 0 |
| test_cleanup_undo_diff.py | 2 | 0 | 0 | 2 | 0 | 0 |
| test_cli.py | 3 | 0 | 1 | 1 | 1 | 0 |
| test_diff.py | 9 | 0 | 0 | 0 | 9 | 0 |
| test_flow01_walking_skeleton.py | 3 | 0 | 2 | 1 | 0 | 0 |
| test_flow21_ledger.py | 2 | 0 | 0 | 2 | 0 | 0 |
| test_flow22_30_prune.py | 3 | 0 | 0 | 3 | 0 | 0 |
| test_flow24_27_recovery.py | 4 | 0 | 1 | 3 | 0 | 0 |
| test_flow32_abort.py | 1 | 0 | 1 | 0 | 0 | 0 |
| test_hardening.py | 7 | 0 | 0 | 7 | 0 | 0 |
| test_hashing.py | 7 | 0 | 0 | 0 | 7 | 0 |
| test_mcp_annot.py | 1 | 0 | 0 | 0 | 1 | 0 |
| test_mcp_errors.py | 2 | 0 | 0 | 2 | 0 | 0 |
| test_mcp_flows_4_8_23.py | 3 | 0 | 2 | 1 | 0 | 0 |
| test_mcp_mask.py | 1 | 0 | 0 | 0 | 1 | 0 |
| test_mcp_noop.py | 1 | 0 | 0 | 1 | 0 | 0 |
| test_mcp_prune.py | 1 | 0 | 0 | 1 | 0 | 0 |
| test_mcp_withdraw.py | 3 | 0 | 0 | 3 | 0 | 0 |
| test_robustness_apply_verify.py | 9 | 0 | 3 | 4 | 2 | 0 |
| test_robustness_planner.py | 8 | 0 | 1 | 7 | 0 | 0 |
| test_spine_flows.py | 15 | 0 | 3 | 12 | 0 | 0 |
| test_statemachine.py | 8 | 0 | 0 | 0 | 8 | 0 |
| **total** | **99** | **0** | **14** | **56** | **29** | **0** |

Flows whose ONLY coverage was own-output: 2 (batch cap), 3, 5, 6, 7 (withdraw), 9, 10, 12, 13, 14, 16 (undo diff
text), 21, 22, 25, 26, 27, 28, 30, 33, 34, 37 (idempotent re-apply). Flows covered by own-client read-back only
(self-confirmation): 1, 4, 7 (reject writes nothing), 8, 15, 17, 18, 20, 23, 24, 29, 31, 32. Independent: none.

### (2) Mutation testing (mutmut 2.5.1; mutmut 3 needs libcst, which has no wheel for this Mac)
Tests used: only `test_statemachine.py`, `test_hashing.py`, `test_diff.py` (the Flagsmith-free unit tests).

| module | before (killed/total) | after T2 |
|---|---|---|
| statemachine.py | 18/21 (85.7 %) | 21/21 (100 %) |
| hashing.py | 10/24 (41.7 %) | 23/24 (95.8 %) |
| approval.py | **0/76 (0 %)** | 74/76 (97.4 %) |
| diff.py | 44/69 (63.8 %) | 68/69 (98.6 %) |
| **total** | **72/190 (37.9 %)** | **186/190 (97.9 %)** |

Surviving mutants BEFORE (by line): statemachine L27 (`contradicted` edge untested), L34/L37 (messages);
hashing L28–L43 (every fingerprint key string — no golden digest pinned, so renaming a key silently
changes every plan hash across releases), L49 (json separators), L60–L61 (source/target keys, sort key);
approval L46–L121 (all 76); diff L14 (value repr), L23 (override value None-check), L32/L59 (MV `or`), L36–L43
(refusal texts, type-mismatch None guards), L53 (same-value logic), L61–L62 (variants equality), L71–L74
(override changed/equal), L80–L82 (prune note, kept warning), L87–L89 (override summary fields).

Surviving AFTER (4, all judged equivalent): approval L26 (`Decision.bound_hash` default literal), approval L83
(`reason or ''` — reason is non-blank by the preceding guard), hashing L61 (sort key of an already canonical
payload), diff L32 (`or`→`and` in the MV guard — the inner `src_ids and tgt_ids` makes it equivalent).


Later additions (box, mutmut 2.5.1, Flagsmith-free tests only):
* `diff.py` after B8 (+ differential + golden tests): **69/70 (98.6 %)**.
* `render.py` (added after B5): before = all original tests on `main` **16/174 (9.2 %)**; after = golden, T9 fuzz,
  mask regression, T3 surfaces **107/185 (57.8 %)**. Surviving 77: plan_to_dict/plan_to_text/prune_summary
  (51; exercised only by live tests, which mutation runs must not use), masking helpers `_inner`/
  `_mask_override`/`aspect_to_dict`/`_looks_secret` (11), compact_json/prune_token/banner/misc (15).

### (3) Structural
* Zero-assert tests: **0**. Tests whose only check is `pytest.raises`: 6.
* Checks per test (asserts + raises): mean 2.86, median 2, min 1, max 18.
* `sleep` in tests: 2 (`test_target_newer_warning_collapsed_once_per_plan`, `test_flow14_target_newer_warns`,
  1 s each, to make Flagsmith `updated_at` differ). No retries/flaky markers.

### After the campaign (same audit, `scripts/oracle_audit.py tests`, now recursive)
213 test functions: **14 independent** (was 0), 18 own-client read-back, 61 own-output, 117 unit, 3 smoke.
Full suite on `test-depth` @ 2f7a11e + docs: **378 passed, 3 xfailed, 0 failed (1000.9 s)** with toxiproxy up.

## T2 — deepening (done)
New files (no existing test modified): `tests/fake_flagsmith.py` (in-memory world model: PATCH merges
overrides by id, PUT replaces — the Phase-0-verified semantics), `test_depth_approval_unit.py` (42),
`test_depth_core_unit.py` (156, incl. exhaustive transition table vs FLOWS.md and golden digests),
`test_depth_messages_unit.py`, `test_depth_metamorphic.py` (MR1–MR4, Hypothesis), `test_depth_stateful.py`
(RuleBasedStateMachine: plan/edit/approve-as/reject/withdraw/apply/undo/verify/drift/tick; 300 examples,
deadline=None; invariants: terminal immutability, legal transitions, requester/editor≠approver,
approved_hash==plan_hash, one pending plan per flag+target, journal monotonic), and the live
`tests/depth/` suite with its own conftest: `EnvDocOracle` reads the server-side **environment document**
and the SDK `/flags/` + transient `/identities/` endpoints with raw httpx (14 tests covering flows 1, 2, 5, 7,
8, 9, 10, 15, 16, 18, 22, 25, 37 plus the MCP and CLI apply paths).
"edit": the product has no edit-after-approval path (flow 9), so the machine exercises the only edit hook
(recording an editor on a PLANNED plan); "approvals void on edit" is checked as "no APPROVED→PLANNED path exists".

## T3 — impactful families (done)
(a) SQLite: SQLITE_BUSY reproduced (12 processes × 300 ops: 3× "database is locked"; deterministic
6.5 s writer test) plus an apply-lock TOCTOU (IntegrityError) → fixed (B2).
(b) Approval-boundary abuse: 9 `--as` variants (case, whitespace, NUL, zero-width, Cyrillic, fullwidth) all
fail closed; row tampering (edited/smuggled item, forged approved_hash, edited undo body) → fixed (B3);
Hypothesis over random MCP tool sequences: no sequence ever produced an approval row or APPROVED state and
nothing was written to Flagsmith. OPEN QUESTION (not fixed, approval semantics): requester strings are
compared verbatim, so a plan requested as `MANN`/` mann` can be approved by `mann` (xfail-strict test).
(c) Secret canary: credential canary (API token + master key) appears on no surface and not in the DB file;
secret-named flag value masked everywhere; token-shaped value in a neutral-named flag leaked on 5 surfaces → fixed (B5).
Flag values are stored in clear in `plan_items`/`snapshots` by design (needed to apply/undo); asserted absent
from plans/journal/approvals/locks/aborts.
(d) MCP fuzzing: 150 Hypothesis examples of hostile JSON per run across all 9 tools — no tracebacks, rejected
calls write nothing, successes are valid JSON.
(e) CLI-vs-MCP parity: identical plan hash, changes, summary, refusals, end state and journal sequence;
refusal parity found B6 (CLI apply/verify unhandled exceptions).
(f) TTL with injected clock: boundary instant valid, +1 µs refused for approve and apply; approved-then-expired
plan cannot apply and keeps blocking the flag (residual R4); backward clock skew harmless.

## Bugs found and fixed (each: failing test first, own commit on `test-depth`)
| # | bug (root cause on `main` @ 9620843) | found by | fix commit |
|---|---|---|---|
| B1 | `undo.py` `build_undo_plan` never checked `pending_plans_for_flag` before `create_plan` — an undo plan could be opened while another plan for the same flag+target was pending (flow 28) | Hypothesis state machine | `848816b` |
| B2 | `store.py:89` bare `sqlite3.connect` (no busy timeout, rollback journal) → "database is locked" across CLI/MCP processes; `acquire_lock` check-then-insert TOCTOU → IntegrityError | multi-process stress | `5b34179` |
| B3 | `apply.py` never re-derived the plan hash at apply time: a smuggled/edited item, a forged `approved_hash` or an edited undo body was written to Flagsmith | row-tampering tests | `c217d01` |
| B4 | `apply.py` `_write_flag` always PATCHed (merge, never deletes) and verify tolerated leftovers → approved `--prune` removals never happened, yet APPLIED + VERIFIED | independent env-document oracle | `de265d2` |
| B5 | `render.py` `aspect_to_dict` ran the secret heuristic on the `"string:'…'"` repr and only on `after` → token-shaped values leaked on 5 surfaces (CLI diff/json, MCP diff/plan/undo) | secret canary + T9 never-leak property | `7bbf605` |
| B6 | `cli.py` apply/verify let `ApplyError`/`VerifyError` escape as tracebacks (MCP returned clean errors) | CLI-vs-MCP refusal parity | `297e05a` |
| B7 | `client.py` `_request` re-sent PATCH/PUT blind on transport errors (flow 37 says read first); `apply.py` `_write_flag`/resume caught only `FlagsmithError`, so an httpx error left the plan stuck APPLYING with an untruthful journal | T4 fault tests (offline + toxiproxy) | `67d3be6` |
| B8 | `diff.py` compared raw MV weights while hashing/apply/verify round to 1e-6 → approver could see a `~ variants` change that apply then skipped as already-desired | T7 differential oracle | `15301d5` |

All on local branch `test-depth` (not pushed). Red/green evidence: `~/fp-logs/tdd-*-{red,green}.log`.

## T4 — fault injection (done)
Offline (`test_depth_faults.py`, 8): lost reply, ConnectError mid-batch, reads unreachable mid-batch, kill -9 at
each of 5 points of an apply (process killed for real; resume converges, journal truthful), disk-full (journal
write fails → no false APPLIED). Live (`tests/depth/test_depth_toxiproxy_live.py`, 3, toxiproxy 2.9.0 in
Docker on the Flagsmith network): response swallowed after the write landed → exactly one PATCH per flag,
journal NOTE "reply lost; confirmed by read-back", end state checked with the env-document oracle; proxy
disabled mid-batch → FAILED with truthful partial state, `resume` completes; 2.5 s latency vs 1 s timeout →
resolved by read-back. `docker pause` was not used (it would disturb the shared Flagsmith); toxiproxy
covers the same cases per connection. Skips cleanly when toxiproxy is not running.

## T5 — soak / ops (partial)
`scripts/soak.py --minutes 8` (shortened from the brief; actual 8 min): 75 full lifecycles
(plan→approve→apply→verify→undo→approve→apply, 3 flags), **0 errors**, latency p50 6.06 s / p95 10.55 s,
first-10 vs last-10 mean 6.40 → 6.71 s (no meaningful drift), **FDs flat at 12**, max RSS 34 MB, DB 396 KB +
WAL 4 MB. Online backup (sqlite3 backup API) taken while a writer was active: `integrity_check=ok`, row
counts consistent, restored plan readable. Not done: MCP server restart drill, long (hours) soak.
Observation: WAL grew to 4 MB with no checkpoint call — harmless (auto-checkpoint) but backups must use the
backup API or include `-wal` (a plain `cp` of the .db can miss recent rows; our rehearsal tripped on this).

## T6 — real agent / Inspector (partial)
Claude Code CLI is not installed on the Mac (`which claude` empty) and would need an account login — not
installed, recorded as blocked. MCP Inspector CLI (`@modelcontextprotocol/inspector --cli`, stdio): 9 tools,
no approve/reject tool, all carry annotations (apply `destructiveHint=true`); error paths return clean
`isError` text (unknown plan, SQL-looking id, negative limit). `health` reports ok even when Flagsmith is
unreachable — documented as liveness-only, but an agent may misread it.

## T7 — golden + differential (done)
`tests/golden/depth_render.txt` pins CLI text + MCP JSON for 8 canonical diffs (every aspect kind, refusal,
kept-override warning, both masking paths, injection-looking value). Differential oracle
(`test_depth_differential.py`, 500 examples): diff "no-op" ⇔ fingerprints agree → found B8.

## T8 — contract (done, live)
`test_depth_contract_live.py` (4): the `__future__` GET keys/types the parser reads, segment listing returns
all segments (12 created), feature `next` links share `FLAGSMITH_API_URL` (list_features slices on it),
transient-identity + featurestate `updated_at` shapes. All pass on 2.295.2. schemathesis not run (it would
test Flagsmith, not Flag Promote).

## T9 — fuzzing (done)
`test_depth_fuzz_t9.py` (Hypothesis, 300 examples each): `__future__` body round-trip preserves
fingerprint/hash; unknown server fields ignored (forward-compat metamorphic); renderers total and JSON-safe;
secret-shaped values never rendered unless `reveal` (red on main → B5). Atheris not used (Hypothesis covers the
pure-Python parsers).

## T10 — DX (done)
README quickstart steps 1–4 executed during setup and rehearsed end-to-end (diff/plan exit 2, self-approve 1,
approve/apply/verify/undo/ledger 0; unknown plan → one-line error with next step). `--help` audit: all 14
commands have summaries; options without help: `plan --tag/--prune/--json`, `ledger --target-env/--requester/--json`
(`--prune` is the dangerous one). README still says "101 tests" (now 381 collected).

## T11 — exploratory notes
* Undoing a VERIFIED plan leaves it VERIFIED (state machine: VERIFIED is terminal; only APPLIED/FAILED → UNDONE).
  The ledger then shows a reverted change as VERIFIED. Changing this is approval/state semantics → open question.
* `fp abort <unknown>` silently records an abort row.
* No lock heartbeat refresh: `heartbeat_at` is set only at acquire, so an apply running > 60 s looks stale and
  `unlock` (without --force) could break it.
* Verify's behavioural check compares `enabled` only, not the value.
* Mask suffix is an unsalted 32-bit SHA-256 prefix — fine for display, but lets someone confirm a guessed
  low-entropy secret.
* `list_segments` reads one page (Flagsmith default 999); >999 segments would hide `pipeline:` names (flow 12).

## Open questions for the user (not fixed — approval semantics)
1. Requester/approver names are compared verbatim: `MANN`/` mann` can be approved by `mann` (3 xfail-strict tests).
2. Should a successful undo of a VERIFIED/CONTRADICTED plan mark it UNDONE?

## Residual risks (ranked)
1. Identity is a caller-supplied string (no auth) — separation of duties holds only among honest callers.
2. Lock heartbeat never refreshed → a long apply can be unlocked as "stale" and race a second writer.
3. Requester case/whitespace normalisation (Q1).
4. Approved-then-expired plan keeps blocking its flag until withdrawn/voided.
5. Secret masking is heuristic (name hint or ≥24-char token shape): e.g. `Bearer xyz…` with a space is shown.
6. Behavioural verify ignores values; structural verify is the real check.
7. Segment list > 999 / `health` liveness-only / `abort` on unknown plan — low.

