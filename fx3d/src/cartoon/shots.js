// Camera director: each cut of the beat-snapped edit gets a camera setup chosen from what the story is doing at that moment.
import * as THREE from "three";
import { smooth, lerp } from "./anim.js";
import { inRange } from "./story.js";

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const PI = Math.PI;

function section(t) {
  if (t < 12.7) return "intro";
  if (t < 41.3) return "v1";
  if (t < 52.5) return "pre";
  if (t < 79.8) return "chorus";
  if (t < 101.2) return "v2";
  if (t < 111.6) return "pre";
  if (t < 133.2) return "chorus";
  if (t < 145.6) return "bridge";
  return "outro";
}

function forward(rig) { const y = rig.root.rotation.y; return V(Math.sin(y), 0, Math.cos(y)); }

/** Camera in front of a character, rotated by `swing` radians around them. */
function frontShot(rig, dist, height, lookH, swing = 0) {
  const f = forward(rig).multiplyScalar(0.55).add(V(0, 0, 0.9)).normalize();
  const a = Math.atan2(f.x, f.z) + swing;
  const p = rig.root.position;
  return { pos: V(p.x + Math.sin(a) * dist, height, p.z + Math.cos(a) * dist), look: V(p.x, lookH, p.z) };
}

export function directCamera(t, cut, k, ctx) {
  const { cast, props } = ctx;
  const u = Math.min(1, Math.max(0, (t - cut.start) / Math.max(0.2, cut.end - cut.start)));
  const e = smooth(u);
  const sec = section(t);
  const { babua, gori, village } = cast;
  const bp = babua.root.position, gp = gori.root.position;
  const dir = k % 2 ? 1 : -1;
  let shot;
  const center = V(0, 1.3, 1.5);
  const orbit = (r, h, a0, da, c = center) => ({ pos: V(c.x + Math.sin(a0 + da * u) * r, h, c.z + Math.cos(a0 + da * u) * r), look: c.clone().setY(1.6) });
  const wide = () => ({ pos: V(dir * lerp(5, 0, e), lerp(3.4, 4.6, e), lerp(17, 14, e)), look: V(0, 2.0, -2) });
  const crane = () => ({ pos: V(dir * -6, lerp(10, 3.4, e), lerp(18, 13, e)), look: V(0, lerp(1.0, 2.0, e), -3) });

  if (sec === "intro") {
    if (t < 4.2) shot = { pos: V(lerp(-10, 6, e), lerp(14, 3.2, e), lerp(26, 15, e)), look: V(0, lerp(7, 2, e), -26) };
    else if (t < 8.4) { const d = village[4].root.position; shot = { pos: V(d.x + lerp(2.6, 3.4, e), 1.9, d.z + lerp(5.2, 3.8, e)), look: V(d.x, 1.7, d.z) }; }
    else if (t < 11) shot = { pos: V(lerp(-4, 3, e), 2.2, 9), look: V(gp.x, 1.8, gp.z) };
    else shot = { pos: V(gp.x + 0.5, 2.2, gp.z + 6.5), look: V(gp.x - 1.5, 2.0, gp.z), fov: 34 };
  } else if (sec === "v1") {
    if (t < 20.1) { const s = frontShot(gori, 6.0, 2.4, 2.0, dir * 0.3); shot = { pos: s.pos.add(V(lerp(0, 1.5, e), 0, 0)), look: s.look }; }
    else if (t < 23.4) shot = { pos: V(0.9, lerp(0.7, 1.6, e), 4.4), look: V(0.3, 0.5, 1.4), fov: 38 };
    else if (t < 28) { const s = frontShot(babua, lerp(5.6, 4.0, e), 2.7, 2.7); shot = { pos: s.pos, look: s.look, fov: 30 }; }
    else if (t < 31.8) { const s = frontShot(babua, 4.2, 2.2, 1.7, -0.5); shot = { pos: s.pos, look: s.look, fov: 32 }; }
    else if (t < 34.5) { const s = frontShot(babua, 3.4, 3.1, 3.0, 0.2); shot = { pos: s.pos, look: s.look, fov: 28 }; }
    else if (t < 37.9) shot = { pos: V(bp.x + lerp(3, 1.5, e), 0.7, bp.z + 4.5), look: V(bp.x, 2.2, bp.z), fov: 40 };
    else { const s = frontShot(gori, 3.6, 3.2, 3.1, -0.3); shot = { pos: s.pos, look: s.look, fov: 27 }; }
  } else if (sec === "pre") {
    const pick = k % 3;
    if (pick === 0) shot = orbit(8, 3.2, 0.4 * dir, 0.7 * dir);
    else if (pick === 1) { const s = frontShot(babua, 4.6, 2.5, 2.2, dir * 0.4); shot = { pos: s.pos, look: s.look, fov: 32 }; }
    else { const s = frontShot(gori, 4.2, 2.8, 2.6, -dir * 0.4); shot = { pos: s.pos, look: s.look, fov: 30 }; }
  } else if (sec === "chorus") {
    const pick = k % 7;
    if (pick === 0) shot = orbit(9.5, 3.4, -0.9, 1.5);
    else if (pick === 1) { const s = frontShot(babua, 4.8, 2.0, 2.0, dir * 0.45); shot = { pos: s.pos.add(V(0, lerp(0, 0.6, e), 0)), look: s.look, fov: 34 }; }
    else if (pick === 2) { const s = frontShot(gori, 4.6, 2.4, 2.2, -dir * 0.35); shot = { pos: s.pos, look: s.look, fov: 32 }; }
    else if (pick === 3) { const d = village[4].root.position; shot = { pos: V(d.x + lerp(1.2, 3.0, e), 1.5, d.z + 4.0), look: V(d.x, 2.1, d.z), fov: 36 }; }
    else if (pick === 4) shot = { pos: V(lerp(-6, 6, e), 0.55, 8.5), look: V(0, 2.6, 1.5), fov: 40 };
    else if (pick === 5) shot = crane();
    else shot = orbit(6.8, 2.4, 1.2, -1.6);
  } else if (sec === "v2") {
    const kk = Math.floor((t - 79.8) / 1);
    if (t < 86.3) { const s = frontShot(k % 2 ? gori : babua, 5.0, 2.4, 2.2, dir * 0.3); shot = { pos: s.pos, look: s.look, fov: 32 }; }
    else if (t < 88.3) { const s = frontShot(babua, 4.2, 1.6, 1.4, 0.2); shot = { pos: s.pos, look: s.look, fov: 36 }; }
    else if (t < 91.6) shot = k % 2 ? orbit(7, 2.6, 0.2, 0.9, V(bp.x, 1.5, bp.z)) : { pos: V(bp.x + 3.5, 1.9, bp.z + 4.2), look: V(bp.x, 2.2, bp.z), fov: 34 };
    else if (t < 94.7) shot = { pos: V(lerp(2, -1.5, e), 2.4, 6.5), look: V(0.5, 1.8, 1.2), fov: 32 };
    else if (t < 98.3) shot = { pos: V(lerp(2, 9, e), 2.8, 8.5), look: V(lerp(gp.x, gp.x, 1), 1.8, gp.z), fov: 34 };
    else { const s = frontShot(babua, lerp(8, 4.6, e), lerp(3.4, 2.0, e), 1.5, 0.1); shot = { pos: s.pos, look: s.look, fov: 32 }; }
    void kk;
  } else if (sec === "bridge") {
    const pick = k % 4;
    if (pick === 0) shot = orbit(8, 3.0, 0.2 * dir, 1.2 * dir);
    else if (pick === 1) shot = { pos: V(0, lerp(1.2, 1.9, e), lerp(7.5, 6.4, e)), look: V((bp.x + gp.x) / 2, 2.4, 2.4), fov: 38 };
    else if (pick === 2) shot = crane();
    else shot = { pos: V(lerp(-7, 7, e), 1.0, 8), look: V(0, 2.6, 1.5), fov: 38 };
  } else {
    if (t < 148.8) shot = { pos: V(lerp(-2, 2, e), 2.4, lerp(8, 6.4, e)), look: V((bp.x + gp.x) / 2, 2.5, 2.4), fov: 34 };
    else shot = { pos: V(lerp(0, -3, e), lerp(3, 9, e), lerp(11, 26, e)), look: V(0, lerp(3, 7, e), -10), fov: 38 };
  }
  return { pos: shot.pos, look: shot.look, fov: shot.fov || 32 };
}
void inRange;
