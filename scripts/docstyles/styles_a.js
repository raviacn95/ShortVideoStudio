// Styles 1-6: hook, archival finishing, annotation, quote, VHS, evidence board. draw(ctx, s, len, d, env)
const STYLES = {};

STYLES.swiss_grid = (ctx, s, len, d) => {          // #34 Swiss Grid: hook number + headline
  rect(ctx, 0, 0, W, H, '#F4F1EA');
  ctx.strokeStyle = '#0F0F0F22'; ctx.lineWidth = 1;
  for (let i = 0; i <= 6; i++) { const x = 60 + i * 140; ctx.beginPath(); ctx.moveTo(x, 90); ctx.lineTo(x, 1500); ctx.stroke(); }
  const wipe = expo(seg(s, 0.05, 0.45));
  rect(ctx, 60, 130, 840 * wipe, 14, '#D62828');
  txt(ctx, (d.tag || '').toUpperCase(), 60, 110, { font: `24px ${F.mono}`, color: '#0F0F0F', spacing: 3 });
  ctx.save(); ctx.beginPath(); ctx.rect(60, 250, 850 * wipe, 420); ctx.clip();
  txt(ctx, String(d.number), 52, 560, { font: `${d.numSize || 250}px ${F.black}`, color: '#0F0F0F' });
  ctx.restore();
  if (d.unit) txt(ctx, d.unit, 66, 640, { font: `44px ${F.black}`, color: '#D62828', alpha: ease(seg(s, 0.4, 0.8)) });
  rect(ctx, 60, 700, 280 * wipe, 280, '#1D3557'); rect(ctx, 340, 700, 140 * wipe, 280, '#D62828');
  ctx.globalAlpha = ease(seg(s, 0.5, 1.0));
  txt(ctx, d.headline, 60, 1080, { font: `800 64px ${F.sans}`, color: '#0F0F0F', maxW: 850, lh: 76 });
  ctx.globalAlpha = 1; sourceLine(ctx, d, '#555');
};

STYLES.doc_cinema = (ctx, s, len, d, env) => {      // #56 Doc Cinema: finishing over a real photo
  rect(ctx, 0, 0, W, H, '#0A0A0C');
  // Window: ratio is width/height. Default 0.864 (1080x1250) keeps the title inside the safe zone (y < 1500); ratio 2.39 gives a true letterbox strip.
  const ratio = d.ratio || 0.864, winH = Math.round(W / ratio), y0 = d.y0 ?? (winH > 1300 ? 150 : Math.round((1500 - winH) / 2) + 40);   // d.y0 lets a host (the reel) keep its own HUD clear
  const p = s / len, m = photoCover(ctx, env.img(d.photo), 0, y0, W, winH, 1 + 0.08 * ease(p), (d.drift || 0.5) * (p * 2 - 1));
  ctx.save(); ctx.beginPath(); ctx.rect(0, y0, W, winH); ctx.clip();
  ctx.globalCompositeOperation = 'soft-light';
  const g = ctx.createLinearGradient(0, y0, 0, y0 + winH); g.addColorStop(0, 'rgba(255,170,80,.45)'); g.addColorStop(1, 'rgba(40,80,140,.5)');
  ctx.fillStyle = g; ctx.fillRect(0, y0, W, winH); ctx.globalCompositeOperation = 'source-over';
  vignette(ctx, 0.6, 0, y0, W, winH); grain(ctx, s, 0.12, 24, 0, y0, W, winH); ctx.restore();
  if (d.title) { const a = ease(seg(s, 0.2, 0.9)), ty = y0 + winH - 90;
    const gr = ctx.createLinearGradient(0, ty - 190, 0, y0 + winH); gr.addColorStop(0, 'rgba(10,10,12,0)'); gr.addColorStop(1, 'rgba(10,10,12,.85)'); ctx.fillStyle = gr; ctx.fillRect(0, ty - 190, W, y0 + winH - (ty - 190));
    txt(ctx, (d.kicker || '').toUpperCase(), W / 2, ty - 100, { font: `22px ${F.mono}`, color: '#E09F3E', align: 'center', spacing: 6, alpha: a });
    txt(ctx, d.title, W / 2, ty, { font: `72px ${F.serif}`, color: '#F4EFE6', align: 'center', alpha: a, maxW: 900, lh: 84 }); }
  if (d.stamp) { const n = Math.floor(s * 28), full = (d.stamp + (d.date ? '  ' + d.date : '')); const shown = full.slice(0, n);
    rect(ctx, 60, y0 + 34, 2, 34, '#E09F3E'); rect(ctx, 60, y0 + 34, 4, 34 * clamp(n / 3), '#E09F3E');
    txt(ctx, shown, 78, y0 + 62, { font: `22px ${F.mono}`, color: '#D8D2C5', shadow: '#000' }); }
  if (d.credit) txt(ctx, d.credit, 930, y0 + winH - 18, { font: `16px ${F.mono}`, color: '#ffffffa6', align: 'right', shadow: '#000' });
};

STYLES.callout_kit = (ctx, s, len, d, env) => {     // #50 Callout Kit: circles, arrows, loupe, redaction
  rect(ctx, 0, 0, W, H, '#111317');
  const win = { x: 0, y: 170, w: W, h: 1240 };
  const m = photoCover(ctx, env.img(d.photo), win.x, win.y, win.w, win.h, 1 + 0.05 * (s / len), 0);
  const spots = d.spots || []; const active = spots.filter(o => s >= o.at).pop();
  if (active) {                                              // spotlight: dim everywhere but the evidence
    const [cx, cy] = toScreen(m, active.x, active.y), k = ease(seg(s, active.at, active.at + 0.4));
    ctx.save(); ctx.beginPath(); ctx.rect(win.x, win.y, win.w, win.h); ctx.clip();
    const g = ctx.createRadialGradient(cx, cy, active.r * 0.8, cx, cy, active.r * 3.2);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, `rgba(0,0,0,${0.55 * k})`); ctx.fillStyle = g; ctx.fillRect(win.x, win.y, win.w, win.h); ctx.restore();
  }
  for (const o of spots) {
    if (s < o.at) continue;
    const [cx, cy] = toScreen(m, o.x, o.y), p = seg(s, o.at, o.at + 0.45), r = o.r || 80, rn = rng(hashStr(o.label || 'x'));
    ctx.save(); ctx.strokeStyle = '#D93829'; ctx.lineWidth = 7; ctx.lineCap = 'round'; ctx.shadowColor = '#0008'; ctx.shadowBlur = 5;
    ctx.beginPath(); const steps = Math.floor(70 * p);
    for (let i = 0; i <= steps; i++) { const a = -Math.PI / 2 + (i / 70) * Math.PI * 2.12, rr = r * (1 + 0.07 * Math.sin(i * 0.35 + rn() * 2));
      const px = cx + Math.cos(a) * rr, py = cy + Math.sin(a) * rr * 0.9; i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); }
    ctx.stroke(); ctx.restore();
    const cp = ease(seg(s, o.at + 0.45, o.at + 0.9));
    if (cp > 0 && o.label) {
      const bx = clamp(cx - 260, 60, 520), by = o.below ? cy + r + 90 : cy - r - 230;
      ctx.save(); ctx.globalAlpha = cp; ctx.strokeStyle = '#D93829'; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(cx, cy + (o.below ? r : -r)); ctx.quadraticCurveTo(cx + 40, by + 60, bx + 260, by + (o.below ? 0 : 150)); ctx.stroke();
      rect(ctx, bx, by, 520, 150, 'rgba(15,18,24,.88)', 14); ctx.strokeStyle = '#ffffff30'; ctx.lineWidth = 1; ctx.strokeRect(bx, by, 520, 150);
      txt(ctx, (o.tag || 'DETAIL').toUpperCase(), bx + 24, by + 38, { font: `18px ${F.mono}`, color: '#E8A848', spacing: 3 });
      txt(ctx, o.label, bx + 24, by + 78, { font: `700 28px ${F.sans}`, color: '#fff', maxW: 470, lh: 34 }); ctx.restore();
    }
    if (o.loupe && s > o.at + 0.9) {                         // 2.2x magnifier box, connector lines to the source area
      const lp = ease(seg(s, o.at + 0.9, o.at + 1.3)), lw = 400, lh = 300, lx = o.loupeX ?? 620, ly = o.loupeY ?? 1090, k = 2.2;
      const wpx = lw / k * (m.sw / m.w), hpx = lh / k * (m.sh / m.h), sxp = m.sx + ((cx - m.x) / m.w) * m.sw - wpx / 2, syp = m.sy + ((cy - m.y) / m.h) * m.sh - hpx / 2;
      ctx.save(); ctx.globalAlpha = lp; ctx.strokeStyle = '#ffffffaa'; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(lx, ly); ctx.moveTo(cx, cy); ctx.lineTo(lx + lw, ly + lh); ctx.stroke();
      ctx.beginPath(); ctx.rect(lx, ly, lw, lh); ctx.clip(); if (m.img) ctx.drawImage(m.img, sxp, syp, wpx, hpx, lx, ly, lw, lh);
      ctx.restore(); ctx.strokeStyle = '#fff'; ctx.lineWidth = 3; ctx.strokeRect(lx, ly, lw, lh);
    }
  }
  for (const rd of d.redact || []) {                          // black bars that slide away at `until`
    if (s >= rd.until) continue; const [rx, ry] = toScreen(m, rd.x, rd.y);
    rect(ctx, rx, ry, rd.w * m.w, rd.h * m.h, '#000'); }
  sourceLine(ctx, d, '#8D99AE', 1460);
};

STYLES.quote_cinema = (ctx, s, len, d) => {         // #45 Quote Cinema: word-by-word serif
  rect(ctx, 0, 0, W, H, '#0D0B0A'); const p = s / len;
  ctx.save(); ctx.translate(W / 2, H / 2); const z = 1 + 0.06 * p; ctx.scale(z, z); ctx.translate(-W / 2, -H / 2);
  const g = ctx.createLinearGradient(0, 0, W, 0); g.addColorStop(0, 'rgba(232,168,72,.18)'); g.addColorStop(0.18, 'rgba(0,0,0,0)'); g.addColorStop(0.82, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(232,168,72,.14)');
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  ctx.font = `64px ${F.serif}`; const words = String(d.quote).split(/\s+/), lines = wrapLines(ctx, d.quote, 800);
  const lh = 80, top = d.top || 640; let idx = 0; const total = words.length, rev = Math.min(len * 0.7, 0.28 * total + 0.6);
  lines.forEach((ln, li) => { const parts = ln.split(' '); let x = W / 2 - ctx.measureText(ln).width / 2;
    parts.forEach(w => { const a = ease(seg(s, 0.3 + idx / total * rev, 0.3 + idx / total * rev + 0.35)), key = d.key && w.toLowerCase().replace(/\W/g, '') === d.key.toLowerCase();
      ctx.font = `${key ? 'italic ' : ''}64px ${F.serif}`; txt(ctx, w, x, top + li * lh + (1 - a) * 18, { font: ctx.font, color: key ? '#E8A848' : '#F5F0E6', alpha: a });
      x += ctx.measureText(w + ' ').width; idx++; }); });
  const ay = top + lines.length * lh + 50, aa = ease(seg(s, 0.3 + rev, 0.3 + rev + 0.5));
  ctx.globalAlpha = aa; rect(ctx, W / 2 - 40, ay, 80, 2, '#9E978E');
  txt(ctx, (d.attribution || '').toUpperCase(), W / 2, ay + 56, { font: `22px ${F.mono}`, color: '#9E978E', align: 'center', spacing: 4, maxW: 860 });
  ctx.globalAlpha = 1; ctx.restore(); grain(ctx, s, 0.14); vignette(ctx, 0.5);
};

STYLES.vhs = (ctx, s, len, d, env) => {             // #57 VHS Camcorder: archival look + OSD
  const oc = env.scratch(), o = oc.getContext('2d', { willReadFrequently: true });
  rect(o, 0, 0, W, H, '#000'); photoCover(o, env.img(d.photo), 0, 0, W, H, 1.04 + 0.03 * (s / len), 0);
  const src = o.getImageData(0, 0, W, H), out = ctx.createImageData(W, H), a = src.data, b = out.data, band = ((s % 5) / 5) * H, bw = 90;
  for (let y = 0; y < H; y++) {
    const inBand = Math.abs(y - band) < bw / 2, shift = inBand ? Math.round(Math.sin(y * 0.4 + s * 30) * 22) : 0, row = y * W * 4;
    for (let x = 0; x < W; x++) {
      const xr = Math.min(W - 1, Math.max(0, x - 2 + shift)), xb = Math.min(W - 1, Math.max(0, x + 2 + shift)), xg = Math.min(W - 1, Math.max(0, x + shift)), i = row + x * 4;
      let r = a[row + xr * 4], g = a[row + xg * 4 + 1], bl = a[row + xb * 4 + 2]; const l = (r + g + bl) / 3;
      r = (r * 0.8 + l * 0.2) * 1.04 + 8; g = (g * 0.8 + l * 0.2) + 4; bl = (bl * 0.8 + l * 0.2) * 0.92;
      const sc = (y % 4 === 0) ? 0.82 : 1, n = inBand ? (Math.random() * 0 + ((x * 13 + y * 7 + Math.floor(s * 60)) % 7) * 12) : 0;
      b[i] = r * sc + n; b[i + 1] = g * sc + n; b[i + 2] = bl * sc + n; b[i + 3] = 255;
    }
  }
  ctx.putImageData(out, 0, 0);
  const osd = `34px ${F.mono}`, sh = '#000';
  txt(ctx, (d.mode || 'PLAY') + (d.mode === 'REC' ? '' : ' ▶'), 70, 150, { font: osd, color: '#fff', shadow: sh, blur: 2 });
  if (d.mode === 'REC' && Math.floor(s) % 2 === 0) { ctx.fillStyle = '#E02020'; ctx.beginPath(); ctx.arc(55, 138, 11, 0, 7); ctx.fill(); }
  const tc = (d.counter0 || 868) + Math.floor(s), hh = String(Math.floor(tc / 3600)).padStart(2, '0'), mm = String(Math.floor(tc / 60) % 60).padStart(2, '0'), ss = String(tc % 60).padStart(2, '0');
  txt(ctx, `${hh}:${mm}:${ss}`, 930, 150, { font: osd, color: '#fff', align: 'right', shadow: sh, blur: 2 });
  txt(ctx, d.date || '', 70, 1450, { font: osd, color: '#fff', shadow: sh, blur: 2 });
  if (d.credit) txt(ctx, d.credit, 930, 1480, { font: `16px ${F.mono}`, color: '#ffffffb0', align: 'right', shadow: sh });
};

STYLES.evidence_board = (ctx, s, len, d, env) => {  // #30 Evidence Board: pinned clues, red string, stamp
  rect(ctx, 0, 0, W, H, '#7A5638'); const r0 = rng(5);
  const nodes = d.nodes || [], times = nodes.map((n, i) => n.at ?? 0.3 + i * ((len - 1.6) / Math.max(1, nodes.length)));
  let cur = 0; times.forEach((t, i) => { if (s >= t) cur = i; });
  const n = nodes[cur] || { x: 540, y: 700 }, pv = nodes[Math.max(0, cur - 1)] || n, k = ease(seg(s, times[cur] || 0, (times[cur] || 0) + 0.7));
  const cam = { x: lerp(pv.x, n.x, k), y: lerp(pv.y, n.y, k), z: 1.1 };
  ctx.save(); ctx.translate(W / 2 - cam.x * cam.z, 760 - cam.y * cam.z); ctx.scale(cam.z, cam.z);
  for (let i = 0; i < 1800; i++) { ctx.fillStyle = `rgba(${r0() < 0.5 ? '40,20,10' : '200,150,100'},${0.15 * r0()})`; ctx.fillRect(r0() * 2000 - 300, r0() * 2400 - 300, 2, 2); }
  const tab = (d.title || 'CASE FILE'); rect(ctx, 230, 70, 560, 70, '#E8D9A8', 6); txt(ctx, tab, 510, 118, { font: `700 30px ${F.mono}`, color: '#2B2118', align: 'center' });
  nodes.forEach((nd, i) => { if (i === 0 || s < times[i]) return; const q = ease(seg(s, times[i], times[i] + 0.6)), p0 = nodes[i - 1];
    ctx.save(); ctx.strokeStyle = '#C92A2A'; ctx.lineWidth = 4; ctx.shadowColor = '#0008'; ctx.shadowBlur = 4; ctx.beginPath(); ctx.moveTo(p0.x, p0.y - 150);
    ctx.lineTo(lerp(p0.x, nd.x, q), lerp(p0.y - 150, nd.y - 150, q)); ctx.stroke(); ctx.restore(); });
  nodes.forEach((nd, i) => { if (s < times[i]) return; const a = ease(seg(s, times[i], times[i] + 0.35)), rot = (nd.rot ?? (i % 2 ? 3 : -3)) * Math.PI / 180;
    ctx.save(); ctx.globalAlpha = a; ctx.translate(nd.x, nd.y + (1 - a) * -30); ctx.rotate(rot); ctx.shadowColor = '#0009'; ctx.shadowBlur = 14; ctx.shadowOffsetY = 8;
    if (nd.photo) { rect(ctx, -170, -190, 340, 380, '#f6f2e8'); ctx.shadowColor = 'transparent'; photoCover(ctx, env.img(nd.photo), -150, -170, 300, 270, 1, 0);
      txt(ctx, nd.text || '', 0, 150, { font: `26px ${F.hand}`, color: '#222', align: 'center', maxW: 300, lh: 26 }); }
    else { rect(ctx, -180, -120, 360, 240, nd.sticky ? '#F2D95C' : '#F4ECD3'); ctx.shadowColor = 'transparent';
      txt(ctx, nd.date || '', -160, -80, { font: `700 20px ${F.mono}`, color: '#9a2a2a' });
      txt(ctx, nd.text || '', -160, -42, { font: nd.sticky ? `30px ${F.hand}` : `22px ${F.mono}`, color: '#1a1a1a', maxW: 320, lh: 30 }); }
    ctx.shadowColor = 'transparent'; const pg = ctx.createRadialGradient(-4, -(nd.photo ? 190 : 120) - 4, 2, 0, -(nd.photo ? 190 : 120), 16); pg.addColorStop(0, '#ff8a8a'); pg.addColorStop(1, '#a01818');
    ctx.fillStyle = pg; ctx.beginPath(); ctx.arc(0, nd.photo ? -190 : -120, 14, 0, 7); ctx.fill(); ctx.restore(); });
  ctx.restore();
  const sp = seg(s, len - 1.2, len - 0.9);
  if (d.stamp && sp > 0) { ctx.save(); ctx.translate(W / 2, 1100); ctx.rotate(-0.14); const sc = 1 + 1.6 * (1 - ease(sp)); ctx.scale(sc, sc); ctx.globalAlpha = clamp(sp * 1.5) * 0.92;
    ctx.strokeStyle = '#B3171B'; ctx.lineWidth = 10; ctx.strokeRect(-300, -80, 600, 160);
    txt(ctx, d.stamp, 0, 28, { font: `${d.stamp.length > 12 ? 66 : 84}px ${F.black}`, color: '#B3171B', align: 'center' }); ctx.restore(); }
  const g = ctx.createRadialGradient(W / 2, 600, 300, W / 2, 800, 1300); g.addColorStop(0, 'rgba(255,230,180,.12)'); g.addColorStop(1, 'rgba(0,0,0,.5)'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
};
