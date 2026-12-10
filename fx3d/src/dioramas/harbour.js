// Harbour Town: a ferry that boards its passengers, on a sea that pours off the edge of the world.
import { THREE, ball, box, cyl, frac, group, hash, island, lerp, mat, person, pose, smooth, span, swarm, tree, walk } from './lib.js';

const W = 28;
const SHORE = -4;
const FRONT = 20;
const PASSENGERS = 8;
const SEA_Y = 0.25;
const SWELL = [0.07, 0.05]; // wave heights along x and z
const BED = { y: -0.5, h: 0.5 }; // dark block under the surface
const WALLS = ['#ff8a80', '#ffd180', '#fff3b0', '#b9f6ca', '#a7d8ff', '#e1bee7'];
const DOCK = new THREE.Vector3(2.9, 0, 4);

function town(scene) {
  box(scene, W, 0.7, SHORE + 20, '#9ccc65', 0, 0, (SHORE - 20) / 2);
  box(scene, W, 0.9, 1, '#cfc4ad', 0, 0, SHORE - 0.5);
  const ground = 0.7;
  let n = 0;
  for (let row = 0; row < 3; row += 1) {
    for (let col = 0; col < 6; col += 1) {
      n += 1;
      if (hash(n) < 0.14) continue;
      const x = -11 + col * 4.2 + hash(n + 1);
      const z = -17 + row * 4.4 + hash(n + 2);
      const h = 1.4 + hash(n + 3) * 1.8;
      box(scene, 2.4, h, 2.2, WALLS[n % WALLS.length], x, ground, z);
      cyl(scene, 0, 1.9, 1.3, '#b5523b', x, ground + h, z, 4).rotation.y = Math.PI / 4;
      box(scene, 0.45, 0.8, 0.05, '#6d4c41', x, ground, z + 1.12);
      for (const side of [-0.7, 0.7]) box(scene, 0.4, 0.4, 0.05, '#fffde7', x + side, ground + h * 0.55, z + 1.12);
    }
  }
  [[-12.5, -6], [-9, -6], [12, -8], [12.5, -18], [-13, -18], [0, -6.5], [7, -6]]
    .forEach(([x, z], i) => { tree(scene, x, z, 0.9 + hash(i) * 0.4).position.y = ground; });
}

function lighthouse(scene) {
  const x = -11;
  cyl(scene, 2.2, 2.6, 0.8, '#8d8d8d', x, 0, 1, 10);
  for (let i = 0; i < 5; i += 1) cyl(scene, 1.05 - i * 0.09, 1.14 - i * 0.09, 1.1, i % 2 ? '#e63946' : '#ffffff', x, 0.8 + i * 1.1, 1);
  cyl(scene, 0.9, 0.9, 0.2, '#37474f', x, 6.3, 1);
  ball(scene, 0.55, '#ffe66d', x, 7, 1);
  cyl(scene, 0, 0.9, 0.8, '#e63946', x, 7.5, 1);
  const beam = group(scene, x, 7, 1);
  box(beam, 2.4, 0.18, 0.4, '#fff59d', 1.6, -0.09, 0, 0.35);
  return (turn) => { beam.rotation.y = turn; };
}

function sea(scene) {
  const depth = FRONT - SHORE;
  const geo = new THREE.PlaneGeometry(W, depth, 56, 48);
  geo.rotateX(-Math.PI / 2);
  const surface = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ color: '#1e9bd7' }));
  surface.position.set(0, SEA_Y, SHORE + depth / 2);
  surface.receiveShadow = true;
  scene.add(surface);
  box(scene, W, BED.h, depth, '#12719f', 0, BED.y, SHORE + depth / 2);
  const rest = geo.attributes.position.array.slice();
  // The falls: sheets on the front and both sides, with white streaks sliding down them.
  const sheet = (w, d, x, z) => box(scene, w, 6.5, d, '#46c0ee', x, -6.3, z, 0.55);
  sheet(W + 0.2, 0.2, 0, FRONT + 0.1);
  for (const side of [-1, 1]) sheet(0.2, depth, side * (W / 2 + 0.1), SHORE + depth / 2);
  const streaks = swarm(scene, 420, '#e1f7ff', 0.85);
  const mist = swarm(scene, 260, '#ffffff', 0.6);
  const lip = (i) => {
    const along = hash(i);
    if (i % 2 === 0) return [-W / 2 + along * W, FRONT + 0.25, 0, 1];
    const side = i % 4 === 1 ? -1 : 1;
    return [side * (W / 2 + 0.25), SHORE + along * depth, side, 0];
  };

  return (u, loops) => {
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i += 1) {
      const x = rest[i * 3];
      const z = rest[i * 3 + 2];
      pos.array[i * 3 + 1] = SWELL[0] * Math.sin(x * 0.8 + u * Math.PI * 2 * loops) + SWELL[1] * Math.sin(z * 1.1 + u * Math.PI * 4 * loops);
    }
    pos.needsUpdate = true;
    geo.computeVertexNormals();
    for (let i = 0; i < 420; i += 1) {
      const [x, z] = lip(i);
      const fall = frac(hash(i + 7) + u * loops * 4);
      streaks.set(i, x, 0.3 - fall * fall * 6.6, z, 0.12, 0.4 + fall * 0.9, 0.12);
    }
    for (let i = 0; i < 260; i += 1) {
      const [x, z, outX, outZ] = lip(i + 1000);
      const k = frac(hash(i + 11) + u * loops * 2);
      mist.set(i, x + outX * k * 1.4, -6.2 + Math.sin(k * Math.PI) * 1.1, z + outZ * k * 1.4, (1 - k) * 0.5);
    }
    streaks.commit();
    mist.commit();
  };
}

function ferry(scene) {
  const boat = group(scene);
  box(boat, 2.8, 0.9, 6, '#ffffff', 0, 0, 0);
  box(boat, 2.9, 0.35, 6.1, '#e63946', 0, 0, 0);
  cyl(boat, 0, 1.4, 1.6, '#ffffff', 0, 0.1, 3.7, 4).rotation.x = Math.PI / 2;
  box(boat, 2.2, 1.1, 1.8, '#fffde7', 0, 0.9, -1.9);
  box(boat, 2.4, 0.2, 2, '#1d3557', 0, 2, -1.9);
  cyl(boat, 0.35, 0.4, 1.1, '#e63946', 0, 2.2, -2.2);
  for (const side of [-1.35, 1.35]) box(boat, 0.1, 0.45, 3.6, '#1d3557', side, 0.9, 0.8);
  return boat;
}

function pier(scene) {
  box(scene, 2.2, 0.22, 10, '#a1745a', 0, 0.65, SHORE + 4.6);
  for (let z = SHORE + 1; z < 6; z += 2) for (const x of [-1, 1]) cyl(scene, 0.14, 0.14, 1.2, '#6d4c41', x, 0, z, 8);
  return box(scene, 1.8, 0.12, 0.9, '#d7ccc8', 1.55, 0.86, 3.6);
}

// Fraction of the clip: board, sail a loop, come home, step off.
function voyage(u) {
  return smooth(span(u, 0.38, 0.88));
}

function sailingRoute() {
  const points = [[DOCK.x, DOCK.z], [3.4, 9], [8.5, 12.5], [8, 16.5], [1, 17], [-5.5, 14], [-5.5, 8], [-2, 4], [1.5, 0.5], [3, 1]];
  return new THREE.CatmullRomCurve3(points.map(([x, z]) => new THREE.Vector3(x, 0, z)), true, 'centripetal');
}

function extras(scene) {
  const yachts = [[9.5, 2, '#ffbe0b'], [-9, 17, '#8338ec'], [11, 8, '#06d6a0']].map(([x, z, color]) => {
    const yacht = group(scene, x, 0.3, z);
    box(yacht, 0.8, 0.35, 2, '#6d4c41', 0, 0, 0);
    box(yacht, 0.08, 2.4, 0.08, '#ffffff', 0, 0.3, 0);
    cyl(yacht, 0, 0.8, 1.8, color, 0, 0.8, 0, 3);
    return yacht;
  });
  const gulls = Array.from({ length: 7 }, (_, i) => {
    const gull = group(scene);
    gull.wings = [-1, 1].map((side) => {
      const wing = group(gull);
      box(wing, 0.6, 0.06, 0.2, '#ffffff', side * 0.3, 0, 0);
      return { wing, side };
    });
    gull.phase = i / 7;
    return gull;
  });
  return (u, loops) => {
    yachts.forEach((yacht, i) => {
      yacht.position.y = 0.3 + Math.sin(u * Math.PI * 2 * loops + i * 2) * 0.12;
      yacht.rotation.z = Math.sin(u * Math.PI * 2 * loops + i) * 0.09;
    });
    gulls.forEach((gull, i) => {
      const a = (u + gull.phase) * Math.PI * 2;
      gull.position.set(Math.cos(a) * (6 + i) - 2, 7 + Math.sin(a * 3) * 0.6, Math.sin(a) * (7 + i * 0.5) + 3);
      gull.rotation.y = -a;
      gull.wings.forEach(({ wing, side }) => { wing.rotation.z = side * Math.sin(u * Math.PI * 2 * loops * 8 + i) * 0.6; });
    });
  };
}

export default function harbour(scene, { seconds }) {
  island(scene, W, 40, '#6d4c41', '#6d4c41').visible = false; // the sea replaces the top slab
  town(scene);
  const beam = lighthouse(scene);
  const water = sea(scene);
  const ramp = pier(scene);
  const boat = ferry(scene);
  const route = sailingRoute();
  const others = extras(scene);
  const wake = swarm(scene, 40, '#ffffff', 0.7);
  const riders = Array.from({ length: PASSENGERS }, (_, i) => ({
    man: person(scene, WALLS[i % WALLS.length], i + 70, 0.9),
    queue: [(i % 2) * 0.5 - 0.25, 0.87, 2.4 - i * 0.9],
    seat: [(i % 2 ? 0.6 : -0.6), 0.9, 2.6 - Math.floor(i / 2) * 0.95],
  }));
  const loops = Math.max(1, Math.round(seconds / 4));

  return {
    title: 'HARBOUR TOWN',
    subtitle: 'all aboard at the edge of the world',
    sky: ['#5b5fc7', '#ffc3a0'],
    view: { w: W + 2, d: 42, tall: 8, yaw: 0.4, pitch: 0.7, low: -6.5 },
    info: { ferries: 1, passengers: riders.length, seabedHidden: BED.y + BED.h < SEA_Y - SWELL[0] - SWELL[1] },
    update(t) {
      const u = t / seconds;
      water(u, loops);
      beam(u * Math.PI * 2 * loops);
      others(u, loops);
      const k = voyage(u);
      const at = route.getPointAt(k % 1);
      const dir = route.getTangentAt(k % 1);
      const bob = 0.3 + Math.sin(u * Math.PI * 2 * loops * 2) * 0.07;
      boat.position.set(at.x, bob, at.z);
      boat.rotation.y = Math.atan2(dir.x, dir.z);
      boat.updateMatrixWorld();
      ramp.visible = u < 0.37 || u > 0.89;
      riders.forEach(({ man, queue, seat }, i) => {
        const on = smooth(span(u, 0.02 + i * 0.03, 0.14 + i * 0.03));
        const off = smooth(span(u, 0.89 + i * 0.004, 0.97 + i * 0.004));
        const deck = boat.localToWorld(new THREE.Vector3(...seat));
        const home = [deck.x, deck.y, deck.z];
        if (on < 1) {
          walk(man, queue, [DOCK.x + seat[0], 1.2, DOCK.z + seat[2]], on, 4);
        } else if (off > 0) {
          walk(man, [DOCK.x + seat[0], 1.2, DOCK.z + seat[2]], queue, off, 4);
        } else {
          man.position.set(...home);
          man.rotation.y = boat.rotation.y;
          pose(man, 0, i % 3 === 0 ? 0.6 + 0.4 * Math.sin(t * 7) : 0);
        }
      });
      const moving = k > 0.01 && k < 0.99;
      for (let i = 0; i < 40; i += 1) {
        const back = voyage(u - 0.004 * (Math.floor(i / 2) + 1)) % 1;
        const p = route.getPointAt(back);
        const side = (i % 2 ? 1 : -1) * (0.5 + i * 0.045);
        const d = route.getTangentAt(back);
        wake.set(i, p.x - d.z * side, 0.45, p.z + d.x * side, moving ? lerp(0.45, 0.08, i / 40) : 0, 0.05, moving ? lerp(0.45, 0.08, i / 40) : 0);
      }
      wake.commit();
    },
  };
}
