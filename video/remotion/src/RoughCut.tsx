import React from "react";
import { AbsoluteFill, Audio, Freeze, OffthreadVideo, Sequence, staticFile, useCurrentFrame } from "remotion";
import edl1 from "./edl.json";
import { EndCard } from "./EndCard";
import { Marker, Overlays, zoomFor } from "./Polish";

type Seg = { src: string; at: number; dur: number; frm: number; rate: number; layout: string; note: string;
  clicks?: { t: number; x: number; y: number }[] };

type Mk = { at: number; dur: number; src: string; box: number[]; label: string };
export type Edl = typeof edl1 & { markers?: Mk[] };
const FPS = edl1.fps;
const f = (s: number) => Math.round(s * FPS);

const box = (layout: string): React.CSSProperties =>
  layout === "left" ? { left: 0, top: 0, width: 960, height: 1080 }
    : layout === "right" ? { left: 960, top: 0, width: 960, height: 1080 }
      : { left: 0, top: 0, width: 1920, height: 1080 };

const Clip: React.FC<{ s: Seg; polish: boolean; markers: Mk[] }> = ({ s, polish, markers }) => {
  const fr = useCurrentFrame();
  const clipT = s.frm + (fr / FPS) * (s.rate || 0);
  const z = polish ? zoomFor(clipT, s.clicks) : { s: 1, x: 960, y: 540 };
  const t = s.at + fr / FPS;   // narration time
  const mine = markers.filter((m) => m.src === s.src && t >= m.at && t < m.at + m.dur);
  const src = staticFile(`captures/${s.src}`);
  const v = (
    <OffthreadVideo src={src} muted startFrom={f(s.frm)} playbackRate={s.rate || 1}
      style={{ width: "100%", height: "100%", objectFit: "contain", background: "#0d1117" }} />
  );
  return (
    <div style={{ position: "absolute", overflow: "hidden", ...box(s.layout) }}>
      <div style={{ width: "100%", height: "100%", transform: `scale(${z.s})`, transformOrigin: `${z.x}px ${z.y}px` }}>
        {s.rate === 0 ? <Freeze frame={0}>{v}</Freeze> : v}
        {mine.map((m, i) => <Marker key={i} m={m} t={t} scale={s.layout === "full" ? 1 : 0.5} />)}
      </div>
    </div>
  );
};

export const RoughCut: React.FC<{ polish: boolean; edl?: Edl }> = ({ polish, edl = edl1 as Edl }) => (
  <AbsoluteFill style={{ background: "#0d1117" }}>
    <Audio src={staticFile(edl.narration)} />
    {(edl.segments as Seg[]).map((s, i) => (
      <Sequence key={i} from={f(s.at)} durationInFrames={Math.max(1, f(s.at + s.dur) - f(s.at))} layout="none">
        <Clip s={s} polish={polish} markers={polish ? edl.markers ?? [] : []} />
      </Sequence>
    ))}
    {polish && <Overlays edl={edl} />}
    <Sequence from={f(edl.endcard.at)} durationInFrames={f(edl.endcard.dur)}>
      <EndCard />
    </Sequence>
  </AbsoluteFill>
);
