// Indian architecture parts shared by the heritage scenes. Facades face +z (towards the camera).
import { THREE, ball, box, cyl, group, mat } from '../lib.js';

export const GOLD = '#f2c14e';
const arches = new Map();

function solid(parent, geometry, color, x, y, z) {
  const mesh = new THREE.Mesh(geometry, mat(color));
  mesh.position.set(x, y, z);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

/** A turned shape from [radius, height] pairs, bottom to top. */
export function lathe(parent, profile, color, x, y, z, sides = 20) {
  const points = profile.map(([r, h]) => new THREE.Vector2(r, h));
  return solid(parent, new THREE.LatheGeometry(points, sides), color, x, y, z);
}

export function finial(parent, x, y, z, size, color = GOLD) {
  cyl(parent, size * 0.12, size * 0.12, size * 1.2, color, x, y, z, 6);
  ball(parent, size * 0.28, color, x, y + size * 0.45, z);
  cyl(parent, 0, size * 0.16, size * 0.6, color, x, y + size * 1.1, z, 6);
}

/** The bulbous Mughal / Rajput dome. About 1.7r tall before its finial. */
export function onion(parent, r, color, x, y, z, tip = GOLD) {
  const profile = [[0.9, 0], [1.06, 0.35], [1.02, 0.7], [0.8, 1.08], [0.42, 1.36], [0.14, 1.55], [0.001, 1.68]];
  lathe(parent, profile.map(([a, b]) => [a * r, b * r]), color, x, y, z);
  finial(parent, x, y + r * 1.6, z, r * 0.45, tip);
}

/** A round dome; squash below 1 flattens it, above 1 stretches it. */
export function cupola(parent, r, color, x, y, z, squash = 1, tip = GOLD) {
  const profile = Array.from({ length: 9 }, (_, i) => {
    const a = (i / 8) * (Math.PI / 2);
    return [Math.max(0.001, Math.cos(a) * r), Math.sin(a) * r * squash];
  });
  lathe(parent, profile, color, x, y, z);
  if (tip) finial(parent, x, y + r * squash * 0.95, z, r * 0.4, tip);
}

/** Open domed pavilion on four posts. */
export function chhatri(parent, x, y, z, s, stone, roof = stone) {
  box(parent, 1.5 * s, 0.18 * s, 1.5 * s, stone, x, y, z);
  for (const dx of [-0.55, 0.55]) for (const dz of [-0.55, 0.55]) {
    cyl(parent, 0.08 * s, 0.1 * s, 0.9 * s, stone, x + dx * s, y + 0.18 * s, z + dz * s, 8);
  }
  box(parent, 1.7 * s, 0.16 * s, 1.7 * s, stone, x, y + 1.08 * s, z);
  onion(parent, 0.62 * s, roof, x, y + 1.24 * s, z);
}

export function minaret(parent, x, y, z, h, stone, roof = stone) {
  const r = h * 0.056;
  cyl(parent, r * 0.72, r, h, stone, x, y, z, 14);
  for (const k of [0.36, 0.68, 1]) {
    cyl(parent, r * 1.45, r * 1.15, h * 0.025, roof, x, y + h * k - h * 0.025, z, 14);
  }
  for (let i = 0; i < 6; i += 1) {
    const a = (i / 6) * Math.PI * 2;
    cyl(parent, r * 0.09, r * 0.09, r * 1.4, stone, x + Math.cos(a) * r * 0.7, y + h, z + Math.sin(a) * r * 0.7, 6);
  }
  onion(parent, r * 0.95, roof, x, y + h + r * 1.4, z);
}

function archGeometry(w, h) {
  const key = `${w}|${h}`;
  if (!arches.has(key)) {
    const shape = new THREE.Shape();
    const neck = Math.max(0, h - w * 0.6);
    shape.moveTo(-w / 2, 0);
    shape.lineTo(-w / 2, neck);
    shape.quadraticCurveTo(-w / 2, neck + (h - neck) * 0.75, 0, h);
    shape.quadraticCurveTo(w / 2, neck + (h - neck) * 0.75, w / 2, neck);
    shape.lineTo(w / 2, 0);
    arches.set(key, new THREE.ShapeGeometry(shape, 8));
  }
  return arches.get(key);
}

/** A pointed archway painted onto a wall. Put it just proud of the surface. */
export function arch(parent, w, h, color, x, y, z, ry = 0) {
  const mesh = solid(parent, archGeometry(w, h), color, x, y, z);
  mesh.rotation.y = ry;
  mesh.castShadow = false;
  return mesh;
}

/** A row of archways centred on (x, y, z), running across the face turned by ry. */
export function arcade(parent, count, spacing, w, h, color, x, y, z, ry = 0) {
  for (let i = 0; i < count; i += 1) {
    const off = (i - (count - 1) / 2) * spacing;
    arch(parent, w, h, color, x + Math.cos(ry) * off, y, z - Math.sin(ry) * off, ry);
  }
}

/** Rows of arched windows. */
export function windows(parent, cols, rows, dx, dy, w, h, color, x, y, z, ry = 0) {
  for (let row = 0; row < rows; row += 1) arcade(parent, cols, dx, w, h, color, x, y + row * dy, z, ry);
}

export function crenels(parent, length, color, x, y, z, ry = 0, size = 0.32) {
  const g = group(parent, x, y, z);
  g.rotation.y = ry;
  const count = Math.max(1, Math.floor(length / (size * 2)));
  for (let i = 0; i < count; i += 1) {
    box(g, size, size * 1.3, size, color, (i - (count - 1) / 2) * (length / count), 0, 0);
  }
}

/** A fort wall with battlements. */
export function rampart(parent, length, h, color, x, y, z, ry = 0, thick = 0.8) {
  const g = group(parent, x, y, z);
  g.rotation.y = ry;
  box(g, length, h, thick, color, 0, 0, 0);
  crenels(g, length, color, 0, h, thick / 2 - 0.16);
}

export function bastion(parent, r, h, color, x, y, z) {
  cyl(parent, r * 0.9, r, h, color, x, y, z, 14);
  cyl(parent, r * 1.02, r * 1.02, h * 0.08, color, x, y + h * 0.82, z, 14);
  for (let i = 0; i < 10; i += 1) {
    const a = (i / 10) * Math.PI * 2;
    box(parent, 0.3, 0.42, 0.3, color, x + Math.cos(a) * r * 0.74, y + h, z + Math.sin(a) * r * 0.74);
  }
}

/** Projecting balcony window with its own little roof. */
export function jharokha(parent, x, y, z, s, stone, roof, dark) {
  cyl(parent, 0.46 * s, 0.2 * s, 0.25 * s, roof, x, y - 0.25 * s, z, 6);
  cyl(parent, 0.46 * s, 0.46 * s, 0.8 * s, stone, x, y, z, 6);
  arch(parent, 0.34 * s, 0.6 * s, dark, x, y + 0.08 * s, z + 0.47 * s);
  cyl(parent, 0.56 * s, 0.56 * s, 0.09 * s, roof, x, y + 0.8 * s, z, 6);
  cupola(parent, 0.4 * s, roof, x, y + 0.89 * s, z, 0.9, null);
}

/** North Indian curved temple tower with its ribbed disc and pot finial. */
export function shikhara(parent, r, h, color, x, y, z, cap = color) {
  const profile = [[1, 0], [0.98, 0.18], [0.89, 0.42], [0.72, 0.64], [0.5, 0.82], [0.32, 0.93], [0.001, 0.95]];
  lathe(parent, profile.map(([a, b]) => [a * r, b * h]), color, x, y, z, 8).rotation.y = Math.PI / 8;
  for (let i = 1; i < 6; i += 1) {
    const k = i / 7;
    cyl(parent, r * (1.02 - k * k * 0.62), r * (1.04 - k * k * 0.62), h * 0.025, cap, x, y + h * k, z, 8);
  }
  cyl(parent, r * 0.42, r * 0.42, h * 0.07, cap, x, y + h * 0.94, z, 16);
  finial(parent, x, y + h * 1.01, z, r * 0.35);
}

/** South Indian gateway tower: shrinking painted storeys under a barrel roof. */
export function gopuram(parent, x, y, z, w, d, tiers, tierH, colors, trim = '#f6e3c0') {
  for (let i = 0; i < tiers; i += 1) {
    const k = 1 - (i / tiers) * 0.55;
    const base = y + i * tierH;
    box(parent, w * k, tierH * 0.76, d * k, colors[i % colors.length], x, base, z);
    box(parent, w * k + 0.3, tierH * 0.24, d * k + 0.3, trim, x, base + tierH * 0.76, z);
    const niches = Math.max(2, Math.round(w * k * 1.4));
    for (let n = 0; n < niches; n += 1) {
      const nx = x - (w * k) / 2 + ((n + 0.5) / niches) * w * k;
      box(parent, 0.2, tierH * 0.5, 0.16, colors[(i + n + 1) % colors.length], nx, base + tierH * 0.1, z + (d * k) / 2 + 0.05);
    }
    arch(parent, 0.5, tierH * 0.6, '#3b2a2a', x, base, z + (d * k) / 2 + 0.15);
  }
  const k = 1 - 0.55;
  const top = y + tiers * tierH;
  const vault = cyl(parent, d * k * 0.62, d * k * 0.62, w * k * 1.15, colors[0], x, 0, z, 12);
  vault.rotation.z = Math.PI / 2;
  vault.position.y = top + d * k * 0.2;
  for (let i = 0; i < 5; i += 1) finial(parent, x + (i - 2) * w * k * 0.24, top + d * k * 0.75, z, 0.28);
}

/** A carved chariot wheel standing upright, facing +z. Spin it with rotation.z. */
export function wheel(parent, r, color, x, y, z) {
  const g = group(parent, x, y, z);
  solid(g, new THREE.TorusGeometry(r, r * 0.14, 8, 28), color, 0, 0, 0);
  solid(g, new THREE.TorusGeometry(r * 0.38, r * 0.08, 6, 18), color, 0, 0, 0);
  for (let i = 0; i < 8; i += 1) box(g, r * 0.12, r * 2, r * 0.12, color, 0, -r, 0).rotation.z = (i / 8) * Math.PI;
  const hub = cyl(g, r * 0.22, r * 0.22, r * 0.4, color, 0, 0, 0, 12);
  hub.rotation.x = Math.PI / 2;
  hub.position.y = 0;
  return g;
}

/** A flight of steps rising towards -z. */
export function steps(parent, w, count, rise, run, color, x, y, z) {
  for (let i = 0; i < count; i += 1) box(parent, w, rise * (i + 1), run, color, x, y, z - i * run);
}
