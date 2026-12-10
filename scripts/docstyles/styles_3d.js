// Styles 14-18 (Three.js): globe_arcs, low_poly_atlas, exploded_view, iso_cutaway, deep_layers.
// Scenes are built once per (style, data) and then posed purely from time s, so seekTo stays deterministic.
const STYLES_3D = new Set(['globe_arcs', 'low_poly_atlas', 'exploded_view', 'iso_cutaway', 'deep_layers']);
window.DS3D = {
  cache: {},
  async init(spec) {
    if (this.T || !spec.beats.some(b => STYLES_3D.has(b.style))) return;
    this.T = await import(spec.three_url);
    this.canvas = document.createElement('canvas'); this.canvas.width = W; this.canvas.height = H;
    this.r = new this.T.WebGLRenderer({ canvas: this.canvas, antialias: true, preserveDrawingBuffer: true });
    this.r.setPixelRatio(1); this.r.setSize(W, H, false);
  },
  get(style, d, build) { const k = style + hashStr(JSON.stringify(d)); return this.cache[k] || (this.cache[k] = build(this.T)); },
  draw(ctx, o) { this.r.render(o.scene, o.cam); ctx.drawImage(this.canvas, 0, 0); },
  proj(o, v) { const p = v.clone().project(o.cam); return [(p.x * 0.5 + 0.5) * W, (1 - (p.y * 0.5 + 0.5)) * H, p.z]; },
};
const ll2v = (T, lat, lon, r = 1) => { const a = lat * Math.PI / 180, b = lon * Math.PI / 180; return new T.Vector3(r * Math.cos(a) * Math.sin(b), r * Math.sin(a), r * Math.cos(a) * Math.cos(b)); };
function tag(ctx, x, y, text, color = '#fff', size = 22) {
  ctx.font = `${size}px ${F.mono}`; const w = ctx.measureText(text).width + 28;
  rect(ctx, x - 6, y - size - 8, w, size + 20, 'rgba(15,20,30,.72)', 8); txt(ctx, text, x + 8, y, { font: ctx.font, color });
}

STYLES.globe_arcs = (ctx, s, len, d) => {          // #17
  const D = DS3D, T = D.T, o = D.get('globe', d, T => {
    const scene = new T.Scene(); scene.background = new T.Color('#04070F'); const cam = new T.PerspectiveCamera(32, W / H, 0.1, 100); cam.position.set(0, 0, 6.4);
    const g = new T.Group(); scene.add(g); g.add(new T.Mesh(new T.SphereGeometry(1, 48, 48), new T.MeshBasicMaterial({ color: '#091326' })));
    const pos = [], N = 7000, ga = Math.PI * (3 - Math.sqrt(5)); const land = d.land;   // optional [[lat,lon],...] points; else the whole sphere is dotted
    if (land) land.forEach(([la, lo]) => pos.push(...ll2v(T, la, lo, 1.003).toArray()));
    else for (let i = 0; i < N; i++) { const y = 1 - 2 * (i + 0.5) / N, r = Math.sqrt(1 - y * y), th = ga * i; pos.push(Math.cos(th) * r * 1.003, y * 1.003, Math.sin(th) * r * 1.003); }
    const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.add(new T.Points(geo, new T.PointsMaterial({ color: '#2CE6FF', size: 0.011, sizeAttenuation: true })));
    g.add(new T.Mesh(new T.SphereGeometry(1.09, 48, 48), new T.MeshBasicMaterial({ color: '#2a78ff', transparent: true, opacity: 0.1, side: T.BackSide })));
    const sp = [], rr = rng(4); for (let i = 0; i < 900; i++) { const v = new T.Vector3(rr() - .5, rr() - .5, rr() - .5).normalize().multiplyScalar(40 + rr() * 20); sp.push(v.x, v.y, v.z); }
    const sg = new T.BufferGeometry(); sg.setAttribute('position', new T.Float32BufferAttribute(sp, 3)); scene.add(new T.Points(sg, new T.PointsMaterial({ color: '#8fb4ff', size: 0.12 })));
    const cities = d.cities || [], arcs = (d.arcs || []).map(([i, j]) => {
      const a = ll2v(T, cities[i].lat, cities[i].lon), b = ll2v(T, cities[j].lat, cities[j].lon), m = a.clone().add(b).multiplyScalar(0.5), h = 1 + a.distanceTo(b) * 0.55;
      const curve = new T.QuadraticBezierCurve3(a, m.clone().normalize().multiplyScalar(h * 1.15), b); const tube = new T.Mesh(new T.TubeGeometry(curve, 64, 0.006, 6, false), new T.MeshBasicMaterial({ color: '#FFA62B' }));
      g.add(tube); const head = new T.Mesh(new T.SphereGeometry(0.02), new T.MeshBasicMaterial({ color: '#FFD28A' })); g.add(head); return { curve, tube, head, mid: [(cities[i].lat + cities[j].lat) / 2, (cities[i].lon + cities[j].lon) / 2] };
    });
    cities.forEach(c => { const p = ll2v(T, c.lat, c.lon); const pin = new T.Mesh(new T.CylinderGeometry(0.004, 0.004, 0.12), new T.MeshBasicMaterial({ color: '#2CE6FF' })); pin.position.copy(p.clone().multiplyScalar(1.06)); pin.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), p.clone().normalize()); g.add(pin); });
    return { scene, cam, g, arcs, cities };
  });
  const n = Math.max(1, o.arcs.length), k = Math.min(n - 1, Math.floor(s / len * n)), prev = o.arcs[Math.max(0, k - 1)].mid, cur = o.arcs[k].mid, q = ease(seg(s / len * n - k, 0, 0.5));
  const lat = lerp(prev[0], cur[0], q), lon = lerp(prev[1], cur[1], q); o.g.rotation.order = 'XYZ'; o.g.rotation.y = -lon * Math.PI / 180; o.g.rotation.x = lat * Math.PI / 180; o.cam.position.z = 6.4 - 1.0 * ease(s / len);
  o.arcs.forEach((a, i) => { const p = clamp(s / len * n - i); a.tube.geometry.setDrawRange(0, Math.floor(p * 64) * 36); a.head.position.copy(a.curve.getPoint(p)); a.head.visible = p > 0 && p < 1; });
  o.g.updateMatrixWorld(); D.draw(ctx, o);
  o.cities.forEach(c => { const wp = ll2v(T, c.lat, c.lon, 1.1).applyMatrix4(o.g.matrixWorld); if (wp.z < 0.55) return; const [x, y] = D.proj(o, wp); tag(ctx, Math.min(x + 14, 760), y, c.name); });
  if (d.stat) tag(ctx, 60, 1400, d.stat, '#FFD28A', 28); sourceLine(ctx, d, '#8D99AE', 1470);
};

STYLES.low_poly_atlas = (ctx, s, len, d) => {       // #12
  const D = DS3D, o = D.get('atlas', d, T => {
    const scene = new T.Scene(); scene.background = new T.Color('#1b2437'); scene.fog = new T.Fog('#1b2437', 9, 22);
    const cam = new T.PerspectiveCamera(40, W / H, 0.1, 60), n = 60, geo = new T.PlaneGeometry(14, 14, n, n); geo.rotateX(-Math.PI / 2); const rr = rng(d.seed || 7), ph = [rr() * 6, rr() * 6, rr() * 6], p = geo.attributes.position, col = [];
    const hgt = (x, z) => Math.max(-0.2, 1.6 * Math.sin(x * .45 + ph[0]) * Math.cos(z * .4 + ph[1]) + 0.8 * Math.sin(x * 1.1 + z * .8 + ph[2]) + 0.15 * Math.sin((x - z) * 2.6) - 0.3);
    for (let i = 0; i < p.count; i++) { const y = hgt(p.getX(i), p.getZ(i)); p.setY(i, y); const c = new T.Color(y < 0 ? '#2b4f86' : y < 0.5 ? '#d8c58a' : y < 1.4 ? '#4f7a4a' : y < 2.1 ? '#7d7466' : '#f2f4f8'); col.push(c.r, c.g, c.b); }
    geo.setAttribute('color', new T.Float32BufferAttribute(col, 3)); geo.computeVertexNormals(); scene.add(new T.Mesh(geo, new T.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 1 })));
    const sun = new T.DirectionalLight('#ffb36b', 2.4); sun.position.set(-6, 4, 5); scene.add(sun, new T.AmbientLight('#6f86c9', 0.9));
    const pts = (d.path || [[-.6, .5], [0, 0], [.6, -.5]]).map(([x, z]) => new T.Vector3(x * 6, Math.max(0, hgt(x * 6, z * 6)) + 0.35, z * 6)), curve = new T.CatmullRomCurve3(pts);
    const tube = new T.Mesh(new T.TubeGeometry(curve, 80, 0.07, 6, false), new T.MeshBasicMaterial({ color: '#ff5a3c' })); scene.add(tube);
    const lm = (d.labels || []).map(l => ({ ...l, v: new T.Vector3(l.x * 6, Math.max(0, hgt(l.x * 6, l.z * 6)) + 0.2, l.z * 6) }));
    return { scene, cam, curve, tube, lm };
  });
  const p = ease(seg(s, 0.3, len - 0.6)); o.tube.geometry.setDrawRange(0, Math.floor(p * 80) * 36);
  const tgt = o.curve.getPoint(Math.max(0.02, p)); o.cam.position.set(tgt.x * 0.4 - 3 + 3 * (s / len), 8.5 - 1.5 * p, tgt.z * 0.4 + 13 - 2 * p); o.cam.lookAt(tgt.x * 0.5, 0.5, tgt.z * 0.5);
  D.draw(ctx, o); o.lm.forEach(l => { const [x, y, z] = D.proj(o, l.v); ctx.strokeStyle = '#fff9'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x, y - 80); ctx.stroke(); tag(ctx, x - 10, y - 90, l.name); });
  if (d.caption) txt(ctx, d.caption, SAFE.x0, 1460, { font: `28px ${F.mono}`, color: '#fff', maxW: 850, lh: 34, shadow: '#000' }); sourceLine(ctx, d, '#cbd2dc', 1480);
};

STYLES.exploded_view = (ctx, s, len, d) => {        // #11
  const D = DS3D, o = D.get('explode', d, T => {
    const scene = new T.Scene(); scene.background = new T.Color('#1C1F26'); const cam = new T.PerspectiveCamera(32, W / H, 0.1, 60); cam.position.set(7, 4.5, 9); cam.lookAt(0, 0.2, 0);
    scene.add(new T.AmbientLight('#aab4c8', 0.8)); const k = new T.DirectionalLight('#fff', 2.2); k.position.set(5, 8, 6); scene.add(k); const f = new T.Mesh(new T.CircleGeometry(12, 48), new T.MeshStandardMaterial({ color: '#252a33' })); f.rotation.x = -Math.PI / 2; f.position.y = -2.6; scene.add(f);
    const parts = (d.parts || ['PART A', 'PART B', 'PART C']).map((name, i, a) => { const faulty = i === (d.faulty ?? 1), m = new T.Mesh(i % 2 ? new T.CylinderGeometry(0.9, 0.9, 0.5, 32) : new T.CylinderGeometry(1.2, 1.2, 0.35, 6), new T.MeshStandardMaterial({ color: faulty ? '#FF4D4D' : '#9aa6b8', emissive: faulty ? '#a01010' : '#000', metalness: 0.5, roughness: 0.4 })); scene.add(m); return { name, m, i, faulty, n: a.length }; });
    return { scene, cam, parts };
  });
  const sep = ease(seg(s, 0.8, 2.6)); o.parts.forEach(p => { p.m.position.y = (p.i - (p.n - 1) / 2) * (0.5 + 1.5 * sep) * 1.0; p.m.rotation.y = s * 0.25 + p.i * 0.4; });
  D.draw(ctx, o); o.parts.forEach(p => { if (sep < 0.5) return; const [x, y] = D.proj(o, p.m.position), lx = 640; ctx.strokeStyle = '#fffb'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(lx, y); ctx.stroke(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x, y, 5, 0, 7); ctx.fill();
    tag(ctx, lx + 8, y + 8, `${String(p.i + 1).padStart(2, '0')} // ${p.name}`, p.faulty ? '#FF8080' : '#fff'); });
  if (d.object) txt(ctx, d.object, SAFE.x0, 190, { font: `800 52px ${F.sans}`, color: '#fff' }); sourceLine(ctx, d, '#8D99AE', 1470);
};

STYLES.iso_cutaway = (ctx, s, len, d) => {          // #16
  const D = DS3D, o = D.get('iso', d, T => {
    const scene = new T.Scene(), cam = new T.OrthographicCamera(-6.2, 6.2, 11, -11, 0.1, 80); cam.position.set(10, 10, 10); cam.lookAt(0, 0, 0); scene.background = new T.Color('#0B132B');
    const amb = new T.AmbientLight('#8fa0c8', 0.7), sun = new T.DirectionalLight('#fff', 1.6); sun.position.set(6, 10, 4); scene.add(amb, sun);
    const rooms = (d.rooms || [{ name: 'ROOM A' }, { name: 'ROOM B' }, { name: 'ROOM C' }]).map((r, i, a) => { const y = (a.length - 1 - i) * 2.2 - (a.length - 1) * 1.1;
      const floor = new T.Mesh(new T.BoxGeometry(5, 0.2, 4), new T.MeshStandardMaterial({ color: '#c9ced8' })); floor.position.y = y; scene.add(floor);
      const wall = new T.Mesh(new T.BoxGeometry(5, 2, 0.15), new T.MeshStandardMaterial({ color: '#4b556c' })); wall.position.set(0, y + 1.1, -2); scene.add(wall);
      const side = new T.Mesh(new T.BoxGeometry(0.15, 2, 4), new T.MeshStandardMaterial({ color: '#3d465b' })); side.position.set(-2.5, y + 1.1, 0); scene.add(side);
      const lamp = new T.PointLight('#ffcf8a', 0, 6); lamp.position.set(0, y + 1.6, 0); scene.add(lamp);
      const fig = new T.Mesh(new T.CapsuleGeometry(0.16, 0.5, 4, 8), new T.MeshStandardMaterial({ color: '#e8a848' })); fig.position.set(-0.8 + (i % 2) * 1.6, y + 0.6, 0.4); scene.add(fig);
      return { ...r, y, lamp, fig }; });
    return { scene, cam, rooms };
  });
  const p = s / len, night = new DS3D.T.Color('#0B132B'), dawn = new DS3D.T.Color('#F4A261'); o.scene.background.copy(night).lerp(dawn, p);
  const act = Math.min(o.rooms.length - 1, Math.floor(p * o.rooms.length)); o.rooms.forEach((r, i) => { r.lamp.intensity = i === act ? 18 : 3; r.fig.scale.setScalar(i === act ? 1.25 : 1); });
  const ry = o.rooms[act].y; o.cam.position.set(10, 10 + ry * 0.5, 10); o.cam.lookAt(0, ry * 0.5, 0); o.cam.zoom = 1 + 0.35 * ease(seg(p * o.rooms.length - act, 0, 0.5)); o.cam.updateProjectionMatrix();
  D.draw(ctx, o); o.rooms.forEach((r, i) => { const [x, y] = D.proj(o, new DS3D.T.Vector3(0, r.y + 2, 0)); tag(ctx, Math.min(x - 60, 700), y, (i === act && r.event ? r.name + ': ' + r.event : r.name), i === act ? '#FFD28A' : '#fff', 20); });
  if (d.clock) { const [a, b] = d.clock; rect(ctx, 700, 80, 230, 64, '#0a0f1c', 32); txt(ctx, p < 0.5 ? a : b, 815, 124, { font: `34px ${F.mono}`, color: '#fff', align: 'center' }); }
};

STYLES.deep_layers = (ctx, s, len, d) => {          // #19
  const D = DS3D, o = D.get('deep', d, T => {
    const scene = new T.Scene(); scene.background = new T.Color('#10131a'); const cam = new T.PerspectiveCamera(38, W / H, 0.1, 100); scene.add(new T.AmbientLight('#b8c0d0', 0.9)); const sun = new T.DirectionalLight('#fff', 1.6); sun.position.set(6, 8, 10); scene.add(sun);
    const layers = d.layers || [{ name: 'TOPSOIL', depth: 5 }, { name: 'CLAY', depth: 20 }, { name: 'LIMESTONE', depth: 45 }, { name: 'BEDROCK', depth: 80 }], cols = ['#6b4a2b', '#8a5f3a', '#b9ae94', '#59595f', '#c0502a'], maxD = d.target || layers[layers.length - 1].depth; let y = 0;
    const blocks = layers.map((l, i) => { const h = (l.depth - (layers[i - 1]?.depth || 0)) / maxD * 14; const m = new T.Mesh(new T.BoxGeometry(5, h, 4), new T.MeshStandardMaterial({ color: cols[i % cols.length] })); m.position.set(0, -y - h / 2, 0); scene.add(m); const out = { ...l, y0: -y, y1: -y - h }; y += h; return out; });
    const tree = new T.Mesh(new T.ConeGeometry(0.5, 1.4, 6), new T.MeshStandardMaterial({ color: '#2f6b3a' })); tree.position.set(-1.2, 0.7, 0.5); scene.add(tree);
    const line = new T.Mesh(new T.CylinderGeometry(0.05, 0.05, 40, 8), new T.MeshBasicMaterial({ color: '#ffffff' })); scene.add(line); return { scene, cam, blocks, line, maxD, total: y };
  });
  const p = ease(seg(s, 0.4, len - 0.4)), yy = -p * o.total; o.line.position.set(0.9, yy + 20, 2.05); o.cam.position.set(9, yy + 3.5, 17); o.cam.lookAt(0, yy - 0.5, 0);
  D.draw(ctx, o); txt(ctx, `-${Math.round(p * o.maxD)} ${(d.unit || 'METERS')}`, 60, 200, { font: `800 64px ${F.mono}`, color: '#fff', shadow: '#000' });
  o.blocks.forEach(b => { const [x, y] = D.proj(o, new DS3D.T.Vector3(2.6, (b.y0 + b.y1) / 2, 2)); if (y > 120 && y < 1500) tag(ctx, Math.min(x + 20, 740), y, b.name, '#fff', 20); });
  sourceLine(ctx, d, '#8D99AE', 1470);
};
