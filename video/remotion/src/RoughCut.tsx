import React from "react";
import { AbsoluteFill, Audio, Freeze, OffthreadVideo, Sequence, staticFile } from "remotion";
import edl from "./edl.json";
import { EndCard } from "./EndCard";

type Seg = { src: string; at: number; dur: number; frm: number; rate: number; layout: string; note: string };

const FPS = edl.fps;
const f = (s: number) => Math.round(s * FPS);

const box = (layout: string): React.CSSProperties =>
  layout === "left" ? { left: 0, top: 0, width: 960, height: 1080 }
    : layout === "right" ? { left: 960, top: 0, width: 960, height: 1080 }
      : { left: 0, top: 0, width: 1920, height: 1080 };

const Clip: React.FC<{ s: Seg }> = ({ s }) => {
  const src = staticFile(`captures/${s.src}`);
  const v = (
    <OffthreadVideo src={src} muted startFrom={f(s.frm)} playbackRate={s.rate || 1}
      style={{ width: "100%", height: "100%", objectFit: "contain", background: "#0d1117" }} />
  );
  return <div style={{ position: "absolute", ...box(s.layout) }}>{s.rate === 0 ? <Freeze frame={0}>{v}</Freeze> : v}</div>;
};

export const RoughCut: React.FC<{ polish: boolean }> = () => (
  <AbsoluteFill style={{ background: "#0d1117" }}>
    <Audio src={staticFile(edl.narration)} />
    {(edl.segments as Seg[]).map((s, i) => (
      <Sequence key={i} from={f(s.at)} durationInFrames={Math.max(1, f(s.at + s.dur) - f(s.at))} layout="none">
        <Clip s={s} />
      </Sequence>
    ))}
    <Sequence from={f(edl.endcard.at)} durationInFrames={f(edl.endcard.dur)}>
      <EndCard />
    </Sequence>
  </AbsoluteFill>
);
