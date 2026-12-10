// The stage every heritage scene stands on: ground, water with a true mirror image, baking of the
// still stonework into a few meshes (software rendering pays per mesh), and the scene contract.
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { THREE, box, cyl, frac, group, hash, island, mat, swarm } from '../lib.js';

export const W = 22;
export const D = 28;

/** Merge every mesh under source into one mesh per material, then drop the originals. */
function bake(scene, source) {
  source.updateMatrixWorld(true);
  const parts = new Map();
  source.traverse((node) => {
    if (!node.isMesh) return;
    const key = `${node.material.uuid}|${node.castShadow}`;
    if (!parts.has(key)) parts.set(key, { material: node.material, shadow: node.castShadow, geometries: [] });
    parts.get(key).geometries.push(node.geometry.clone().applyMatrix4(node.matrixWorld));
  });
  scene.remove(source);
  const baked = group(scene);
  for (const { material, shadow, geometries } of parts.values()) {
    const mesh = new THREE.Mesh(mergeGeometries(geometries), material);
    mesh.castShadow = shadow;
    mesh.receiveShadow = true;
    baked.add(mesh);
  }
  return baked;
}

/** The monument drawn flat on a pool, exactly where a mirror would show it from this camera. */
function reflect(scene, baked, pool) {
  const { x, z, w, d, level, color } = pool;
  const planes = [
    new THREE.Plane(new THREE.Vector3(1, 0, 0), -(x - w / 2)),
    new THREE.Plane(new THREE.Vector3(-1, 0, 0), x + w / 2),
    new THREE.Plane(new THREE.Vector3(0, 0, 1), -(z - d / 2)),
    new THREE.Plane(new THREE.Vector3(0, 0, -1), z + d / 2),
  ];
  const water = new THREE.Color(color);
  const image = group(scene);
  image.matrixAutoUpdate = false;
  for (const mesh of baked.children) {
    const tint = mesh.material.color.clone().multiplyScalar(0.62).lerp(water, 0.5);
    const material = new THREE.MeshBasicMaterial({ color: tint, side: THREE.DoubleSide, clippingPlanes: planes });
    image.add(new THREE.Mesh(mesh.geometry, material));
  }
  return (u, view) => {
    const dx = Math.sin(view.yaw) * Math.cos(view.pitch);
    const dy = Math.sin(view.pitch);
    const dz = Math.cos(view.yaw) * Math.cos(view.pitch);
    const sx = dx / dy + Math.sin(u * Math.PI * 2 * 3) * 0.006;
    const sz = dz / dy;
    // Flatten the mirrored monument onto the pool, then nudge each point along the line of sight
    // (invisible to this camera) so nearer parts of the reflection still cover farther ones.
    const e = 0.002;
    image.matrix.set(
      1 + e * dx * dx, sx - e * dx * dy, e * dx * dz, 0,
      e * dy * dx, -e * dy * dy, e * dy * dz, level + 0.09,
      e * dz * dx, sz - e * dz * dy, 1 + e * dz * dz, 0,
      0, 0, 0, 1,
    );
    image.matrixWorldNeedsUpdate = true;
  };
}

/** Water with moving glints. mirror: show the monument's reflection in it. */
export function water(s, x, z, w, d, { color = '#3d9fc4', rim = '#d8c8a8', mirror = true, level = 0.06 } = {}) {
  const bed = Math.min(0, level - 0.06); // sunken water (a stepwell) is a thin sheet at its own level
  box(s.base, w, level - bed, d, color, x, bed, z);
  if (rim) {
    for (const side of [-1, 1]) {
      box(s.base, w + 0.5, 0.2, 0.25, rim, x, 0, z + side * (d / 2 + 0.125));
      box(s.base, 0.25, 0.2, d, rim, x + side * (w / 2 + 0.125), 0, z);
    }
  }
  const count = Math.min(90, Math.round((w * d) / 3));
  const glints = swarm(s.scene, count, '#ffffff', 0.65);
  s.animate((u) => {
    for (let i = 0; i < count; i += 1) {
      const gx = x + (hash(i + w) - 0.5) * (w - 0.8);
      const gz = z + (hash(i + d + 9) - 0.5) * (d - 0.8);
      const k = Math.sin(frac(u * s.loops * 2 + hash(i + 2)) * Math.PI);
      glints.set(i, gx, level + 0.16, gz, 0.55 * k, 0.015, 0.07 * k);
    }
    glints.commit();
  }, 0);
  if (mirror) s.pools.push({ x, z, w, d, level, color });
}

export function cypress(parent, x, z, size = 1, y = 0) {
  cyl(parent, 0.08, 0.1, 0.4 * size, '#6d4c41', x, y, z, 6);
  cyl(parent, 0, 0.45 * size, 2.2 * size, '#2d6a4f', x, y + 0.35 * size, z, 8);
}

export function palm(parent, x, z, size = 1, y = 0) {
  cyl(parent, 0.12 * size, 0.2 * size, 3 * size, '#8d6e63', x, y, z, 7);
  for (let i = 0; i < 7; i += 1) {
    const frond = group(parent, x, y + 3 * size, z);
    frond.rotation.y = (i / 7) * Math.PI * 2;
    const leaf = box(frond, 0.3 * size, 0.07, 1.5 * size, '#40916c', 0, 0, 0);
    leaf.position.set(0, -0.15 * size, 0.7 * size);
    leaf.rotation.x = 0.4;
  }
}

export function bush(parent, x, z, size = 1, color = '#52b788', y = 0) {
  const mesh = new THREE.Mesh(new THREE.IcosahedronGeometry(0.6 * size, 0), mat(color));
  mesh.geometry.setIndex([...Array(mesh.geometry.attributes.position.count).keys()]);
  mesh.position.set(x, y + 0.45 * size, z);
  mesh.castShadow = true;
  parent.add(mesh);
}

/** Turn a build(stage) function into a scene template. */
export function monument(meta, build) {
  return (scene, { seconds }) => {
    const updates = [];
    let movers = 0;
    const base = group(scene);
    const solid = group(scene);
    const s = {
      scene, base, solid, pools: [], loops: Math.max(1, Math.round(seconds / 4)),
      animate(update, count = 1) { updates.push(update); movers += count; },
    };
    if (meta.ground) island(base, W, D, meta.ground, meta.soil);
    build(s);
    const baked = bake(scene, solid);
    bake(scene, base);
    const mirrors = s.pools.map((pool) => reflect(scene, baked, pool));

    return {
      title: meta.title,
      subtitle: meta.subtitle,
      titleHi: meta.titleHi,
      subtitleHi: meta.subtitleHi,
      sky: meta.sky,
      dim: meta.dim,
      orbit: Math.min(meta.orbit ?? 0.16, 0.22),
      view: { w: W, d: D, tall: meta.tall, yaw: meta.yaw ?? 0.28, pitch: meta.pitch ?? 0.55, zoom: meta.zoom ?? 1.14 },
      info: { movers },
      update(t, view) {
        const u = t / seconds;
        updates.forEach((update) => update(u, view));
        mirrors.forEach((mirror) => mirror(u, view));
      },
    };
  };
}
