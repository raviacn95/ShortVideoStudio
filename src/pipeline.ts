// Audio-driven, cached, parallel, QA-checked shot mux. Renderer-agnostic.
import { spawn, execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { cpus } from "node:os";
import { join } from "node:path";
import { ffmpegPath, ffprobePath } from "./ffmpeg.js";

export interface Shot {
  id: string;
  line: string;
  audio: string;
  seed: number;
  params: Record<string, number | string>;
}
export interface Config {
  width: number;
  height: number;
  fps: number;
  workDir: string;
  out: string;
  pad: number;
}
export type Renderer = (shot: Shot, i: number, n: number, t: number, cfg: Config) => Buffer | Promise<Buffer>;

export function audioSeconds(file: string): number {
  const out = execFileSync(ffprobePath(), [
    "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", file,
  ]).toString();
  return parseFloat(out);
}

export function rng(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const smoothstep = (t: number) => t * t * (3 - 2 * t);
export const bezier = (p0: number, p1: number, p2: number, p3: number, t: number) => {
  const u = 1 - t;
  return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3;
};

export const FINISH_V = "tmix=frames=2:weights='1 1',eq=contrast=1.06:saturation=1.08,vignette=PI/6,noise=alls=6:allf=t";
export const FINISH_A = "loudnorm=I=-16:TP=-1.5:LRA=11";

function shotKey(shot: Shot, cfg: Config, rendererVersion: string, dur: number): string {
  const h = createHash("sha256");
  h.update(JSON.stringify({ shot, w: cfg.width, h: cfg.height, fps: cfg.fps, dur: dur.toFixed(3), rendererVersion }));
  return h.digest("hex").slice(0, 16);
}

function renderShot(shot: Shot, cfg: Config, render: Renderer, dur: number, outFile: string): Promise<void> {
  const n = Math.round(dur * cfg.fps);
  return new Promise(async (resolve, reject) => {
    const ff = spawn(ffmpegPath(), ["-y", "-loglevel", "error",
      "-f", "rawvideo", "-pix_fmt", "rgba", "-s", `${cfg.width}x${cfg.height}`, "-r", String(cfg.fps), "-i", "-",
      "-i", shot.audio,
      "-t", dur.toFixed(3), "-af", `apad=pad_dur=${cfg.pad}`,
      "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
      "-c:a", "aac", "-b:a", "192k", "-shortest", outFile]);
    ff.on("error", reject);
    ff.on("close", (c) => (c === 0 ? resolve() : reject(new Error(`ffmpeg exit ${c} on ${shot.id}`))));
    try {
      for (let i = 0; i < n; i++) {
        const frame = await render(shot, i, n, i / cfg.fps, cfg);
        if (!ff.stdin.write(frame)) await new Promise((r) => ff.stdin.once("drain", r));
      }
      ff.stdin.end();
    } catch (e) { ff.kill(); reject(e); }
  });
}

export async function run(shots: Shot[], cfg: Config, render: Renderer, rendererVersion = "v1") {
  mkdirSync(cfg.workDir, { recursive: true });
  const durations = shots.map((s) => audioSeconds(s.audio) + cfg.pad);
  const files = shots.map((s, i) => join(cfg.workDir, `${s.id}-${shotKey(s, cfg, rendererVersion, durations[i])}.mp4`));
  const todo = shots.map((_, i) => i).filter((i) => !existsSync(files[i]));
  const workers = Math.max(1, cpus().length - 1);
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(workers, todo.length) }, async () => {
    while (next < todo.length) {
      const i = todo[next++];
      await renderShot(shots[i], cfg, render, durations[i], files[i]);
    }
  }));
  for (let i = 0; i < shots.length; i++) {
    const got = audioSeconds(files[i]);
    if (Math.abs(got - durations[i]) > 1 / cfg.fps + 0.05)
      throw new Error(`Shot ${shots[i].id}: expected ${durations[i].toFixed(2)}s, got ${got.toFixed(2)}s`);
  }
  const list = join(cfg.workDir, "concat.txt");
  writeFileSync(list, files.map((f) => `file '${f.replace(/'/g, "'\\''")}'`).join("\n"));
  execFileSync(ffmpegPath(), ["-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", list,
    "-vf", FINISH_V, "-af", FINISH_A, "-c:v", "libx264", "-preset", "slow", "-crf", "17",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "192k", cfg.out]);
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].replaceAll("\\", "/"))) {
  if (Math.abs(smoothstep(0.5) - 0.5) > 1e-9) throw new Error("smoothstep");
  if (Math.abs(bezier(0, 1, 1, 2, 0)) > 1e-9) throw new Error("bezier0");
  if (Math.abs(bezier(0, 1, 1, 2, 1) - 2) > 1e-9) throw new Error("bezier1");
  const a = rng(7)();
  if (rng(7)() !== a) throw new Error("rng");
  console.log("pipeline-ok");
}
