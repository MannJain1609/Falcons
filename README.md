# Flag Promote

**Promote Flagsmith feature flags from one environment to another the way you ship code: diff, second-person approval, atomic apply, verify, undo. Driven by an AI agent over MCP or by a person over the CLI.**

Toggle Wars hackathon (WeMakeDevs), Track 02 · Team Falcons: Mann, Siddhesh, Vedang

[Setup & usage](docs/SETUP_AND_USAGE.md) · [Architecture](docs/ARCHITECTURE.md) · [Demo runbook](docs/demo.md)

[![Watch the 3-minute demo](https://img.youtube.com/vi/y4o-Zd11qH8/maxresdefault.jpg)](https://youtu.be/y4o-Zd11qH8)

**▶ [Watch the demo on YouTube](https://youtu.be/y4o-Zd11qH8)** (3 min)

## Why

Moving a flag from staging to production is still done by hand in the dashboard: open it in both environments, compare by eye, re-type the value, re-create the segment overrides. There is no diff, no approval record, no undo, and nothing stops you promoting a kill switch or flattening a running experiment. Flag Promote turns that into a reviewed, approved, verified change.

## How it works

```mermaid
sequenceDiagram
    participant A as AI agent (MCP)
    participant F as Flag Promote
    participant H as Reviewer (CLI)
    participant S as Flagsmith
    A->>F: diff / plan --tag release-42
    F->>S: read source + target
    F-->>A: plan + content hash
    A->>F: apply
    F-->>A: refused: not approved
    H->>F: fp approve <plan> --as reviewer
    Note over F,H: requester ≠ approver · bound to the plan hash
    A->>F: apply
    F->>S: re-hash both environments, then one atomic write per flag
    F->>S: verify through throwaway identities
    F-->>A: APPLIED · VERIFIED
```

- **diff / plan** — current vs proposed for each flag: enabled, value, multivariate weights, every segment override. Plans are content-hashed and stored.
- **approve** — a named reviewer who is not the requester, on the CLI. Agents have no approve tool.
- **apply** — re-reads both environments first; any drift voids the plan instead of writing. Each flag is one atomic write.
- **verify** — re-reads production and evaluates it through throwaway identities, naming the segment that matched.
- **undo** — restores the pre-apply snapshot, through the same approval gate.
- **schedule** — `--not-before <time>`: approved now, written later by `fp run-due` (cron) or `fp scheduler`, still drift-checked when it fires.

![fp diff on a tagged release: two flags change, one is identical, the kill-switch is refused](docs/img/diff.png)

![early apply refused, self-approval refused, reviewer approves](docs/img/approve.png)

## Guardrails

- Kill-switch-tagged flags are excluded unless `--include`; running experiments are never flattened; multivariate option mismatches and Change-Request-protected targets are refused.
- One writer per target environment, with crash resume and stuck-lock recovery.
- Secret-looking values are masked in every output.
- Every plan, approval, apply, void and undo is in a queryable ledger.

![fp ledger: who planned, who approved, hash, undo link](docs/img/ledger.png)

## Proven on a real app, not just API reads

We instrumented [microblog](https://github.com/miguelgrinberg/microblog) (Flask, MIT) with the Flagsmith server-side SDK, ran it twice with the staging and production keys, and drove eight scenarios through Flag Promote: basic promote with a segment override, batch-by-tag with the kill-switch refusal, undo, drift void, secret masking, integer and multivariate promote, and scheduled go-live. Every pass/fail comes from Playwright asserting the rendered pages, and `verify`'s verdicts agreed with the browser in all 60 checks. Report, instrumentation patch, seed and scenario scripts: [docs/oss-app/](docs/oss-app/REPORT.md).

## Also in the box

- **Flags & tags** — create and update definitions and tags directly; deleting a flag is governed and reversible with `recreate`.
- **`set-flag`** — the one ungoverned path: an immediate kill switch for one flag in one environment. Still locked, journaled and undo-able.
- **Insight views** — `activity`, `flags`, `users`, `user-flags` answer "what is live right now?"

## Quickstart

Prerequisites: Docker, Python 3.12, [uv](https://docs.astral.sh/uv/). Full walkthrough in [docs/SETUP_AND_USAGE.md](docs/SETUP_AND_USAGE.md).

```bash
# 1. Local Flagsmith OSS (pinned 2.295.2); first boot runs migrations, so wait for /health
cd infra/flagsmith && docker compose up -d
until curl -sf localhost:8000/health >/dev/null; do sleep 3; done

# 2. Create the admin user, then let setup_admin.py create org, project,
#    the Source (staging) and Target (production) environments, and write .env
export FP_ADMIN_PASSWORD='choose-a-password'
curl -s -X POST localhost:8000/api/v1/auth/users/ -H 'content-type: application/json' \
  -d "{\"email\":\"admin@flagpromote.local\",\"first_name\":\"Admin\",\"last_name\":\"User\",\"password\":\"$FP_ADMIN_PASSWORD\",\"re_password\":\"$FP_ADMIN_PASSWORD\"}"
python3 -I setup_admin.py

# 3. Install and seed four demo_* flags tagged release-42
cd ../.. && uv sync && uv run python scripts/demo_seed.py

# 4. Promote
uv run fp diff    --tag release-42
uv run fp plan    -r mann --reason "ship release-42" --tag release-42
uv run fp approve <plan_id> --as siddhesh      # a different person
uv run fp apply   <plan_id> --as siddhesh
uv run fp verify  <plan_id>
uv run fp undo    <plan_id> --as mann          # builds a restore plan to approve
uv run fp ledger
```

As an MCP server (for example in Claude Code), `.mcp.json`:

```json
{ "mcpServers": { "flag-promote": {
    "command": "uv", "args": ["run", "python", "-m", "flagpromote.server"] } } }
```

**MCP tools** (compact JSON, each annotated read-only or destructive):

- Pipeline: `health`, `diff`, `plan`, `plan_status`, `apply`, `verify`, `undo`, `withdraw`, `ledger`
- Flags: `create_flag`, `update_flag`, `delete_flag` (governed), `recreate_flags`, `set_flag`
- Tags: `tags`, `create_tag`, `update_tag`, `delete_tag`, `tag_flag`, `untag_flag`
- Insight: `activity`, `list_flags`, `user_flags`, `list_users`
- Deliberately absent: `approve`, `reject`, and any trigger for scheduled plans. `plan(not_before=…)` schedules; a person approves on the CLI and `fp run-due` fires it.

## Limitations

- Requester and approver names are an allowlist, not authentication. The rules (requester ≠ approver, hash binding, no agent approve tool) are enforced regardless.
- Approvals live in a local SQLite ledger, so a reviewer needs access to the same database: a shared volume, or a thin service in front of the core.
- Verified against self-hosted OSS Flagsmith 2.295.2. The rest, including the over-eager "target newer" note, is in [docs/SETUP_AND_USAGE.md](docs/SETUP_AND_USAGE.md).

## Team

Falcons — [Mann Jain](https://www.linkedin.com/in/mann-kumar-jain-818617202/) · [Siddhesh Kanawade](https://www.linkedin.com/in/siddhesh-kanawade-9a9950208/) · [Vedang Chavan](https://www.linkedin.com/in/vedang-chavan-881771217/)
