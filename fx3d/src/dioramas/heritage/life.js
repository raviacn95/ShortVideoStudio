// Everything that moves around a monument. Each helper registers a function of u (0..1 over the
// clip) with the stage, and uses whole numbers of cycles so the clip loops without a jump.
import { THREE, ball, box, cyl, frac, group, hash, lerp, person, pose, swarm } from '../lib.js';

const TAU = Math.PI * 2;
const CLOTHES = ['#ff5d8f', '#ffb703', '#8338ec', '#06d6a0', '#ef476f', '#118ab2', '#fb5607', '#ffffff'];
/** 0 -> 1 -> 0 once per whole unit of v. */
const pingPong = (v) => 1 - Math.abs(frac(v) * 2 - 1);

function closedPath(points, y) {
  return new THREE.CatmullRomCurve3(points.map(([x, z]) => new THREE.Vector3(x, y, z)), true, 'centripetal');
}

/** Move thing round the loop; k is the fraction travelled. Faces +z along the way. */
function follow(thing, path, k) {
  const at = path.getPointAt(frac(k));
  const dir = path.getTangentAt(frac(k));
  thing.position.copy(at);
  thing.rotation.y = Math.atan2(dir.x, dir.z);
}

export function birds(s, { count = 9, height = 13, radius = 8, color = '#ffffff', z = -3 } = {}) {
  const flock = Array.from({ length: count }, (_, i) => {
    const bird = group(s.scene);
    bird.wings = [-1, 1].map((side) => {
      const wing = group(bird);
      box(wing, 0.5, 0.05, 0.17, color, side * 0.25, 0, 0);
      return { wing, side };
    });
    box(bird, 0.14, 0.12, 0.42, color, 0, -0.04, 0);
    return bird;
  });
  s.animate((u) => flock.forEach((bird, i) => {
    const a = (u + i / count) * TAU;
    const r = radius * (0.7 + hash(i) * 0.5);
    bird.position.set(Math.cos(a) * r, height + Math.sin(a * 3 + i) * 0.7 + hash(i + 3) * 2, z + Math.sin(a) * r * 0.75);
    bird.rotation.y = -a;
    bird.wings.forEach(({ wing, side }) => { wing.rotation.z = side * Math.sin(u * TAU * s.loops * 9 + i) * 0.65; });
  }), count);
}

/** Walkers strolling to and fro. paths: [[x0, z0, x1, z1], ...]; every other one wears a sari. */
export function visitors(s, paths, { y = 0, per = 2, size = 0.85, colors = CLOTHES } = {}) {
  paths.forEach(([x0, z0, x1, z1], p) => {
    for (let i = 0; i < per; i += 1) {
      const seed = p * 17 + i * 5 + 1;
      const color = colors[seed % colors.length];
      const walker = person(s.scene, color, seed, size);
      if ((p + i) % 2) cyl(walker, 0.2, 0.42, 0.75, color, 0, 0.02, 0, 10);
      const phase = hash(seed) + i / per;
      s.animate((u) => {
        const k = pingPong(u + phase);
        walker.position.set(lerp(x0, x1, k), y, lerp(z0, z1, k));
        const way = frac(u + phase) < 0.5 ? 1 : -1;
        walker.rotation.y = Math.atan2((x1 - x0) * way, (z1 - z0) * way);
        pose(walker, Math.sin(u * TAU * s.loops * 6 + i) * 0.55);
      });
    }
  });
}

/** People or vehicles circling a closed route. */
function circuit(s, build, points, { count, y, laps = 1, each }) {
  const path = closedPath(points, y);
  Array.from({ length: count }, (_, i) => build(i)).forEach((thing, i) => {
    s.animate((u) => {
      follow(thing, path, u * laps + i / count);
      each?.(thing, u, i);
    });
  });
}

export function procession(s, points, { count = 8, y = 0, colors = CLOTHES, size = 0.8 } = {}) {
  circuit(s, (i) => person(s.scene, colors[i % colors.length], i + 31, size), points, {
    count, y, each: (walker, u, i) => pose(walker, Math.sin(u * TAU * s.loops * 7 + i) * 0.55),
  });
}

function boatMesh(parent, color) {
  const boat = group(parent);
  box(boat, 1.1, 0.35, 2.4, color, 0, 0, 0);
  cyl(boat, 0, 0.55, 0.9, color, 0, 0.02, 1.6, 4).rotation.x = Math.PI / 2;
  box(boat, 1.2, 0.1, 2.5, '#f4e1c1', 0, 0.35, 0);
  for (const x of [-0.45, 0.45]) for (const z of [-0.7, 0.3]) cyl(boat, 0.05, 0.05, 0.8, '#6d4c41', x, 0.45, z, 6);
  box(boat, 1.15, 0.14, 1.35, '#e63946', 0, 1.25, -0.2);
  person(boat, '#ffffff', 3, 0.6).position.set(0, 0.35, -0.9);
  return boat;
}

export function boats(s, points, { count = 3, y = 0.12, colors = ['#8d5a3b', '#2a6f97', '#bc4749'] } = {}) {
  circuit(s, (i) => boatMesh(s.scene, colors[i % colors.length]), points, {
    count, y, each: (boat, u, i) => {
      boat.position.y = y + Math.sin(u * TAU * s.loops * 3 + i * 2) * 0.05;
      boat.rotation.z = Math.sin(u * TAU * s.loops * 2 + i) * 0.04;
    },
  });
}

/** Round woven coracles that spin as they drift. */
export function coracles(s, points, { count = 3, y = 0.12 } = {}) {
  circuit(s, (i) => {
    const tub = group(s.scene);
    cyl(tub, 0.85, 0.55, 0.4, '#5d4037', 0, 0, 0, 14);
    cyl(tub, 0.7, 0.7, 0.05, '#8d6e63', 0, 0.38, 0, 14);
    person(tub, CLOTHES[i % CLOTHES.length], i + 5, 0.6).position.set(0, 0.35, 0);
    return tub;
  }, points, { count, y, each: (tub, u, i) => { tub.rotation.y = u * TAU * s.loops + i; } });
}

function elephantMesh(parent, cloth) {
  const g = group(parent);
  const hide = '#8f8a8c';
  box(g, 1.5, 1.35, 2.2, hide, 0, 1.0, 0);
  box(g, 1.65, 0.9, 1.5, cloth, 0, 1.55, -0.1);
  box(g, 1.7, 0.14, 1.52, '#f2c14e', 0, 1.55, -0.1);
  box(g, 1.1, 1.05, 0.9, hide, 0, 1.5, 1.45);
  box(g, 0.75, 0.55, 0.07, '#f2c14e', 0, 1.85, 1.92);
  for (const side of [-0.75, 0.75]) box(g, 0.14, 0.95, 0.7, '#7d7779', side, 1.4, 1.35);
  g.trunk = group(g, 0, 1.75, 1.95);
  cyl(g.trunk, 0.2, 0.13, 1.5, hide, 0, -1.5, 0, 8);
  for (const side of [-0.28, 0.28]) cyl(g, 0.02, 0.08, 0.7, '#fffbea', side, 0.95, 2.05, 6).rotation.x = -0.9;
  g.legs = [[-0.5, 0.8], [0.5, 0.8], [-0.5, -0.8], [0.5, -0.8]].map(([x, z]) => {
    const hip = group(g, x, 1.05, z);
    cyl(hip, 0.26, 0.28, 1.05, hide, 0, -1.05, 0, 8);
    return hip;
  });
  person(g, '#ff5d8f', 9, 0.65).position.set(0, 2.45, 0.5);
  box(g, 0.9, 0.12, 0.9, '#e63946', 0, 3.2, -0.5);
  return g;
}

export function elephants(s, points, { count = 2, y = 0, size = 0.85, laps = 1 } = {}) {
  circuit(s, (i) => {
    const jumbo = elephantMesh(s.scene, ['#c1121f', '#7b2cbf', '#0077b6'][i % 3]);
    jumbo.scale.setScalar(size);
    return jumbo;
  }, points, {
    count, y, laps, each: (jumbo, u, i) => {
      const stride = Math.sin(u * TAU * s.loops * 4 + i) * 0.32;
      jumbo.legs.forEach((leg, n) => { leg.rotation.x = (n === 0 || n === 3 ? stride : -stride); });
      jumbo.trunk.rotation.x = Math.sin(u * TAU * s.loops * 2 + i) * 0.35;
    },
  });
}

function camelMesh(parent) {
  const g = group(parent);
  const fur = '#c68b4f';
  box(g, 0.75, 0.75, 1.7, fur, 0, 1.15, 0);
  ball(g, 0.46, fur, 0, 1.95, -0.1);
  box(g, 0.9, 0.12, 0.7, '#c1121f', 0, 1.9, 0.35);
  g.neck = group(g, 0, 1.7, 0.85);
  box(g.neck, 0.28, 1.15, 0.28, fur, 0, 0, 0.1).rotation.x = 0.5;
  box(g.neck, 0.34, 0.34, 0.65, fur, 0, 0.95, 0.55);
  g.legs = [[-0.25, 0.65], [0.25, 0.65], [-0.25, -0.65], [0.25, -0.65]].map(([x, z]) => {
    const hip = group(g, x, 1.2, z);
    box(hip, 0.17, 1.2, 0.17, fur, 0, -1.2, 0);
    return hip;
  });
  person(g, '#ffb703', 12, 0.65).position.set(0, 2.0, 0.35);
  return g;
}

export function camels(s, points, { count = 3, y = 0, laps = 1 } = {}) {
  circuit(s, () => camelMesh(s.scene), points, {
    count, y, laps, each: (camel, u, i) => {
      const stride = Math.sin(u * TAU * s.loops * 5 + i) * 0.4;
      camel.legs.forEach((leg, n) => { leg.rotation.x = (n === 0 || n === 3 ? stride : -stride); });
      camel.neck.rotation.x = Math.sin(u * TAU * s.loops * 3 + i) * 0.12;
    },
  });
}

function rickshawMesh(parent) {
  const g = group(parent);
  box(g, 0.95, 0.5, 1.5, '#2b9348', 0, 0.28, 0);
  box(g, 0.98, 0.14, 1.3, '#ffd60a', 0, 1.45, -0.08);
  box(g, 0.95, 0.65, 0.12, '#ffd60a', 0, 0.78, -0.7);
  box(g, 0.8, 0.55, 0.08, '#caf0f8', 0, 0.8, 0.55, 0.8);
  for (const x of [-0.42, 0.42]) box(g, 0.07, 0.7, 0.07, '#1b1b1b', x, 0.76, 0.55);
  for (const [x, z] of [[-0.48, -0.5], [0.48, -0.5], [0, 0.65]]) {
    cyl(g, 0.24, 0.24, 0.16, '#1b1b1b', x, 0.14, z, 10).rotation.z = Math.PI / 2;
  }
  return g;
}

export function rickshaws(s, points, { count = 4, y = 0, laps = 1 } = {}) {
  circuit(s, () => rickshawMesh(s.scene), points, { count, y, laps });
}

/** An open vintage car, or a horse carriage when horse is true. */
export function carriages(s, points, { count = 2, y = 0, horse = false, color = '#7f1d1d' } = {}) {
  circuit(s, () => {
    const g = group(s.scene);
    box(g, 1.0, 0.45, horse ? 1.4 : 2.2, color, 0, 0.45, horse ? -0.5 : 0);
    for (const x of [-0.55, 0.55]) for (const z of horse ? [-0.9, -0.1] : [-0.75, 0.75]) {
      cyl(g, 0.34, 0.34, 0.12, '#1b1b1b', x, 0.12, z, 12).rotation.z = Math.PI / 2;
    }
    person(g, '#ffffff', 21, 0.6).position.set(0, 0.75, -0.3);
    if (horse) {
      box(g, 0.45, 0.55, 1.1, '#5d4037', 0, 0.85, 1.1);
      box(g, 0.25, 0.75, 0.3, '#5d4037', 0, 1.2, 1.6).rotation.x = 0.4;
      for (const x of [-0.15, 0.15]) for (const z of [0.7, 1.5]) box(g, 0.1, 0.85, 0.1, '#4e342e', x, 0, z);
    } else {
      box(g, 0.8, 0.4, 0.6, color, 0, 0.7, 1.0);
    }
    return g;
  }, points, { count, y });
}

export function kites(s, { count = 6, height = 14, spread = 10, z = -4 } = {}) {
  const flock = Array.from({ length: count }, (_, i) => {
    const kite = group(s.scene);
    const color = CLOTHES[i % (CLOTHES.length - 1)];
    const sail = box(kite, 0.8, 0.8, 0.05, color, 0, -0.4, 0);
    sail.rotation.z = Math.PI / 4;
    for (let n = 1; n <= 4; n += 1) box(kite, 0.12, 0.12, 0.04, color, Math.sin(n) * 0.18, -0.6 - n * 0.28, 0);
    return kite;
  });
  s.animate((u) => flock.forEach((kite, i) => {
    const a = u * TAU * s.loops + i * 1.7;
    kite.position.set((hash(i) - 0.5) * spread * 2 + Math.sin(a) * 1.4, height + hash(i + 2) * 3 + Math.cos(a * 2) * 0.6, z + (hash(i + 5) - 0.5) * 8);
    kite.rotation.z = Math.sin(a) * 0.35;
  }), count);
}

const TRICOLOUR = ['#ff9933', '#ffffff', '#138808'];

/** A rippling flag on a pole. colors from top to bottom (default: the national flag). */
export function flag(s, x, y, z, { colors = TRICOLOUR, width = 2.4, pole = 2.6 } = {}) {
  cyl(s.scene, 0.06, 0.08, pole, '#d9d9d9', x, y, z, 8);
  const strips = 10;
  const stripe = 1.2 / colors.length;
  const columns = Array.from({ length: strips }, (_, i) => {
    const column = group(s.scene, x + (i + 0.5) * (width / strips), y + pole - 1.2, z);
    colors.forEach((color, n) => box(column, width / strips + 0.02, stripe, 0.06, color, 0, (colors.length - 1 - n) * stripe, 0));
    if (colors === TRICOLOUR && (i === 4 || i === 5)) box(column, width / strips * 0.8, stripe * 0.8, 0.09, '#000080', 0, stripe * 1.1, 0);
    return column;
  });
  s.animate((u) => columns.forEach((column, i) => {
    column.position.z = z + Math.sin(i * 0.8 - u * TAU * s.loops * 4) * 0.2 * (i / strips);
  }));
}

export function fountains(s, spots, { y = 0.1, height = 1.1, drops = 14, color = '#e6f7ff' } = {}) {
  const spray = swarm(s.scene, spots.length * drops, color, 0.9);
  s.animate((u) => {
    spots.forEach(([x, z], f) => {
      for (let i = 0; i < drops; i += 1) {
        const k = frac(u * s.loops * 3 + i / drops + f * 0.13);
        const a = i * 2.4;
        spray.set(f * drops + i, x + Math.cos(a) * k * 0.4, y + Math.sin(k * Math.PI) * height, z + Math.sin(a) * k * 0.4, 0.1);
      }
    });
    spray.commit();
  }, spots.length);
}

/** Strings of festival bulbs that stay lit and twinkle. */
export function lamps(s, points, { color = '#ffd76a', size = 0.16 } = {}) {
  const bulbs = swarm(s.scene, points.length, color);
  bulbs.mesh.material = new THREE.MeshBasicMaterial({ color });
  s.animate((u) => {
    points.forEach(([x, y, z], i) => {
      const glow = 1 + 0.45 * Math.sin(u * TAU * s.loops * 6 + i * 1.3);
      bulbs.set(i, x, y, z, size * glow);
    });
    bulbs.commit();
  }, 1);
}

export function fireworks(s, spots, { sparks = 60 } = {}) {
  const hues = ['#ff5d8f', '#ffd60a', '#80ffdb', '#bdb2ff'];
  spots.forEach(([x, y, z], f) => {
    const burst = swarm(s.scene, sparks, hues[f % hues.length]);
    burst.mesh.material = new THREE.MeshBasicMaterial({ color: hues[f % hues.length] });
    s.animate((u) => {
      const k = frac(u * s.loops + f / spots.length);
      for (let i = 0; i < sparks; i += 1) {
        const a = hash(i) * TAU;
        const b = (hash(i + 40) - 0.5) * Math.PI;
        const r = Math.sqrt(k) * 3.2;
        burst.set(i, x + Math.cos(a) * Math.cos(b) * r, y + Math.sin(b) * r - k * k * 1.6, z + Math.sin(a) * Math.cos(b) * r, 0.22 * (1 - k));
      }
      burst.commit();
    });
  });
}

/** A peacock that fans its tail open and shut. */
export function peacock(s, x, z, { y = 0, turn = 0 } = {}) {
  const bird = group(s.scene, x, y, z);
  bird.rotation.y = turn;
  box(bird, 0.4, 0.4, 0.8, '#005f99', 0, 0.45, 0);
  box(bird, 0.16, 0.6, 0.16, '#005f99', 0, 0.75, 0.35);
  ball(bird, 0.15, '#005f99', 0, 1.4, 0.4);
  for (const side of [-0.1, 0.1]) box(bird, 0.05, 0.45, 0.05, '#7a5c3e', side, 0, 0);
  const feathers = Array.from({ length: 11 }, (_, i) => {
    const feather = group(bird, 0, 0.65, -0.3 - i * 0.004);
    box(feather, 0.18, 1.3, 0.04, '#0a9396', 0, 0, 0);
    ball(feather, 0.13, '#3a0ca3', 0, 1.25, 0.02);
    return feather;
  });
  s.animate((u) => {
    const open = 0.25 + 0.75 * pingPong(u * s.loops);
    feathers.forEach((feather, i) => { feather.rotation.z = ((i - 5) / 5) * 1.45 * open; });
  });
}
