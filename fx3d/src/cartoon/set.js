// The Chait mela: sky, ground, stalls, bunting, ferris wheel, huts and trees. Everything is code-made.
import * as THREE from "three";
import { toon, part, sphere, stripeTexture } from "./toon.js";

function signTexture(text, bg, fg = "#fff6d8") {
  const c = document.createElement("canvas");
  c.width = 256; c.height = 96;
  const g = c.getContext("2d");
  g.fillStyle = bg; g.fillRect(0, 0, 256, 96);
  g.strokeStyle = "#ffd34d"; g.lineWidth = 8; g.strokeRect(6, 6, 244, 84);
  g.fillStyle = fg; g.font = "bold 52px Arial"; g.textAlign = "center"; g.textBaseline = "middle";
  g.fillText(text, 128, 50);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export function buildSky() {
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    uniforms: { top: { value: new THREE.Color(0x3a5aa8) }, mid: { value: new THREE.Color(0xf08a50) }, low: { value: new THREE.Color(0xffd68a) } },
    vertexShader: "varying vec3 v; void main(){ v = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }",
    fragmentShader: "uniform vec3 top; uniform vec3 mid; uniform vec3 low; varying vec3 v; void main(){ float h = clamp(v.y, 0.0, 1.0); vec3 c = mix(low, mid, smoothstep(0.0, 0.25, h)); c = mix(c, top, smoothstep(0.2, 0.8, h)); gl_FragColor = vec4(c, 1.0); }",
  });
  const sky = new THREE.Mesh(new THREE.SphereGeometry(150, 24, 16), mat);
  const sun = new THREE.Mesh(new THREE.CircleGeometry(9, 32), new THREE.MeshBasicMaterial({ color: 0xfff0b8, fog: false }));
  sun.position.set(-25, 18, -120);
  sun.lookAt(0, 0, 0);
  const halo = new THREE.Mesh(new THREE.CircleGeometry(20, 32), new THREE.MeshBasicMaterial({ color: 0xffb870, transparent: true, opacity: 0.35 }));
  halo.position.copy(sun.position).add(new THREE.Vector3(0, 0, -0.5));
  halo.lookAt(0, 0, 0);
  const group = new THREE.Group();
  group.add(sky, halo, sun);
  return { group, mat, sun, halo };
}

function stall(x, z, rot, name, awningA, awningB, signBg) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  g.rotation.y = rot;
  const wood = toon(0x8a5a30);
  const counter = part(new THREE.BoxGeometry(3.2, 1.1, 1.2), toon(0xb87a40), 0.02);
  counter.position.y = 0.55;
  g.add(counter);
  for (const sx of [-1.5, 1.5]) for (const sz of [-0.6, 0.6]) {
    const post = part(new THREE.CylinderGeometry(0.06, 0.06, 3, 8), wood, 0.01);
    post.position.set(sx, 1.5, sz);
    g.add(post);
  }
  const awning = part(new THREE.BoxGeometry(3.7, 0.12, 1.9), toon(0xffffff, { map: stripeTexture(awningA, awningB, 8, true) }), 0.02);
  awning.position.set(0, 3.0, 0.15);
  awning.rotation.x = 0.22;
  g.add(awning);
  const sign = part(new THREE.BoxGeometry(2.2, 0.8, 0.08), new THREE.MeshBasicMaterial({ map: signTexture(name, signBg) }), 0.01);
  sign.position.set(0, 3.45, 0.1);
  g.add(sign);
  return g;
}

function addStallGoods(stalls) {
  const [chaat, lassi, bangles, jalebi] = stalls;
  const pot = (x, c) => { const p = part(new THREE.CylinderGeometry(0.28, 0.2, 0.34, 14), toon(c), 0.012); p.position.set(x, 1.28, 0); return p; };
  chaat.add(pot(-0.8, 0xc0702a), pot(0, 0xd04030), pot(0.8, 0xe0a030));
  for (let i = 0; i < 4; i++) {
    const glass = part(new THREE.CylinderGeometry(0.15, 0.12, 0.42, 12), toon(0xf6f0dc), 0.01);
    glass.position.set(-0.9 + i * 0.6, 1.3, 0.1);
    lassi.add(glass);
    const foam = sphere(0.14, toon(0xffffff), 0.006, 1, 0.5, 1);
    foam.position.set(-0.9 + i * 0.6, 1.52, 0.1);
    lassi.add(foam);
  }
  for (let i = 0; i < 9; i++) {
    const ring = part(new THREE.TorusGeometry(0.25, 0.04, 8, 18), toon([0xd8262f, 0x2a8a5a, 0xf2b632, 0x3a5ad0][i % 4]), 0);
    ring.position.set(-1.2 + i * 0.3, 2.35, 0.55);
    bangles.add(ring);
  }
  for (let i = 0; i < 6; i++) {
    const j = part(new THREE.TorusGeometry(0.17, 0.07, 8, 14), toon(0xf08a18, { emissive: 0x3a1800 }), 0.008);
    j.rotation.x = -Math.PI / 2;
    j.position.set(-0.9 + i * 0.36, 1.18, 0.1);
    jalebi.add(j);
  }
}

function hut(x, z, s, wall) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const body = part(new THREE.BoxGeometry(5 * s, 2.6 * s, 4 * s), toon(wall), 0.03);
  body.position.y = 1.3 * s;
  const roof = part(new THREE.ConeGeometry(4.2 * s, 2 * s, 4), toon(0x6a4a24), 0.03);
  roof.position.y = 3.6 * s;
  roof.rotation.y = Math.PI / 4;
  const door = part(new THREE.BoxGeometry(1 * s, 1.6 * s, 0.1), toon(0x3a2418), 0);
  door.position.set(0, 0.8 * s, 2.02 * s);
  g.add(body, roof, door);
  return g;
}

function tree(x, z, s) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  const trunk = part(new THREE.CylinderGeometry(0.25 * s, 0.35 * s, 3.2 * s, 8), toon(0x6a4528), 0.02);
  trunk.position.y = 1.6 * s;
  g.add(trunk);
  for (let i = 0; i < 3; i++) {
    const blob = sphere((1.5 - i * 0.2) * s, toon([0x3c7a3a, 0x4a8a3a, 0x347034][i]), 0.03);
    blob.position.set((i - 1) * 0.9 * s, (3.6 + i * 0.4) * s, (i % 2 ? 0.4 : -0.4) * s);
    g.add(blob);
  }
  return g;
}

export function buildFerris() {
  const g = new THREE.Group();
  g.position.set(0, 0, -34);
  const radius = 9.5;
  const hub = new THREE.Group();
  hub.position.y = radius + 1.2;
  g.add(hub);
  const metal = toon(0xe8e0d0);
  for (const z of [-0.5, 0.5]) {
    const rim = part(new THREE.TorusGeometry(radius, 0.18, 8, 48), metal, 0.03);
    rim.position.z = z;
    hub.add(rim);
  }
  const bulbs = [];
  for (let i = 0; i < 16; i++) {
    const a = (i / 16) * Math.PI * 2;
    const spoke = part(new THREE.BoxGeometry(0.14, radius * 2, 0.14), metal, 0.02);
    spoke.rotation.z = a;
    hub.add(spoke);
    const bulb = sphere(0.28, new THREE.MeshBasicMaterial({ color: 0xffd060 }), 0);
    bulb.position.set(Math.cos(a) * radius, Math.sin(a) * radius, 0.7);
    hub.add(bulb);
    bulbs.push(bulb);
  }
  const gondolas = [];
  for (let i = 0; i < 10; i++) {
    const a = (i / 10) * Math.PI * 2;
    const holder = new THREE.Group();
    holder.position.set(Math.cos(a) * radius, Math.sin(a) * radius, 0);
    const cab = part(new THREE.BoxGeometry(1.5, 1.2, 1.4), toon([0xd8262f, 0x2a8a5a, 0xf2b632, 0x3a5ad0, 0xd04a8a][i % 5]), 0.03);
    cab.position.y = -0.9;
    const roof = part(new THREE.ConeGeometry(1.1, 0.6, 4), toon(0xffffff), 0.02);
    roof.position.y = -0.1;
    roof.rotation.y = Math.PI / 4;
    holder.add(cab, roof);
    hub.add(holder);
    gondolas.push(holder);
  }
  for (const s of [-1, 1]) {
    const leg = part(new THREE.BoxGeometry(0.4, radius + 2.4, 0.4), toon(0x9a3a2a), 0.03);
    leg.position.set(s * 3.2, (radius + 2.4) / 2 - 0.4, 0);
    leg.rotation.z = -s * 0.28;
    g.add(leg);
  }
  return { group: g, hub, gondolas, bulbs };
}

export function buildMela() {
  const g = new THREE.Group();
  const ground = new THREE.Mesh(new THREE.CircleGeometry(90, 48), toon(0xcf9a58));
  ground.rotation.x = -Math.PI / 2;
  g.add(ground);
  const path = new THREE.Mesh(new THREE.PlaneGeometry(26, 60), toon(0xe2b676));
  path.rotation.x = -Math.PI / 2;
  path.position.set(0, 0.01, -4);
  g.add(path);
  const stalls = [
    stall(-11, -9, 0.35, "CHAAT", "#d8262f", "#ffe9b8", "#a8261f"),
    stall(-4.5, -12, 0.1, "LASSI", "#2a62c8", "#ffffff", "#1f4a9a"),
    stall(4.5, -12, -0.1, "CHURI", "#d04a8a", "#ffe0f0", "#a8307a"),
    stall(11, -9, -0.35, "JALEBI", "#f08a18", "#fff0c8", "#c06a10"),
  ];
  stalls.forEach((s) => g.add(s));
  addStallGoods(stalls);
  for (const [x, z, s, c] of [[-26, -26, 1.3, 0xd8b890], [24, -28, 1.5, 0xe0a870], [-38, -14, 1.2, 0xc89868], [40, -12, 1.3, 0xd8b078], [-16, -40, 1.6, 0xd0a070], [18, -44, 1.5, 0xdcb482]]) g.add(hut(x, z, s, c));
  for (const [x, z, s] of [[-20, -18, 1.1], [19, -19, 1.2], [-32, -30, 1.4], [33, -32, 1.3], [-9, -24, 1], [9, -25, 1]]) g.add(tree(x, z, s));
  // bunting: flags and string lights along four poles
  const bunting = new THREE.Group();
  const flagCols = [0xd8262f, 0xf2b632, 0x2a8a5a, 0x3a5ad0, 0xd04a8a];
  const lights = [];
  const poleX = [-15, -5, 5, 15];
  for (const x of poleX) {
    const pole = part(new THREE.CylinderGeometry(0.1, 0.12, 6.4, 8), toon(0x6a4528), 0.015);
    pole.position.set(x, 3.2, -5.5);
    bunting.add(pole);
  }
  for (let k = 0; k < poleX.length - 1; k++) {
    for (let i = 0; i < 12; i++) {
      const u = (i + 0.5) / 12;
      const x = poleX[k] + (poleX[k + 1] - poleX[k]) * u;
      const y = 6.2 - Math.sin(u * Math.PI) * 0.9;
      const flag = part(new THREE.ConeGeometry(0.28, 0.6, 3), toon(flagCols[(i + k) % 5], { side: THREE.DoubleSide }), 0);
      flag.rotation.z = Math.PI;
      flag.position.set(x, y - 0.35, -5.5);
      bunting.add(flag);
      const bulb = sphere(0.1, new THREE.MeshBasicMaterial({ color: 0xffe08a }), 0);
      bulb.position.set(x + 0.2, y - 0.1, -5.45);
      bunting.add(bulb);
      lights.push(bulb);
    }
  }
  g.add(bunting);
  return { group: g, stalls, lights };
}

/** Floating dust / confetti / sparkle points; positions are rewritten each frame by the caller. */
export function buildSparkles(count) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(count * 3), 3));
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.28, color: 0xffe9a0, transparent: true, opacity: 0.9, depthWrite: false }));
  pts.frustumCulled = false;
  return pts;
}
