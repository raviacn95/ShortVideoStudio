// Pose library: every function rewrites joint angles from the beat count, so frame i is the same on every render.
import * as THREE from "three";

const PI = Math.PI;
const sin = Math.sin;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const smooth = (x) => { const t = clamp(x); return t * t * (3 - 2 * t); };
export const lerp = (a, b, t) => a + (b - a) * t;
const tri = (x) => Math.abs(((x % 1) + 1) % 1 * 2 - 1); // 0..1..0 triangle wave

export function reset(c) {
  c.root.position.y = 0;
  c.root.rotation.set(0, c.root.rotation.y, 0);
  c.hips.position.y = c.baseY;
  c.hips.rotation.set(0, 0, 0);
  c.torso.rotation.set(0, 0, 0);
  c.head.rotation.set(0, 0, 0);
  for (const s of ["L", "R"]) {
    arm(c, s, 0.12, 0, 0.1);
    c["leg" + s].rotation.set(0, 0, 0);
    c["shin" + s].rotation.set(0, 0, 0);
  }
  face(c, { open: 0, smile: 1, blink: 0, brow: 0 });
}

/** out: raise sideways (0 down, PI overhead). fwd: swing forward. elbow: bend of the forearm. */
export function arm(c, side, out, fwd = 0, elbow = 0.1) {
  const a = c["arm" + side];
  const sign = side === "L" ? 1 : -1;
  a.rotation.order = "ZXY";
  a.rotation.set(-fwd, 0, sign * out);
  c["fore" + side].rotation.set(-elbow, 0, 0);
}

export function face(c, { open = 0, smile = 1, blink = 0, brow = 0, look = 0 }) {
  c.open.visible = open > 0.08;
  c.open.scale.y = 0.35 + open * 1.3;
  c.smile.visible = open <= 0.08;
  c.smile.scale.y = 0.4 + smile * 0.8;
  for (const e of c.eyes) { e.scale.y = Math.max(0.08, 1 - blink); e.children[1].position.x = look * 0.03; }
  c.brows.forEach((b, i) => { b.position.y = 0.24 + brow * 0.05; b.rotation.z = (i ? 1 : -1) * brow * -0.25; });
}

export function blinkAt(t, seed = 0) {
  const p = (t + seed * 0.77) % 3.3;
  return p < 0.12 ? sin((p / 0.12) * PI) : 0;
}

export function idle(c, bt) {
  const k = sin(bt * PI * 0.5);
  c.torso.rotation.z = 0.02 * k;
  c.head.rotation.z = -0.03 * k;
  c.hips.position.y = c.baseY + 0.012 * sin(bt * PI);
}

/** Bhangra: alternating arm-ups, hops, shoulder shrugs. */
export function bhangra(c, bt, amp = 1, phase = 0) {
  const b = bt + phase;
  const hop = Math.abs(sin(b * PI));
  c.root.position.y = 0.2 * hop * amp;
  c.hips.rotation.z = 0.1 * sin(b * PI) * amp;
  c.torso.rotation.z = -0.14 * sin(b * PI) * amp;
  c.torso.rotation.y = 0.28 * sin(b * PI * 0.5) * amp;
  const up = 0.5 + 0.5 * sin(b * PI);
  arm(c, "L", lerp(0.5, 2.7, up), 0.15, lerp(0.6, 0.15, up));
  arm(c, "R", lerp(0.5, 2.7, 1 - up), 0.15, lerp(0.6, 0.15, 1 - up));
  const bend = 0.5 * hop * amp;
  for (const s of ["L", "R"]) { c["leg" + s].rotation.x = -bend * 0.7; c["shin" + s].rotation.x = bend * 1.1; }
  c.legL.rotation.z = 0.05; c.legR.rotation.z = -0.05;
  c.head.rotation.z = 0.12 * sin(b * PI + 1) * amp;
  c.head.rotation.x = 0.06 * hop;
}

/** Thumka: hip sway, one hand on hip, one hand waving. */
export function thumka(c, bt, amp = 1, phase = 0) {
  const b = bt + phase;
  const sway = sin(b * PI);
  c.hips.rotation.z = 0.2 * sway * amp;
  c.hips.position.x = 0.05 * sway * amp;
  c.torso.rotation.z = -0.14 * sway * amp;
  c.root.position.y = 0.05 * Math.abs(sin(b * PI)) * amp;
  arm(c, "R", 0.5, 0.55, 1.9);
  arm(c, "L", lerp(1.4, 2.5, 0.5 + 0.5 * sin(b * PI * 2)), 0, lerp(0.3, 0.7, 0.5 + 0.5 * sin(b * PI * 2)));
  c.head.rotation.z = 0.18 * sin(b * PI + 0.6) * amp;
  c.legL.rotation.x = -0.2 * (0.5 + 0.5 * sway) * amp;
  c.legR.rotation.x = -0.2 * (0.5 - 0.5 * sway) * amp;
}

/** Dholak: both hands strike alternately at double speed. */
export function dholak(c, bt, amp = 1) {
  const hit = (p) => 0.5 + 0.5 * sin(p * PI * 4);
  arm(c, "L", 0.55, 0.9, 1.0 + 0.6 * hit(bt));
  arm(c, "R", 0.55, 0.9, 1.0 + 0.6 * hit(bt + 0.25));
  c.root.position.y = 0.08 * Math.abs(sin(bt * PI)) * amp;
  c.torso.rotation.x = 0.1 + 0.05 * sin(bt * PI * 2);
  c.torso.rotation.z = 0.1 * sin(bt * PI * 0.5);
  c.head.rotation.z = 0.14 * sin(bt * PI);
  face(c, { open: 0.4 + 0.3 * sin(bt * PI * 2), smile: 1 });
}

export function clap(c, bt, amp = 1) {
  const hit = Math.abs(sin(bt * PI));
  arm(c, "L", lerp(0.5, 0.15, hit), lerp(1.0, 1.35, hit), 1.5);
  arm(c, "R", lerp(0.5, 0.15, hit), lerp(1.0, 1.35, hit), 1.5);
  c.root.position.y = 0.1 * hit * amp;
  c.head.rotation.z = 0.1 * sin(bt * PI);
  c.hips.rotation.z = 0.08 * sin(bt * PI) * amp;
}

/** Walk: phase advances by distance; heading is set by the caller via root.rotation.y. */
export function walk(c, phase, amp = 1) {
  const s = sin(phase);
  c.legL.rotation.x = -0.7 * s * amp;
  c.legR.rotation.x = 0.7 * s * amp;
  c.shinL.rotation.x = 0.7 * Math.max(0, sin(phase + PI / 2)) * amp;
  c.shinR.rotation.x = 0.7 * Math.max(0, sin(phase - PI / 2)) * amp;
  arm(c, "L", 0.14, 0.6 * s * amp, 0.35);
  arm(c, "R", 0.14, -0.6 * s * amp, 0.35);
  c.root.position.y = 0.06 * Math.abs(s) * amp;
  c.torso.rotation.y = -0.15 * s * amp;
  c.hips.rotation.y = 0.12 * s * amp;
}

export function strut(c, phase) {
  walk(c, phase, 1.1);
  c.torso.rotation.x = -0.08;
  c.head.rotation.x = -0.1;
  arm(c, "R", 0.4, -0.4 * sin(phase), 0.6);
  c.hips.rotation.z = 0.1 * sin(phase);
}

export function cheer(c, bt) {
  const hop = Math.abs(sin(bt * PI * 2));
  c.root.position.y = 0.25 * hop;
  arm(c, "L", 2.7, 0, 0.2);
  arm(c, "R", 2.7, 0, 0.2);
  c.head.rotation.x = -0.18;
  face(c, { open: 0.9, smile: 1, brow: 1 });
}

export function laugh(c, t) {
  const k = sin(t * 24);
  c.torso.rotation.x = -0.12 + 0.05 * k;
  c.head.rotation.x = -0.3 + 0.06 * k;
  c.root.position.y = 0.03 * Math.abs(k);
  arm(c, "L", 0.3, 0.4, 1.6);
  arm(c, "R", 0.4, 0.2, 0.5);
  face(c, { open: 0.8 + 0.2 * k, smile: 1, brow: 1, blink: 0.7 });
}

export function sad(c, t) {
  c.torso.rotation.x = 0.28;
  c.head.rotation.x = 0.3;
  c.head.rotation.z = 0.06 * sin(t * 1.5);
  arm(c, "L", 0.12, 0.05, 0.1);
  arm(c, "R", 0.12, 0.05, 0.1);
  face(c, { open: 0, smile: 0, brow: -1 });
}

export function pose(c, name, bt, t, extra = 0) {
  ({ idle, bhangra, thumka, dholak, clap, cheer, laugh, sad, walk, strut }[name] || idle)(c, name === "walk" || name === "strut" ? extra : name === "laugh" || name === "sad" ? t : bt, 1);
}

const tmp = new THREE.Vector3();
/** Flutter a cloth strip: z-displace each vertex by a travelling wave that grows with distance from the shoulder. */
export function flutter(c, t, wind = 1) {
  const pos = c.pallu.geometry.attributes.position;
  const base = c.palluBase;
  for (let i = 0; i < pos.count; i++) {
    const x = base[i * 3], y = base[i * 3 + 1];
    const d = -y / 1.5;
    pos.setXYZ(i, x + 0.25 * wind * d * d, y, -0.35 * wind * d * sin(d * 7 - t * 7) - 0.25 * wind * d);
  }
  pos.needsUpdate = true;
  c.pallu.geometry.computeVertexNormals();
}

export function secondary(c, t) {
  if (c.braid) c.braid.forEach((seg, i) => { seg.rotation.z = 0.16 * sin(t * 6 - i * 0.7) * (i + 1) / 3; seg.rotation.x = 0.08 * sin(t * 4 - i * 0.5); });
  if (c.scarfTail) { c.scarfTail.rotation.z = 0.2 * sin(t * 5); c.scarfTail.rotation.x = 0.15 * sin(t * 4 + 1); }
  for (const j of [c.jhumkaL, c.jhumkaR]) if (j) j.rotation.z = 0.22 * sin(t * 9 + (j.userData.side || 0));
}
void tmp;
