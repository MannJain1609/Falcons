import React from "react";
import { Composition } from "remotion";
import edl from "./edl.json";
import edl2 from "./edl-v2.json";
import { Edl, RoughCut } from "./RoughCut";

const FPS = edl.fps;
const FRAMES = Math.ceil(edl.duration * FPS);

export const Root: React.FC = () => (
  <>
    <Composition id="RoughCut" component={RoughCut} durationInFrames={FRAMES} fps={FPS} width={1920} height={1080}
      defaultProps={{ polish: false }} />
    <Composition id="Final" component={RoughCut} durationInFrames={FRAMES} fps={FPS} width={1920} height={1080}
      defaultProps={{ polish: true }} />
    <Composition id="FinalV2" component={RoughCut} durationInFrames={Math.ceil(edl2.duration * FPS)} fps={FPS}
      width={1920} height={1080} defaultProps={{ polish: true, edl: edl2 as unknown as Edl }} />
  </>
);
