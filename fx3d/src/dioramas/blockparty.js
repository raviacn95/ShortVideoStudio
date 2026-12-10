// Block Party: street hoops, a pool diver and a ferris wheel.
import { THREE, ball, box, clamp01, cyl, group, hash, island, lerp, mat, person, pose, smooth, span, swarm, tree, walk, frac } from './lib.js';

const BRIGHT = ['#ff5d73', '#ffc43d', '#36c5f0', '#7bd88f', '#b388ff', '#ff924c'];
const CABINS = 10;
const WHEEL = { x: -2, y: 7.6, z: -13, r: 6 };

function ferrisWheel(scene) {
  const hub = group(scene, WHEEL.x, WHEEL.y, WHEEL.z);
  const rim = group(hub);
  for (const depth of [-0.5, 0.5]) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(WHEEL.r, 0.14, 8, 48), mat('#f4f4f8'));
    ring.position.z = depth;
    ring.castShadow = true;
    rim.add(ring);
    for (let i = 0; i < CABINS; i += 1) {
      const spoke = group(rim, 0, 0, depth);
      spoke.rotation.z = (i / CABINS) * Math.PI * 2;
      box(spoke, 0.1, WHEEL.r, 0.1, '#d9d9e3');
    }
  }
  ball(hub, 0.6, '#ff5d73');
  const cabins = Array.from({ length: CABINS }, (_, i) => {
    const cabin = group(hub);
    box(cabin, 1.2, 0.8, 0.9, BRIGHT[i % BRIGHT.length], 0, -1.15, 0);
    box(cabin, 1.35, 0.18, 1.05, '#ffffff', 0, -0.3, 0);
    ball(cabin, 0.18, '#f2c29b', 0, -0.2, 0.35);
    return cabin;
  });
  for (const side of [-1, 1]) for (const depth of [-1.1, 1.1]) {
    const leg = box(scene, 0.35, WHEEL.y + 0.4, 0.35, '#8f95b2', WHEEL.x + side * 2.1, 0, WHEEL.z + depth);
    leg.rotation.z = side * 0.26;
  }
  return (turn) => {
    rim.rotation.z = turn;
    cabins.forEach((cabin, i) => {
      const a = turn + (i / CABINS) * Math.PI * 2 + Math.PI / 2;
      cabin.position.set(Math.cos(a) * WHEEL.r, Math.sin(a) * WHEEL.r, 0);
    });
  };
}

function pool(scene) {
  const x = -4.5;
  const z = -1;
  box(scene, 9.4, 0.5, 8.4, '#e8e2d4', x, 0, z);
  box(scene, 8, 0.52, 7, '#2fb9e8', x, 0.02, z);
  for (let i = 0; i < 6; i += 1) box(scene, 1.4, 0.02, 0.12, '#9fe3fa', x - 2.8 + hash(i) * 5.6, 0.54, z - 2.8 + hash(i + 9) * 5.6);
  box(scene, 0.35, 3.4, 0.35, '#9aa0b8', x - 4.8, 0, z);
  box(scene, 3.8, 0.2, 1, '#ffffff', x - 3.1, 3.4, z);
  for (let i = 0; i < 8; i += 1) box(scene, 0.12, 0.08, 0.9, '#9aa0b8', x - 5.2, 0.4 + i * 0.4, z);
  const diver = person(scene, '#ff5d73', 3);
  const drops = swarm(scene, 70, '#e8fbff');
  const entry = [x + 0.6, 0.5, z];

  return (p) => {
    const board = 3.6;
    diver.visible = true;
    diver.rotation.set(0, Math.PI / 2, 0);
    if (p < 0.34) {
      walk(diver, [x - 4.4, board, z], [x - 1.5, board, z], p / 0.34, 3);
    } else if (p < 0.46) {
      const k = (p - 0.34) / 0.12;
      diver.position.set(x - 1.5, board + Math.abs(Math.sin(k * Math.PI * 2)) * 0.7, z);
      pose(diver, 0, 1);
    } else if (p < 0.62) {
      const k = (p - 0.46) / 0.16;
      diver.position.set(lerp(x - 1.5, entry[0], k), lerp(board, -0.9, k * k) + Math.sin(k * Math.PI) * 2.4, z);
      diver.rotation.set(0, 0, -smooth(k) * Math.PI * 3);
      pose(diver, 0, 1);
    } else if (p < 0.82) {
      diver.visible = false;
    } else {
      diver.position.set(lerp(entry[0], x - 4.6, (p - 0.82) / 0.18), -0.35, z);
      diver.rotation.set(0, -Math.PI / 2, 0);
      pose(diver, 0, 0.6 + 0.4 * Math.sin(p * 90));
    }
    const s = span(p, 0.6, 0.84);
    for (let i = 0; i < 70; i += 1) {
      const a = hash(i) * Math.PI * 2;
      const reach = (0.4 + hash(i + 80) * 2) * s;
      const lift = (1.5 + hash(i + 40) * 3.5) * 4 * s * (1 - s);
      const size = s > 0 && s < 1 ? 0.22 * (1 - s) + 0.05 : 0;
      drops.set(i, entry[0] + Math.cos(a) * reach, 0.55 + lift, entry[2] + Math.sin(a) * reach, size);
    }
    drops.commit();
  };
}

function hoops(scene) {
  const z = 11.5;
  box(scene, 17, 0.08, 10, '#d9764a', -0.5, 0, z);
  for (const [w, d, x, dz] of [[17, 0.12, -0.5, -4.8], [17, 0.12, -0.5, 4.8], [0.12, 9.6, -8.8, 0], [0.12, 9.6, 7.8, 0], [0.12, 9.6, -0.5, 0]]) {
    box(scene, w, 0.02, d, '#fff4e0', x, 0.08, z + dz);
  }
  cyl(scene, 0.16, 0.2, 3.8, '#4a4f66', 7.6, 0, z);
  box(scene, 0.18, 1.5, 2.2, '#ffffff', 7.3, 3.2, z);
  const hoop = new THREE.Mesh(new THREE.TorusGeometry(0.55, 0.07, 8, 24), mat('#ff4d2e'));
  hoop.rotation.x = Math.PI / 2;
  hoop.position.set(6.65, 3.4, z);
  scene.add(hoop);
  const net = new THREE.Mesh(new THREE.CylinderGeometry(0.52, 0.34, 0.7, 12, 3, true),
    new THREE.MeshBasicMaterial({ color: '#ffffff', wireframe: true }));
  net.position.set(6.65, 3.02, z);
  scene.add(net);
  const spots = [[1.5, z - 2.4], [0.5, z + 1.2], [2.2, z + 3]];
  const players = spots.map(([px, pz], i) => {
    const p = person(scene, i === 1 ? '#ffc43d' : '#5a4bda', i + 11, 1.25);
    p.position.set(px, 0.08, pz);
    p.rotation.y = Math.atan2(6.65 - px, z - pz);
    return p;
  });
  const rock = ball(scene, 0.32, '#ff8c2b');

  return (shots) => {
    const turn = Math.floor(shots) % 3;
    const p = frac(shots);
    const from = spots[turn];
    const next = spots[(turn + 1) % 3];
    const jump = Math.sin(span(p, 0.32, 0.55) * Math.PI) * 1.1;
    players.forEach((player, i) => {
      player.position.y = 0.08 + (i === turn ? jump : jump * 0.35);
      pose(player, 0, i === turn ? span(p, 0.28, 0.42) * (1 - span(p, 0.6, 0.75)) : 0.15);
    });
    if (p < 0.32) {
      rock.position.set(from[0] + 0.6, 0.4 + Math.abs(Math.sin((p / 0.32) * Math.PI * 3)) * 1.1, from[1]);
    } else if (p < 0.42) {
      rock.position.set(from[0] + 0.3, lerp(1.2, 2.9, span(p, 0.32, 0.42)) + jump * 0.4, from[1]);
    } else if (p < 0.68) {
      const k = (p - 0.42) / 0.26;
      rock.position.set(lerp(from[0], 6.65, k), lerp(3.2, 3.6, k) + Math.sin(k * Math.PI) * 2.6, lerp(from[1], z, k));
    } else if (p < 0.78) {
      rock.position.set(6.65, lerp(3.6, 0.4, smooth((p - 0.68) / 0.1)), z);
    } else {
      const k = (p - 0.78) / 0.22;
      rock.position.set(lerp(6.65, next[0] + 0.6, k), 0.4 + Math.sin(k * Math.PI) * 1.6, lerp(z, next[1], k));
    }
    net.scale.x = net.scale.z = 1 + Math.sin(span(p, 0.66, 0.84) * Math.PI) * 0.3;
  };
}

function street(scene) {
  box(scene, 23, 0.06, 3, '#5b6072', 0, 0, 5);
  for (let x = -10; x <= 10; x += 3) box(scene, 1.4, 0.02, 0.18, '#fff4e0', x, 0.06, 5);
  [[6.5, -6, '#ffc43d'], [7.5, -1, '#36c5f0'], [7, -11, '#7bd88f']].forEach(([x, z, color]) => {
    box(scene, 2.6, 1.2, 2, '#fff4e0', x, 0, z);
    cyl(scene, 0, 2.1, 1.2, color, x, 2, z, 4).rotation.y = Math.PI / 4;
    for (const side of [-1.1, 1.1]) box(scene, 0.1, 2.1, 0.1, '#7a4e2d', x + side, 0, z + 0.9);
  });
  [[-9.5, -18], [9, -18], [10, -15], [-10, -8], [10, 3], [-10.5, 18], [10, 18.5], [-10.5, 6.8]]
    .forEach(([x, z], i) => tree(scene, x, z, 1 + hash(i) * 0.5));
  const crowd = Array.from({ length: 16 }, (_, i) => {
    const p = person(scene, BRIGHT[i % BRIGHT.length], i + 30);
    const home = i < 8 ? [-8.2 + i * 2.1, 0, 17.8] : [2 + hash(i) * 7, 0, -9 + hash(i + 3) * 10];
    p.position.set(...home);
    p.rotation.y = i < 8 ? Math.PI : hash(i + 7) * 6;
    return p;
  });
  return (beat) => crowd.forEach((p, i) => {
    const bounce = Math.abs(Math.sin((beat + hash(i)) * Math.PI));
    p.position.y = bounce * 0.25;
    pose(p, 0, i % 3 === 0 ? bounce : 0.1);
  });
}

export default function blockparty(scene, { seconds }) {
  island(scene, 23, 40, '#8fd175');
  const wheel = ferrisWheel(scene);
  const dive = pool(scene);
  const shoot = hoops(scene);
  const dance = street(scene);
  const cycles = (every) => Math.max(1, Math.round(seconds / every));
  return {
    title: 'BLOCK PARTY',
    subtitle: 'street hoops  •  pool dives  •  big wheel',
    sky: ['#ff8a65', '#ffd9a0'],
    view: { w: 23, d: 40, tall: 12, yaw: 0.3, pitch: 0.8 },
    info: { ferrisCabins: CABINS, hoopPlayers: 3, divers: 1 },
    update(t) {
      const u = clamp01(t / seconds);
      wheel(u * Math.PI * 2);
      dive(frac(u * cycles(4)));
      shoot(u * cycles(3));
      dance(u * cycles(0.5));
    },
  };
}
