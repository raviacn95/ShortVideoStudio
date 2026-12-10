// Shared building blocks for the diorama templates. Everything is a pure function of time,
// so any frame can be rendered on its own and a clip loops cleanly.
import * as THREE from 'three';

export { THREE };

export const clamp01 = (v) => Math.min(1, Math.max(0, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const smooth = (t) => { const c = clamp01(t); return c * c * (3 - 2 * c); };
/** Progress of t through the window [a, b], clamped to 0..1. */
export const span = (t, a, b) => clamp01((t - a) / (b - a));
export const frac = (v) => v - Math.floor(v);
export const hash = (n) => frac(Math.sin(n * 127.1 + 311.7) * 43758.5453);

const BOX = new THREE.BoxGeometry(1, 1, 1);
const materials = new Map();

export function mat(color, opacity = 1) {
  const key = `${color}|${opacity}`;
  if (!materials.has(key)) {
    materials.set(key, new THREE.MeshLambertMaterial({ color, opacity, transparent: opacity < 1 }));
  }
  return materials.get(key);
}

function place(parent, mesh, x, y, z, shadow = true) {
  mesh.position.set(x, y, z);
  mesh.castShadow = shadow;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

/** A box whose base sits at height y. */
export function box(parent, w, h, d, color, x = 0, y = 0, z = 0, opacity = 1) {
  const mesh = new THREE.Mesh(BOX, mat(color, opacity));
  mesh.scale.set(w, h, d);
  return place(parent, mesh, x, y + h / 2, z, opacity === 1);
}

/** A cylinder (or cone when top is 0) whose base sits at height y. */
export function cyl(parent, top, bottom, h, color, x = 0, y = 0, z = 0, sides = 12) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(top, bottom, h, sides), mat(color));
  return place(parent, mesh, x, y + h / 2, z);
}

export function ball(parent, r, color, x = 0, y = 0, z = 0) {
  return place(parent, new THREE.Mesh(new THREE.SphereGeometry(r, 12, 10), mat(color)), x, y, z);
}

export function group(parent, x = 0, y = 0, z = 0) {
  const g = new THREE.Group();
  g.position.set(x, y, z);
  parent.add(g);
  return g;
}

/** A floating slab of ground with its top surface at y = 0. */
export function island(parent, w, d, top, soil = '#8a5a3b') {
  const surface = box(parent, w, 0.7, d, top, 0, -0.7, 0);
  box(parent, w - 0.3, 1.5, d - 0.3, soil, 0, -2.2, 0);
  box(parent, w - 1.6, 1.1, d - 1.6, '#5f3d2b', 0, -3.3, 0);
  return surface;
}

export function tree(parent, x, z, size = 1, leaf = '#3f9b4f') {
  const g = group(parent, x, 0, z);
  cyl(g, 0.14, 0.2, 0.8, '#7a4e2d', 0, 0, 0, 6);
  cyl(g, 0, 0.9, 1.3, leaf, 0, 0.6, 0, 7);
  cyl(g, 0, 0.65, 1.0, leaf, 0, 1.35, 0, 7);
  g.scale.setScalar(size);
  return g;
}

const SKIN = ['#f2c29b', '#c98d62', '#8d5a3b', '#e8b088'];

/** A little figure about 1.5 units tall, with swinging arms and legs. */
export function person(parent, shirt, seed = 0, size = 1) {
  const g = group(parent);
  const skin = SKIN[Math.floor(hash(seed) * SKIN.length)];
  const limb = (x, y, h, color) => {
    const pivot = group(g, x, y, 0);
    box(pivot, 0.16, h, 0.18, color, 0, -h, 0);
    return pivot;
  };
  g.legs = [limb(-0.13, 0.55, 0.55, '#2d3a55'), limb(0.13, 0.55, 0.55, '#2d3a55')];
  g.arms = [limb(-0.32, 1.1, 0.5, skin), limb(0.32, 1.1, 0.5, skin)];
  box(g, 0.46, 0.6, 0.28, shirt, 0, 0.55, 0);
  ball(g, 0.2, skin, 0, 1.35, 0);
  g.scale.setScalar(size);
  return g;
}

/** swing: stride angle; raise: 0 = arms down, 1 = arms straight up. */
export function pose(p, swing = 0, raise = 0) {
  p.legs[0].rotation.x = swing;
  p.legs[1].rotation.x = -swing;
  p.arms[0].rotation.x = -swing * (1 - raise);
  p.arms[1].rotation.x = swing * (1 - raise);
  p.arms[0].rotation.z = -raise * 2.8;
  p.arms[1].rotation.z = raise * 2.8;
}

/** Walk p from a to b (each [x, y, z]) as k goes 0 to 1, facing the way it moves. */
export function walk(p, a, b, k, steps = 6) {
  p.position.set(lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k));
  const moving = k > 0 && k < 1;
  if (moving) p.rotation.y = Math.atan2(b[0] - a[0], b[2] - a[2]);
  pose(p, moving ? Math.sin(k * steps * Math.PI * 2) * 0.7 : 0);
}

/** Many identical small cubes, positioned each frame: splashes, confetti, spray. */
export function swarm(parent, count, color, opacity = 1) {
  const mesh = new THREE.InstancedMesh(BOX, mat(color, opacity), count);
  mesh.frustumCulled = false;
  parent.add(mesh);
  const dummy = new THREE.Object3D();
  return {
    mesh,
    set(i, x, y, z, sx, sy = sx, sz = sx) {
      dummy.position.set(x, y, z);
      dummy.scale.set(sx, sy, sz);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    },
    commit() { mesh.instanceMatrix.needsUpdate = true; },
  };
}
