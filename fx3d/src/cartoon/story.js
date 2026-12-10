// The story of Jhumka Ke Chakkar as a function of song time: who stands where, who dances, where the earring is.
import * as THREE from "three";
import { buildBabua, buildGori, buildVillager, makeJhumka } from "./chars.js";
import { toon, part, sphere } from "./toon.js";
import * as A from "./anim.js";

const { lerp, smooth } = A;
const PI = Math.PI;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const seg = (t, a, b) => smooth((t - a) / (b - a));
export const inRange = (t, a, b) => t >= a && t < b;

/** Piecewise-smooth path through [t, x, z] keys. Returns {x, z, vx, vz}. */
export function path(t, keys) {
  if (t <= keys[0][0]) return { x: keys[0][1], z: keys[0][2], vx: 0, vz: 0 };
  for (let i = 1; i < keys.length; i++) {
    if (t <= keys[i][0]) {
      const [t0, x0, z0] = keys[i - 1], [t1, x1, z1] = keys[i];
      const u = (t - t0) / (t1 - t0);
      return { x: lerp(x0, x1, u), z: lerp(z0, z1, u), vx: (x1 - x0) / (t1 - t0), vz: (z1 - z0) / (t1 - t0) };
    }
  }
  const k = keys[keys.length - 1];
  return { x: k[1], z: k[2], vx: 0, vz: 0 };
}

const BABUA_PATH = [[0, -9, 2], [23.4, -9, 2], [28, -0.6, 1.8], [30.6, -0.6, 1.8], [34.5, -0.6, 1.8], [37.9, -3.2, 3.2], [41.3, -3.2, 3.2], [49, -1.8, 2.6], [52.5, -1, 2.4],
  [75.1, -1, 2.4], [84, -1.2, 2.4], [96.6, 0, 1.6], [98.0, 7, -0.5], [101.2, 5.5, 0.5], [109, 5.5, 0.5], [111.6, -1, 2.4], [150, -1, 2.4]];
const GORI_PATH = [[0, 17, 1.5], [6, 17, 1.5], [20.1, 0.4, 1.5], [28, -3.4, 1.7], [36, -5.8, 2.4], [41.3, -5.8, 2.4], [52.5, 2.2, 2.4], [79.8, 2.2, 2.4], [91.6, 3, 2.4],
  [94.0, -0.2, 1.1], [94.7, 0.4, 1.4], [98.3, 14, -2], [109, 14, -2], [111.6, 2.4, 2.4], [150, 2.4, 2.4]];
const SPOTS = [[-8, -2.5], [8.5, -2], [-6.8, 0.8], [7.2, 0.6], [-4.6, -2.2], [5.4, -3.6], [-9.6, 0], [10, 0.4], [-3, -4.4], [3.6, -4.6]];
const KIND = [["v", 0], ["v", 1], ["v", 2], ["v", 3], ["dhol", 4], ["v", 5], ["v", 6], ["v", 7], ["v", 8], ["v", 9]];

function lowDetail(rig) {
  const kill = [];
  rig.root.traverse((o) => { if (o.material && o.material.isShaderMaterial) kill.push(o); });
  kill.forEach((o) => o.parent.remove(o));
}

export function buildCast(scene) {
  const babua = buildBabua(), gori = buildGori();
  scene.add(babua.root, gori.root);
  const village = KIND.map(([role, i]) => {
    const rig = buildVillager(i, role === "dhol" ? "dhol" : "dancer");
    scene.add(rig.root);
    return rig;
  });
  const crowd = [];
  for (let i = 0; i < 8; i++) {
    const rig = buildVillager(10 + i);
    lowDetail(rig);
    const a = (i / 8) * PI * 1.4 + 0.3;
    rig.root.position.set(Math.cos(a) * 15 * (i % 2 ? 1 : -1), 0, -7 + Math.sin(a) * 2.5);
    rig.root.scale.setScalar(0.92 + (i % 3) * 0.05);
    scene.add(rig.root);
    crowd.push(rig);
  }
  return { babua, gori, village, crowd };
}

export function buildProps(scene, cast) {
  const gold = toon(0xf5c542, { emissive: 0x4a3000 });
  const jhumka = makeJhumka(1);
  jhumka.scale.setScalar(2.1);
  scene.add(jhumka);
  const star = new THREE.Group();
  for (let i = 0; i < 8; i++) {
    const ray = part(new THREE.ConeGeometry(0.06, 0.5, 4), new THREE.MeshBasicMaterial({ color: 0xfff2a0 }), 0);
    ray.position.y = 0.3;
    const holder = new THREE.Group();
    holder.rotation.z = (i / 8) * PI * 2;
    holder.add(ray);
    star.add(holder);
  }
  scene.add(star);
  const chappal = new THREE.Group();
  const sole = part(new THREE.BoxGeometry(0.22, 0.05, 0.5), toon(0x6b3d1d), 0.01);
  const strap = part(new THREE.TorusGeometry(0.1, 0.02, 6, 10, PI), toon(0x3a2418), 0);
  strap.position.set(0, 0.04, 0.04);
  chappal.add(sole, strap);
  scene.add(chappal);
  const heartShape = new THREE.Shape();
  heartShape.moveTo(0, -0.3).bezierCurveTo(-0.5, 0.05, -0.3, 0.45, 0, 0.2).bezierCurveTo(0.3, 0.45, 0.5, 0.05, 0, -0.3);
  const hearts = [];
  for (let i = 0; i < 8; i++) {
    const h = new THREE.Mesh(new THREE.ShapeGeometry(heartShape), new THREE.MeshBasicMaterial({ color: i % 2 ? 0xff4a7a : 0xff2a4a, side: THREE.DoubleSide }));
    scene.add(h);
    hearts.push(h);
  }
  const bills = [];
  for (let i = 0; i < 10; i++) {
    const b = part(new THREE.BoxGeometry(0.5, 0.01, 0.26), toon([0x6ac07a, 0x8ad08a, 0xf0e090][i % 3]), 0.004);
    scene.add(b);
    bills.push(b);
  }
  const coins = [];
  for (let i = 0; i < 8; i++) {
    const c = part(new THREE.CylinderGeometry(0.09, 0.09, 0.02, 12), gold, 0);
    scene.add(c);
    coins.push(c);
  }
  const sweat = [];
  for (let i = 0; i < 4; i++) {
    const d = sphere(0.05, new THREE.MeshBasicMaterial({ color: 0x7ad0ff }), 0, 1, 1.4, 1);
    scene.add(d);
    sweat.push(d);
  }
  const plate = part(new THREE.CylinderGeometry(0.28, 0.2, 0.05, 14), toon(0xf4f0e0), 0.01);
  for (let i = 0; i < 5; i++) {
    const bit = sphere(0.07, toon([0xe0a020, 0xd04030, 0x60a040][i % 3]), 0);
    bit.position.set(Math.cos(i * 1.3) * 0.12, 0.06, Math.sin(i * 1.3) * 0.12);
    plate.add(bit);
  }
  const glass = part(new THREE.CylinderGeometry(0.11, 0.08, 0.32, 12), toon(0xfff6dc), 0.01);
  scene.add(plate, glass);
  const pockets = [-1, 1].map((s) => {
    const lining = part(new THREE.CapsuleGeometry(0.06, 0.18, 4, 8), toon(0xf4f4f4), 0.006);
    lining.position.set(s * 0.26, -0.05, 0.1);
    lining.rotation.z = s * 0.4;
    cast.babua.hips.add(lining);
    lining.visible = false;
    return lining;
  });
  return { jhumka, star, chappal, hearts, bills, coins, sweat, plate, glass, pockets };
}

const hide = (...objs) => objs.flat().forEach((o) => { o.visible = false; });

/** Put every character, prop and expression where song time t says. Returns focus points for the camera. */
export function update(t, ctx) {
  const { cast, props, bt, env, bpm } = ctx;
  const { babua, gori, village, crowd } = cast;
  const chorus1 = inRange(t, 52.5, 79.8), chorus2 = inRange(t, 111.6, 152.7);
  const circle = Math.max(seg(t, 52.5, 55) * (1 - seg(t, 79.8, 82)), seg(t, 105, 109) * (1 - 0 * seg(t, 150, 152)));
  const singing = inRange(t, 12.7, 75.1) || inRange(t, 79.8, 148.8);
  const mouth = clamp((env[Math.min(env.length - 1, Math.floor(t * 30))] || 0) * 1.5);

  for (const c of [babua, gori, ...village, ...crowd]) A.reset(c);

  // ---------------- Babua
  const bp = path(t, BABUA_PATH);
  babua.root.position.set(bp.x, 0, bp.z);
  const babuaMoving = Math.hypot(bp.vx, bp.vz) > 0.25;
  let bface = 0;
  if (t < 23.4) { A.idle(babua, bt); A.arm(babua, "L", 0.3, 0.6, 1.6); bface = -2.4; }
  else if (t < 28) { A.walk(babua, bt * PI * 1.1, 1.2); bface = Math.atan2(bp.vx, bp.vz); A.arm(babua, "L", 0.5, 0.2, 1.2); }
  else if (t < 31.8) {
    const bend = seg(t, 28, 29) * (1 - seg(t, 29.7, 30.4));
    babua.torso.rotation.x = 0.9 * bend;
    babua.hips.rotation.x = 0.35 * bend;
    A.arm(babua, "R", 0.2, 0.9 * bend + 0.1, 0.6);
    const toPocket = seg(t, 30.4, 31.2);
    if (toPocket > 0) A.arm(babua, "R", lerp(0.2, 0.55, toPocket), lerp(0.2, 0.6, toPocket), lerp(0.6, 2.0, toPocket));
    A.face(babua, { open: 0, smile: 1, brow: 0.5 });
    bface = 0;
  } else if (t < 34.5) { A.idle(babua, bt); A.arm(babua, "R", 0.6, 0.6, 2.4); babua.head.rotation.z = 0.2; A.face(babua, { smile: 1, brow: 1 }); }
  else if (t < 37.9) { A.strut(babua, (t - 34.5) * 6.5); bface = Math.atan2(bp.vx, bp.vz) * 0.4; }
  else if (t < 41.3) { A.idle(babua, bt); A.face(babua, { smile: 1, brow: 1 }); babua.torso.rotation.x = -0.1; A.arm(babua, "R", 0.5, 0.2, 1.6); bface = 0.5; }
  else if (t < 52.5) { A.thumka(babua, bt, 0.7); A.face(babua, { smile: 1, brow: 1, blink: t % 1.6 < 0.25 ? 1 : 0 }); }
  else if (t < 60.1) A.bhangra(babua, bt, 1.1);
  else if (t < 62.9) { A.thumka(babua, bt, 0.9); }
  else if (t < 66.8) { A.idle(babua, bt); A.arm(babua, "L", 0.7, 0.4, 1.0); A.arm(babua, "R", 0.7, 0.4, 1.0); A.face(babua, { open: 0.6, smile: 0, brow: 1 }); babua.head.rotation.z = 0.15 * Math.sin(t * 12); }
  else if (t < 79.8) A.bhangra(babua, bt, 1.2);
  else if (t < 86.3) { A.thumka(babua, bt, 1.1); bface = -0.5; }
  else if (t < 88.3) { A.bhangra(babua, bt, 0.9); bface = -0.2; }
  else if (t < 91.6) {
    const hop = Math.abs(Math.sin((t - 88.3) * 9));
    A.cheer(babua, bt * 0.5);
    babua.root.position.y = 0.2 * hop;
    babua.legR.rotation.x = -1.0;
    babua.shinR.rotation.x = 1.0;
    A.face(babua, { open: 0.6, smile: 0, brow: 1 });
  } else if (t < 94.0) { A.sad(babua, t); A.arm(babua, "R", 0.3, 0.5, 1.7); A.face(babua, { open: 0, smile: 0, brow: 1 }); bface = 0.2; }
  else if (t < 94.7) { A.cheer(babua, bt); babua.root.position.y = 0.3 * Math.sin(seg(t, 94, 94.7) * PI); A.face(babua, { open: 1, brow: 1 }); }
  else if (t < 96.6) { A.idle(babua, bt); A.arm(babua, "L", 1.0, 0.5, 0.4); A.face(babua, { open: 0.7, smile: 0, brow: 1 }); }
  else if (t < 98.0) { A.walk(babua, (t - 96.6) * 14, 1.5); babua.torso.rotation.x = 0.2; bface = Math.atan2(bp.vx, bp.vz); }
  else if (t < 98.8) { const k = seg(t, 98.0, 98.6); babua.root.rotation.x = 1.3 * k; babua.root.position.y = 0.4 * Math.sin(k * PI) * 0.0 + 0.0; A.arm(babua, "L", 1.2, 0.9, 0.2); A.arm(babua, "R", 1.2, 0.9, 0.2); }
  else if (t < 109) {
    const up = seg(t, 98.8, 99.8);
    babua.root.rotation.x = 1.3 * (1 - up);
    A.sad(babua, t);
    A.arm(babua, "L", 2.5, 0.1, 2.3); A.arm(babua, "R", 2.5, 0.1, 2.3);
    babua.hips.position.y = A.lerp(0.55, babua.baseY - 0.45, 1) * (t > 100 ? 1 : 1);
    babua.legL.rotation.x = -1.4; babua.legR.rotation.x = -1.4; babua.shinL.rotation.x = 1.5; babua.shinR.rotation.x = 1.5;
    A.face(babua, { open: 0.4, smile: 0, brow: -1 });
    if (t > 106) { const k = seg(t, 106, 109); A.cheer(babua, bt * 0.5); babua.root.position.y *= k; }
  } else if (t < 111.6) { A.cheer(babua, bt); }
  else A.bhangra(babua, bt, t > 133 && t < 145.6 ? 0.9 : 1.2);
  if (t >= 133.2 && t < 145.6) {
    const hold = Math.floor((t - 133.2) / 1.672) % 2;
    A.arm(babua, "R", hold ? 2.7 : 0.5, 0.15, hold ? 0.2 : 1.9);
    A.arm(babua, "L", hold ? 0.5 : 2.7, 0.15, hold ? 1.9 : 0.2);
  }
  if (t >= 145.6) { A.reset(babua); A.idle(babua, bt); A.arm(babua, "R", 2.6, 0.1, 0.2); A.arm(babua, "L", 0.5, 0.2, 1.9); A.face(babua, { open: 0.5, smile: 1 }); }
  if (babuaMoving && t < 100) babua.root.rotation.y = bface;
  else if (t < 28 || (t >= 31.8 && t < 34.5)) babua.root.rotation.y = bface || 0.0;
  else babua.root.rotation.y = lerp(babua.root.rotation.y, 0, 1) + (t >= 37.9 && t < 41.3 ? 0.5 : 0) + (t >= 79.8 && t < 86.3 ? 0.3 : 0);
  if (t >= 23.4 && t < 28) babua.root.rotation.y = bface;
  babua.glasses.position.set(0, 0.88, 0.0);
  babua.glasses.rotation.x = -0.5;
  const shades = t >= 34.5 && t < 41.3 || t >= 96 && t < 100;
  babua.glasses.position.set(0, shades ? 0.4 + 0.08 : 0.92, shades ? 0.43 : 0.1);
  babua.glasses.rotation.x = shades ? 0 : -0.9;
  if (singing && !(t >= 98.8 && t < 111)) {
    const e = babua.open.scale.y;
    const open = mouth > 0.12 ? 0.25 + mouth : 0;
    if (open > 0) A.face(babua, { open, smile: 1, brow: 0.4 });
    void e;
  }

  // ---------------- Gori
  const gp = path(t, GORI_PATH);
  gori.root.position.set(gp.x, 0, gp.z);
  const gMoving = Math.hypot(gp.vx, gp.vz) > 0.3;
  let gface = Math.atan2(gp.vx, gp.vz);
  const gWalk = (amp = 1) => { A.walk(gori, t * 5.2, amp); A.arm(gori, "R", 0.5, 0.5, 1.8); A.face(gori, { smile: 1 }); };
  if (gMoving && t < 41.3) { gWalk(0.8); }
  else if (t < 41.3) { A.idle(gori, bt); A.thumka(gori, bt, 0.5); }
  if (t >= 16.8 && t < 20.1) { const k = seg(t, 16.8, 18.5); gori.root.rotation.y = gface; gori.torso.rotation.y = Math.sin(k * PI * 2) * 0.6; A.arm(gori, "L", 2.2, 0.1, 0.4); }
  if (t >= 37.9 && t < 41.3) { gface = -2.4; A.reset(gori); A.idle(gori, bt); A.arm(gori, "R", 0.5, 0.6, 1.9); A.arm(gori, "L", 1.2, 1.1, 0.3); A.face(gori, { smile: 0.6, brow: 1, blink: 0.4 }); gori.root.position.set(-5.8, 0, 2.4); }
  else if (t >= 41.3 && t < 52.5) { A.thumka(gori, bt, 0.9); gface = 0.6; A.face(gori, { smile: 1, brow: 0.5, blink: t % 2 < 0.2 ? 1 : 0 }); }
  else if (t >= 52.5 && t < 79.8) { A.thumka(gori, bt, 1.2, 0.5); gface = -0.4; }
  else if (t >= 79.8 && t < 86.3) { A.reset(gori); A.idle(gori, bt); A.arm(gori, "R", 0.55, 0.55, 1.9); A.arm(gori, "L", 1.0, 1.3, 0.2); gori.hips.rotation.z = 0.18; A.face(gori, { open: 0.5, smile: 1, brow: 1 }); gface = -0.9; }
  else if (t >= 86.3 && t < 91.6) { A.laugh(gori, t); gface = -0.5; }
  else if (t >= 91.6 && t < 94.7) { A.walk(gori, t * 3.2, 0.5); gori.torso.rotation.x = 0.25; A.arm(gori, "R", 0.9, 0.9, 0.3); A.face(gori, { smile: 1, brow: 1 }); gface = 3.0; }
  else if (t >= 94.7 && t < 98.3) { A.walk(gori, t * 9, 1.6); gori.torso.rotation.x = 0.2; A.arm(gori, "R", 0.2, 0.6, 0.8); A.face(gori, { open: 0.7, smile: 1, brow: 1 }); gface = Math.atan2(gp.vx, gp.vz); }
  else if (t >= 98.3 && t < 111.6) {
    if (t < 109) { A.thumka(gori, bt, 0.7); gface = -0.8; A.arm(gori, "L", 1.9, 0.2, 0.5); } else { A.walk(gori, t * 5.2, 0.9); gface = Math.atan2(gp.vx, gp.vz); }
  }
  else if (t >= 111.6 && t < 133.2) A.thumka(gori, bt, 1.3, 0.5);
  else if (t >= 133.2 && t < 145.6) { A.thumka(gori, bt, 1.0, 0.5); const hold = Math.floor((t - 133.2) / 1.672) % 2; A.arm(gori, "L", hold ? 0.5 : 2.7, 0.2, hold ? 1.9 : 0.2); A.arm(gori, "R", hold ? 2.7 : 0.5, 0.2, hold ? 0.2 : 1.9); }
  else if (t >= 145.6) { A.reset(gori); A.idle(gori, bt); A.arm(gori, "L", 2.6, 0.1, 0.2); A.arm(gori, "R", 0.5, 0.2, 1.9); A.face(gori, { open: 0.5, smile: 1 }); }
  if (!(t >= 37.9 && t < 41.3)) gori.root.rotation.y = gface;
  else gori.root.rotation.y = gface;
  if (inRange(t, 111.6, 133.2) || inRange(t, 52.5, 75.1)) { const open = mouth > 0.12 ? 0.3 + mouth * 0.8 : 0; if (open) A.face(gori, { open, smile: 1, brow: 0.3 }); }
  A.flutter(gori, t, t >= 16.8 && t < 20.1 ? 2.1 : 1);

  // ---------------- villagers
  village.forEach((v, i) => {
    const spot = SPOTS[i % SPOTS.length];
    const ang = (i / village.length) * PI * 2 + (chorus1 || chorus2 ? t * 0.35 : 0);
    const rad = 4.3 + (i % 2) * 1.1;
    const cx = lerp(spot[0], Math.cos(ang) * rad - 0.4, circle), cz = lerp(spot[1], Math.sin(ang) * rad * 0.45 - 1.6, circle);
    if (v.kind === "dhol") v.root.position.set(lerp(spot[0], -4.8, 1), 0, lerp(spot[1], -1, 1));
    else v.root.position.set(cx, 0, cz);
    const faceTo = Math.atan2(-(v.root.position.x + 0.4), 2.4 - v.root.position.z) + PI;
    v.root.rotation.y = v.kind === "dhol" ? 0.35 : Math.max(-0.7, Math.min(0.7, Math.atan2(-(v.root.position.x + 0.4), 7)));
    void faceTo;
    const joy = chorus1 || chorus2 || inRange(t, 133, 152);
    const laughing = inRange(t, 88.3, 91.6);
    if (v.kind === "dhol") { A.dholak(v, bt * (t < 12.7 ? 1 : 1)); }
    else if (laughing) A.laugh(v, t + i);
    else if (t >= 98.3 && t < 111.6 && t >= 101.2) { (v.woman ? A.thumka : A.bhangra)(v, bt, 0.9, i * 0.25); }
    else if (joy) { (v.woman ? A.thumka : A.bhangra)(v, bt, 1.0 + 0.2 * (i % 3), i * 0.25); }
    else if (t >= 34.5 && t < 37.9) A.cheer(v, bt);
    else if (t >= 12 && t < 52.5) { A.clap(v, bt, 0.6); }
    else A.idle(v, bt + i);
    if (singing && v.kind !== "dhol" && joy && mouth > 0.12) A.face(v, { open: 0.3 + mouth * 0.7, smile: 1 });
  });
  crowd.forEach((v, i) => {
    const joy = chorus1 || chorus2 || inRange(t, 133, 152);
    if (joy) A.cheer(v, bt * 0.5 + i * 0.3); else A.clap(v, bt + i * 0.4, 0.5);
    v.root.rotation.y = i % 2 ? -0.4 : 0.4;
  });
  [babua, gori, ...village, ...crowd].forEach((c, i) => {
    const blink = A.blinkAt(t, i);
    if (blink) c.eyes.forEach((e) => { e.scale.y = Math.max(0.08, 1 - blink); });
    A.secondary(c, t + i);
  });

  // ---------------- props
  const { jhumka, star, chappal, hearts, bills, coins, sweat, plate, glass, pockets } = props;
  hide(star, chappal, hearts, bills, coins, sweat, plate, glass);
  gori.jhumkaL.visible = !(t >= 20.1 && t < 118);
  gori.jhumkaR.visible = true;
  const ear = new THREE.Vector3();
  gori.head.updateWorldMatrix(true, false);
  const jp = new THREE.Vector3();
  if (t < 20.1) jhumka.visible = false;
  else if (t < 24.4) {
    const u = (t - 20.1) / 0.5;
    const fall = clamp(u);
    const drop = 1 - Math.abs(Math.cos(fall * PI * 1.5)) * (1 - fall) * 0.0;
    const startY = 2.3, bounce = fall < 1 ? startY * (1 - fall * fall) : Math.abs(Math.sin((t - 20.6) * 9)) * 0.28 * Math.exp(-(t - 20.6) * 2.4);
    jp.set(-0.15 + 0.5 * Math.min(1, u), 0.12 + bounce, 1.4);
    jhumka.visible = true;
    jhumka.rotation.set(0, 0, clamp(u) * 1.2);
    void drop;
    jhumka.position.copy(jp);
  } else if (t < 30.0) {
    jhumka.visible = true;
    jhumka.position.set(0.35, 0.12, 1.4);
    jhumka.rotation.set(0, 0, 1.2);
    if (t >= 28.6) { const k = seg(t, 28.6, 29.6); jhumka.position.lerp(new THREE.Vector3(-0.6, 1.3, 2.2), k); }
    if (t < 28.0) { star.visible = true; star.position.set(0.35, 0.5, 1.5); star.scale.setScalar(0.6 + 0.4 * Math.abs(Math.sin(t * 8))); star.rotation.z = t * 2; }
  } else if (t < 94.0) {
    jhumka.visible = t < 31.0;
    if (t < 31.0) jhumka.position.set(babua.root.position.x - 0.35, 1.8 - seg(t, 30, 31) * 0.9, babua.root.position.z + 0.45);
    if (t >= 31 && t < 94) { jhumka.visible = false; if (t >= 31.8 && t < 34.5) { star.visible = true; star.position.set(babua.root.position.x + 0.4, 3.9, babua.root.position.z); star.scale.setScalar(0.9); star.rotation.z = t * 3; } }
  } else if (t < 94.7) {
    const k = seg(t, 94.0, 94.7);
    jhumka.visible = true;
    jhumka.position.set(lerp(babua.root.position.x - 0.35, gori.root.position.x + 0.5, k), lerp(0.9, 1.6, k) + Math.sin(k * PI) * 0.3, lerp(babua.root.position.z + 0.4, gori.root.position.z + 0.3, k));
  } else if (t < 118) {
    jhumka.visible = t < 117.6;
    jhumka.position.set(gori.root.position.x + 0.5, 1.9 + Math.sin(t * 6) * 0.1, gori.root.position.z + 0.3);
    if (t >= 115 && t < 117.6) { const k = seg(t, 115, 117.6); jhumka.position.set(gori.root.position.x + lerp(0.5, 0.45, k), lerp(1.9, 3.35, k), gori.root.position.z + 0.0); }
  } else jhumka.visible = false;
  jhumka.updateMatrix();

  // earring on Babua's pocket glow handled above; chappal flight
  if (t >= 86.3 && t < 92) {
    chappal.visible = true;
    const u = (t - 87.0) / 1.2;
    const k = clamp(u);
    chappal.position.set(babua.root.position.x + 0.2 + k * 5, 0.2 + Math.sin(k * PI) * 3.5, babua.root.position.z + k * 1.5);
    chappal.rotation.set(k * 9, k * 5, 0.3);
    if (t < 87.0) chappal.position.set(babua.root.position.x + 0.15, 0.1, babua.root.position.z), chappal.rotation.set(0, 0, 0);
    if (k >= 1) { chappal.position.y = 0.05; chappal.rotation.set(0, 0.7, 0); }
  }
  if (t >= 88.3 && t < 91.8) sweat.forEach((d, i) => { d.visible = true; const k = ((t - 88.3) * 2 + i * 0.25) % 1; d.position.set(babua.root.position.x + (i - 1.5) * 0.35, 3.4 - k * 0.6 + 0.2, babua.root.position.z + 0.5); d.scale.setScalar(1 - k * 0.5); });
  if (t >= 23.4 && t < 28) { const h = hearts[0]; h.visible = true; h.position.set(babua.root.position.x, 4.3 + 0.15 * Math.sin(t * 20), babua.root.position.z); h.scale.setScalar(1 + 0.35 * Math.abs(Math.sin(bt * PI))); h.rotation.y = 0; }
  if (t >= 41.3 && t < 52.5) hearts.forEach((h, i) => { h.visible = true; const k = ((t - 41.3) * 0.5 + i / 8) % 1; h.position.set(babua.root.position.x + Math.sin(i * 2.1 + t) * 1.4 + 0.5, 3 + k * 3.2, babua.root.position.z + 0.6 + (i % 3) * 0.3); h.scale.setScalar(0.7 + 0.5 * (1 - k)); h.rotation.y = Math.sin(t * 3 + i) * 0.5; });
  // plate and glass change hands
  if (t >= 60.1 && t < 66.8) {
    const giving = seg(t, 61.6, 62.2);
    const holder = giving > 0.5 ? gori : babua;
    plate.visible = true;
    glass.visible = t >= 61.6;
    const wp = new THREE.Vector3();
    holder.handR.getWorldPosition(wp);
    plate.position.copy(wp).add(new THREE.Vector3(0, 0.12, 0.1));
    gori.handL.getWorldPosition(wp);
    glass.position.copy(wp).add(new THREE.Vector3(0, 0.1, 0.05));
    if (t < 61.6) { babua.handL.getWorldPosition(wp); glass.position.copy(wp); }
  }
  pockets.forEach((p) => { p.visible = inRange(t, 62.9, 67); });
  if (t >= 63.2 && t < 66) coins.forEach((c, i) => {
    c.visible = true;
    const k = (t - 63.2 - i * 0.12) / 1.1;
    if (k < 0) { c.visible = false; return; }
    c.position.set(babua.root.position.x + (i - 3.5) * 0.35, 1.3 + Math.sin(clamp(k) * PI) * 1.6 - clamp(k) * 1.1, babua.root.position.z + 0.5 + k * 0.5);
    c.rotation.set(k * 14, 0, k * 3);
  });
  if (t >= 98.3 && t < 104) bills.forEach((b, i) => {
    b.visible = true;
    const k = (t - 98.3 - i * 0.1) / 3.4;
    if (k < 0) { b.visible = false; return; }
    const kk = clamp(k);
    b.position.set(babua.root.position.x + Math.sin(i * 1.7 + kk * 6) * (0.8 + kk * 1.6), 1.2 + Math.sin(kk * PI) * 2.6 + (1 - kk) * 0.2, babua.root.position.z + Math.cos(i * 2.3 + kk * 5) * 1.2);
    b.rotation.set(kk * 9 + i, kk * 7, kk * 5);
  });
  return { babua: babua.root.position, gori: gori.root.position, dhol: village[4].root.position };
}
