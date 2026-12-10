// Headless entry point: window.diorama.init(options) then window.diorama.frame(i) -> JPEG data URL.
import { THREE } from './lib.js';
import blockparty from './blockparty.js';
import matchday from './matchday.js';
import grandprix from './grandprix.js';
import harbour from './harbour.js';
import { HERITAGE } from './heritage/index.js';

const TEMPLATES = { ...HERITAGE, blockparty, matchday, grandprix, harbour };
let state;

function lights(scene, dim = 1) {
  scene.add(new THREE.HemisphereLight('#ffffff', '#8a7a66', 1.7 * dim));
  const sun = new THREE.DirectionalLight('#fff1d6', 2.2 * dim);
  sun.position.set(18, 34, 14);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -34, right: 34, top: 34, bottom: -34, far: 90 });
  sun.shadow.bias = -0.0008;
  scene.add(sun);
}

/** Point the camera at the middle of the island from the given compass angle and height. */
function aim(camera, yaw, pitch) {
  const dir = new THREE.Vector3(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
  camera.position.copy(dir.multiplyScalar(120));
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld();
}

/** Orthographic camera sized so the whole footprint fits below the headline. */
function frameCamera(view, width, height) {
  const { w, d, tall, yaw, pitch, low = -3.3, zoom = 1 } = view;
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 400);
  aim(camera, yaw, pitch);
  const bounds = new THREE.Box2();
  for (const x of [-w / 2, w / 2]) for (const y of [low, tall]) for (const z of [-d / 2, d / 2]) {
    const p = new THREE.Vector3(x, y, z).applyMatrix4(camera.matrixWorldInverse);
    bounds.expandByPoint(new THREE.Vector2(p.x, p.y));
  }
  const size = bounds.getSize(new THREE.Vector2());
  const centre = bounds.getCenter(new THREE.Vector2());
  const aspect = width / height;
  const viewH = Math.max(size.y / 0.74, size.x / (0.96 * aspect)) / zoom;
  const viewW = viewH * aspect;
  const lift = viewH * 0.06;
  Object.assign(camera, {
    left: centre.x - viewW / 2, right: centre.x + viewW / 2,
    top: centre.y + viewH / 2 + lift, bottom: centre.y - viewH / 2 + lift,
  });
  camera.updateProjectionMatrix();
  return camera;
}

function headline(ctx, width, height, title, subtitle) {
  const fit = (text, size, weight) => {
    ctx.font = `${weight} ${size}px "Arial Black", "Nirmala UI", sans-serif`;
    const over = ctx.measureText(text).width / (width * 0.9);
    if (over > 1) ctx.font = `${weight} ${size / over}px "Arial Black", "Nirmala UI", sans-serif`;
  };
  ctx.textAlign = 'center';
  ctx.fillStyle = '#ffffff';
  ctx.shadowColor = 'rgba(0,0,0,0.35)';
  ctx.shadowBlur = width * 0.012;
  ctx.shadowOffsetY = width * 0.006;
  fit(title, width * 0.1, 900);
  ctx.fillText(title, width / 2, height * 0.1);
  fit(subtitle, width * 0.038, 700);
  ctx.fillText(subtitle, width / 2, height * 0.135);
  ctx.shadowColor = 'transparent';
}

function init({ template, width, height, fps, seconds, title, subtitle, lang }) {
  const make = TEMPLATES[template];
  if (!make) throw new Error(`unknown template ${template}`);
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setSize(width, height);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.localClippingEnabled = true;
  const scene = new THREE.Scene();
  const built = make(scene, { seconds });
  lights(scene, built.dim);
  const canvas = Object.assign(document.createElement('canvas'), { width, height });
  document.body.appendChild(canvas);
  state = {
    renderer, scene, built, canvas, width, height, fps, seconds,
    camera: frameCamera(built.view, width, height),
    title: title || (lang === 'hi' && built.titleHi) || built.title,
    subtitle: subtitle || (lang === 'hi' && built.subtitleHi) || built.subtitle,
  };
  return built.info;
}

function frame(index) {
  const { renderer, scene, camera, built, canvas, width, height, fps, seconds } = state;
  const t = (index / fps) % seconds;
  // A slow swing of the camera, one full cycle per clip so the loop has no jump.
  const { yaw, pitch } = built.view;
  const view = { yaw: yaw + (built.orbit ?? 0) * Math.sin((t / seconds) * Math.PI * 2), pitch };
  if (built.orbit) aim(camera, view.yaw, view.pitch);
  built.update(t, view);
  renderer.render(scene, camera);
  const ctx = canvas.getContext('2d');
  const sky = ctx.createLinearGradient(0, 0, 0, height);
  sky.addColorStop(0, built.sky[0]);
  sky.addColorStop(1, built.sky[1]);
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, width, height);
  ctx.drawImage(renderer.domElement, 0, 0);
  headline(ctx, width, height, state.title, state.subtitle);
  built.overlay?.(ctx, t, width, height);
  return canvas.toDataURL('image/jpeg', 0.92);
}

window.diorama = { init, frame };
