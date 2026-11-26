# S-E: Promotion recon, 2026-11-26 (read-only, gh)

## 1. Tracker (Flagsmith/flagsmith)
| # | State | Assignee | Milestone | New comments since 20 Nov | Linked PRs |
|---|---|---|---|---|---|
| 542 | OPEN | matthewelwell, gagantrivedi | none | none (last activity 10 Nov: shreesha345 posts Figma mockup, asks "let me know if good to go") | none |
| 7072 | OPEN | none | none | none (updated Apr) | none |
| 1472 | OPEN | matthewelwell, gagantrivedi | none | none (Mar 2025) | none |
| 5231 | OPEN | none | none | none (Jan) | none |
| 6303 | OPEN | none | none | none (Jan) | none |
No maintainer reply to the mockup entrant on #542 as of today.

## 2. Flagsmith native shipping
- PR searches (compare/copy/promote/apply environment/import/clone) updated since 19 Nov: nothing promotion-related. Matches are UI refactors, Snowflake, icons. 9102 (DiffSegment stale state) is a bug fix only.
- Stale branches: feat/compare-projects (Apr 2024, 1 commit, 3008 behind), clone-unpublish-pipelines-be-fe (Jul 2025). Nothing new.
- Releases v2.293 to v2.295.2 (19-23 Nov): no promotion feature.
- Release Pipelines: docs page still says "closed beta". Last PRs 13 Nov (abort-if-unhealthy on wait stages). Epic #5486 plus #5760, #5757 were CLOSED NOT_PLANNED today 15:54Z, "now tracked internally". Not a GA signal, but it hides public progress. Pipelines = staged rollout of a flag through environments, not an approve-gated env diff/apply.

## 3. Known entrants
| Repo | Last push | Does apply? |
|---|---|---|
| shreesha345 (#542 mockup) | no Flagsmith repo; profile pushes are unrelated | no code, Figma only |
| mrjack-star/FlagLens | 25 Nov | read-only dev/prod drift dashboard (SDK keys) |
| rishikroyofficial-dev-a11y/flagdrift | 26 Nov | read-only CLI drift across envs |
| Kevinchen1104/rollout-replay | 25 Nov | read-only, compares env documents |
| langhun1/rollout-preflight | 25 Nov | local approval record only; "makes no change to Flagsmith" |
| Pranav-Singh-Devloper/flaglens (VS Code, Open VSX) | 26 Nov | view/eval only; links upstream fix Flagsmith#9123 |

## 4. New entrants (created >25 Nov), overlap
- vanshwadhwa24/flagsmith-migrate-parity: plan, human-approved hash, apply via CLI, but create-only and legacy-system-to-Flagsmith, not env-to-env. Low-medium.
- janitestkr-collab/flagsmith-incident-triage: approval token, env clone rehearsal, rollback printed. Incident fix not promotion. Low-medium.
- rushibhosalepro/FlagSmithOps: approve-gated write, restore. Cleanup/incident, not promotion. Low.
- AbhiDevLab/FlagLens (FlagLens Guard): env compare + release guard CI. No apply seen. Medium-low.
- robotxelliot/flagsmith-release-preflight: read-only PASS/HOLD plan check. Low.
- Your-high-lord/flagpilot-flagsmith-agent: approval-gated experiment provisioning. Low.
- Many Toggle Wars A/B and experiment entrants: no overlap.

## 5. Sanity check (GitHub-wide)
Repo searches for "flagsmith promote", "sync environments", "copy environment", "environments diff", "terraform" (also clone / staging production): no third-party tool doing approve-gated apply between Flagsmith environments. Only the official terraform provider.

## THREAT TABLE
| Who/what | State today | Overlap | Severity |
|---|---|---|---|
| Flagsmith native (#542) | open, assigned, no PR/milestone, silent since 10 Nov | full | Low (now) |
| Release Pipelines | closed beta, tracker epics closed internally today | partial (staged rollout) | Low-med |
| #542 Figma mockup entrant | design only, awaiting reply | UI of diff/apply | Low |
| flagsmith-migrate-parity | plan-hash approval then apply, create-only | approval gate pattern | Med-low |
| incident-triage | approval + clone rehearsal + rollback | undo/rehearse | Med-low |
| AbhiDevLab/FlagLens, mrjack-star, flagdrift, rollout-replay, rollout-preflight, flaglens VSC | read/diff only | diff slice | Low |
| Any existing apply+approval promotion tool | none found | n/a | none |
