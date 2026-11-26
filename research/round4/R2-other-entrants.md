# Other hackathon entrants found on GitHub (crowding map)

Source: `gh search repos` for flagsmith / toggle wars / wemakedevs, created since 2026-11-09, run 26 Nov 2026. Descriptions only; READMEs were not opened. Not evidence of user pain. Track 1 = A/B test a real thing; Track 2 = AI agents; Track 3 = devtools; Track 4 = incident. "Starter" = organizer starter idea.

## Track 2 style: agents (most crowded)

| Repo | Created | What it builds | Overlaps |
|---|---|---|---|
| Jaw1jennaira/flagpilot | 2026-11-16 | One prompt in, one human-approved Flagsmith experiment | G4, F11, F13 |
| aakashpawar/flagpilot | 11-24 | Agent runs experiments end to end: plan, provision, code, launch, analyse, ship | G4, F6, F11 |
| shahkavya23/flagpilot | 11-24 | AI release agent on Flagsmith | G4, E6 |
| KPRAHUL1/flagpilot | 11-25 | Closed-loop experimentation engineer with approval gates | G4, F6 |
| Your-high-lord/flagpilot-flagsmith-agent | 11-26 | Approval-gated experiment agent via CLI and API | G4, C3 |
| amanrane28coder/ExpAgent | 11-23 | Prompt-to-experiment, checked plan, applied after human approval | G4, F1 |
| pintu544/togglepilot | 11-26 | One-sentence A/B test: validate, plan, approve, launch, report | G4, F1 |
| muimuiYoHo/experiment-steward | 11-26 | Human-approved experiment steward | G4, F6 |
| yourmememachine/experimentation-copilot | 11-26 | Plain-English request to guarded experiment, results, winner rollout, stale cleanup | G4, F6, A2, starter (roll out winner) |
| Adarsh-Polsey/flagsmith-preflight | 11-26 | Idea to production experiment with a human yes at each step | G4, F1 |
| rcortez056-spec/toggle-wars-agent | 11-25 | Natural-language prompt to flags with approval | G4, E5, starter (feature request to flag) |
| anugrah55/darwin | 11-25 | Agent mutations decided by Flagsmith experiments, human approves | G5, F6 |
| abebars/rollout-marshal | 11-24 | Agent-run model-migration experiments on AWS | G5, E6 |
| Kaizen02403X/Dynamic-ai-router | 11-25 | Model routing, failover, A/B, kill switch | G5 |
| Gemmahadi/flagged-trader-toggle-wars | 11-24 | Trading agent whose strategy is flag-driven | G5 |
| lalitkumar790/RoboFlag | 11-24 | Experimentation and auto rollback for physical AI | E6, G5 |
| jenish1345/relay-flags | 11-26 | Every coding-agent change ships behind a flag sized by trust score | C3, E6, E4 |
| sohamsssssssssssssssss/flagsmithtrack2-2026nov, victrvondoom/TOGGLE-WARS---AI-Agents-and-Feature-Flags-, Suryansh00769/flagsmith-safe-rollout-skill | 11-10 to 11-26 | No description (safe-rollout skill by name) | unknown, E6 |

## Stale flags and cleanup

| Repo | Created | What it builds | Overlaps |
|---|---|---|---|
| ArjunAJ7/flag-janitor | 11-26 | Finds stale flags, opens human-approved cleanup PRs | A1, A2, starter (stale-flag PRs) |
| mohammedsharukhh/flag-janitor | 11-26 | Removes stale flags from code, opens PR, archives flag after merge | A2, starter |
| Bhavya-Dhanwani/flagsmith-sweeper | 11-24 | Find and auto-remove stale flags, GitHub Action PR | A1, A2, starter |
| Athiban-32/flag-debt | 11-25 | Stale, unused and missing flags by diffing code with self-hosted Flagsmith; CLI + Action | A1, A3, A7 |
| murali101002/flagpilot | 11-25 | Lifecycle autopilot: statuses with evidence, auto-graduation, purge | A1, A4, A6 |
| marcelobusico/operational-lifecycle | 11-12 | Live map of features, owners, blockers from GitHub, Statsig, Flagsmith | A8 |

## Rollout, release safety, incidents

| Repo | Created | What it builds | Overlaps |
|---|---|---|---|
| 0xvikram/ship-safely | 11-26 | Ship behind a flag, staged rollout with health gates, auto-kill | E6, E4, starter |
| Harsh16Bhardwaj/releasepilot | 11-25 | Human-approved progressive releases | E6 |
| YashasviThakur/marshal | 11-26 | Adaptive traffic allocation following experiment evidence | F3, E6 |
| kcprabin/Flagsmith_Agent | 11-25 | Google ADK agent audits diffs, auto-reverts unflagged code, gates merges | E4, starter (PR reviewer) |
| janitestkr-collab/flagsmith-incident-triage | 11-26 | Trace and kill broken feature with smallest blast radius | E8, starter (incident), Track 4 |
| kunduarka089/FeatureGuard-AI | 11-25 | Feature intelligence and automated incident recovery | E8 |
| Ali-Rauf368/rootline | 11-21 | Anomaly detection, deploy correlation, root cause | E8 |
| aneek22112007-tech/greengate | 11-22 | Carbon-aware flags: grid decides full, eco or off | none (novel) |

## Governance, safety, audit

| Repo | Created | What it builds | Overlaps |
|---|---|---|---|
| amanrane28coder/FlagGate | 11-23 | Approval and audit for self-hosted flag changes | C1, C2 |
| Friends43NM/flagledger | 11-26 | Tamper-evident forensics and ISO 27001 sidecar | C1, C6 |
| GGGODLIN/flagradius | 11-25 | Split-privilege blast-radius MCP guard, Git snapshot timeline | C3, C4, B4 |
| aravmittal123/RelayQuell | 11-24 | Agent runtime containment, policy rehearsal, model routing | C3, G5 |

## Explain, verify, migrate, drift, testing, devtools

| Repo | Created | What it builds | Overlaps |
|---|---|---|---|
| ULLAS-7/flagsmith-why | 11-26 | Agent skill: explain, compare, code-gated fix | D1 |
| Kevinchen1104/rollout-replay | 11-25 | Compare rollout assignments for same accounts before release | D5 |
| langhun1/rollout-preflight | 11-25 | Compare rollout decisions by user profile, record review | D5, C6 |
| meayush77/FlagFlight | 11-21 | Release rehearsal: personas and exposure comparison | D5, D1 |
| Aditya030207/flag-contract | 11-24 | Contract tests for rollouts | D5, E2 |
| YashasviThakur/liftover | 11-26 | Move flags from Unleash/env vars into Flagsmith, prove nothing changed | G2, G1 |
| vanshwadhwa24/flagsmith-migrate-parity | 11-26 | CLI skill: migrate flags, per-user parity check | G2 |
| mrjack-star/FlagLens | 11-25 | Dashboard of dev vs prod flag drift | B1, B2 |
| rishikroyofficial-dev-a11y/flagdrift-Toggle-Wars-Hackathon | 11-25 | Flag drift plus A/B head-to-head | B1 |
| Pranav-Singh-Devloper/flaglens | 11-24 | VS Code extension: inline flag states, safe toggles, drift, typo, stale | A7, E3, D6 |
| earlonrails/flagsmith-x-ray-extension | 11-25 | Chrome X-ray extension | D1, D6 |
| NottieCat/toggle-wars | 11-25 | ToggleDock: self-hosted Flagsmith devtools and playground | D6, E1 |
| CamDuncalfe/flagshots | 11-26 | Action screenshots each flag variant onto the PR | E2, E3 |
| raj9073/flag-flight-recorder | 11-25 | Reproduce flag-dependent Python failures offline as regression tests | E1, E2 |
| iamAdarshh/experiment-doctor | 11-25 | Finds Experimentation setup bugs that silently drop events | F1, F4, F9 |
| Rhythm280/flagsmith-devkit | 11-22 | No description (devkit) | unknown |

## Track 1: real A/B tests of a product (no indexed problem; low crowding relevance)

Mcarl97/bous-paw-experiment, benjaminkincses/parcel-math, PKD5896/payfirst, Krrishkumar125/pacing-wars, ace-coderr/goslow, DesignMaster-Solutions/first-click, dunoil/onboardlift, Athiban-32/install-ab, iamAdarshh (above), S-h-u-b-h-1/CiteTrace, wasp22b/recalldeck, mitulkheni/guess-the-output, slatscartoon4o/pulsehook-flagsmith, TUMO-MOGAME/heirloom-toggle-wars, AadityaDeshmukh-Patil/toggle-wars-signup, muhmd-jasim/skillstart, prabii/buzzitbro-experimentos, SwapnilKachare7/devlaunch, ANUSHA-001/flagsmith-ab-testing, missvanshikabaaniya/studybuddy-plannerr, akashgamerz6575-spec/codecheck, Syedmehraj098/mehraj-store-toggle-wars-2026, ZQ051031/toggle-wars-2026, Garima0207/toggle-wars-flagsmith. (24; all created 11-20 to 11-26.)

## Empty or undescribed repos (not read)

0-two/MixLab---Flagsmith-hackathon, Dhruv54/flagsmith-hackathon, dtw-code/flagsmith_testing, krishh0310/flagsmith-, michaeljackson7200191-ctrl/flagsmith-hackathon, omerzaheer10-oss/wemakedevs-flagsmith, yvssshubam/ToggleWars-Flagsmith, victrvondoom/track-1-flagsmith, victrvondoom/TOGGLE-WARS---Test-Something-Real, abhimish2001/focuspulse-toggle-wars, Aditya-Karmalkar/Toggle-Wars, ayushmanthehero-lab/toggle_wars, YashM211/Toggle_Wars, vineeta07/flagsmith, priyankarpal/python-flagsmith-test, SiddheshKanawade/flagsmith-plugin (the user's own), Your-high-lord/asir-infra-flagsmith-experiment.

## Out of scope (Festive Hacks 2026, Sarvam AI voice apps that merely use Flagsmith)

raktflow, raktsetu, shaadi-os, insidious, thatfriend, tayyari, darshan-rush, memories, Memo, bolo, saath, shagun-ledger, shagunbook, mithaiflow, puja-saathi, before-the-pheras (16 repos).

## Crowding summary

- Prompt-to-experiment / experiment lifecycle agents (G4, F11, F6, F1): about 12 repos, the most crowded; at least five are named "flagpilot".
- Stale-flag cleanup PRs (A1, A2): 6 repos.
- Rollout and release safety with kill gates (E6, E4): 6 repos; plus incident triage (E8): 3.
- Drift and parity checks (B1, D5, G2): 8 repos.
- Approval/audit/guard (C1-C4): 4 repos.
