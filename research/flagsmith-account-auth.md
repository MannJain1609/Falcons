# Flagsmith-account approver authentication — TDD evidence and test-change log

Branch `cursor/flagsmith-account-auth-1a27`. Every behaviour below was written as a failing
test first; the red output is captured verbatim (trimmed to the decisive lines), then the
implementation, then the green run. Live facts were re-verified against Flagsmith OSS
2.295.2 (the repo's compose image) before coding — see "Live API facts".

## Live API facts (probed 29 Nov 2026 on the local compose)

| Probe | Result |
| --- | --- |
| `GET /auth/users/me/` with admin login token | 200, keys include `id`, `email`, `uuid`, `is_superuser` |
| `GET /auth/users/me/` with `Api-Key <org master key>` | **500** (org key is not user-bound) |
| `GET /auth/users/me/` with the org key sent as `Token` | 401 |
| org master key shape | `prefix.secret` (contains a `.`); personal tokens are 40 hex chars |
| `GET /environments/{key}/my-permissions/` (admin) | `{"permissions": [], "admin": true, "tag_based_permissions": []}` |
| same with `Api-Key` | 400 "can only be used with a user and not Master API Key" |
| new user, no grants | `{"permissions": [], "admin": false}` |
| after group grant `VIEW_ENVIRONMENT` on prod | `{"permissions": ["VIEW_ENVIRONMENT"], "admin": false}` |
| view-only user `GET __future__` prod flag | 200 |
| view-only user `PATCH __future__` prod flag | **404** `environment_not_found` |
| re-login same user | identical token |
| `POST /auth/logout/` then `/me` | 204, then 401 "Invalid token." (revoked) |
| org membership | `POST /organisations/{id}/invite-links/ {"role":"USER"}` → hash; user `POST /users/join/link/{hash}/` |
| groups | `POST /organisations/{id}/groups/`, `.../groups/{gid}/add-users/ {"user_ids": [...]}` |
| group perms | `POST /projects/{pid}/user-group-permissions/`, `POST /environments/{key}/user-group-permissions/` |

## TDD log

### Stage 1 — identity module (`src/flagpromote/identity.py`, client `me`/`my_env_permissions`/`logout`)

Tests: `tests/auth/test_auth_identity_unit.py` (30) with the respx fake in `tests/auth/authfakes.py`.

Red (module did not exist):
```
tests/auth/test_auth_identity_unit.py:11: in <module>
    from flagpromote import identity
E   ImportError: cannot import name 'identity' from 'flagpromote'
1 error in 0.15s
```
Green: `30 passed in 0.31s`.

## Baseline on clean origin/main (b14b156) — pre-existing failures, not caused by this branch

Full suite on main: 298 collected, **296 passed, 2 failed** (382 s). Re-verified both on a
clean `git worktree` of origin/main:

1. `tests/depth/test_t6_mcp_inspector_audit.py::test_mcp_inspector_strict_tools_list_schemas_and_annotations`
   — `assert set(by_name) == expected_tools` (line 57). Nothing missing; 5 tools *extra* vs the
   hardcoded 19-tool list: `activity`, `list_flags`, `list_users`, `user_flags` (added in #5) and
   `set_flag` (added in #6). The test was last touched in #4. Strict schema audit itself passes.
   **Verdict: outdated test.**
2. `tests/depth/test_t6_mcp_inspector_audit.py::test_t6_eval_results_artifact_complete`
   — `assert results_file.exists()` (line 115) for `research/t6_eval_results.json`, untracked by
   c474d82 and git-ignored. Passes once the file is restored from `c474d82^`.
   **Verdict: environment/missing untracked artifact.** Restored locally (git-ignored) for this work.

Neither is flakiness; the DB connection timeout seen during setup was Docker bridge
networking in this VM, fixed before any test ran.


## Stage 2-4 TDD: account-only core, gate, CLI, MCP

Red: the new tests/auth files run against an untouched origin/main worktree (respx installed temporarily there):

```
==================================== ERRORS ====================================
_____________ ERROR collecting tests/auth/test_auth_authz_unit.py ______________
ImportError while importing test module '/tmp/main-red/tests/auth/test_auth_authz_unit.py'.
E   ImportError: cannot import name 'authz' from 'flagpromote' (/tmp/main-red/src/flagpromote/__init__.py)
______________ ERROR collecting tests/auth/test_auth_cli_unit.py _______________
ImportError while importing test module '/tmp/main-red/tests/auth/test_auth_cli_unit.py'.
E   ModuleNotFoundError: No module named 'flagpromote.identity'
_____________ ERROR collecting tests/auth/test_auth_core_id_sod.py _____________
ImportError while importing test module '/tmp/main-red/tests/auth/test_auth_core_id_sod.py'.
E   ImportError: cannot import name 'separation_violation' from 'flagpromote.approval' (/tmp/main-red/src/flagpromote/approval.py)
____________ ERROR collecting tests/auth/test_auth_identity_unit.py ____________
ImportError while importing test module '/tmp/main-red/tests/auth/test_auth_identity_unit.py'.
E   ImportError: cannot import name 'identity' from 'flagpromote' (/tmp/main-red/src/flagpromote/__init__.py)
______________ ERROR collecting tests/auth/test_auth_mcp_unit.py _______________
ImportError while importing test module '/tmp/main-red/tests/auth/test_auth_mcp_unit.py'.
E   ModuleNotFoundError: No module named 'flagpromote.identity'
__________ ERROR collecting tests/auth/test_auth_store_ledger_ids.py ___________
ImportError while importing test module '/tmp/main-red/tests/auth/test_auth_store_ledger_ids.py'.
E   ModuleNotFoundError: No module named 'flagpromote.identity'
ERROR tests/auth/test_auth_authz_unit.py
ERROR tests/auth/test_auth_cli_unit.py
ERROR tests/auth/test_auth_core_id_sod.py
ERROR tests/auth/test_auth_identity_unit.py
ERROR tests/auth/test_auth_mcp_unit.py
ERROR tests/auth/test_auth_store_ledger_ids.py
!!!!!!!!!!!!!!!!!!! Interrupted: 6 errors during collection !!!!!!!!!!!!!!!!!!!!
6 errors in 1.50s
main: `fp approve --help` mentions --as: True
main: `fp login` exists: False
main: MCP identity params: {'plan': ['requester'], 'apply': ['actor'], 'withdraw': ['requester'], 'undo': ['requester'], 'delete_flag': ['requester'], 'recreate_flags': ['actor'], 'set_flag': ['actor']}
main: one person typing another name approves: APPROVED
```

Green on the branch: `uv run pytest tests/auth` -> 125 passed.


## Stage 5 — real accounts, provisioning, and two gate fixes found live

Provisioning (`scripts/provision_accounts.py`) and a manual run with the real demo accounts
(requester id 4, approver id 5, agent id 6) surfaced two behaviours the faked tests had not:

1. **Segment-override writes need `MANAGE_SEGMENT_OVERRIDES`.** The agent (target
   `UPDATE_FEATURE_STATE` only) approved-plan apply of `demo_checkout-v2` failed mid-apply:
   `PATCH /api/__future__/.../features/991/ -> 403 "You do not have permission"` (plan FAILED).
   Fix: the apply gate also requires `MANAGE_SEGMENT_OVERRIDES` when any non-refused item writes
   overrides or the target snapshot has overrides, so it refuses *before* the first write; the
   provisioned "update" groups get the permission. Red (gate disabled):
   ```
   FAILED tests/auth/test_auth_authz_unit.py::test_apply_writing_segment_overrides_needs_manage_segment_overrides
   FAILED tests/auth/test_auth_authz_unit.py::test_removing_target_overrides_also_needs_manage_segment_overrides
   2 failed, 1 passed, 19 deselected
   ```
   Green: 22 passed. After re-provisioning, `fp resume` as the agent finished the FAILED plan: APPLIED.
2. **Reject checked permission before separation of duties.** A requester rejecting their own
   plan was told "lacks APPROVE_CHANGE_REQUEST" instead of the actionable SoD message with the
   `fp withdraw` hint (approve already ordered SoD first). Red:
   `FAILED ...::test_requester_without_permission_rejecting_own_plan_gets_the_withdraw_hint — 1 failed, 22 passed`.
   Green after `authz._separation_first` + `approval.review_refusal`: 23 passed.

Other live facts (re-verified this stage):

| Probe | Result |
| --- | --- |
| `POST /auth/users/` (open registration) | 201, returns `key` (token) directly |
| `DELETE /auth/users/me/ {"current_password"}` | 204 (accounts can delete themselves — used for test cleanup) |
| re-joining an org via invite link as an existing member | **500** (provisioning skips the join for members) |
| requester (target `VIEW_ENVIRONMENT`) `PATCH /environments/{key}/featurestates/{id}/` | **403** |
| same token `PATCH /api/__future__/environments/{key}/features/{id}/` | **404** `environment_not_found` |
| agent (target view + update) same `__future__` PATCH | 200 |
| `fp activity` (audit log) after real applies | empty |
| `GET /environments/{id}/features/{fid}/versions/` | `count: 0` (feature versioning v2 off → no `published_by`) |
| environment permission keys | `VIEW_ENVIRONMENT, UPDATE_FEATURE_STATE, MANAGE_IDENTITIES, CREATE_CHANGE_REQUEST, APPROVE_CHANGE_REQUEST, VIEW_IDENTITIES, MANAGE_SEGMENT_OVERRIDES` |

### Live multi-account tests (`tests/auth/test_auth_live_accounts.py`, 13 tests)

A session fixture provisions four throwaway accounts (`fpt-<role>-<rand>@flagpromote.local`) and
four groups with the same code as the demo provisioning, then deletes the accounts
(self-delete) and groups. Each CLI step runs through the real `open_runtime` with that
account's own `FP_USER_TOKEN`. Covered: whoami ids + real permissions; org master key refused
for approve/reject/apply/plan/whoami and at the gate; `--as` cannot impersonate;
self-approval/self-reject refused by id (also for a requester who *holds* approve);
approver without permission refused (agent, outsider); happy path requester → approver →
agent with ledger `requester_id`/`actor_id`/`applied_by_id`; requester cannot apply;
`MANAGE_SEGMENT_OVERRIDES` gate against a real override write; `FP_APPLY_REQUIRES_APPROVER`;
withdraw only by the requester; the requester's direct prod PATCH refused by Flagsmith (404 on
`__future__`, 403 on featurestates) while the source write succeeds; the MCP server acting as
the agent account (no approve tool; requester token refused at apply); `fp login` stores 0600
and `fp logout` revokes server-side (`/me` → 401).

Red: on an untouched origin/main worktree the file fails at collection
(`ModuleNotFoundError: No module named 'flagpromote.identity'`); the behavioural red for main is
the probe above ("one person typing another name approves: APPROVED"). First live run on the
branch exposed test bugs only (wrong JSON key, plan exit code 2, `withdraw` has no `--reason`)
plus the reject-ordering bug in (2). Green: 13 passed (~18 s).

## Mutation testing (mutmut 3.9.0)

Config in `pyproject.toml` `[tool.mutmut]`: mutates only `identity.py`, `authz.py`,
`approval.py`; runs only `tests/auth/` **excluding** `test_auth_live_accounts.py` (the live
suite is never run against mutants). `uv run mutmut run` takes ~35 s.

| Run | Killed | Survived | No tests | Score |
| --- | --- | --- | --- | --- |
| 1 (before targeted tests) | 668 | 231 | 10 | 73.5 % overall |
| final, **new account-auth code** (all of identity.py + authz.py, and approval.py's account/SoD/decision functions) | **786** | **9** | 0 | **98.9 %** |
| final, pre-existing `approval._verify_plan_integrity` / `_strip_seg_ids` (plan-hash integrity, covered by the live suite only) | 8 | 81 | 10 | — |
| final overall | 794 | 90 | 10 | 88.8 % |

`tests/auth/test_auth_mutation_killers_unit.py` (47 tests) was written from the run-1 survivor
diffs (exact refusal messages, journal/approval side effects, idempotent re-approve, URL
normalisation, env-override paths, malformed `/me` bodies, refused-item skipping). Two
equivalent constructs were simplified rather than tested (`login`'s redundant JSON content-type
header; `reject`'s unreachable `reason or ''`). The 9 remaining survivors are equivalent:
`rstrip("/")` → `rstrip("XX/XX")` ×4 (same result for URLs not ending in `X`), `os.open` mode
removed/changed ×2 (immediately followed by `fchmod(0o600)`), `body = {}` → `None` (same "no
token" path), and `approve`'s idempotent branch `prior.get("actor", default)` ×2 (an APPROVED
plan always has a binding approval with an actor).

## Test-change log (binding rule: existing tests are never edited)

Counts: origin/main **298 collected (296 passed, 2 failed — see baseline)**; branch **459
collected**. Every change below is a delete of an existing file plus, for ports, a new
`*_acct.py` file with the same assertions except identity plumbing.

### Retired — tests that solely exercised `--as` / name identity (40 test cases, deleted)

| Test | Why it only tested names |
| --- | --- |
| `tests/depth/test_sod_invisible_chars.py` (whole file) | zero-width/format characters in typed names must not bypass SoD (`_canon_actor`, removed); no typed names exist now |
| `tests/depth/test_withdraw_normalisation.py` (whole file) | case/whitespace normalisation of the typed requester name for withdraw (PR #1's bug #17 fix) |
| `test_approval_boundaries.py::test_allowlist_rejects_case_whitespace_unicode_variants` (8 params) | allowlist spelling variants; the allowlist is gone |
| `test_approval_boundaries.py::test_requester_case_whitespace_unicode_cannot_self_approve_or_reject` (7) | requester-name spelling variants; SoD is by user id (covered by `test_auth_core_id_sod.py`, e.g. same id under another email) |
| `test_approval_boundaries.py::test_editor_case_whitespace_unicode_cannot_approve` (4) | editor-name spelling variants (same) |
| `test_approval_boundaries.py::test_cli_approve_rejects_case_and_whitespace_variants` | `--as` spelling variants on the CLI; `--as` is rejected outright (covered by `test_auth_cli_unit.py`) |
| `test_exploratory_charters.py::test_charter1_invisible_unicode_format_chars_cannot_bypass_sod` (6) | invisible characters in typed names |
| `test_spine_flows.py::test_flow06_allowlist_scoped_per_env` | per-env name allowlist; replaced by Flagsmith per-env permissions (`test_auth_authz_unit.py`, live `test_live_approver_without_permission_is_refused`) |
| `test_mutation_killers.py` approve/reject tests — the "Non-allowlisted" message assertions only (rest ported) | allowlist message |

### Ported — tests covering other behaviour that happened to pass `--as` / `-r` / `requester=` (40 files)

Mechanism: `tests/fp_accounts.py` maps each former name to a deterministic test `Identity`
(`acct("siddhesh")` → user id 1000+crc32, `siddhesh@flagpromote.test`), `strip_identity()`
turns `--as/-r NAME` into "act as that account" (except `fp ledger`, whose `--requester/--actor`
are search filters), `mcp_args()` drops MCP `requester`/`actor`, and the `acct_runtime` fixture
makes `Runtime.who()` return the current test account. Assertions are unchanged except where
the wording of a message is the thing under test (noted).

- `tests/`: `test_cleanup_reject`, `test_cleanup_token_efficiency`, `test_cleanup_undo_diff`,
  `test_cli`, `test_flags`, `test_flow01_walking_skeleton`, `test_flow21_ledger`,
  `test_flow22_30_prune`, `test_flow24_27_recovery`, `test_flow32_abort`, `test_hardening`,
  `test_mcp_flows_4_8_23`, `test_mcp_withdraw`, `test_ops`, `test_robustness_apply_verify`,
  `test_robustness_planner`, `test_spine_flows` (minus flow 6) → each `*_acct.py`.
- `tests/depth/`: `test_approval_boundaries` (minus section 1 above), `test_bugfix_flow12_pipeline`,
  `test_bugfix_undo_clash`, `test_cli_mcp_parity` (MCP text compared with `endswith(_mcp_text(core))`
  because MCP prefixes tool errors), `test_config_banner` and `test_mcp_hints_use_tool_names`
  (set `FP_USER_TOKEN` from the admin token so the real runtime resolves an account),
  `test_exploratory_charters` (minus charter 1), `test_fault_injection`, `test_flagsmith_contracts`,
  `test_independent_oracles`, `test_metamorphic`, `test_mutation_killers` (exact-message pins
  updated to the new SoD/withdraw messages), `test_operational_drills` (real stdio server gets
  `FP_USER_TOKEN`), `test_parser_fuzz`, `test_real_snapshots`, `test_scheduled_apply`,
  `test_secret_canaries`, `test_sqlite_concurrency`, `test_ttl_boundaries`, `test_usability_audit`
  (step 7 now asserts "lacks APPROVE_CHANGE_REQUEST" + "fp whoami"; step 10 asserts
  `fp withdraw <id>` + "only that account") → each `*_acct.py`.
- Ported because they had become **hollow passes** under account auth (they still passed, but
  no longer exercised their target): `test_stateful_lifecycle` (plan op swallowed the identity
  error; port adds a guard that plans are actually created plus id-based SoD invariants),
  `test_unknown_tag_fails_closed` (CLI exited 1 because of `-r`, not the unknown tag),
  `test_mcp_fuzz` (calls stopped at identity resolution).

Unchanged existing files that still pass and use real admin-token identity resolution:
`test_mcp_errors`, `test_mcp_noop`, `test_mcp_prune`, `test_differential_oracle`.

No test is skipped.
