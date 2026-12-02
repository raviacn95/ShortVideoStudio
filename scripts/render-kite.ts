import * as fs from "node:fs";
import * as path from "node:path";
import { buildWordCues, writeAssFile } from "../src/captions.js";
import { runFfmpeg } from "../src/ffmpeg.js";
import { audioSeconds, run, type Config, type Shot } from "../src/pipeline.js";
import { kiteParams, RENDERER_VERSION, renderKite } from "../src/renderer.js";
import { assPathForFfmpeg } from "../src/visuals.js";

const LINES = [
  "Once upon a time, a tiny red kite lay folded in a boy's room.",
  "Every day, it dreamed of touching the sky.",
  "One breezy afternoon, the boy carried it to the park.",
  "At first, the kite trembled, afraid of the tall trees and wide clouds.",
  "But when the wind lifted, the kite soared higher and higher.",
  "Birds flew beside it, cheering, Welcome to the sky!",
  "The kite laughed with joy, realizing that courage was all it needed.",
  "From that day, whenever the wind blew, the little kite danced freely above the world.",
];

const job = path.resolve("jobs/20261014-065838-the-little-kite-s-first-ffcd");
const workDir = path.resolve(".work/kite-flight");
const output = path.resolve("output/kite-flight.mp4");

const shots: Shot[] = LINES.map((line, i) => ({
  id: `scene-${i}`,
  line,
  audio: path.join(job, "audio", "beats", `${String(i).padStart(2, "0")}.wav`),
  seed: 424242 + i,
  params: kiteParams(line),
}));

const pad = 0.1;
fs.mkdirSync(workDir, { recursive: true });
fs.mkdirSync(path.dirname(output), { recursive: true });
const stitched = path.join(workDir, "stitched.mp4");
const cfg: Config = { width: 1080, height: 1920, fps: 30, workDir, out: stitched, pad };

const cues = [];
let t = 0;
for (const shot of shots) {
  const d = audioSeconds(shot.audio) + pad;
  cues.push(...buildWordCues(shot.line, t, t + d, shot.id === "scene-0" || shot.id === "scene-7"));
  t += d;
}
const ass = path.join(workDir, "captions.ass");
writeAssFile(cues, ass);

await run(shots, cfg, renderKite, RENDERER_VERSION);
runFfmpeg(
  ["-i", stitched, "-vf", `ass='${assPathForFfmpeg(ass)}'`, "-c:a", "copy", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y", output],
  "captions",
);
console.log(`Done: ${output}`);
