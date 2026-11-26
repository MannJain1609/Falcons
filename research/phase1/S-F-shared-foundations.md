# S-F — Shared foundations (extracted 27 Nov 2026)

Facts that Flag Promote (promotion-only scope) relies on, extracted from the Phase-1 research before the grant-scope files were removed from the repo. Verified by the Phase-1 agents against Flagsmith `main` source, the swagger spec and vendor docs at the time; items marked (day-one) still need a live-instance check.

## Flagsmith auth model (OSS, local)

- Admin/Management API calls: `Authorization: Api-Key <organisation master key>`.
- SDK endpoints (`/identities/`, `/traits/`): `X-Environment-Key` (client key).
- `/environment-document/`: server-side key (`ser.` prefix).
- A master Api-Key can only be minted with a user Token (login), never with another Api-Key.
- A fresh instance: `createsuperuser`/`bootstrap` print a password-reset link rather than set a password; headless signup via `/auth/users/` (day-one).
- The task-processor container must be running for audit rows and webhooks to fire.

## Local run facts

- docker-compose in the Flagsmith repo root; unified image ≈117 MB compressed + Postgres ≈95 MB (fits the ~5 GB disk budget).
- Segment `members` endpoint 404s by default (gated behind an internal flag, off in OSS).
- No search-identities-by-trait endpoint; `q` matches identifier only.

## The verification trick (used by Flag Promote's `verify` step)

`POST /api/v1/identities/` with `transient: true` plus traits evaluates an identity against an environment **without persisting anything**, and (v2.294+) the response carries a `reason` field — e.g. `TARGETING_MATCH; segment=<name>` — which names the matching segment. This is how `verify` proves "users matching segment X in env B now get the flag" with no test-data residue.

## CLI facts (flagsmith-cli v2)

- `flagsmith evaluate [feature] --identity --trait key=value` (SDK-equivalent resolution), `flag get/update/enable/disable` with `--segment <id>` / `--identifier <id>`, `environment document`, and a generic `api <path>` escape hatch.
- Points at a local instance via a base-URL env var (exact variable name: day-one).

## Approval-workflow shapes borrowed from the industry (for the approval machinery)

- **Unleash change-request states** (the model our plan states extend): Draft → In review → Approved → Scheduled → Applied / Rejected / Cancelled. Editing an Approved request returns it to In review and resets approvals; Applied and Cancelled are terminal; a failed apply stays Scheduled for retry.
- **GitHub environment protection**: "Required reviewers" + "Prevent self-review" (blocks the person who initiated, even if they are a required reviewer); optional comment on approve/reject.
- **LaunchDarkly**: `version` as an optimistic-concurrency token on copy (409 on mismatch); approval settings expose "minimum number of approvals" and a requester-self-review toggle (we hard-ban self-review instead, always-on).
- **NIST SP 800-53 AC-5** (separation of duties) is the citable standard for requester ≠ approver.
