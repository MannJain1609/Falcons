# Flag Promote — demo video production plan

Submission: Toggle Wars (WeMakeDevs), Track 02. Deadline **Sat 29 Nov 2026, 20:00 IST**.
Official video requirement is only "a short demo video of the working project". The scorecard
question is: *"Does the video clearly show the problem, what you built and how Flagsmith fits
in?"* Track 02 judges also look for: Flagsmith CLI/API/MCP · saves real time · a human approves
changes · clear output.

Target length: **about 3 minutes** (advisory, not a hard cap). Clarity beats brevity; dead air is
the enemy, not seconds.

## Principles

1. **Real over generated.** Every frame is a real capture: the real `fp` CLI, the real MCP server
   inside Claude Code, the real Flagsmith dashboard, the real instrumented app. Nothing mocked,
   nothing re-rendered from JSON.
2. **Illustrations are minimal.** No stock footage, no AI imagery in the body. The transcript
   author decides the few places (if any) where a simple diagram says something the screen can't,
   e.g. "the agent's toolbox has no approve tool". Those are plain Remotion-drawn cards, exact to
   the code. Default is zero.
3. **One continuous voiceover take.** The script is synthesised start to finish as a single TTS
   file so the narration flows. Scenes are cut to the voice, never the other way round. Regenerate
   the whole take if a line changes; do not splice sentences.
4. **Problem → what we built → how Flagsmith fits in**, in that order, product on screen within
   15 seconds. No team intro, no architecture slide up front.
5. **Show the refusal, not just the success.** The agent being refused, the requester being
   refused, and the drift void are the most convincing frames in the video.
6. **No secrets on screen.** The `app_api-token` value must only ever appear masked.

## Story arc (what each beat shows)

| # | Beat | ~Time | On screen (real capture) | Must land |
|---|------|------:|---------------------------|-----------|
| 0 | Cold open: same app, two environments | 0:00–0:12 | Split screen: the microblog app on `:3001` (staging, new editor + premium perks) and `:3002` (production, old) | The problem is visible before a word of explanation |
| 1 | The way it's done today | 0:12–0:25 | Flagsmith dashboard: open a flag in staging, open it in production, hand-copy; zoom on the segment-override tab | "No diff, no approval, no undo, easy to miss an override" |
| 2 | The agent proposes | 0:25–1:00 | Claude Code with the Flag Promote MCP server: *"Diff the release batch from staging to production."* Callouts: PARTIAL banner, kill-switch flag excluded, segment override caught, no-op flag | Flagsmith core: MCP server over the Flagsmith API; clear output |
| 3 | The agent cannot approve | 1:00–1:30 | Agent calls `plan` then `apply` → refused (not approved). Tool list has no `approve`. CLI: `fp-req approve` refused (no approve permission / same account), `fp-apv approve` approved as `approver@flagpromote.local`, hash-bound | A human approves; separation of duties is enforced, not a convention |
| 4 | Apply, verify, see it live | 1:30–2:05 | `fp apply` per-flag results; `fp verify` behavioural verdict naming the premium segment; production app reloads: banner for a `plan=premium` user, nothing for anonymous | Real impact in a real product, not just an API read |
| 5 | Drift is refused | 2:05–2:30 | Edit a flag in the production dashboard, run `fp apply` on an approved plan → **VOIDED: target changed**, production app unchanged | Approve-now-apply-later is safe; one line also mentions scheduled go-live (`--not-before` + `fp run-due`) |
| 6 | Undo and the ledger | 2:30–2:45 | `fp undo` as a third person, approve, apply; production reverts; `fp ledger` table | Undo is itself an approved plan; everything is auditable |
| 7 | Also in the box | 2:45–2:55 | Quick cut of `fp set-flag --on` and the tag/flag lifecycle tools (`create_tag`, `tag_flag`, `create_flag`, `update_flag`, governed `delete_flag`) in the MCP tool list | Small extension added on the last day: manage tags and flags without leaving the agent. One sentence, not a focus |
| 8 | End card | 2:55–3:05 | Four criteria ticks, repo URL, team Falcons | Obvious ending |

Cut lines if time runs short: drop beat 7, then beat 6, then beat 1.

## Steps

### 1. Transcript (next step, ~30 min)
- Write `docs/demo-script.md`: one continuous narration, roughly 430–470 words, written to be read
  aloud in one take at a natural pace.
- Beside each paragraph: the on-screen capture it runs over, the callouts to draw, and whether an
  illustration is warranted (default no; the author justifies any yes in one line).
- Read it aloud once with a timer before anything is captured.

### 2. Environment (~45 min)
- Check out the `oss-app-testing` branch artifacts (`docs/oss-app/`): clone microblog beside
  the repo, apply `instrumentation.patch`, install from `requirements-microblog.txt`, run
  `seed_app_flags.py`.
- Restyle the flag-driven page using microblog's own Bootstrap so the editor banner, premium
  card, feed and onboarding variant read as product UI, not a test fixture. Keep the `data-testid`
  nodes so the existing Playwright harness still passes.
- Run the app twice: `:3001` with the Source key, `:3002` with the Target key.
- Install capture tooling: `vhs` (brew), Playwright (`uv add --dev playwright` + chromium),
  a Remotion project under `video/`.
- Confirm Flagsmith (`localhost:8000`) is healthy and the MCP server is wired in `.mcp.json`.
- Immediately before capture: re-run both seed scripts so every take starts from the same state.

### 3. Capture (~60 min), three lanes, all real
- **Terminal (VHS tapes):** one tape per beat. Scripted typing, same font/theme/size, commands
  actually execute. Re-runnable with no retakes. Output 1080p MP4.
- **Browser (Playwright, video on):** app pages at `:3001`/`:3002`, the dashboard copy-paste in
  beat 1, the drift edit in beat 5, premium vs anonymous in beat 4. The script writes a sidecar
  JSON of every click `{t, x, y}` so the edit can auto-zoom on clicks.
- **Agent (Claude Code + MCP):** a VHS tape that launches `claude` and types the prompts for beats
  2, 3 and 7. Fallback: a QuickTime screen recording of the same session.
- Naming: `video/captures/<beat>-<lane>-<take>.mp4`. Keep the last good take only.

### 4. Voiceover (~10 min, agent-owned)
- TTS of the whole script as ONE continuous file via the ElevenLabs API, voice **Eric**
  (storytelling delivery). API key comes from `ELEVENLABS_API_KEY` in the environment, never
  committed. Budget ~2,700 characters per take; expect 4–6 takes. No per-scene files.
  macOS `say` only as a last resort if the key is unavailable.
- Any script change means regenerating the full take.
- Captions are generated from the script text and aligned to the take.

### 5. Assembly (Remotion, ~90 min)
- One composition driven by a scene list `{beat, clip, inPoint, zoom[], callouts[], caption}`.
- The voice track is the timeline; scene boundaries are set at the narration's paragraph breaks.
- Auto-zoom from the click sidecar; callout labels drawn over the real frames; lower-third beat
  titles; thin progress bar; music bed well under the voice.
- Illustrations, if the script calls for any, are simple Remotion cards and appear for ≤ 4 s.
- Render 1920×1080 H.264 MP4.

### 6. QA (~30 min)
- Watch end to end. Check: about 3 min, 1080p, every narrated claim is visible on screen at that
  moment, no secret value ever visible, captions correct, no dead air over agent latency.
- Run the video-critic pass; fix; re-render.

### 7. Hand back (~10 min)
- Commit the script, Remotion project, VHS tapes and the rendered MP4 (and a GIF of the beat-4
  shot) on the `demo-video` branch. No PR.
- README on the branch: video link placeholder at the top, GIF, link to `docs/demo-script.md`.
- YouTube upload is done by the team after sign-off.

## Feedback loop: rough cut first, polish last

The team gives feedback fast, so produce reviewable checkpoints early instead of one big reveal.
Post each checkpoint on the branch and in the chat with a one-line "what to look at".

| Checkpoint | What's delivered | Target |
|------------|------------------|-------:|
| C1 Script | `docs/demo-script.md` + the continuous TTS take (MP3) so the team hears the flow | +30 min |
| C2 Rough cut | All beats captured and assembled against the voice, no zoom/callouts/polish yet | +2 h |
| C3 Final cut | Zooms, callouts, captions, lower-thirds, end card, QA passed | +3.5 h |

Feedback on C1 changes the script before anything is captured. Feedback on C2 changes ordering
or recaptures a beat. C3 feedback is cosmetic only.

## Open items
- Whether to keep the scheduled go-live as a one-liner in beat 5 or drop it entirely.

## Paste-ready kickoff prompt

> Read `docs/demo-video-plan.md` in https://github.com/MannJain1609/Falcons and execute it end to end, autonomously, including the voiceover. Deadline is Sat 29 Nov 2026 20:00 IST; follow the plan's cut lines if time runs short. FIRST create branch `demo-video` off the latest `origin/main`; every commit (script, TTS take, Remotion project, VHS tapes, rendered MP4, GIF, README changes) goes there and is pushed often. No PR. Never push to main. Set up your own prerequisites: clone Falcons, `gh auth`, Docker, local Flagsmith per README, `uv sync`, MCP server wired in `.mcp.json`. For the app, take `docs/oss-app/` from the `origin/oss-app-testing` branch (copy the artifacts; do not merge that branch), clone Miguel Grinberg's microblog OUTSIDE the repo, apply `instrumentation.patch`, seed with `seed_app_flags.py`, restyle the flag-driven page with microblog's Bootstrap so it reads as product UI (keep every `data-testid`; the existing Playwright scenarios must still pass), and run it on `:3001` (Source key) and `:3002` (Target key). Work to the plan's three checkpoints and announce each one the moment it is pushed, with a one-line "what to look at", then keep going without waiting: **C1 (target +30 min)** `docs/demo-script.md` as ONE continuous narration of about 430–470 words, with the real capture and callouts noted beside each paragraph, illustrations defaulting to none (any you add gets a one-line justification), a one-sentence beat 7 mention of the flag-management tools (`set-flag`, tag and flag lifecycle) that is not a focus, plus the continuous TTS take of the whole script via the ElevenLabs API using the voice **Eric** with a storytelling delivery (`ELEVENLABS_API_KEY` from the environment, never committed; each take is ~2,700 characters, so expect 4–6 takes; macOS `say` only if the key is unavailable). **C2 (target +2 h)** every beat captured for real (VHS tapes for the CLI and the Claude Code + MCP session; Playwright with video recording for the app and dashboard, writing a click sidecar JSON per recording; both seed scripts re-run before each take) and assembled in a Remotion composition under `video/` against the voice, no polish yet, rendered to `video/out/rough-cut.mp4`. **C3 (target +3.5 h)** auto-zoom from the click sidecars, callouts, captions from the script, lower-thirds, end card; QA passed (about 3 minutes, 1080p, every narrated claim visible on screen at that moment, no secret value ever visible with `app_api-token` always masked, captions correct, no dead air over agent latency; run the video-critic pass and fix); rendered to `video/out/flag-promote-demo.mp4` with a GIF of the beat-4 shot and a README link placeholder on the branch. If feedback arrives between checkpoints, apply it before continuing; a script change means regenerating the whole TTS take, never splicing. Finish with a short summary in chat: final length, a per-beat table of which capture is used, anything you could not capture for real and why. Rules: real captures only, no mocked or re-rendered output; never commit or display Flagsmith keys or secret values; no product-code changes beyond the page restyle in the OSS app; if a beat fails to capture as planned, retry it at least three times with a different approach each time (re-seed and re-run, switch capture lane such as VHS to a QuickTime screen recording or Playwright to a manual browser capture, simplify the tape) before giving up, and only then say what you tried and why it did not work rather than improvising around it.
