"""Record a VHS-syntax .tape for real: ttyd (real shell) + Playwright Chromium (records video).

Why not `vhs` itself: on this machine vhs can only drive the enterprise-managed Google Chrome,
which drops the DevTools connection a few seconds into every tape (5 attempts, see
video/README.md). This runner keeps the same .tape files and the same architecture as vhs
(ttyd terminal driven by a browser), but uses Playwright's bundled Chromium.

Supported tape commands (VHS subset): Output, Set FontSize/TypingSpeed/Width/Height,
Type "...", Enter, Tab, Space, Backspace [n], Escape, Up/Down [n], Ctrl+<k>, Sleep <n>s|ms,
Wait[+Screen] /regex/ [timeout], Hide, Show, Screenshot "<path>".
Extra (comment directives, ignored by vhs): `#@ mark <label>` writes a sidecar marker.

Output: <out>.mp4 (H.264, 1920x1080, hidden spans cut out) and <out>.events.json (sidecar:
typed commands, waits and marks with t in seconds on the FINAL, cut timeline).
Safety: the terminal buffer is sampled continuously; if any secret (full or 12-char prefix)
appears, the take is aborted and the video deleted.

Usage: uv run python video/capture/term.py video/tapes/<name>.tape [--port 7681]
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shlex
import socket
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import ROOT, secrets_in, secrets_redact  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

THEME = {  # Catppuccin Mocha
    "background": "#1e1e2e", "foreground": "#cdd6f4", "cursor": "#f5e0dc",
    "black": "#45475a", "red": "#f38ba8", "green": "#a6e3a1", "yellow": "#f9e2af",
    "blue": "#89b4fa", "magenta": "#f5c2e7", "cyan": "#94e2d5", "white": "#bac2de",
    "brightBlack": "#585b70", "brightRed": "#f38ba8", "brightGreen": "#a6e3a1",
    "brightYellow": "#f9e2af", "brightBlue": "#89b4fa", "brightMagenta": "#f5c2e7",
    "brightCyan": "#94e2d5", "brightWhite": "#a6adc8",
}

BUFFER_JS = """() => { const t = window.term; if (!t) return '';
  const b = t.buffer.active; const out = [];
  for (let i = 0; i < b.length; i++) { const l = b.getLine(i); if (l) out.push(l.translateToString(true)); }
  return out.join('\\n'); }"""
SCREEN_JS = """() => { const t = window.term; if (!t) return '';
  const b = t.buffer.active; const out = [];
  for (let i = b.viewportY; i < b.viewportY + t.rows; i++) { const l = b.getLine(i); if (l) out.push(l.translateToString(true)); }
  return out.join('\\n'); }"""


def _free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def _dur(tok: str) -> float:
    m = re.fullmatch(r"([\d.]+)(ms|s)?", tok)
    if not m:
        raise ValueError(f"bad duration {tok!r}")
    v = float(m.group(1))
    return v / 1000 if m.group(2) == "ms" else v


class Take:
    def __init__(self, tape: pathlib.Path, port: int):
        self.tape, self.port = tape, port
        self.font, self.speed = 22, 0.04
        self.w, self.h = 1920, 1080
        self.out: pathlib.Path | None = None
        self.events: list[dict] = []
        self.hidden: list[list[float]] = []   # [start, end] in raw recording seconds
        self._hide_start: float | None = None
        self.t0 = 0.0
        self.last_scan = 0.0
        self.vars: dict[str, str] = {}
        self.env: dict[str, str] = {}

    # ---- timeline -------------------------------------------------------------------------
    def now(self) -> float:
        return time.monotonic() - self.t0

    def ev(self, kind: str, **kw):
        self.events.append({"t_raw": round(self.now(), 3), "kind": kind, **kw})

    # ---- safety ---------------------------------------------------------------------------
    def scan(self, page, force=False):
        if not force and time.monotonic() - self.last_scan < 0.4:
            return
        self.last_scan = time.monotonic()
        leaked = secrets_in(page.evaluate(BUFFER_JS))
        if leaked:
            raise SystemExit(f"ABORT: secret(s) visible in terminal: {leaked}")

    def pause(self, page, seconds: float):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            page.wait_for_timeout(min(200, max(1, int((end - time.monotonic()) * 1000))))
            self.scan(page)

    # ---- run ------------------------------------------------------------------------------
    def parse_settings(self, lines):
        for ln in lines:
            p = shlex.split(ln, posix=True) if ln.strip() and not ln.lstrip().startswith("#") else []
            if p[:1] == ["Output"]:
                self.out = (ROOT / p[1]).with_suffix("") if not p[1].startswith("/") else pathlib.Path(p[1]).with_suffix("")
            elif p[:2] == ["Set", "FontSize"]:
                self.font = int(p[2])
            elif p[:2] == ["Set", "TypingSpeed"]:
                self.speed = _dur(p[2])
            elif p[:2] == ["Set", "Width"]:
                self.w = int(p[2])
            elif p[:2] == ["Set", "Height"]:
                self.h = int(p[2])
        if self.out is None:
            raise SystemExit("tape needs an Output line")

    def run(self):
        lines = self.tape.read_text().splitlines()
        self.parse_settings(lines)
        self.out.parent.mkdir(parents=True, exist_ok=True)
        rec_dir = self.out.parent / ".raw"
        rec_dir.mkdir(exist_ok=True)

        rc = ROOT / "video" / "tapes" / "shellrc.sh"
        env = {**os.environ, "PATH": f"/opt/homebrew/bin:{os.environ.get('PATH', '')}", "FP_REPO": str(ROOT),
               "BASH_SILENCE_DEPRECATION_WARNING": "1"}
        env.pop("ELEVENLABS_API_KEY", None)
        self.env = env
        for k in ("CLAUDE_CODE_CHILD_SESSION", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_EXECPATH",
                  "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_CODE_SESSION_ATTENDED",
                  "CLAUDE_CODE_SESSION_ID", "CLAUDE_PID"):
            env.pop(k, None)   # per-session markers of the parent session; recorded session is standalone
        assert _free(self.port), f"port {self.port} busy"
        ttyd = subprocess.Popen(
            ["ttyd", "-p", str(self.port), "-i", "127.0.0.1", "-W", "-o",
             "-t", f"fontSize={self.font}", "-t", "fontFamily=Menlo, monospace",
             "-t", "disableLeaveAlert=true", "-t", "disableResizeOverlay=true",
             "-t", "cursorBlink=false", "-t", f"theme={json.dumps(THEME)}",
             "bash", "--rcfile", str(rc), "-i"],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                if not _free(self.port):
                    break
                time.sleep(0.1)
            with sync_playwright() as p:
                b = p.chromium.launch()
                ctx = b.new_context(viewport={"width": self.w, "height": self.h},
                                    record_video_dir=str(rec_dir),
                                    record_video_size={"width": self.w, "height": self.h})
                page = ctx.new_page()
                self.t0 = time.monotonic()
                page.goto(f"http://127.0.0.1:{self.port}/", wait_until="load")
                page.wait_for_function("() => window.term && window.term.buffer", timeout=15000)
                page.add_style_tag(content=f"html,body{{background:{THEME['background']}!important;margin:0}}"
                                           "#terminal-container{position:absolute;top:30px;left:40px;right:40px;"
                                           "bottom:24px;padding:0}")
                page.evaluate("() => window.dispatchEvent(new Event('resize'))")
                page.wait_for_timeout(600)
                page.keyboard.type("clear\n")
                page.wait_for_timeout(300)
                page.evaluate("() => window.term && window.term.focus()")
                self.ev("ready")
                try:
                    for i, ln in enumerate(lines, 1):
                        self.step(page, ln, i)
                    self.scan(page, force=True)
                    self.pause(page, 0.5)
                finally:
                    video = page.video
                    ctx.close()
                    b.close()
                raw = pathlib.Path(video.path())
        finally:
            ttyd.terminate()
        self.finish(raw)

    def step(self, page, ln: str, lineno: int):
        s = ln.strip()
        if not s:
            return
        if s.startswith("#@ mark "):
            self.ev("mark", label=s[len("#@ mark "):].strip())
            return
        if s.startswith("#@ run ") or s.startswith("#@ set "):
            # off-screen setup: `#@ run <cmd>` runs a shell command; `#@ set NAME <cmd>` stores its
            # stdout for ${NAME} substitution in later Type lines. Output is never shown or logged.
            _, kind, rest = s.split(" ", 2)
            name = None
            if kind == "set":
                name, rest = rest.split(" ", 1)
            r = subprocess.run(["bash", "-c", rest], cwd=ROOT, env=self.env, capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit(f"line {lineno}: setup command failed (rc={r.returncode}); "
                                 f"stderr tail: {secrets_redact(r.stderr[-400:])}")
            if name:
                self.vars[name] = r.stdout.strip().splitlines()[-1].strip() if r.stdout.strip() else ""
                if not self.vars[name]:
                    raise SystemExit(f"line {lineno}: {name} came back empty")
            self.ev("setup", cmd=kind, name=name)
            return
        if s.startswith("#@ idle"):
            # wait until the agent is done: no busy marker on screen and screen stable for N s
            parts = s.split()
            stable = _dur(parts[2]) if len(parts) > 2 else 2.5
            timeout = _dur(parts[3]) if len(parts) > 3 else 240
            start, end = self.now(), time.monotonic() + timeout
            last, since = None, time.monotonic()
            while True:
                scr = page.evaluate(SCREEN_JS)
                busy = "esc to interrupt" in scr or "to interrupt)" in scr
                if scr != last or busy:
                    last, since = scr, time.monotonic()
                elif time.monotonic() - since >= stable:
                    break
                if time.monotonic() > end:
                    page.screenshot(path=str(self.out) + f".idle-timeout-L{lineno}.png")
                    raise SystemExit(f"line {lineno}: agent still busy after {timeout}s")
                self.pause(page, 0.3)
            self.ev("idle", waited=round(self.now() - start, 2))
            return
        if s.startswith("#"):
            return
        p = shlex.split(s, posix=True)
        cmd = p[0]
        if cmd in ("Output", "Set", "Require", "Source"):
            return
        if cmd == "Type" or cmd.startswith("Type@"):
            speed = _dur(cmd.split("@")[1]) if "@" in cmd else self.speed
            text = re.sub(r"\$\{(\w+)\}", lambda m: self.vars[m.group(1)], " ".join(p[1:]))
            if self._hide_start is None:
                self.ev("type", text=text)
            page.keyboard.type(text, delay=int(speed * 1000) if self._hide_start is None else 0)
            self.scan(page)
        elif cmd in ("Enter", "Tab", "Space", "Escape", "Backspace", "Up", "Down", "Left", "Right"):
            key = {"Space": " ", "Up": "ArrowUp", "Down": "ArrowDown", "Left": "ArrowLeft", "Right": "ArrowRight"}.get(cmd, cmd)
            n = int(p[1]) if len(p) > 1 and p[1].isdigit() else 1
            for _ in range(n):
                page.keyboard.press(key)
                page.wait_for_timeout(60)
            if cmd == "Enter" and self._hide_start is None:
                self.ev("enter")
        elif cmd.startswith("Ctrl+"):
            page.keyboard.press("Control+" + cmd.split("+", 1)[1].lower())
        elif cmd == "Sleep":
            self.pause(page, _dur(p[1]))
        elif cmd.startswith("Wait"):
            m = re.match(r"Wait(\+Screen|\+Line)?(?:@(\S+))?\s+/(.*)/\s*(\S+)?$", s)
            if not m:
                raise SystemExit(f"line {lineno}: bad Wait: {s}")
            timeout = _dur(m.group(2) or m.group(4) or "120s")
            rx = re.compile(m.group(3), re.M)
            js = SCREEN_JS if m.group(1) == "+Screen" else BUFFER_JS
            start, end = self.now(), time.monotonic() + timeout
            while True:
                if rx.search(page.evaluate(js)):
                    break
                if time.monotonic() > end:
                    page.screenshot(path=str(self.out) + f".wait-timeout-L{lineno}.png")
                    raise SystemExit(f"line {lineno}: Wait /{m.group(3)}/ timed out after {timeout}s")
                self.pause(page, 0.25)
            self.ev("wait", pattern=m.group(3), waited=round(self.now() - start, 2))
        elif cmd == "Hide":
            self._hide_start = self.now()
        elif cmd == "Show":
            if self._hide_start is not None:
                page.wait_for_timeout(150)
                self.hidden.append([self._hide_start, self.now()])
                self._hide_start = None
        elif cmd == "Screenshot":
            page.screenshot(path=p[1])
        else:
            raise SystemExit(f"line {lineno}: unsupported command {cmd!r}")

    # ---- post -----------------------------------------------------------------------------
    def finish(self, raw: pathlib.Path):
        # keep spans = complement of hidden spans
        dur = float(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(raw)]).strip() or 0)
        keep, cur = [], 0.0
        for a, b in sorted(self.hidden):
            if a > cur:
                keep.append((cur, a))
            cur = max(cur, b)
        keep.append((cur, dur))
        keep = [(a, b) for a, b in keep if b - a > 0.05]
        sel = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in keep)
        mp4 = self.out.with_suffix(".mp4")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw),
                        "-vf", f"select='{sel}',setpts=N/FRAME_RATE/TB,fps=30,format=yuv420p",
                        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16", str(mp4)], check=True)
        raw.unlink(missing_ok=True)

        def cut(t: float) -> float | None:   # raw time -> final time (None if inside a hidden span)
            acc = 0.0
            for a, b in keep:
                if a <= t <= b:
                    return round(acc + (t - a), 3)
                acc += b - a
            return None

        evs = []
        for e in self.events:
            t = cut(e.pop("t_raw"))
            if t is not None:
                evs.append({"t": t, **e})
        final = sum(b - a for a, b in keep)
        side = {"tape": str(self.tape.relative_to(ROOT)), "duration": round(final, 3),
                "size": [self.w, self.h], "events": evs}
        self.out.with_suffix(".events.json").write_text(json.dumps(side, indent=1))
        print(f"{mp4.relative_to(ROOT)}  {final:.1f}s  ({len(evs)} events, {len(self.hidden)} hidden span(s) cut)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("tape")
    ap.add_argument("--port", type=int, default=7681)
    a = ap.parse_args()
    Take(pathlib.Path(a.tape).resolve(), a.port).run()
