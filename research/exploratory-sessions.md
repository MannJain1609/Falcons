# Flag Promote — Exploratory Testing Chartered Sessions (T11)

Two time-boxed exploratory charters executed against live local OSS Flagsmith (`2.295.2`), SQLite WAL ledgers, Typer CLI, and MCP stdio surfaces on branch `cursor/test-depth-remote-af98`.

---

## Session 1 — Adversarial Requester

- **Charter**: Probe ways an untrusted requester, compromised agent prompt, or malicious caller could bypass separation of duties, experiment locks, prune safeguards, or hash integrity across CLI, MCP, and SQLite.
- **Target**: `planner.build_plan`, `approval.{approve,reject,withdraw}`, `apply.apply_plan`, `undo.build_undo_plan`, `render`, and MCP `server.py`.
- **Probes Executed**:
  1. **Bypassing `running-experiment` via `include=`**: Attempted `build_plan(..., feature_names=[exp], include=(exp,))` on a `running-experiment`-tagged flag.
     - *Observation*: Refused cleanly (`plan_id=None`); `experiment_tags` refusal runs before `kill_switch_tags`, so `include=` only overrides kill-switch flags and cannot flatten experiments.
  2. **Invisible Unicode & homoglyph actor spoofing against SoD (`requester` vs `approver`)**: Tested `"Mann"`, `"mann "`, `"\u200bmann"` (ZWSP), `"mann\u200d"` (ZWJ), `"\ufeffmann"` (BOM), `"ma\u00adnn"` (soft hyphen), `"mann\u200c"` (ZWNJ), `"ma\x00nn"` (NUL), `"ｍａｎｎ"` (NFKC fullwidth), and `"m\u0430nn"` (Cyrillic `а`).
     - *Observation & Bug #17 Found*: `NFKC + strip().casefold()` caught fullwidth `"ｍａｎｎ"`, case, and spaces, **but `"\u200bmann"` and other Unicode `Cf`/`Cc` invisible format/control characters bypassed `_canon_actor`**, allowing real allowlisted `"mann"` to self-approve their own plan (`ZERO-WIDTH SELF-APPROVAL BYPASS CONFIRMED`).
     - *Fix (TDD)*: Updated `approval._canon_actor` to strip `unicodedata.category(ch) in ("Cf", "Cc")` after `NFKC` normalization; verified in `tests/depth/test_exploratory_charters.py` (`6/6` parametrized invisible-char tests failing before fix, passing after).
     - *Note on Cyrillic homoglyph `"m\u0430nn"`*: Blocked by allowlist check unless an administrator explicitly put `"m\u0430nn"` on `FLAGPROMOTE_APPROVERS`; noted as residual risk when allowlists themselves aren't ASCII-constrained.
  3. **Trailing whitespace on requester in `withdraw`**: Created a plan as `"siddhesh "` and attempted `withdraw(..., "siddhesh")`.
     - *Observation*: Blocked cleanly (`"only the requester or an editor may withdraw"`), keeping exact author ownership while `_canon_actor` blocks invisible-char SoD evasion on `approve`/`reject`.
  4. **Arbitrary `actor` on `apply` after approval**: Verified `apply_plan(..., actor="rogue_applier")` succeeds after a valid out-of-band approval by `siddhesh`, and `ledger` accurately records `approver="siddhesh"` (separating approver identity from applier identity).
  5. **Undo of an undo**: Applied `p1` (`v1 -> v2`), built & applied `u1` (`v2 -> v1`), then built & applied `u2 = build_undo_plan(u1)` (`v1 -> v2`).
     - *Observation*: Both `p1` and `u1` flip cleanly to `UNDONE`, `u2` finishes `APPLIED`, and live Flagsmith restores to `v2`.
  6. **`confirm_prune` token binding**: Checked `render.prune_token` on a prunable plan.
     - *Observation*: Token binds cleanly (`prune <n>`) to the exact preview count of flags losing all overrides; non-zero removals require exact token match.

---

## Session 2 — Operational Chaos

- **Charter**: Probe partial failures, deleted upstream objects, dead Flagsmith endpoints, mid-batch cooperative aborts, and malformed CLI query inputs.
- **Target**: Live Flagsmith + `apply_plan`, `resume_plan`, `verify_plan`, `unlock`, `abort`, and `cli.app`.
- **Probes Executed**:
  1. **External Flagsmith deletion between `approve` and `apply`**: Approved plan for `f_del`, then deleted `f_del` in Flagsmith (`DELETE /projects/1/features/{id}/`), then ran `apply_plan`.
     - *Observation*: Failed closed cleanly (`ApplyError: Flagsmith unreadable during pre-apply check ... 404 feature_not_found`), released target lock (`lock=None`), and wrote nothing.
     - *Residual risk noted*: The plan stays in `APPROVED` until TTL expiration because `withdraw` only accepts `PLANNED` plans (`APPROVED` plans cannot be withdrawn cleanly if their Flagsmith feature was deleted).
  2. **Mid-batch cooperative `abort` followed by `resume_plan`**: Triggered `store.request_abort(plan_id, requested_by="vedang")` immediately after flag 1 of a 2-flag apply batch wrote to Flagsmith, then invoked `resume_plan`.
     - *Observation*: `apply_plan` stopped cleanly after flag 1 with `state="FAILED"`, `applied=[f1]`, and `lock=None`; `resume_plan` then recovered cleanly to `state="APPLIED"`, applying `f2` without re-writing `f1` and releasing the lock.
  3. **Malformed `--since` / `--until` dates on `fp ledger`**: Executed `fp ledger --since not-a-date --until 9999`.
     - *Observation*: Exited `0` cleanly (`(no plans)`) via lexicographic SQL comparison without crashing, though invalid date syntax is not rejected with a warning.
  4. **Dead Flagsmith endpoint (`127.0.0.1:59999`) across `diff`, `plan`, and `verify`**: Executed CLI commands against a closed TCP port with `max_retries=0`.
     - *Observation*: All three exited `1` with single-line `error: ... Connection refused` diagnostics and zero Python tracebacks.
