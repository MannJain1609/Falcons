import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

const ITEMS = [
  "Uses Flagsmith's API, CLI and MCP server",
  "Saves real time: one reviewed batch, not a dozen hand copies",
  "A human approves every change (never the requester, never the agent)",
  "Clear output: diffs, verify verdicts, ledger, masked secrets",
];

export const EndCard: React.FC = () => {
  const fr = useCurrentFrame();
  const o = (d: number) => interpolate(fr, [d, d + 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ background: "#0d1117", color: "#e6edf3", fontFamily: "Inter, Helvetica, Arial, sans-serif",
      justifyContent: "center", padding: "0 220px" }}>
      <div style={{ fontSize: 96, fontWeight: 800, opacity: o(0) }}>Flag Promote</div>
      <div style={{ fontSize: 36, color: "#8b949e", marginTop: 12, opacity: o(6) }}>
        Promote Flagsmith flags between environments, with an agent and a human in the loop
      </div>
      <div style={{ marginTop: 56 }}>
        {ITEMS.map((t, i) => (
          <div key={t} style={{ fontSize: 34, margin: "14px 0", opacity: o(18 + i * 8) }}>
            <span style={{ color: "#3fb950", marginRight: 20 }}>✓</span>{t}
          </div>
        ))}
      </div>
      <div style={{ marginTop: 64, fontSize: 30, color: "#58a6ff", opacity: o(60) }}>
        github.com/MannJain1609/Falcons · Team Falcons · Toggle Wars Track 02
      </div>
    </AbsoluteFill>
  );
};
