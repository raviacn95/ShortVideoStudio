import * as THREE from "three";
import { buildSky, buildMela, buildFerris, buildSparkles } from "./set.js";
import { buildCast, buildProps, update } from "./story.js";
import { directCamera } from "./shots.js";
import { lerp } from "./anim.js";

const SKY = [
  [0, 0x2f4a9a, 0xf0804a, 0xffc47a], [41, 0x4a6ab0, 0xf59a4a, 0xffd68a], [101, 0x6a3a8a, 0xe85a4a, 0xffb060],
  [133, 0x20204a, 0x8a3a6a, 0xf07a50], [146, 0x0c1030, 0x3a2a6a, 0xa0507a], [160, 0x0c1030, 0x3a2a6a, 0xa0507a],
];
const colour = (a, b, u) => new THREE.Color(a).lerp(new THREE.Color(b), u);
let R, scene, camera, ctx, sky, mela, ferris, motes, fw, sun, hemi, cuts, data, opts;

function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

window.cartoon = {
  init(o) {
    opts = o; data = o;
    R = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
    R.setSize(o.width, o.height);
    R.setPixelRatio(1);
    document.body.appendChild(R.domElement);
    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(32, o.width / o.height, 0.1, 400);
    hemi = new THREE.HemisphereLight(0xffe2b8, 0x7a5a8a, 1.35);
    sun = new THREE.DirectionalLight(0xffd8a0, 2.4);
    sun.position.set(-8, 10, 9);
    scene.add(hemi, sun);
    sky = buildSky(); scene.add(sky.group);
    mela = buildMela(); scene.add(mela.group);
    ferris = buildFerris(); scene.add(ferris.group);
    motes = buildSparkles(90); scene.add(motes);
    fw = buildSparkles(700); fw.material.size = 1.1; fw.material.color.set(0xfff0b0); scene.add(fw);
    const cast = buildCast(scene);
    ctx = { cast, props: buildProps(scene, cast), env: o.env || [], bpm: o.bpm || 143.55, offset: o.offset || 0 };
    cuts = o.cuts || [{ start: 0, end: 200 }];
    return true;
  },
  frame(i) {
    const t = i / opts.fps;
    ctx.bt = (t - ctx.offset) * ctx.bpm / 60;
    update(t, ctx);
    let k = cuts.findIndex((c) => t >= c.start && t < c.end);
    if (k < 0) k = cuts.length - 1;
    const cam = directCamera(t, cuts[k], k, ctx);
    if (!opts.cover) for (const c of [ctx.cast.babua, ctx.cast.gori, ...ctx.cast.village]) {
      const p = c.root.position;
      if (Math.hypot(p.x - cam.look.x, p.z - cam.look.z) < 1.4) continue;
      const dx = cam.pos.x - p.x, dz = cam.pos.z - p.z, d = Math.hypot(dx, dz);
      if (d < 3 && cam.pos.y < 4.5) { cam.pos.x += (dx / (d || 1)) * (3.2 - d); cam.pos.z += (dz / (d || 1)) * (3.2 - d); cam.pos.y += 0.5; }
    }
    if (opts.cover) { cam.pos = new THREE.Vector3(...opts.cover.pos); cam.look = new THREE.Vector3(...opts.cover.look); cam.fov = opts.cover.fov; }
    camera.position.copy(cam.pos);
    camera.fov = cam.fov;
    camera.updateProjectionMatrix();
    camera.lookAt(cam.look);
    // time of day
    let a = SKY[0], b = SKY[1], u = 0;
    for (let s = 0; s < SKY.length - 1; s++) if (t >= SKY[s][0] && t < SKY[s + 1][0]) { a = SKY[s]; b = SKY[s + 1]; u = (t - a[0]) / (b[0] - a[0]); }
    sky.mat.uniforms.top.value = colour(a[1], b[1], u);
    sky.mat.uniforms.mid.value = colour(a[2], b[2], u);
    sky.mat.uniforms.low.value = colour(a[3], b[3], u);
    const night = Math.min(1, Math.max(0, (t - 120) / 28));
    hemi.intensity = lerp(1.35, 0.8, night);
    sun.intensity = lerp(2.4, 0.9, night);
    sun.color.set(colour(0xffd8a0, 0xb0a0ff, night));
    sky.sun.visible = sky.halo.visible = night < 0.7;
    ferris.hub.rotation.z = -t * 0.12;
    ferris.gondolas.forEach((g) => { g.rotation.z = t * 0.12; });
    ferris.bulbs.forEach((b2, j) => { b2.visible = ((Math.floor(t * 4) + j) % 2 === 0) || night > 0.3; });
    mela.lights.forEach((l, j) => { l.visible = night > 0.1 || (Math.floor(t * 2.8 + j) % 3 !== 0); l.scale.setScalar(1 + 0.4 * Math.abs(Math.sin(ctx.bt * Math.PI + j))); });
    // dust motes
    const mp = motes.geometry.attributes.position, r = rng(5);
    for (let n = 0; n < 90; n++) mp.setXYZ(n, (r() - 0.5) * 36 + Math.sin(t * 0.4 + n) * 0.8, 0.5 + r() * 7 + Math.sin(t * 0.6 + n * 2) * 0.4, 12 - r() * 26);
    mp.needsUpdate = true;
    // fireworks from the second chorus on, one burst per bar
    const fp = fw.geometry.attributes.position;
    let n = 0;
    if (t > 117) {
      const bar = 240 / ctx.bpm;
      const first = Math.floor((t - 117) / bar) - 3;
      for (let bi = Math.max(0, first); bi <= first + 3; bi++) {
        const t0 = 117 + bi * bar, age = t - t0;
        if (age < 0 || age > 2.4) continue;
        const rr = rng(900 + bi);
        const cx = (rr() - 0.5) * 40, cy = 14 + rr() * 8, cz = -28 - rr() * 14;
        for (let p = 0; p < 90 && n < 700; p++, n++) {
          const th = rr() * Math.PI * 2, ph = Math.acos(2 * rr() - 1), sp = 4 + rr() * 5;
          fp.setXYZ(n, cx + Math.sin(ph) * Math.cos(th) * sp * age * 0.9, cy + Math.cos(ph) * sp * age * 0.9 - 2.2 * age * age, cz + Math.sin(ph) * Math.sin(th) * sp * age * 0.9);
        }
      }
    }
    for (; n < 700; n++) fp.setXYZ(n, 0, -50, 0);
    fp.needsUpdate = true;
    R.render(scene, camera);
    return R.domElement.toDataURL("image/jpeg", 0.92);
  },
};
