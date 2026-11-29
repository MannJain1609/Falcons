# Flag Promote — demo video script

One continuous narration, read in a single take (ElevenLabs, voice **Eric**). Only the
`>` quoted lines are spoken; `video/voice/build_tts_input.py` extracts them in order, so the
audio is always generated from exactly this file. Change a line here → regenerate the whole take.

Every on-screen string quoted below was taken from a real dry run against local Flagsmith
(`oss-batch` tag, microblog app seeded by `docs/oss-app/seed_app_flags.py`).

**Illustrations: none.** Every beat has a real capture that says it better than a card. Beat 3's
"no approve tool" is shown with the real MCP tool list in Claude Code, not a diagram.

**Redaction:** the CLI prints both environment keys in its first line. Every terminal capture pipes
through `video/tapes/redact.sh`, which swaps them for `<staging key>` / `<prod key>`. The keys are
loaded from `.env` at runtime and never typed on screen. `app_api-token` is masked by Flag Promote
itself and only ever appears as `(sensitive value) #…`.

---

## Beat 0 — Cold open (≈0:00–0:13)

> Here's the same app, running twice. On the left is staging, with a new editor, premium perks and a bigger feed. On the right is production, still on the old release. Every one of those differences is a Flagsmith flag. Moving them across safely is the hard part.

| Capture | Callouts |
|---|---|
| Playwright, split screen: `localhost:3001/promo?plan=premium` (staging) left, `localhost:3002/promo?plan=premium` (production) right | Labels "staging" / "production"; light highlight on the editor banner, premium card and feed on the left |

## Beat 1 — The way it's done today (≈0:13–0:27)

> Today that means opening each flag in staging, opening it again in production, and copying values by hand. There's no diff, no second pair of eyes and no undo. And the override for premium users sits on its own tab, which is exactly the one you forget.

| Capture | Callouts |
|---|---|
| Playwright on the Flagsmith dashboard (`localhost:8000`): open `app_editor-v2` in Staging, then in Production; open `app_premium-banner` → Segment Overrides tab | Zoom on the Segment Overrides tab; caption "no diff · no approval · no undo" |

## Beat 2 — The agent proposes (≈0:27–1:00)

> So we built Flag Promote, an MCP server and CLI on top of the Flagsmith API. I ask Claude to diff the release batch from staging to production. One call reads both environments and comes back with a clear answer. The batch is partial. The comments flag is tagged do-not-promote, so it's excluded, and the output says why. The premium segment override is caught, not missed. And the API token is masked. The agent never sees the secret, and neither do you.

| Capture | Callouts |
|---|---|
| VHS tape running `claude` (Flag Promote MCP server from `.mcp.json`), prompt: *"Diff the oss-batch release from staging to production."* Agent calls `diff` | `PARTIAL: 1 excluded, 5 included` · `⊘ app_comments: REFUSED — excluded: tagged ['do-not-promote']` · `+ segment app_premium: on · "Premium perks"` · `(sensitive value) #…` |

Note: the plan listed a no-op callout, but this batch has no identical flag (`0 no-op`), so the
masked token takes that slot. The `⚠ target was updated more recently` line is the known recency
false-positive (fires on every flag) and is not narrated or called out.

## Beat 3 — The agent cannot approve (≈1:00–1:30)

> Now the agent drafts a plan and tries to apply it. Refused, because the plan isn't approved. That isn't the agent being polite. Look at its toolbox. There's no tool called approve. Approval happens outside the agent, by a person. Even then, I can't approve my own plan. Flag Promote refuses the requester. So a teammate, Siddhesh, approves it, and that approval is bound to a hash of exactly what was reviewed.

| Capture | Callouts |
|---|---|
| Same Claude Code session: agent calls `plan` (requester `mann`) then `apply` → refused, not approved. Then `/mcp` tool list for `flag-promote` | Tool list: highlight that there is no `approve` |
| VHS: `fp approve <id> --as mann` → `refused: separation of duties: the requester cannot approve their own plan`; `fp approve <id> --as siddhesh` → `APPROVED by siddhesh (hash …)` | Red tick on the refusal; green on APPROVED; underline the hash |

## Beat 4 — Apply, verify, see it live (≈1:30–2:03)

> Apply runs flag by flag and reports each result. Then verify goes further than re-reading config. It evaluates throwaway identities and confirms the behaviour, including that a premium user now matches the premium segment. And here's production. A premium user sees the new perks. An anonymous visitor doesn't. Real impact, in a real app.

| Capture | Callouts |
|---|---|
| VHS: `fp apply <id> --as siddhesh` → `APPLIED` + per-flag list; `fp verify <id>` → `VERIFIED`, `segment app_premium: matching identity evaluates enabled=True ✓` | Highlight the segment line |
| Playwright: reload `localhost:3002/promo?plan=premium` (premium card appears), then `localhost:3002/promo` (no card) | Labels "plan=premium" / "anonymous" |

## Beat 5 — Drift is refused (≈2:03–2:28)

> Approvals often wait. So what happens if someone edits production in the meantime? Here a teammate changes the page size in the dashboard. When the approved plan runs, Flag Promote compares production with what it hashed at approval, voids the plan and names the flag that moved. Nothing is overwritten. The same check guards scheduled go-lives, where an approved plan waits for its start time.

| Capture | Callouts |
|---|---|
| Playwright on the dashboard: Production → `app_page-size` → value `5` → Update | Zoom on the edited value |
| VHS: `fp apply <id> --as siddhesh` → `VOIDED` / `aborted (target changed: ['app_page-size'])` | Red highlight on VOIDED and the flag name |
| (one frame) `fp plan --help` showing `--not-before` and `fp run-due` | Small caption "scheduled go-live: same drift check" |

## Beat 6 — Undo and the ledger (≈2:28–2:43)

> Rolling back is just another plan. Vedang asks for an undo, Siddhesh approves it, and production returns to its earlier state. The ledger records every plan, approver, hash and undo link.

| Capture | Callouts |
|---|---|
| VHS: `fp undo <id> --as vedang` (shows the honesty line "Cannot restore: audit-log rows, already-fired webhooks…"), `fp approve … --as siddhesh`, `fp apply …`; then `fp ledger` | Highlight `undo=` link and `VOIDED-AFTER-APPROVAL` in the ledger |
| Playwright: reload `localhost:3002/promo?plan=premium`, back to the old page | — |

## Beat 7 — Also in the box (≈2:43–2:52)

> And without leaving the agent, you can toggle a flag, manage tags, and create, update or retire flags, with deletion still going through approval.

| Capture | Callouts |
|---|---|
| Claude Code `/mcp` tool list scrolled to `set_flag`, `create_tag`, `tag_flag`, `create_flag`, `update_flag`, `delete_flag`; quick VHS cut of `fp set-flag app_comments --on` | Small caption only; no zoom. Not a focus |

## Beat 8 — End card (≈2:52–3:02)

> That's Flag Promote. Flagsmith's API, CLI and MCP, a person approving every change, and one reviewed batch instead of a dozen hand copies. Built by team Falcons.

| Capture | Callouts |
|---|---|
| Remotion end card (text only): ✓ Flagsmith API · CLI · MCP ✓ a human approves ✓ saves real time ✓ clear output; repo URL `github.com/MannJain1609/Falcons`; "Team Falcons" | — |

---

Cut lines if time runs short (from the plan): drop beat 7, then beat 6, then beat 1.
