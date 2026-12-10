// Grand Prix: ten cars that brake for corners, with three of them making a pit stop.
import { THREE, ball, box, cyl, group, hash, island, mat, person, pose, tree } from './lib.js';

const CIRCUIT = [[11, 14], [11, 0], [11, -14], [8, -19], [2, -19], [-2, -14], [-1, -8], [-6, -4], [-11, -9],
  [-11, -1], [-9, 5], [-3, 6], [-2, 11], [-8, 13], [-10, 18], [-3, 20], [6, 20], [10, 18]];
const PIT = [[11, 16], [9.6, 13], [7.6, 10], [7.6, 0], [7.6, -10], [9.6, -13], [11, -15.5]];
const PAINT = ['#e63946', '#ffbe0b', '#3a86ff', '#06d6a0', '#8338ec', '#fb5607', '#ffffff', '#ff4d8d', '#222831', '#00b4d8'];
const STOPS = [ { car: 1, box: 0.34 }, { car: 4, box: 0.5 }, { car: 7, box: 0.66 } ];
const SAMPLES = 800;
const TOP_SPEED = 21;
const PIT_SPEED = 8;
const ACCEL = 10;
const BRAKE = 20;
const GRIP = 24;

function path(points, closed) {
  const curve = new THREE.CatmullRomCurve3(points.map(([x, z]) => new THREE.Vector3(x, 0, z)), closed, 'centripetal');
  return { curve, length: curve.getLength() };
}

/** Speed at each sample: corner limit, then what braking and acceleration allow. */
function speedProfile({ curve, length }) {
  const ds = length / SAMPLES;
  const v = Array.from({ length: SAMPLES }, (_, i) => {
    const a = curve.getTangentAt(i / SAMPLES);
    const b = curve.getTangentAt(((i + 6) % SAMPLES) / SAMPLES);
    const bend = a.angleTo(b) / (6 * ds);
    return Math.min(TOP_SPEED, Math.sqrt(GRIP / Math.max(bend, 1e-3)));
  });
  for (let n = 2 * SAMPLES; n > 0; n -= 1) {
    const i = n % SAMPLES;
    v[i] = Math.min(v[i], Math.sqrt(v[(i + 1) % SAMPLES] ** 2 + 2 * BRAKE * ds));
  }
  for (let n = 0; n < 2 * SAMPLES; n += 1) {
    const i = (n + 1) % SAMPLES;
    v[i] = Math.min(v[i], Math.sqrt(v[n % SAMPLES] ** 2 + 2 * ACCEL * ds));
  }
  return v;
}

function nearest(track, x, z) {
  let best = 0;
  let bestD = Infinity;
  for (let i = 0; i < SAMPLES; i += 1) {
    const p = track.curve.getPointAt(i / SAMPLES);
    const d = (p.x - x) ** 2 + (p.z - z) ** 2;
    if (d < bestD) { bestD = d; best = i; }
  }
  return (best / SAMPLES) * track.length;
}

/** Drive every car through the whole clip once, so any frame can be looked up. */
function simulate(track, pit, profile, seconds) {
  const dt = 1 / 120;
  const entry = nearest(track, ...PIT[0]);
  const exit = nearest(track, ...PIT[PIT.length - 1]);
  const speedAt = (s) => profile[Math.floor((s / track.length) * SAMPLES) % SAMPLES];
  return PAINT.map((_, car) => {
    const stop = STOPS.find((candidate) => candidate.car === car);
    // Pitting cars start just before pit entry, spaced so their stops happen one after another.
    const start = stop ? entry - 6 - STOPS.indexOf(stop) * 16 : entry + 12 + car * 6.5;
    const state = { s: (start + track.length) % track.length, pit: null, wait: 1.5, served: false };
    const pace = 0.9 + hash(car + 3) * 0.12;
    const frames = [];
    for (let step = 0; step <= Math.ceil(seconds / dt); step += 1) {
      let braking = false;
      if (state.pit === null) {
        const v = speedAt(state.s) * pace;
        braking = speedAt((state.s + 1.2) % track.length) < speedAt(state.s) - 0.05;
        const next = state.s + v * dt;
        if (stop && !state.served && state.s <= entry && next > entry) state.pit = 0;
        state.s = next % track.length;
      } else {
        const boxAt = stop.box * pit.length;
        if (!state.served && state.pit >= boxAt) {
          state.wait -= dt;
          braking = true;
          if (state.wait <= 0) state.served = true;
        } else {
          state.pit += PIT_SPEED * dt;
        }
        if (state.pit >= pit.length) { state.pit = null; state.s = exit; }
      }
      if (step % 2 === 0) {
        frames.push({ s: state.s, pit: state.pit, braking, stopped: state.pit !== null && braking });
      }
    }
    return frames;
  });
}

function ribbon(scene, { curve }, width, color, y, closed) {
  const pts = [];
  const index = [];
  const steps = 400;
  for (let i = 0; i <= steps; i += 1) {
    const u = closed ? (i % steps) / steps : i / steps;
    const p = curve.getPointAt(u);
    const t = curve.getTangentAt(u);
    const side = new THREE.Vector3(-t.z, 0, t.x).normalize().multiplyScalar(width / 2);
    pts.push(p.x + side.x, y, p.z + side.z, p.x - side.x, y, p.z - side.z);
    if (i < steps) {
      const a = i * 2;
      index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  geo.setIndex(index);
  geo.computeVertexNormals();
  const material = mat(color).clone();
  material.side = THREE.DoubleSide;
  const mesh = new THREE.Mesh(geo, material);
  mesh.receiveShadow = true;
  scene.add(mesh);
}

function kerbs(scene, track, profile) {
  for (let i = 0; i < SAMPLES; i += 8) {
    if (profile[i] > TOP_SPEED * 0.7) continue;
    const p = track.curve.getPointAt(i / SAMPLES);
    const t = track.curve.getTangentAt(i / SAMPLES);
    for (const side of [-1, 1]) {
      const kerb = box(scene, 0.3, 0.14, 0.45, (i / 8) % 2 ? '#e63946' : '#ffffff', p.x - t.z * side * 1.55, 0, p.z + t.x * side * 1.55);
      kerb.rotation.y = Math.atan2(t.x, t.z);
    }
  }
}

function raceCar(scene, color) {
  const car = group(scene);
  const body = group(car);
  box(body, 0.7, 0.28, 1.5, color, 0, 0.18, 0);
  box(body, 0.34, 0.2, 0.6, color, 0, 0.18, 1.0);
  box(body, 1.1, 0.08, 0.28, '#222831', 0, 0.16, 1.28);
  box(body, 1.0, 0.1, 0.3, color, 0, 0.66, -0.8);
  ball(body, 0.17, '#fff4e0', 0, 0.55, -0.05);
  for (const x of [-0.5, 0.5]) for (const z of [-0.55, 0.7]) {
    const wheel = cyl(body, 0.25, 0.25, 0.26, '#17191f', x, 0, z, 10);
    wheel.rotation.z = Math.PI / 2;
    wheel.position.y = 0.25;
  }
  const lamp = box(car, 0.5, 0.18, 0.1, '#ff1f1f', 0, 0.38, -0.8);
  lamp.material = new THREE.MeshBasicMaterial({ color: '#ff1f1f' });
  return { car, lamp };
}

function trackside(scene, pit) {
  box(scene, 2, 1.8, 15, '#d9dde8', 4.9, 0, 0);
  box(scene, 2.6, 0.2, 15.6, '#e63946', 4.9, 1.8, 0);
  const crews = STOPS.map((stop) => {
    const at = pit.curve.getPointAt(stop.box);
    box(scene, 1.4, 0.02, 2.4, PAINT[stop.car], at.x, 0.09, at.z);
    return [[-1.1, 0.7], [-1.1, -0.7], [1.1, 0.7], [1.1, -0.7]].map(([dx, dz], i) => {
      const man = person(scene, PAINT[stop.car], stop.car * 10 + i, 0.75);
      return { man, at, dx, dz };
    });
  });
  for (let row = 0; row < 4; row += 1) {
    box(scene, 0.8, 0.5 + row * 0.5, 16, '#8d93a8', 13.8 + row * 0.8, 0, 0);
    for (let i = 0; i < 26; i += 1) ball(scene, 0.24, PAINT[(row * 7 + i * 3) % 10], 13.8 + row * 0.8, 0.75 + row * 0.5, -7.6 + i * 0.6);
  }
  const startLine = 15.2;
  for (let i = 0; i < 12; i += 1) box(scene, 0.25, 0.02, 0.5, i % 2 ? '#ffffff' : '#17191f', 9.6 + i * 0.25, 0.1, startLine);
  for (const x of [9.1, 12.9]) box(scene, 0.25, 3.4, 0.25, '#c8ccd8', x, 0, startLine);
  box(scene, 4.2, 0.7, 0.3, '#17191f', 11, 3.1, startLine);
  [[-13, -17], [-12, -14], [-6, -17], [-5, 1], [0, 1], [3, -3], [2, 9], [3, 15], [-4, 16], [-13, 10], [-13, 14], [14, -18], [14, 17], [-7, -11]]
    .forEach(([x, z], i) => tree(scene, x, z, 0.9 + hash(i) * 0.7));
  return crews;
}

export default function grandprix(scene, { seconds }) {
  island(scene, 31, 46, '#7fc66b');
  const track = path(CIRCUIT, true);
  const pit = path(PIT, false);
  const profile = speedProfile(track);
  ribbon(scene, track, 3, '#4b5063', 0.05, true);
  ribbon(scene, pit, 1.9, '#6b7186', 0.07, false);
  kerbs(scene, track, profile);
  const crews = trackside(scene, pit);
  const cars = PAINT.map((color) => raceCar(scene, color));
  const runs = simulate(track, pit, profile, seconds);

  return {
    title: 'GRAND PRIX',
    subtitle: '10 cars  •  late braking  •  pit stops',
    sky: ['#2193b0', '#bdf0f5'],
    view: { w: 31, d: 46, tall: 4, yaw: 0.36, pitch: 0.84 },
    info: { cars: cars.length, pitStops: STOPS.length },
    update(t) {
      const frame = Math.min(runs[0].length - 1, Math.round(t * 60));
      cars.forEach(({ car, lamp }, i) => {
        const now = runs[i][frame];
        const route = now.pit === null ? track : pit;
        const u = Math.min(0.9999, (now.pit ?? now.s) / route.length);
        const p = route.curve.getPointAt(u);
        const dir = route.curve.getTangentAt(u);
        const lane = now.pit === null ? (i % 2 ? 0.6 : -0.6) : 0;
        car.position.set(p.x - dir.z * lane, 0.08, p.z + dir.x * lane);
        car.rotation.y = Math.atan2(dir.x, dir.z);
        lamp.visible = now.braking;
      });
      STOPS.forEach((stop, k) => {
        const busy = runs[stop.car][frame].stopped;
        crews[k].forEach(({ man, at, dx, dz }, j) => {
          const reach = busy ? 0.55 : 1;
          man.position.set(at.x + dx * reach, 0.08, at.z + dz * reach);
          man.rotation.y = dx > 0 ? -Math.PI / 2 : Math.PI / 2;
          pose(man, busy ? Math.sin(t * 22 + j) * 0.5 : 0, 0);
        });
      });
    },
  };
}
