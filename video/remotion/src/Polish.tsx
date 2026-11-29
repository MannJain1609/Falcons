import React from "react";
import { AbsoluteFill, interpolate, Sequence, useCurrentFrame, useVideoConfig } from "remotion";
import edl1 from "./edl.json";
import timing from "./timing.json";

const FPS = edl1.fps;
const f = (s: number) => Math.round(s * FPS);
const FONT = "Inter, Helvetica, Arial, sans-serif";
const fade = (fr: number, dur: number, k = 8) =>
  interpolate(fr, [0, k, dur - k, dur], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

/* ---- auto-zoom: scale toward each sidecar click, eased in/out ---------------------------------- */
type Click = { t: number; x: number; y: number };
export const zoomFor = (clipT: number, clicks: Click[] | undefined) => {
  if (!clicks?.length) return { s: 1, x: 960, y: 540 };
  let best = { s: 1, x: 960, y: 540 };
  for (const c of clicks) {
    const k = interpolate(clipT, [c.t - 0.6, c.t - 0.1, c.t + 1.6, c.t + 2.2], [0, 1, 1, 0],
      { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const s = 1 + 0.35 * k;
    if (s > best.s) best = { s, x: c.x, y: c.y };
  }
  return best;
};

/* ---- captions from the narration alignment ---------------------------------------------------- */
type W = { w: string; start: number; end: number; beat: number };
const lines: { start: number; end: number; words: W[] }[] = [];
{
  let cur: W[] = [];
  const flush = () => { if (cur.length) lines.push({ start: cur[0].start, end: cur[cur.length - 1].end, words: cur }); cur = []; };
  (timing.words as W[]).forEach((w, i, all) => {
    if (cur.length && all[i - 1].beat !== w.beat) flush();
    cur.push(w);
    if (cur.length >= 8 || /[.?!:;]$/.test(w.w) || (cur.length >= 5 && /,$/.test(w.w))) flush();
  });
  flush();
}

const Captions: React.FC = () => {
  const t = useCurrentFrame() / FPS;
  const ln = lines.find((l, i) => t >= l.start - 0.05 && t < (lines[i + 1]?.start ?? l.end + 0.6) && t < l.end + 0.8);
  if (!ln) return null;
  return (
    <div style={{ position: "absolute", bottom: 54, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
      <div style={{ background: "rgba(13,17,23,0.86)", color: "#f0f6fc", fontFamily: FONT, fontSize: 38, fontWeight: 600,
        padding: "12px 26px", borderRadius: 12, maxWidth: 1500, textAlign: "center", lineHeight: 1.25 }}>
        {ln.words.map((w, i) => (
          <span key={i} style={{ color: t >= w.start ? "#f0f6fc" : "#8b949e" }}>{w.w}{" "}</span>
        ))}
      </div>
    </div>
  );
};

/* ---- lower-thirds and callouts ---------------------------------------------------------------- */
const TONE: Record<string, string> = { info: "#58a6ff", ok: "#3fb950", warn: "#d29922", bad: "#f85149" };

const Lower: React.FC<{ text: string; n: number; dur: number }> = ({ text, n, dur }) => {
  const fr = useCurrentFrame();
  const x = interpolate(fr, [0, 10], [-40, 0], { extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", left: 48 + x, top: 900 - 120, opacity: fade(fr, f(dur)), fontFamily: FONT }}>
      <div style={{ background: "#1f6feb", color: "white", fontSize: 22, fontWeight: 700, padding: "6px 14px",
        borderRadius: "8px 8px 0 0", display: "inline-block", letterSpacing: 1 }}>BEAT {n + 1}</div>
      <div style={{ background: "rgba(13,17,23,0.92)", color: "#f0f6fc", fontSize: 36, fontWeight: 700,
        padding: "10px 20px", borderRadius: "0 8px 8px 8px", borderLeft: "6px solid #1f6feb" }}>{text}</div>
    </div>
  );
};

const Callout: React.FC<{ text: string; tone: string; dur: number; low?: boolean }> = ({ text, tone, dur, low }) => {
  const fr = useCurrentFrame();
  const y = interpolate(fr, [0, 8], [-16, 0], { extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", ...(low ? { bottom: 150 - y } : { top: 36 + y }), right: 48, opacity: fade(fr, f(dur), 6), fontFamily: FONT,
      background: "rgba(13,17,23,0.94)", color: "#f0f6fc", fontSize: 34, fontWeight: 700, padding: "14px 24px",
      borderRadius: 12, border: `3px solid ${TONE[tone] ?? TONE.info}`, boxShadow: "0 8px 30px rgba(0,0,0,0.45)",
      maxWidth: 1100 }}>
      <span style={{ color: TONE[tone] ?? TONE.info, marginRight: 14 }}>●</span>{text}
    </div>
  );
};

const SplitLabels: React.FC = () => (
  <>
    {[["STAGING", 0, "#d29922"], ["PRODUCTION", 960, "#3fb950"]].map(([t, l, c]) => (
      <div key={t as string} style={{ position: "absolute", left: (l as number) + 24, bottom: 150, fontFamily: FONT,
        fontSize: 30, fontWeight: 800, color: "white", background: c as string, padding: "6px 16px", borderRadius: 8 }}>{t}</div>
    ))}
    <div style={{ position: "absolute", left: 958, top: 0, width: 4, height: 1080, background: "#30363d" }} />
  </>
);

const Progress: React.FC = () => {
  const fr = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  return <div style={{ position: "absolute", left: 0, bottom: 0, height: 6, width: `${(fr / durationInFrames) * 100}%`,
    background: "#1f6feb" }} />;
};

/* ---- red marker: box (capture pixels) + optional tag; drawn inside the zoom transform -------- */
export const Marker: React.FC<{ m: { at: number; dur: number; box: number[]; label: string }; t: number; scale: number }> =
  ({ m, t, scale }) => {
    const [x, y, w, h] = m.box.map((v) => v * scale);
    const k = interpolate(t, [m.at, m.at + 0.25, m.at + m.dur - 0.2, m.at + m.dur], [0, 1, 1, 0],
      { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const pop = interpolate(t, [m.at, m.at + 0.25], [1.25, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const pad = 6;
    const right = x + w + pad + 280 < 1920 * scale;   // tag beside the box if there is room
    const below = !right && y < 120;
    return (
      <div style={{ position: "absolute", left: x - pad, top: y - pad, width: w + 2 * pad, height: h + 2 * pad, opacity: k,
        transform: `scale(${pop})`, transformOrigin: "center", border: "4px solid #ff3b30", borderRadius: 10,
        boxShadow: "0 0 0 3px rgba(255,59,48,0.25), 0 0 24px rgba(255,59,48,0.55)", pointerEvents: "none" }}>
        {m.label ? (
          <div style={{ position: "absolute", ...(right ? { left: w + 2 * pad + 6, top: Math.max(0, (h + 2 * pad) / 2 - 17) }
            : below ? { left: 0, top: h + 2 * pad + 4 } : { left: 0, bottom: h + 2 * pad + 4 }),
            background: "#ff3b30", color: "white", fontFamily: FONT, fontSize: 22, fontWeight: 800, whiteSpace: "nowrap",
            padding: "3px 10px", borderRadius: 6, letterSpacing: 0.3 }}>{m.label}</div>
        ) : null}
      </div>
    );
  };

export const Overlays: React.FC<{ edl: typeof edl1 }> = ({ edl }) => (
  <AbsoluteFill>
    <Sequence from={0} durationInFrames={f(edl.beats[1].start)} layout="none"><SplitLabels /></Sequence>
    {edl.lower.map((l, i) => (
      <Sequence key={`l${i}`} from={f(l.at)} durationInFrames={f(l.dur)} layout="none">
        <Lower text={l.text} n={l.n} dur={l.dur} />
      </Sequence>
    ))}
    {edl.callouts.map((c, i) => (
      <Sequence key={`c${i}`} from={f(c.at)} durationInFrames={f(c.dur)} layout="none">
        <Callout text={c.text} tone={c.tone} dur={c.dur} low={(c as { low?: boolean }).low} />
      </Sequence>
    ))}
    <Sequence from={0} durationInFrames={f(edl.endcard.at)} layout="none"><Captions /></Sequence>
    <Progress />
  </AbsoluteFill>
);
