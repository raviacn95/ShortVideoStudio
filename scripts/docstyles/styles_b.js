// Styles 7-13: map, terminal, breaking desk, timeline rail, data story, isotype, woodcut.
STYLES.parchment_map = (ctx, s, len, d) => {        // #27 Parchment Map
  rect(ctx, 0, 0, W, H, '#E6D5B8'); const r = rng(11);
  for (let i = 0; i < 2600; i++) { ctx.fillStyle = `rgba(110,80,40,${0.07 * r()})`; ctx.fillRect(r() * W, r() * H, 1 + r() * 3, 1 + r() * 2); }
  const route = d.route || [], total = Math.max(1, route.length - 1), p = ease(seg(s, 0.4, len - 1.2)) * total, i0 = Math.min(total - 1, Math.floor(p)), f = p - i0;
  const pt = q => [q.x * 1080, 150 + q.y * 1250], a = pt(route[i0] || { x: .5, y: .5 }), b = pt(route[i0 + 1] || route[i0] || { x: .5, y: .5 });
  const mk = [lerp(a[0], b[0], f), lerp(a[1], b[1], f)], zoomOut = ease(seg(s, len - 1.2, len - 0.2)), z = lerp(1.7, 1, zoomOut);
  ctx.save(); ctx.translate(W / 2 - mk[0] * z * (1 - zoomOut) - 540 * zoomOut * z + 540 * zoomOut, 760 - mk[1] * z * (1 - zoomOut) - 760 * zoomOut * z + 760 * zoomOut);
  if (!zoomOut) { /* camera follows the marker */ } ctx.scale(z, z);
  ctx.strokeStyle = '#2B211822'; ctx.lineWidth = 1; for (let g = 0; g <= 1080; g += 90) { ctx.beginPath(); ctx.moveTo(g, 150); ctx.lineTo(g, 1400); ctx.stroke(); }
  for (let g = 150; g <= 1400; g += 90) { ctx.beginPath(); ctx.moveTo(0, g); ctx.lineTo(1080, g); ctx.stroke(); }
  const land = d.land || [];                         // real coastlines only: pass polylines (0..1) from scripts/ Natural Earth data
  ctx.strokeStyle = '#2B2118'; ctx.fillStyle = 'rgba(190,160,110,.45)'; ctx.lineWidth = 3; ctx.lineJoin = 'round';
  land.forEach(poly => { for (const off of [0, 9]) { ctx.beginPath(); poly.forEach(([x, y], k) => { const [px, py] = pt({ x, y }); const jx = Math.sin(k * 2.3) * 6; k ? ctx.lineTo(px + off + jx, py + off) : ctx.moveTo(px + off + jx, py + off); }); ctx.closePath(); if (!off) ctx.fill(); ctx.globalAlpha = off ? 0.3 : 1; ctx.stroke(); ctx.globalAlpha = 1; } });
  ctx.strokeStyle = '#B82924'; ctx.lineWidth = 6; ctx.setLineDash([22, 14]); ctx.beginPath(); route.forEach((q, k) => { if (k > p + 1) return; const [x, y] = k <= i0 ? pt(q) : mk; k ? ctx.lineTo(k <= i0 ? x : mk[0], k <= i0 ? y : mk[1]) : ctx.moveTo(x, y); });
  ctx.lineTo(mk[0], mk[1]); ctx.stroke(); ctx.setLineDash([]);
  route.forEach((q, k) => { if (k > p + 0.2) return; const [x, y] = pt(q); ctx.fillStyle = '#2B2118'; ctx.beginPath(); ctx.arc(x, y, 9, 0, 7); ctx.fill(); txt(ctx, q.name || '', x + 18, y - 14, { font: `34px ${F.serif}`, color: '#2B2118' }); });
  ctx.save(); ctx.translate(mk[0], mk[1]); ctx.rotate(Math.atan2(b[1] - a[1], b[0] - a[0])); ctx.fillStyle = '#B82924'; ctx.beginPath(); ctx.moveTo(26, 0); ctx.lineTo(-18, -16); ctx.lineTo(-8, 0); ctx.lineTo(-18, 16); ctx.closePath(); ctx.fill(); ctx.restore();
  ctx.restore();
  ctx.save(); ctx.translate(850, 1300); ctx.strokeStyle = '#2B2118'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, 60, 0, 7); ctx.stroke();
  for (let k = 0; k < 8; k++) { ctx.rotate(Math.PI / 4); ctx.beginPath(); ctx.moveTo(0, -60); ctx.lineTo(10, 0); ctx.lineTo(-10, 0); ctx.closePath(); ctx.fillStyle = k % 2 ? '#8a6a3a' : '#2B2118'; ctx.fill(); } ctx.restore(); txt(ctx, 'N', 850, 1210, { font: `30px ${F.serif}`, color: '#2B2118', align: 'center' });
  const bg = ctx.createRadialGradient(W / 2, 760, 400, W / 2, 760, 1100); bg.addColorStop(0, 'rgba(60,30,10,0)'); bg.addColorStop(1, 'rgba(60,30,10,.6)'); ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H);
  if (d.caption) txt(ctx, d.caption, SAFE.x0, 1460, { font: `30px ${F.serif}`, color: '#2B2118', maxW: 850, lh: 38 });
};

STYLES.terminal = (ctx, s, len, d) => {             // #33 Terminal: telemetry / logs
  rect(ctx, 0, 0, W, H, '#050806'); const cols = { sys: '#39FF88', data: '#7D8A82', alert: '#FF3B3B', warn: '#FFB020' };
  const fs = d.size || 26, step = d.size ? Math.round(d.size * 1.7) : 44;      // d.size / d.y0: larger type for a reel, where the default log is too small
  let y = d.y0 ?? 190; const lines = d.lines || [];
  for (const ln of lines) {
    if (s < ln.t) continue; const kind = ln.kind || 'data', shown = typed(ln.text, s - ln.t, 42);
    if (kind === 'alert' || kind === 'warn') { const flash = Math.floor(s * 3) % 2 === 0 ? 1 : 0.7; rect(ctx, 50, y - fs * 1.15, 880, fs * 1.6, `rgba(${kind === 'alert' ? '255,59,59' : '255,176,32'},${0.12 * flash})`); }
    txt(ctx, shown, 70, y, { font: `${fs}px ${F.mono}`, color: cols[kind], shadow: cols[kind] + '99', blur: 8 }); y += step;
  }
  if (d.gauge && s >= d.gauge.at) { const gp = ease(seg(s, d.gauge.at, d.gauge.at + (d.gauge.dur || 2))), v = lerp(d.gauge.from, d.gauge.to, gp), n = 24, fill = Math.round(clamp(v / (d.gauge.max || 100)) * n);
    txt(ctx, `${d.gauge.label}`, 70, 1250, { font: `24px ${F.mono}`, color: '#39FF88' });
    txt(ctx, `[${'█'.repeat(fill)}${'░'.repeat(n - fill)}] ${Math.round(v)}${d.gauge.unit || '%'}`, 70, 1300, { font: `34px ${F.mono}`, color: v < (d.gauge.warnBelow ?? -1) ? '#FF3B3B' : '#FFB020' }); }
  if (Math.floor(s * 2) % 2 === 0) txt(ctx, '█', 70, y, { font: `${fs}px ${F.mono}`, color: '#39FF88' });
  const g = ctx.createRadialGradient(W / 2, H / 2, 500, W / 2, H / 2, 1250); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,.7)'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H); scanlines(ctx, 0.2, 3);
};

STYLES.breaking_desk = (ctx, s, len, d, env) => {   // #46 Breaking Desk: broadcast graphics over a photo
  rect(ctx, 0, 0, W, H, '#05070c'); photoCover(ctx, env.img(d.photo), 0, 0, W, 1500, 1.02 + 0.05 * (s / len), 0);
  rect(ctx, 50, 70, 250, 54, '#0f1a2e', 4); txt(ctx, d.channel || 'ARCHIVE NEWS', 70, 107, { font: `700 24px ${F.sans}`, color: '#fff', spacing: 2 });
  rect(ctx, 310, 70, 100, 54, '#C8102E', 4); txt(ctx, d.live === false ? 'REPLAY' : 'LIVE', 360, 107, { font: `800 24px ${F.sans}`, color: '#fff', align: 'center' });
  txt(ctx, d.clock || '', 430, 107, { font: `26px ${F.mono}`, color: '#fff', shadow: '#000' });
  const mx = 740, my = 150; rect(ctx, mx, my, 190, 190, '#0d1117dd', 8); ctx.strokeStyle = '#fff6'; ctx.lineWidth = 2; ctx.strokeRect(mx, my, 190, 190);
  for (let k = 0; k < 3; k++) { const rr = ((s * 0.8 + k / 3) % 1); ctx.strokeStyle = `rgba(255,50,50,${1 - rr})`; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(mx + 95, my + 95, 10 + rr * 60, 0, 7); ctx.stroke(); }
  ctx.fillStyle = '#ff3232'; ctx.beginPath(); ctx.arc(mx + 95, my + 95, 7, 0, 7); ctx.fill(); txt(ctx, (d.location || '').toUpperCase(), mx + 95, my + 182, { font: `16px ${F.mono}`, color: '#fff', align: 'center' });
  const slide = ease(seg(s, 0.2, 0.6)), by = 1210; rect(ctx, 0 - 400 * (1 - slide), by, 330, 52, '#C8102E'); txt(ctx, 'BREAKING NEWS', 24 - 400 * (1 - slide), by + 36, { font: `800 24px ${F.sans}`, color: '#fff' });
  rect(ctx, 0, by + 52, 930 * slide, 120, '#fff'); ctx.save(); ctx.beginPath(); ctx.rect(0, by + 52, 930, 120); ctx.clip();
  txt(ctx, typed((d.headline || '').toUpperCase(), s - 0.5, 34), 30, by + 104, { font: `800 38px ${F.sans}`, color: '#0D1117', maxW: 880, lh: 44 }); ctx.restore();
  rect(ctx, 0, by + 172, 930, 56, '#0a1630'); ctx.save(); ctx.beginPath(); ctx.rect(0, by + 172, 930, 56, '#0a1630'); ctx.clip();
  ctx.font = `26px ${F.sans}`; const tk = d.ticker || '', wdt = ctx.measureText(tk + '      ').width; txt(ctx, tk + '      ' + tk, 930 - ((s * 110) % (wdt + 930)), by + 210, { font: `26px ${F.sans}`, color: '#fff' }); ctx.restore();
  vignette(ctx, 0.35, 0, 0, W, 1500);
};

STYLES.timeline_rail = (ctx, s, len, d) => {        // #28 Timeline Rail
  rect(ctx, 0, 0, W, H, '#0E1F1B'); grain(ctx, 0, 0.05, 1);
  const nodes = d.nodes || [], gap = 330, p = ease(seg(s, 0.2, len - 0.6)), scroll = p * Math.max(0, (nodes.length - 1) * gap - 650);
  rect(ctx, 217, 0, 6, H, '#F3EDE0');
  nodes.forEach((n, i) => { const y = 380 + i * gap - scroll, appear = ease(seg(s, 0.3 + i * (len - 1) / nodes.length, 0.8 + i * (len - 1) / nodes.length)); if (y < 150 || y > 1450) return;
    ctx.globalAlpha = appear; ctx.fillStyle = '#E5A93C'; ctx.beginPath(); ctx.arc(220, y, 20, 0, 7); ctx.fill();
    rect(ctx, 270 + (1 - appear) * 60, y - 100, 640, 200, '#F7F3EA', 18);
    txt(ctx, n.time, 300 + (1 - appear) * 60, y - 36, { font: `700 44px ${F.serif}`, color: '#B07A12' });
    txt(ctx, n.headline, 300 + (1 - appear) * 60, y + 18, { font: `600 28px ${F.sans}`, color: '#141A18', maxW: 580, lh: 36 }); ctx.globalAlpha = 1; });
  const cur = nodes[Math.min(nodes.length - 1, Math.floor(clamp(p) * nodes.length - 0.001))]; rect(ctx, 590, 70, 340, 70, '#0a0f0e', 35);
  txt(ctx, cur ? cur.time.slice(0, 12) : '', 760, 118, { font: `36px ${F.mono}`, color: '#F3EDE0', align: 'center' });
  sourceLine(ctx, d, '#9db5ab', 1470);
};

STYLES.data_story = (ctx, s, len, d) => {           // #05 Data Story: chart that draws to scale, with SOURCE
  rect(ctx, 0, 0, W, H, '#0B0E14'); ctx.strokeStyle = '#ffffff10'; ctx.lineWidth = 1; for (let g = 60; g < W; g += 60) { ctx.beginPath(); ctx.moveTo(g, 0); ctx.lineTo(g, H); ctx.stroke(); }
  const acc = d.accent || '#FF5A5F', items = d.items || [], max = d.max || Math.max(...items.map(i => i.value)) * 1.1, p = ease(seg(s, 0.3, Math.min(len - 0.4, 2.6)));
  txt(ctx, d.headline, 60, 190, { font: `800 56px ${F.sans}`, color: '#F4F6F9', maxW: 850, lh: 66 });
  const x0 = 60, y0 = 1250, ch = 760, bw = Math.min(180, 780 / items.length - 30);
  ctx.strokeStyle = '#8D99AE'; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(930, y0); ctx.stroke();
  items.forEach((it, i) => { const x = x0 + 30 + i * (bw + 30), h = it.value / max * ch * p, hot = it.hot ?? i === items.length - 1;
    if (d.type === 'line') { const px = x0 + 40 + i * (800 / Math.max(1, items.length - 1)), py = y0 - it.value / max * ch * p; ctx.fillStyle = hot ? acc : '#F4F6F9'; ctx.beginPath(); ctx.arc(px, py, hot ? 14 : 8, 0, 7); ctx.fill();
      if (i) { const q = items[i - 1], qx = x0 + 40 + (i - 1) * (800 / Math.max(1, items.length - 1)), qy = y0 - q.value / max * ch * p; ctx.strokeStyle = acc; ctx.lineWidth = 5; ctx.beginPath(); ctx.moveTo(qx, qy); ctx.lineTo(px, py); ctx.stroke(); }
      txt(ctx, it.label, px, y0 + 40, { font: `20px ${F.mono}`, color: '#8D99AE', align: 'center' }); txt(ctx, Math.round(it.value * p).toLocaleString('en-US'), px, py - 24, { font: `26px ${F.mono}`, color: '#F4F6F9', align: 'center' }); }
    else { rect(ctx, x, y0 - h, bw, h, hot ? acc : '#3a4558'); txt(ctx, Math.round(it.value * p).toLocaleString('en-US') + (d.unit || ''), x + bw / 2, y0 - h - 18, { font: `700 34px ${F.mono}`, color: '#F4F6F9', align: 'center' });
      txt(ctx, it.label, x + bw / 2, y0 + 40, { font: `20px ${F.mono}`, color: '#8D99AE', align: 'center', maxW: bw + 20, lh: 22 }); } });
  sourceLine(ctx, d, '#8D99AE', 1440);
};

STYLES.isotype = (ctx, s, len, d) => {              // #29 Isotype: people grid, highlighted share
  const dark = d.dark !== false; rect(ctx, 0, 0, W, H, dark ? '#101216' : '#F5F2EB'); const total = d.total, hi = d.highlight, cols = d.cols || 10, rows = Math.ceil(total / cols);
  const cell = Math.min(80, 760 / cols), dy = d.dy || 0, gx = (W - cols * cell) / 2 + cell / 2, gy = 520 + dy, iconsIn = ease(seg(s, 0.2, 1.4)) * total, hl = seg(s, 1.6, 3.0) * hi, regroup = ease(seg(s, 3.2, 4.2));
  const shown = Math.min(hi, Math.floor(hl));
  txt(ctx, `${Math.round(hl)} / ${total}`, W / 2, 300 + dy, { font: `140px ${F.black}`, color: dark ? '#F4F6F9' : '#101216', align: 'center' });
  for (let i = 0; i < total; i++) {
    if (i >= iconsIn) continue; const r = Math.floor(i / cols), c = i % cols, lit = i < shown; let x = gx + c * cell, y = gy + r * cell * 1.15;
    if (lit && regroup) { const k = i % Math.max(1, Math.min(hi, cols)), rr = Math.floor(i / Math.max(1, Math.min(hi, cols))); x = lerp(x, gx + k * cell, regroup); y = lerp(y, gy + (rows + 1) * cell * 1.15 + rr * cell * 1.15, regroup); }
    ctx.fillStyle = lit ? '#E63946' : (dark ? '#4A5568' : '#B8B2A5'); const sc = cell * 0.36; ctx.beginPath(); ctx.arc(x, y - sc * 0.9, sc * 0.5, 0, 7); ctx.fill(); ctx.beginPath(); ctx.moveTo(x - sc * 0.8, y + sc * 1.2); ctx.lineTo(x - sc * 0.55, y - sc * 0.25); ctx.lineTo(x + sc * 0.55, y - sc * 0.25); ctx.lineTo(x + sc * 0.8, y + sc * 1.2); ctx.closePath(); ctx.fill();
  }
  if (d.caption) txt(ctx, d.caption, SAFE.x0, 1430, { font: `26px ${F.mono}`, color: dark ? '#cbd2dc' : '#333', maxW: 850, lh: 34, alpha: ease(seg(s, 3.4, 4)) });
  sourceLine(ctx, d, '#8D99AE', 1475);
};

STYLES.woodcut = (ctx, s, len, d) => {              // #61 Woodcut Tale: pre-photography scenes, 12fps parallax
  rect(ctx, 0, 0, W, H, '#EFE6D5'); const t = Math.floor(s * 12) / 12, r = rng(3);
  for (let i = 0; i < 3000; i++) { ctx.fillStyle = `rgba(80,60,30,${0.1 * r()})`; ctx.fillRect(r() * W, r() * H, 1 + r() * 2, 1); }
  const plate = (ox, col, fn) => { ctx.save(); ctx.translate(ox, 0); ctx.fillStyle = col; ctx.strokeStyle = col; fn(); ctx.restore(); };
  const draw = col => () => {                       // sun, hills, ship, carved hatching
    ctx.beginPath(); ctx.arc(780, 380, 130, 0, 7); ctx.fill(); ctx.fillStyle = '#EFE6D5'; for (let k = -4; k < 5; k++) { ctx.fillRect(650, 380 + k * 28, 260, 8); } ctx.fillStyle = col;
    ctx.beginPath(); ctx.moveTo(60, 900); for (let x = 60; x <= 1020; x += 40) ctx.lineTo(x, 900 - 120 * Math.abs(Math.sin(x * 0.006 + 1))); ctx.lineTo(1020, 1100); ctx.lineTo(60, 1100); ctx.closePath(); ctx.fill();
    ctx.lineWidth = 3; ctx.strokeStyle = '#EFE6D5'; for (let y = 930; y < 1090; y += 18) { ctx.beginPath(); ctx.moveTo(60, y); ctx.lineTo(1020, y + 6); ctx.stroke(); }
    const bob = Math.sin(t * 2.2) * 8; ctx.fillStyle = col; ctx.beginPath(); ctx.moveTo(260, 1160 + bob); ctx.lineTo(760, 1160 + bob); ctx.lineTo(690, 1240 + bob); ctx.lineTo(330, 1240 + bob); ctx.closePath(); ctx.fill();
    ctx.fillRect(500, 860 + bob, 10, 300); ctx.beginPath(); ctx.moveTo(515, 870 + bob); ctx.lineTo(700, 1100 + bob); ctx.lineTo(515, 1100 + bob); ctx.closePath(); ctx.fill();
  };
  plate(3 + Math.sin(t) * 2, '#B82924AA', draw('#B82924')); plate(Math.sin(t * 0.7) * -3, '#141210', draw('#141210'));
  ctx.strokeStyle = '#141210'; ctx.lineWidth = 6; ctx.strokeRect(100, 1250, 880, 200); txt(ctx, d.caption || '', 540, 1330, { font: `42px ${F.serif}`, color: '#141210', align: 'center', maxW: 800, lh: 52 });
};
