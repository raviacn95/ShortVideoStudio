// Transparent 3D overlays for reels: Three.js scene, Rapier physics, postprocessing bloom.
// Deterministic: physics steps exactly 1/fps per frame, randomness comes from a seeded mulberry32,
// and nothing reads the wall clock, so frame i is identical on every render.
import * as THREE from "three";
import RAPIER from "@dimforge/rapier3d-compat";
import { BloomEffect, EffectComposer, EffectPass, RenderPass } from "postprocessing";

const FOV = 35;
const CAMERA_Z = 20;

function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function textCard(text, colour) {
  const canvas = document.createElement("canvas");
  canvas.width = 1024;
  canvas.height = 300;
  const g = canvas.getContext("2d");
  g.fillStyle = colour;
  g.fillRect(0, 0, canvas.width, canvas.height);
  g.strokeStyle = "#ffd34d";
  g.lineWidth = 14;
  g.strokeRect(10, 10, canvas.width - 20, canvas.height - 20);
  g.fillStyle = "#ffffff";
  g.font = "bold 170px 'Nirmala UI', 'Mangal', sans-serif"; // browser text shaping handles Devanagari conjuncts
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.shadowColor = "rgba(0,0,0,0.55)";
  g.shadowBlur = 18;
  g.fillText(text, canvas.width / 2, canvas.height / 2 + 10);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

// Title: a thick card drops from above, tumbles, lands on an invisible shelf and settles.
function buildTitle(ctx, opts) {
  const { scene, world, rand, halfH } = ctx;
  const w = 6.2, h = w * 300 / 1024, d = 0.5;
  const face = new THREE.MeshStandardMaterial({ map: textCard(opts.text || "", "#c81e1e"), roughness: 0.35, metalness: 0.1 });
  const edge = new THREE.MeshStandardMaterial({ color: "#ffb31a", roughness: 0.25, metalness: 0.8, emissive: "#5a2a00" });
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), [edge, edge, edge, edge, face, edge]);
  scene.add(mesh);
  const shelfY = halfH * 0.52; // card rests in the upper third, above the captions
  world.createCollider(RAPIER.ColliderDesc.cuboid(20, 0.5, 20).setTranslation(0, shelfY - h / 2 - 0.5, 0).setRestitution(0.35));
  const body = world.createRigidBody(
    RAPIER.RigidBodyDesc.dynamic()
      .setTranslation(0, halfH + h * 2, 0)
      .setRotation(new THREE.Quaternion().setFromEuler(new THREE.Euler(0.35, 0, (rand() - 0.5) * 0.5)))
      .setLinvel(0, -14, 0)
      .setAngularDamping(3.5)
      .setLinearDamping(0.3)
      .enabledRotations(true, false, true)
      .enabledTranslations(false, true, false), // falls straight down onto the shelf, stays centred
  );
  world.createCollider(RAPIER.ColliderDesc.cuboid(w / 2, h / 2, d / 2).setRestitution(0.35).setFriction(0.9), body);
  ctx.links.push([mesh, body]);
  // Upright spring: pulls the card back to face the camera after the bounce.
  ctx.forces.push(() => {
    const r = body.rotation();
    const q = new THREE.Quaternion(r.x, r.y, r.z, r.w);
    const e = new THREE.Euler().setFromQuaternion(q);
    body.applyTorqueImpulse({ x: -e.x * 0.9, y: 0, z: -e.z * 0.9 }, true);
  });
}

// Petals: a burst of marigold petals thrown up from the frame centre, falling and piling at the bottom.
function buildPetals(ctx, opts) {
  const { scene, world, rand, halfH, halfW } = ctx;
  const count = opts.count || 140;
  const colours = ["#ff8c00", "#ffa500", "#ffb000", "#ff7a00", "#ffcc33"];
  const geo = new THREE.CylinderGeometry(0.22, 0.16, 0.05, 10);
  const mats = colours.map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.55, emissive: c, emissiveIntensity: 0.25 }));
  world.createCollider(RAPIER.ColliderDesc.cuboid(30, 0.5, 30).setTranslation(0, -halfH - 0.2, 0));
  for (const x of [-halfW - 0.5, halfW + 0.5]) world.createCollider(RAPIER.ColliderDesc.cuboid(0.5, 40, 30).setTranslation(x, 0, 0));
  for (let i = 0; i < count; i++) {
    const mesh = new THREE.Mesh(geo, mats[i % mats.length]);
    const s = 0.7 + rand() * 0.7;
    mesh.scale.set(s, 1, s);
    scene.add(mesh);
    const angle = rand() * Math.PI * 2;
    const speed = 6 + rand() * 9;
    const body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic()
        .setTranslation((rand() - 0.5) * 1.2, halfH * 0.15 + (rand() - 0.5), (rand() - 0.5) * 2)
        .setRotation(new THREE.Quaternion().setFromEuler(new THREE.Euler(rand() * 6, rand() * 6, rand() * 6)))
        .setLinvel(Math.cos(angle) * speed * 0.6, Math.abs(Math.sin(angle)) * speed + 3, (rand() - 0.5) * 3)
        .setAngvel({ x: (rand() - 0.5) * 20, y: (rand() - 0.5) * 20, z: (rand() - 0.5) * 20 })
        .setLinearDamping(1.6) // air drag: petals flutter instead of dropping like stones
        .setAngularDamping(0.4),
    );
    world.createCollider(RAPIER.ColliderDesc.cylinder(0.025, 0.2 * s).setDensity(0.4).setFriction(0.8).setRestitution(0.1), body);
    ctx.links.push([mesh, body]);
  }
  ctx.gravity = -9.81 * 0.7;
}

const BUILDERS = { title: buildTitle, petals: buildPetals };

let state = null;

async function init(opts) {
  await RAPIER.init();
  const { width, height } = opts;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(1);
  renderer.setSize(width, height);
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  document.body.appendChild(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(FOV, width / height, 0.1, 100);
  camera.position.set(0, 0, CAMERA_Z);
  const halfH = CAMERA_Z * Math.tan((FOV / 2) * Math.PI / 180);
  const halfW = halfH * width / height;
  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight("#fff6e0", "#402010", 1.6));
  const key = new THREE.DirectionalLight("#ffffff", 2.4);
  key.position.set(3, 6, 10);
  scene.add(key);
  const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  world.timestep = 1 / opts.fps;
  const ctx = { scene, world, rand: mulberry32(opts.seed || 7), halfH, halfW, links: [], forces: [], gravity: -9.81 };
  BUILDERS[opts.effect](ctx, opts);
  world.gravity = { x: 0, y: ctx.gravity, z: 0 };
  const composer = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType, alpha: true });
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(new EffectPass(camera, new BloomEffect({ intensity: 1.1, luminanceThreshold: 0.55, luminanceSmoothing: 0.2, mipmapBlur: true })));
  state = { ...ctx, renderer, camera, composer, frame: -1 };
  return { halfH, halfW };
}

function frame(i) {
  // Step physics up to frame i at exactly 1/fps per step (never wall-clock delta).
  while (state.frame < i) {
    for (const f of state.forces) f();
    state.world.step();
    state.frame += 1;
  }
  for (const [mesh, body] of state.links) {
    const p = body.translation();
    const r = body.rotation();
    mesh.position.set(p.x, p.y, p.z);
    mesh.quaternion.set(r.x, r.y, r.z, r.w);
  }
  state.composer.render();
  return state.renderer.domElement.toDataURL("image/png");
}

window.fx = { init, frame };
