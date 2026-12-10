// Shared helpers for the documentary style engine (1080x1920, deterministic: everything is a function of time).
const W = 1080, H = 1920;
const SAFE = { x0: 60, x1: 930, y0: 90, y1: 1500 };   // AGENTS.md: keep right 14% and bottom 22% clear
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ease = t => 1 - Math.pow(1 - clamp(t), 3);
const expo = t => { t = clamp(t); return t >= 1 ? 1 : 1 - Math.pow(2, -10 * t); };
const lerp = (a, b, t) => a + (b - a) * t;
const seg = (s, a, b) => clamp((s - a) / (b - a));      // progress of s inside [a,b]
function rng(seed) { let s = (seed >>> 0) || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }
function hashStr(str) { let h = 2166136261; for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }

const F = {
  serif: '"Fraunces", "Noto Serif Devanagari", Georgia, serif',
  sans: '"Archivo", "Nirmala UI", "Segoe UI", Arial, sans-serif',
  black: '"Archivo Black", "Anton", Impact, "Arial Black", sans-serif',
  mono: '"IBM Plex Mono", Consolas, "Courier New", monospace',
  hand: '"Caveat", "Segoe Print", "Comic Sans MS", cursive',
};

function wrapLines(ctx, text, maxW) {
  const out = []; let line = '';
  for (const word of String(text).split(/\s+/)) {
    const test = line ? line + ' ' + word : word;
    if (ctx.measureText(test).width > maxW && line) { out.push(line); line = word; } else line = test;
  }
  if (line) out.push(line);
  return out;
}
function txt(ctx, s, x, y, o = {}) {
  ctx.save();
  ctx.font = o.font || `32px ${F.sans}`; ctx.fillStyle = o.color || '#fff';
  ctx.textAlign = o.align || 'left'; ctx.textBaseline = o.base || 'alphabetic';
  if (o.alpha !== undefined) ctx.globalAlpha *= o.alpha;
  if (o.shadow) { ctx.shadowColor = o.shadow; ctx.shadowBlur = o.blur || 6; ctx.shadowOffsetY = 2; }
  if (o.spacing && 'letterSpacing' in ctx) ctx.letterSpacing = o.spacing + 'px';
  if (o.maxW) {
    const lines = wrapLines(ctx, s, o.maxW); const lh = o.lh || 1.25 * parseInt(ctx.font.match(/(\d+)px/)[1], 10);
    lines.forEach((ln, i) => ctx.fillText(ln, x, y + i * lh));
    ctx.restore(); return lines.length * lh;
  }
  ctx.fillText(s, x, y); ctx.restore(); return 0;
}
function typed(str, s, cps = 38) { return String(str).slice(0, Math.max(0, Math.floor(s * cps))); }
function rect(ctx, x, y, w, h, color, r = 0) {
  ctx.fillStyle = color; ctx.beginPath();
  if (r && ctx.roundRect) ctx.roundRect(x, y, w, h, r); else ctx.rect(x, y, w, h);
  ctx.fill();
}
// Cover-fit an image into a window, with zoom (>=1) and drift (-1..1). Returns the mapping for annotation layers.
function photoCover(ctx, img, x, y, w, h, zoom = 1, drift = 0) {
  if (!img) { rect(ctx, x, y, w, h, '#222'); return { sx: 0, sy: 0, sw: 1, sh: 1, x, y, w, h }; }
  const ar = w / h, ir = img.width / img.height;
  let sw = ir > ar ? img.height * ar : img.width, sh = ir > ar ? img.height : img.width / ar;
  sw /= zoom; sh /= zoom;
  const sx = (img.width - sw) / 2 + drift * (img.width - sw) / 2, sy = (img.height - sh) / 2;
  ctx.save(); ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
  ctx.drawImage(img, sx, sy, sw, sh, x, y, w, h); ctx.restore();
  return { sx, sy, sw, sh, x, y, w, h, img };
}
const toScreen = (m, fx, fy) => [m.x + fx * m.w, m.y + fy * m.h];   // fraction of the window -> pixels
function vignette(ctx, strength = 0.55, x = 0, y = 0, w = W, h = H) {
  const g = ctx.createRadialGradient(x + w / 2, y + h / 2, Math.min(w, h) * 0.35, x + w / 2, y + h / 2, Math.max(w, h) * 0.72);
  g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, `rgba(0,0,0,${strength})`);
  ctx.fillStyle = g; ctx.fillRect(x, y, w, h);
}
function grain(ctx, t, amount = 0.08, fps = 24, x = 0, y = 0, w = W, h = H) {
  const r = rng(Math.floor(t * fps) * 7919 + 13); ctx.save(); ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
  for (let i = 0; i < 2200; i++) {
    const v = r() < 0.5 ? 255 : 0; ctx.fillStyle = `rgba(${v},${v},${v},${amount * r()})`;
    ctx.fillRect(x + r() * w, y + r() * h, 1 + r() * 2, 1 + r() * 2);
  }
  ctx.restore();
}
function scanlines(ctx, alpha = 0.12, gap = 4) {
  ctx.fillStyle = `rgba(0,0,0,${alpha})`; for (let yy = 0; yy < H; yy += gap) ctx.fillRect(0, yy, W, 1);
}
function sourceLine(ctx, d, color = '#8D99AE', y = 1470) {   // permanent citation, from facts.tsv via the spec
  if (d && d.source) txt(ctx, 'SOURCE: ' + d.source, SAFE.x0, y, { font: `18px ${F.mono}`, color, maxW: 850, lh: 24 });
}
