# Demo video: how it was made

Output is `out/flag-promote-demo.mp4`: 3:00 at 1920x1080 30 fps, with Eric (ElevenLabs) narrating in one take. `out/rough-cut.mp4` is the C2 cut and `out/beat4.gif` is the beat-4 shot.

Every frame comes from a real capture of the running system: local Flagsmith OSS, the Flag Promote CLI and MCP server, Claude Code, and microblog on :3001/:3002. Nothing on screen is mocked or re-rendered.

| Dir | What |
|---|---|
| `voice/` | Script → TTS take (`tts_take.py`) and alignment → `timing.py` (beat and word times) |
| `capture/` | Recorders. `term.py` runs VHS-syntax tapes in ttyd + Playwright Chromium. `app.py` records microblog and `dash.py` the Flagsmith dashboard (Playwright video and click sidecars). `reseed.sh` runs both seed scripts. |
| `tapes/` | Terminal tapes for the Claude Code + MCP session and the CLI beats |
| `captures/` | The real takes (`*.mp4`) and click sidecars (`*.clicks.json`) |
| `remotion/` | `edl.py` anchors each capture window to narration words and writes `src/edl.json`. The composition adds auto-zoom from sidecars, callouts, captions, lower-thirds and the end card. |

To rebuild: `cd remotion && npm i && mkdir -p public/captures && cp ../captures/*.mp4 public/captures && cp ../voice/narration.mp3 public && python3 edl.py && npm run final`

## Disclosures
- **VHS → ttyd + Playwright.** VHS could not launch its browser on this machine, so the same tapes run through `capture/term.py`.
- **Environments.** They were renamed Source/Target → Staging/Production for readability.
- **Redaction.** Environment keys in the CLI banner are rendered as `<staging key>`/`<prod key>`. The agent's session shows `app_api-token` only as a masked hash. Every app and dashboard step was checked against the secrets in the DOM, and any hit would have aborted the take.
- **App restyle.** The microblog `/promo` page was restyled with Bootstrap. Every `data-testid` was kept and the scenarios still pass.
- **Recorded Claude Code session.** It ran with auto-memory disabled, so the agent sees only the repo and the MCP server.
- **Reseeding.** Each story was reseeded before its first take. The continuation takes (agent → approve/apply → prod → undo) deliberately ran on one seed so the plan IDs match across beats.
- **Agent waits.** These are sped up (5x/8x), and short holds freeze the last real frame.
- **Recency warning.** The "target updated more recently" warning shown by the diff is real output and is not narrated.
