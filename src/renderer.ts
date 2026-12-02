// Procedural kite scene. Plugs into pipeline.ts as a Renderer.
import { createCanvas, type Canvas, type SKRSContext2D } from "@napi-rs/canvas";
import { bezier, rng, smoothstep, type Config, type Shot } from "./pipeline.js";

export const RENDERER_VERSION = "kite-1";
const TAU = Math.PI * 2;
let cv: Canvas;
let ctx: SKRSContext2D;

function dustAt(seed: number, i: number, count: number) {
  const r = rng(seed ^ 0x9e3779b9);
  const p = Array.from({ length: count }, () => ({ x: r(), y: r(), s: 0.4 + r() * 1.2 }));
  for (let f = 0; f < i; f++)
    for (const d of p) {
      d.x += (r() - 0.5) * 0.004 + 0.0006 * d.s;
      d.y += (r() - 0.5) * 0.004 - 0.0004 * d.s;
      d.x = (d.x + 1) % 1; d.y = (d.y + 1) % 1;
    }
  return p;
}

const num = (v: unknown, d: number) => (typeof v === "number" ? v : d);

export function renderKite(shot: Shot, i: number, n: number, t: number, cfg: Config): Buffer {
  const { width: W, height: H } = cfg;
  if (!cv || cv.width !== W || cv.height !== H) { cv = createCanvas(W, H); ctx = cv.getContext("2d"); }
  const u = smoothstep(n > 1 ? i / (n - 1) : 0);
  const flock = shot.params.mode === "birds";

  const camX = bezier(-0.04, 0.02, 0.06, 0.1, u) * W;
  const camY = bezier(0.03, 0.0, -0.03, -0.06, u) * H;
  const zoom = bezier(1.0, 1.02, 1.06, 1.1, u);

  ctx.save();
  const sky = ctx.createLinearGradient(0, 0, 0, H);
  sky.addColorStop(0, "#5aa7e8"); sky.addColorStop(0.65, "#bfe3f7"); sky.addColorStop(1, "#ffe9c2");
  ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H);

  const layers = [
    { depth: 0.2, base: 0.78, amp: 0.035, col: "#9cc7a3" },
    { depth: 0.5, base: 0.84, amp: 0.045, col: "#6fae7c" },
    { depth: 1.0, base: 0.92, amp: 0.05, col: "#3f8a58" },
  ];
  for (const L of layers) {
    ctx.fillStyle = L.col; ctx.beginPath(); ctx.moveTo(0, H);
    for (let x = 0; x <= W; x += 6) {
      const wx = (x - camX * L.depth * zoom) / W;
      const y = (L.base - camY / H * L.depth * 0.5 + Math.sin(wx * TAU * 1.3 + L.depth * 5) * L.amp
        + Math.sin(wx * TAU * 3.1 + L.depth) * L.amp * 0.3) * H;
      ctx.lineTo(x, y);
    }
    ctx.lineTo(W, H); ctx.closePath(); ctx.fill();
  }

  if (!flock) {
    const sway = Math.sin(t * 1.7 + shot.seed);
    const kx = W * (0.5 + 0.12 * sway) - camX * 0.6;
    const ky = H * (0.34 + 0.04 * Math.sin(t * 1.1)) - camY * 0.6;
    const rot = 0.35 * Math.sin(t * 1.7 + shot.seed - 0.6);
    const s = (W / 6) * zoom;
    ctx.strokeStyle = "#ffffffcc"; ctx.lineWidth = Math.max(1, W / 360);
    ctx.beginPath(); ctx.moveTo(W * 0.5 - camX, H * 1.02);
    ctx.quadraticCurveTo(W * 0.5 + 0.3 * (kx - W / 2), H * 0.7, kx, ky); ctx.stroke();
    ctx.translate(kx, ky); ctx.rotate(rot);
    ctx.fillStyle = "#e5483c"; ctx.beginPath();
    ctx.moveTo(0, -s); ctx.lineTo(s * 0.62, 0); ctx.lineTo(0, s * 1.15); ctx.lineTo(-s * 0.62, 0); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#f6c945"; ctx.beginPath();
    ctx.moveTo(0, -s); ctx.lineTo(s * 0.62, 0); ctx.lineTo(0, 0); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = "#fff"; ctx.beginPath(); ctx.moveTo(0, -s); ctx.lineTo(0, s * 1.15);
    ctx.moveTo(-s * 0.62, 0); ctx.lineTo(s * 0.62, 0); ctx.stroke();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
  } else {
    const r = rng(shot.seed); const count = num(shot.params.birds, 14);
    ctx.strokeStyle = "#2b3a4a"; ctx.lineCap = "round"; ctx.lineWidth = Math.max(1.5, W / 220);
    for (let b = 0; b < count; b++) {
      const ph = r() * TAU, lane = r(), speed = 0.05 + r() * 0.04;
      const x = ((lane * 0.5 + t * speed + b * 0.037) % 1.2 - 0.1) * W - camX * 0.8;
      const y = H * (0.2 + 0.25 * r() + 0.02 * Math.sin(t * 2 + ph));
      const flap = Math.sin(t * 9 + ph) * (W / 60), w = W / 38;
      ctx.beginPath(); ctx.moveTo(x - w, y - flap); ctx.quadraticCurveTo(x - w / 2, y - w / 3, x, y);
      ctx.quadraticCurveTo(x + w / 2, y - w / 3, x + w, y - flap); ctx.stroke();
    }
  }

  for (const d of dustAt(shot.seed, i, num(shot.params.dust, 40))) {
    ctx.fillStyle = `rgba(255,248,225,${0.25 + 0.25 * Math.sin(t * 3 + d.x * 40)})`;
    ctx.beginPath(); ctx.arc(d.x * W, d.y * H, d.s * W / 300, 0, TAU); ctx.fill();
  }
  ctx.restore();
  const pixels = ctx.getImageData(0, 0, W, H).data;
  return Buffer.from(pixels.buffer, pixels.byteOffset, pixels.byteLength);
}

export function kiteParams(line: string): Record<string, number | string> {
  return /\bbirds?\b/i.test(line) ? { mode: "birds", birds: 14 } : { dust: 40 };
}
