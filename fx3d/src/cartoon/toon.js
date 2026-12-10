// Toon materials and inverted-hull outlines shared by every cartoon part.
import * as THREE from "three";

const ramp = (() => {
  const data = new Uint8Array([105, 185, 255]);
  const tex = new THREE.DataTexture(data, 3, 1, THREE.RedFormat);
  tex.minFilter = tex.magFilter = THREE.NearestFilter;
  tex.needsUpdate = true;
  return tex;
})();

export const toon = (color, extra = {}) => new THREE.MeshToonMaterial({ color, gradientMap: ramp, ...extra });

const outlines = new Map();
function outlineMaterial(thickness) {
  if (!outlines.has(thickness)) {
    outlines.set(thickness, new THREE.ShaderMaterial({
      side: THREE.BackSide,
      uniforms: { th: { value: thickness } },
      vertexShader: "uniform float th; void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position + normal * th, 1.0); }",
      fragmentShader: "void main(){ gl_FragColor = vec4(0.07, 0.035, 0.04, 1.0); }",
    }));
  }
  return outlines.get(thickness);
}

/** A mesh with a dark inverted-hull outline child (outline 0 turns it off). */
export function part(geometry, material, outline = 0.016) {
  const m = new THREE.Mesh(geometry, material);
  if (outline > 0) m.add(new THREE.Mesh(geometry, outlineMaterial(outline)));
  return m;
}

export const sphere = (r, mat, outline, sx = 1, sy = 1, sz = 1) => {
  const m = part(new THREE.SphereGeometry(r, 24, 16), mat, outline);
  m.scale.set(sx, sy, sz);
  return m;
};

/** Capsule that hangs down from its joint at the origin. */
export function limb(r, len, mat, outline = 0.016) {
  const geo = new THREE.CapsuleGeometry(r, len, 6, 14);
  geo.translate(0, -len / 2, 0);
  return part(geo, mat, outline);
}

export function checkTexture(a, b, cells = 4) {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const step = 128 / cells;
  for (let y = 0; y < cells; y++) for (let x = 0; x < cells; x++) {
    g.fillStyle = (x + y) % 2 ? a : b;
    g.fillRect(x * step, y * step, step, step);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(3, 2);
  return t;
}

export function stripeTexture(a, b, stripes = 8, vertical = true) {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const step = 128 / stripes;
  for (let i = 0; i < stripes; i++) {
    g.fillStyle = i % 2 ? a : b;
    if (vertical) g.fillRect(i * step, 0, step, 128); else g.fillRect(0, i * step, 128, step);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}
