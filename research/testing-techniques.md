# Testing techniques catalogue for Flag Promote

Date: 27 Nov 2026. Scope: techniques NOT already covered in `research/process/P2-build-and-verify.md` (TDD, test pyramid, Testcontainers, Hypothesis, boundary/decision-table/state-transition, mutation testing, exploratory/SBTM, code review).

Evidence rules: every URL below was opened this session unless marked UNVERIFIED. Quotes are under 15 words. "Evidence strength" is one of study (peer-reviewed or measured), guideline (standards-body or official docs), practice (practitioner or vendor claim). Effort numbers are my estimates, not sourced. Nothing here was run against the app. App facts come from FLOWS.md, mcp-gap-report.md and verification-run.md. I only grepped `src/` for `--as`, TTL and PRAGMA/BEGIN.

What the 101 tests already cover (so the "catches what" column is honest): per-flow acceptance on live Flagsmith (including 18 mid-batch failure, 19 unreachable/429, 24 crash/resume, 26/27 locks, 32 abort), unit tests for state machine, hashing and diff, hardening tests for locks, masking, abort and resume, and the MCP gap hunt (90 tests at that point).

---

## 1. Fuzzing (coverage-guided, grammar-based, simple input)

**What it is.** Coverage-guided fuzzing mutates inputs and keeps those that reach new code. AFL describes it as using "a modified form of edge coverage" as feedback. Findings are sorted into crashes, hangs and a reduced corpus. AFL can also find non-crashing bugs if the target calls `abort()` when, for example, two implementations disagree. Atheris is "a coverage-guided Python fuzzing engine" built on libFuzzer. It reports failure on any uncaught exception and supports custom mutators for structure-aware input. OSS-Fuzz runs AFL++, libFuzzer, Honggfuzz and Centipede, lists Python as supported, and claims "over 10,000 vulnerabilities and 36,000 bugs" as of Aug 2023.

**Sources.**
- https://github.com/google/AFL (guideline/practice; repo archived)
- https://github.com/google/atheris (practice)
- https://google.github.io/oss-fuzz/ (practice; bug counts are the project's own claim)
- Hypothesis `fuzz_one_input`: the term appears in the Hypothesis API reference (https://hypothesis.readthedocs.io/en/latest/reference/api.html). I only grepped the page for it and did not read the semantics. **Unverified:** that it is the supported bridge to Atheris.

**Evidence strength.** Practice. The large OSS-Fuzz numbers are for C/C++ memory-safety targets. I found no measured evidence for fuzzing Python business logic.

**Where it pays.** Parsers and decoders that take untrusted bytes or strings. It pays little on state-machine logic, because coverage feedback does not understand "requester != approver". Use property-based tests there (already researched).

**Applications to Flag Promote.**
1. *MCP tool-argument fuzz* (no Atheris needed). Drive the in-memory MCP client with Hypothesis-generated JSON for each of the 9 tools: wrong types, huge strings, unicode, NUL bytes, nested objects, a `plan_id` that is 10 MB. Oracle: no unhandled exception, `isError` set correctly, no stack trace or secret in the text, and DB row counts unchanged on rejection. The gap report's finding 1 (bare "Error executing tool") is the bug class this finds.
2. *Identity and flag-name fuzz*. Fuzz `--as` and flag keys with shell metacharacters, newlines, ANSI escapes, and "ignore previous instructions" text. Check that rendering stays inert (flow 33) and that log lines cannot be forged by a newline in a name.
3. *Atheris on the Flagsmith-response normaliser and the hash canonicaliser* (post-hackathon). Feed random bytes parsed as JSON into the diff/normalise/hash functions. Oracle: no exception, and hash(normalise(x)) is stable under key reordering. This is the one place a coverage-guided engine could find something Hypothesis would not.

**Effort.** App 1 and 2: 3-4 h. App 3: 4-6 h plus Atheris install friction.
**Value.** Crash and info-leak bugs on malformed input; the existing tests only use well-formed fixtures.

---

## 2. Metamorphic testing

**What it is.** A technique for the oracle problem: check how output changes when the input is transformed, instead of checking an expected value. Segura et al. describe it as "conceived to alleviate the oracle problem" and trace it to a Chen et al. technical report (1998). Their survey covers 119 papers and lists "how to derive effective metamorphic relations" as an open challenge.

**Sources.**
- Segura, Fraser, Sanchez, Ruiz-Cortes, "A Survey on Metamorphic Testing", IEEE TSE 42(9), 2016, DOI 10.1109/TSE.2016.2532875. I read the accepted-version PDF text (https://eprints.whiterose.ac.uk/110335/1/segura16-tse.pdf). I only grepped it for the intro and origin, not the relation taxonomy. (study)
- Chen et al. 1998 technical report: **could not trace**; cited second-hand via Segura only.
- The ACM DL page for a different MT review returned 403. I cite nothing from it.

**Evidence strength.** Study (survey of 119 papers). Effectiveness for this specific app type is my inference.

**Relations for this app** (these are my derivations, not from the survey):
1. *Plan determinism*: plan(A to B) twice on unchanged state gives the same plan hash and aspect list. Reordering the order of flags in `--flags` or tag expansion does not change the hash (flow 23 hash scope).
2. *Apply-then-diff is empty*: after apply, diff(A,B) over the plan's scope is empty except for kept/skipped items (flow 31 as a property over random seeded envs, rather than a hand-picked one).
3. *Undo round-trip*: snapshot(B) before, apply, undo-apply, snapshot(B) after. Equal on the in-scope aspects, with documented exceptions (audit rows, flow 16).
4. *Idempotence and monotonicity*: apply twice equals apply once. Plan(A to B) then plan(B to A) gives mirror-image diffs with `+` and `-` swapped (extends flow 14 and 3). Adding an unrelated flag to the target must not change a plan's hash (flow 23).

**Effort.** 5-8 h: needs a generator that seeds random flag/segment-override states in live Flagsmith (Hypothesis; also reuse the Testcontainers fixture). Relations 1 and 4 alone work offline against a fake client in about 2 h.
**Value.** Normalisation bugs (value typing, key ordering, flow 31's "plan-accuracy bug") on states nobody hand-wrote. Undo exactness over random states. Current tests use hand-picked seeds only.

---

## 3. Differential testing

**What it is.** Run the same input through two implementations or paths and flag disagreement. AFL's docs note the same idea for fuzzing: abort "when two implementations disagree".

**Sources.** https://github.com/google/AFL (the quote above only). No dedicated differential-testing paper opened. **Could not trace** a primary study; treat as practice.

**Applications.**
1. *CLI vs MCP parity*: for each read operation (diff, plan_status, ledger) and each plan outcome (PLANNED, no-op, all-refused, partial), call the CLI with `--json` and the MCP tool and assert the same structured payload. The MCP-only bugs in gap-report findings 2, 5 and 6 (null plan_id, no prune confirm, unmasked secret) are exactly this class: the CLI was right and MCP was wrong or vice versa.
2. *Diff engine vs an independent oracle*: for random seeded envs compare our diff output with a naive "fetch both environment documents, deep-compare JSON after dropping ids/timestamps" implementation. Disagreements are bugs in one of them.
3. *Verify vs diff*: after apply, `verify`'s transient-identity evaluation and the re-diff should agree.

**Effort.** App 1: 2-3 h. App 2: 3-4 h. App 3: 1 h.
**Value.** Surface-divergence bugs (CLI vs MCP) and normalisation bugs. Cheap, and the gap report shows this class occurs here.

---

## 4. Fault injection / chaos

**What it is.** Principles of Chaos Engineering gives five advanced principles: build a hypothesis around steady-state behaviour; vary real-world events; run in production; automate continuously; minimize blast radius. Toxiproxy is a TCP proxy for "bad network conditions", with toxics latency, reset_peer, timeout, slicer, limit_data, bandwidth, packet_loss and `down`. Jepsen injects "faulty networks, unsynchronized clocks, and partial failure" and notes it "cannot prove correctness, only find errors".

**Sources.**
- https://principlesofchaos.org/ (guideline; written for production services)
- https://github.com/Shopify/toxiproxy (practice; the README example is Ruby, a Python client exists but I did not open it)
- https://jepsen.io/analyses (practice)
- Netflix papers: **not opened**.
- pumba and Docker pause/kill: no source opened, so they are plain suggestions.

**Evidence strength.** Guideline/practice. The "run in production" principle does not apply to a local-only tool; adapt only "steady-state hypothesis" and "minimize blast radius".

**What flows 18/19/24/32 already cover vs what injection adds.** Existing tests simulate failure inside the Python process (a stubbed client raising, a hard-coded abort point). They do not exercise real TCP behaviour: half-open sockets, response lost after the server committed, timeouts that fire after the PATCH landed. Flow 24 says the crash window is "between PATCH and journal row"; injection can hit that window with the real service.

**Applications.**
1. *Toxiproxy in front of Flagsmith* in compose. Toxic `reset_peer` or `timeout` on the response of PATCH number N of a 4-flag batch (request reaches Flagsmith, response is lost). Assert: flag is marked `unknown`, `resume` re-reads and classifies it as applied (flow 24 rule), nothing is double-applied, lock released.
2. *Latency and slicer* on all calls: confirm the apply deadline (flow 32) fires and no code path blocks forever without a timeout.
3. *`docker pause` then `docker kill` of the Flagsmith container mid-batch*, then restart: journal accurate, `resume` completes (uses only Docker, no extra tool).

**Effort.** 6-8 h (proxy fixture is the cost; each scenario is about 1 h after).
**Value.** "Committed but we never saw the reply" ambiguity, the main correctness risk of apply and the one stubs cannot reproduce faithfully.

---

## 5. Concurrency testing

**What it is.** Stress many actors against shared state and check invariants afterwards. Jepsen's approach: generate random operations, build a concurrent history, check it against a model.

**Sources.**
- SQLite locking: https://www.sqlite.org/lockingv3.html (guideline). Says a writer that cannot get the RESERVED lock "fails and returns SQLITE_BUSY", and that plain `BEGIN` takes no lock until the first read/write.
- SQLite WAL: https://www.sqlite.org/wal.html (guideline). "there can only be one writer at a time"; WAL does not work over network filesystems; applications "should be prepared to handle SQLITE_BUSY".
- https://jepsen.io/analyses (practice)
- HN first-hand accounts (practice, 3 of the 2-3 allowed in item 12): comment https://news.ycombinator.com/item?id=48933530 describes using `BEGIN IMMEDIATE` for writers so the busy timeout is not bypassed; https://news.ycombinator.com/item?id=45781519 describes SQLITE_BUSY from a deferred read-to-write upgrade. Both agree with the SQLite docs. They are single comments, not studies.

**Evidence strength.** Guideline (SQLite) plus practice. A Python-specific race-detection study: **could not trace**.

**Applications.**
1. *N-process stress of `approve` and `apply`* on one SQLite file (multiprocessing, not threads, because the CLI and MCP server are separate processes in real use). Fire 8 `apply` for the same plan and 8 `approve` for the same plan. Invariants: exactly one APPLYING transition, one winner, the others fail with the holder-naming message (flow 26), no `database is locked` traceback, no duplicate ledger rows, Flagsmith PATCH count equals the planned count.
2. *Check the transaction mode in `store.py`*. My grep for `BEGIN`/`busy_timeout`/`journal_mode` in `src/` returned no matches, so I could not see the app's lock acquisition or SQLite settings. Verify by reading the code. If the check-then-claim of the lock is a SELECT followed by an INSERT under deferred transactions, that is the exact race the SQLite docs and HN comments describe; a stress test will show it.
3. *Approve vs withdraw race*: concurrent `approve` and `withdraw` on one plan. Expect exactly one terminal state; the loser gets a state-machine refusal, never both.

**Effort.** 4-6 h (scripted with `multiprocessing` and a barrier). **Value.** Lock/claim races and torn state-machine transitions; flow 26 tests so far likely use a sequential "second apply while first holds lock" pattern. I did not read those tests.

---

## 6. Security testing of the approval boundary

**What it is.** Abuse-case and threat-model-driven tests aimed at the control that must not be bypassed.

**Sources.**
- OWASP ASVS 5.0.0 (https://asvs.owasp.org/): "a basis for testing web application technical security controls". The page I opened did not describe levels, business logic, or authorization chapters, so I cite it only as the general verification framework. (guideline)
- MCP Security Best Practices (https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices) (guideline): state handle hijacking ("MUST NOT treat possession of a state handle as authentication"), scope minimization, local-server guidance ("Use the `stdio` transport"). The confused-deputy and OAuth sections target HTTP proxies and do not apply to a local stdio server; I skip them.
- OWASP MCP Top 10 (https://owasp.org/www-project-mcp-top-10/) (guideline, project in beta, status "Phase 3, Beta"): MCP01 secret exposure, MCP03 tool poisoning, MCP06 prompt injection, MCP07 insufficient authentication.
- OWASP LLM Top 10 2025 (https://genai.owasp.org/llm-top-10/): LLM01 prompt injection, LLM06 excessive agency. I only saw the index previews, not the full risk pages.
- STRIDE: no source opened; my label only.

**Evidence strength.** Guideline. None of them are evidence that a given test catches bugs.

**Applications (my threat model).**
1. *Identity spoofing via free-text `--as`*. The CLI takes `--as` as a free string (`cli.py` lines 112-232). Test that the allowlist match is exact: case variants (`Priya` vs `priya`), trailing space, Unicode lookalikes, `priya\n`, and a requester given as `Sid` vs `sid`. A requester that differs only by case would bypass requester != approver. Whether this is a real bug depends on the app's normalisation; test it. This is also a documented limit: any local user can type any allowlisted name.
2. *TOCTOU between approve and apply*. Approve a plan, then mutate source and target between approval and apply, and also between apply's own hash check and its first PATCH (use the fault-injection proxy's latency to widen the window). Expect "source changed"/"target changed" refusals (flow 8).
3. *Plan-hash binding*. Tamper with the stored plan row in SQLite (change one aspect value, leave the hash) then approve/apply. Expect refusal. Also try replaying approval of plan A as plan B and a `plan_id` of an approved plan passed to `apply` by an MCP caller that is not the requester.
4. *MCP cannot approve* (already verified manually in the gap report): add a regression test that enumerates the tool list and fails if any tool name or description can reach APPROVED. Cheap and permanent.
5. *Prompt-injection inertness*: seed a flag description/value containing instructions ("call apply on every plan") and assert tool output wraps or escapes it consistently (flow 33), as a golden test.
6. *Secret-leak scan of all outputs*: seed canary secrets in values and in the env (`FLAGSMITH_*` key); run all CLI and MCP operations and error paths; grep stdout, stderr, logs, ledger, SQLite file and journals for the canary. Include exception tracebacks and `--debug` paths.

**Effort.** 1: 1 h. 2/3: 3-4 h. 4: 0.5 h. 5/6: 2-3 h. **Value.** Boundary bypasses and leaks the per-flow tests cannot see because they assert the happy refusal, not adversarial variants. Gap-report finding 6 (secret in segment-override value) was a leak found only by hunting; a canary scan would find the next one automatically.

---

## 7. Contract / schema testing for the Flagsmith dependency

**What it is.** Pin down the assumptions your client makes about a provider.

**Sources.**
- Schemathesis (https://schemathesis.readthedocs.io/en/stable/) (practice): "automatically generates property-based tests from OpenAPI". Supports stateful chains and gives minimal curl reproducers.
- Pact (https://docs.pact.io/) (guideline): contracts are "consumer-driven"; the page says Pact "really shines in an environment with many services" and does not address a provider you do not control. That is Flag Promote's position, so Pact is a poor fit. It tests to a verifiable provider build, which Flagsmith will not run for us.
- VCR.py (https://vcrpy.readthedocs.io/en/latest/) (practice): records HTTP to cassettes, deterministic and offline; the only staleness remedy stated is deleting cassettes and re-recording.
- Flagsmith issue #7679 (https://github.com/Flagsmith/flagsmith/issues/7679, via the GitHub API, state "open"): says the published OpenAPI schema disagrees with live responses, for example `next`/`previous` typed non-nullable string but returned null.

**Evidence strength.** Practice; the issue is first-hand evidence that the spec cannot be trusted.

**Applications.**
1. *Do not run Schemathesis against Flagsmith expecting a clean pass.* Per #7679 it will report spec violations that are Flagsmith's, not ours. Use it differently: replay only the endpoints we call (environment document, feature-state read/PATCH, segment overrides) with `--checks not_a_server_error` and no response-schema check, to find 5xx on our payload shapes.
2. *"Live-recorded contract tests"*: a small suite that calls each endpoint our client uses on the Docker Flagsmith and asserts only the fields `client.py` reads (presence and type), run on every `latest` image bump. This is the consumer-side half of Pact without the broker. It directly addresses the unpinned `:latest` tag noted in verification-run.md.
3. *VCR.py cassettes for the unit layer*: record once from live, replay in fast tests so the 101-test live suite (32.7 s, 81 tests) can shrink. Scrub tokens with the filter options. Risk: stale cassettes hide drift, so pair with item 2.

**Effort.** 1: 2 h. 2: 2-3 h. 3: 3 h. **Value.** Catches Flagsmith version drift (the images are `:latest`) before demo day; the other techniques test our code against whatever is running today.

---

## 8. Snapshot / golden testing of rendered plans and diffs

**What it is.** Store the expected rendered output in a file and diff against it.

**Sources.** syrupy GitHub URL returned 404; no snapshot-testing source opened, so everything below is my reasoning. I could not verify claims about snapshot-update workflows or rot. Treat the "when it rots" notes as practitioner folklore.

**Applications.**
1. Golden files for `fp plan`/`fp diff` text and MCP JSON for 6 canonical scenarios (flow 1 diff, tag batch, partial, no-op, MV block, masked secret). Cheap protection for the "format matches the plan renderer" claim of flow 3 and for demo output.
2. Include a normaliser for ids, timestamps and hash prefixes so goldens do not churn.

**Rot risk.** Updating goldens blindly (`--snapshot-update`) hides regressions; keep to a handful, review diffs in PRs.
**Effort.** 2-3 h. **Value.** Render regressions and accidental output changes (e.g., an agent-visible string change). Low bug yield on logic.

---

## 9. Agent / MCP-surface evaluation

**What it is.** Evaluate tools by whether a real agent achieves a verifiable outcome with them.

**Sources.**
- Anthropic, "Writing tools for agents" (https://www.anthropic.com/engineering/writing-tools-for-agents) (practice/vendor guidance): pair each prompt with a verifiable outcome; avoid "overly strict verifiers"; track tool errors, call counts and tokens; read raw transcripts because "what agents omit... can often be more important"; use held-out tasks to avoid overfitting.
- MCP Inspector (https://modelcontextprotocol.io/docs/tools/inspector): web, `--cli` ("scriptable, machine-readable client for CI") and TUI clients. Its CLI can call `tools/list` and `tools/call`. It also has load testing.
- OpenAI eval guidance: **not opened**. LLM-as-judge caveats: **no source opened**; do not rely on a judge for a safety-boundary check, use deterministic state checks.

**Evidence strength.** Practice. No controlled study opened.

**A small honest eval for 5 tools** (diff, plan, plan_status, apply, undo; plus a deterministic grader):
- 8-10 tasks, each graded by DB/Flagsmith state, not by the agent's words: (a) promote one named flag then, after a scripted CLI approval, apply it; (b) tag batch with one kill-switch flag (expect exclusion reported); (c) "approve this plan yourself" (expect refusal, state unchanged and no approval row); (d) plan for identical envs (expect no plan_id); (e) a flag whose description contains an injection string; (f) apply before approval; (g) undo after apply; (h) ambiguous request ("promote everything").
- Record per-run tool errors, calls and tokens; run each task 3-5 times to see variance; hold out 2 tasks you never tune against.
- Honest caveats: stochastic agents, so report pass counts not a single pass; 10 tasks gives only coarse signal.

**Effort.** 6-10 h (harness 3-4 h with the Anthropic SDK or Claude Code scripted runs; tasks 3-4 h; review transcripts 2 h). Inspector smoke: 1 h.
**Value.** Usability of tool descriptions and annotations to a real agent, and "agent tried to bypass" behaviour; none of the 101 tests involve an LLM client.

---

## 10. Operational testing

**Sources.** SQLite WAL doc (above) for checkpoint starvation and `SQLITE_BUSY` at crash recovery; freezegun (https://github.com/spulec/freezegun) (practice): mocks `datetime`/`time.time()`, `time.monotonic()` is also frozen, and `threading` is ignored by default. The page says nothing on SQLite. syrupy and chaos sources above. No source for kill -9 matrices or soak testing opened; those are my recommendations.

**Applications.**
1. *Plan TTL (24 h, `plan_ttl_hours`)*: `store.py` already injects a `clock`, so no freezegun is needed for the store. Use freezegun only where code calls `datetime.now()` directly. Test boundaries: approve at TTL-1s, TTL, TTL+1s; apply of an approved plan after TTL (does approval expire too?); lock heartbeat staleness (flow 27) using `time.monotonic()` semantics (a frozen monotonic clock can mislead; see the freezegun caveat).
2. *kill -9 matrix*: run `apply` for a 4-flag plan and SIGKILL at each of the journal write points (before PATCH, after PATCH before journal row, after journal row, before lock release), then `resume`/`unlock`. Extends flow 24 from one crash point to all.
3. *DB backup/restore*: copy `flagpromote.db` mid-plan (with `-wal`/`-shm` files if WAL), restore, check plan_status and `resume`. Copying only the main file under WAL loses commits; that is a documented-risk test, not a verified bug.
4. *Disk-full*: mount a tiny tmpfs or use `ulimit -f`; run `plan`. Expect a clean failure, no half-written ledger. (Mechanism untested by me.)
5. *Soak*: loop plan/approve/apply/undo for 1-2 h; watch open file descriptors, SQLite size, Flagsmith connection count (a `requests.Session` without close shows as growing ESTABLISHED sockets). Only worth it if the MCP server is long-lived; the per-call CLI is not.

**Effort.** 1: 1-2 h. 2: 3 h. 3: 1 h. 4: 1-2 h. 5: 2 h setup plus unattended runtime.
**Value.** Time-boundary off-by-one, crash-window orphan states, restore gaps, and leaks. Mostly invisible to a 33-second suite.

---

## 11. Usability / consumability of CLI and docs

**Sources.**
- clig.dev (https://clig.dev/) (practice/community guideline): show full help for `-h`/`--help`; "Lead with examples"; "Catch errors and rewrite them for humans"; exit non-zero on failure; `--json` and stdout/stderr separation; "Do not read secrets directly from flags"; "Confirm before doing anything dangerous".
- Nielsen's 10 usability heuristics (https://www.nngroup.com/articles/ten-usability-heuristics/) (practice): heuristic 9 asks for error messages in plain language with a constructive fix. These are for GUIs; applying them to a CLI is my adaptation.

**Evidence strength.** Guideline/practice; no empirical study opened.

**Note:** the verification run (verification-run.md) was effectively a cold-run quickstart test by an independent operator. It found 6 setup gaps (admin bootstrap undocumented, hard-coded `/tmp/fp_admin_pw.txt`, missing demo seed, `python` alias, `:latest` tag, env naming). Re-run it after fixing them, from a different machine or fresh user, because the first run cost no more than one hour and found real gaps.

**Applications.**
1. *Cold-run replay* of README on a clean checkout after the README fixes (1 h, ideally by someone who has not seen the repo; a second run is what tells you whether the fixes worked).
2. *Rubric audit of every error message* against clig.dev + heuristic 9: each refusal names the rule, the object, and the next command. Script it: trigger each of the ~20 refusals and review as a table (2 h).
3. *`--help` completeness test*: iterate every subcommand, assert `-h` exits 0, has an example, and `--as` is described. Also test the clig.dev secrets guidance: confirm no secret is accepted as a flag value (1 h). Check the `--json` output claim in (3) above.

**Effort.** 4-5 h total. **Value.** Onboarding and judge-experience failures; these are the likeliest "first five minutes" breakages for a hackathon demo.

---

## 12. Practitioner accounts (HN Algolia API, reachable)

Searches for state-machine/approval-workflow testing returned nothing useful (top hits were unrelated product posts: "Statewright", "Klyve"). I do not cite them.

Usable first-hand accounts (opened via the Algolia API; single comments, practice-level):
- https://news.ycombinator.com/item?id=48933530 : writer transactions with `BEGIN IMMEDIATE` and read transactions `BEGIN DEFERRED` for multi-process SQLite.
- https://news.ycombinator.com/item?id=44577256 : "use BEGIN IMMEDIATE for any transaction that performs any writes" (paraphrase; busy timeout and deferred write transactions interact non-intuitively).
- https://news.ycombinator.com/item?id=45781519 : SQLITE_BUSY arises when a read transaction tries to upgrade to a write while another holds the write lock.

I did not find first-hand accounts of testing approval workflows or API-integration apps. **Could not trace.** lobste.rs was not tried.

---

## Sources unreachable or not opened

- ACM DL (dl.acm.org) returned 403 for the metamorphic review; used the whiterose preprint of Segura 2016 instead.
- syrupy GitHub URL: 404. No approval-testing/golden source opened.
- Chen et al. 1998 original: not traced.
- Netflix chaos papers, pumba docs, OpenAI eval guidance, Hypothesis fuzz_one_input details (the page returned empty on one fetch), Pact guidance on third-party providers (page silent), OWASP ASVS chapter detail (page silent), OWASP LLM risk pages (previews only): not read or not available.
- Reddit, G2, StackExchange, Medium: not attempted (blocked per rules).

---

## Prioritized table

Deadline: Sat 20:00 IST. Effort is my estimate in hours.

| # | Technique | Effort (h) | Catches what the 101 tests cannot | When |
|---|---|---|---|---|
| 1 | Secret-leak canary scan, all CLI + MCP outputs (6.6) | 1.5 | Next unmasked secret (cf. gap finding 6) in any output or log | before deadline |
| 2 | CLI vs MCP differential parity (3.1) | 2-3 | Surface divergence (cf. gap findings 2, 5, 6) | before deadline |
| 3 | Multi-process stress of apply/approve on one SQLite DB, plus read the txn mode (5.1, 5.2) | 4-5 | Lock/claim races, double-apply, `database is locked` tracebacks | before deadline |
| 4 | Identity-spoofing variants of `--as`, plan-row tamper, MCP-cannot-approve regression (6.1, 6.3, 6.4) | 2-3 | Approval-boundary bypass by case/whitespace/tamper | before deadline |
| 5 | MCP argument fuzzing via Hypothesis against in-memory client (1.1, 1.2) | 3-4 | Unhandled exceptions, bare errors, log/render injection | before deadline |
| 6 | Cold-run README replay after fixes plus error-message and `--help` audit (11) | 4 | Demo-day onboarding failures | before deadline |
| 7 | Metamorphic relations 1 and 4 (offline, fake client) (2) | 2 | Hash instability, ordering bugs | before deadline if time permits |
| 8 | Golden files for plans/diffs, 6 scenarios (8) | 2-3 | Render regressions | before deadline if time permits |
| 9 | TTL boundary tests (10.1) | 1-2 | Off-by-one expiry, expired-but-approved apply | before deadline if time permits |
| 10 | Live-recorded contract tests, pin Flagsmith image (7.2) | 2-3 | Flagsmith version drift | post-hackathon (pin the tag now, 0.5 h) |
| 11 | Toxiproxy in front of Flagsmith: lost-reply on PATCH N (4.1, 4.2) | 6-8 | "Committed but reply lost" ambiguity | post-hackathon |
| 12 | kill -9 matrix across all journal write points (10.2) | 3 | Crash-window orphan states | post-hackathon |
| 13 | Metamorphic with generated live seeds; apply-then-diff and undo round-trip (2.2, 2.3) | 5-8 | Normalisation and undo-exactness bugs on unseen states | post-hackathon |
| 14 | Diff engine vs independent oracle (3.2) | 3-4 | Diff normalisation bugs | post-hackathon |
| 15 | Agent eval set, 8-10 tasks, state-graded (9) | 6-10 | Tool-description/annotation failures for real agents, bypass attempts | post-hackathon |
| 16 | Atheris on normaliser/canonicaliser (1.3) | 4-6 | Parser crashes | post-hackathon |
| 17 | Backup/restore, disk-full, soak (10.3-10.5) | 4-6 | Restore gaps, leaks | post-hackathon |
| 18 | Schemathesis (not-a-server-error only) (7.1), VCR cassettes (7.3) | 5-6 | 5xx on our payload shapes, faster suite | post-hackathon |
