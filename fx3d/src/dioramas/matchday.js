// Matchday: a passing move that ends in a goal, in front of 1,720 fans doing the wave.
import { THREE, ball, box, hash, island, lerp, person, pose, smooth, span, swarm } from './lib.js';

const KITS = ['#e63946', '#ffffff', '#ffd166', '#1d3557', '#e63946', '#457b9d'];
// Long sides: 8 rows of 70 seats; ends: 6 rows of 50 seats. 2*560 + 2*300 = 1720.
const STANDS = [
  { axis: 'x', sign: -1, rows: 8, seats: 70, edge: 10.6, length: 33 },
  { axis: 'x', sign: 1, rows: 8, seats: 70, edge: 10.6, length: 33 },
  { axis: 'z', sign: -1, rows: 6, seats: 50, edge: 18.2, length: 19 },
  { axis: 'z', sign: 1, rows: 6, seats: 50, edge: 18.2, length: 19 },
];
const GOAL_AT = 0.6; // fraction of the clip at which the ball crosses the line

function pitch(scene) {
  for (let i = 0; i < 10; i += 1) box(scene, 19, 0.06, 3.2, i % 2 ? '#3f9e46' : '#4cb050', 0, 0, -14.4 + i * 3.2);
  const line = (w, d, x, z) => box(scene, w, 0.02, d, '#f4fff4', x, 0.06, z);
  line(18, 0.12, 0, -15.5); line(18, 0.12, 0, 15.5); line(18, 0.12, 0, 0);
  line(0.12, 31, -9, 0); line(0.12, 31, 9, 0);
  for (const end of [-1, 1]) {
    line(10, 0.12, 0, end * 10.5); line(0.12, 5, -5, end * 13); line(0.12, 5, 5, end * 13);
  }
  const circle = new THREE.Mesh(new THREE.RingGeometry(2.9, 3.04, 48), new THREE.MeshBasicMaterial({ color: '#f4fff4' }));
  circle.rotation.x = -Math.PI / 2;
  circle.position.y = 0.09;
  scene.add(circle);
}

function goal(scene, z) {
  const back = z + Math.sign(z) * 1.6;
  for (const x of [-3, 3]) box(scene, 0.18, 2.4, 0.18, '#ffffff', x, 0, z);
  box(scene, 6.2, 0.18, 0.18, '#ffffff', 0, 2.31, z);
  const net = new THREE.Mesh(new THREE.PlaneGeometry(6, 2.4, 20, 8),
    new THREE.MeshBasicMaterial({ color: '#ffffff', wireframe: true, transparent: true, opacity: 0.75 }));
  net.position.set(0, 1.2, back);
  scene.add(net);
  const rest = net.geometry.attributes.position.array.slice();
  return (push, hitX, hitY) => {
    const pos = net.geometry.attributes.position;
    for (let i = 0; i < pos.count; i += 1) {
      const dx = rest[i * 3] - hitX;
      const dy = rest[i * 3 + 1] + 1.2 - hitY;
      pos.array[i * 3 + 2] = Math.sign(z) * push * Math.exp(-(dx * dx + dy * dy) / 1.6);
    }
    pos.needsUpdate = true;
  };
}

function seatPositions() {
  const seats = [];
  for (const stand of STANDS) {
    for (let row = 0; row < stand.rows; row += 1) {
      for (let s = 0; s < stand.seats; s += 1) {
        const along = -stand.length / 2 + (s + 0.5) * (stand.length / stand.seats);
        const out = stand.sign * (stand.edge + row * 0.55);
        const x = stand.axis === 'x' ? out : along;
        const z = stand.axis === 'x' ? along : out;
        seats.push({ x, z, y: 0.35 + row * 0.34, angle: Math.atan2(z / 1.7, x) });
      }
    }
  }
  return seats;
}

function crowd(scene) {
  for (const stand of STANDS) {
    for (let row = 0; row < stand.rows; row += 1) {
      const out = stand.sign * (stand.edge + row * 0.55);
      const h = 0.35 + row * 0.34;
      if (stand.axis === 'x') box(scene, 0.55, h, stand.length, '#8d93a8', out, 0, 0);
      else box(scene, stand.length, h, 0.55, '#8d93a8', 0, 0, out);
    }
  }
  const seats = seatPositions();
  const bodies = swarm(scene, seats.length, '#ffffff');
  const kit = new THREE.Color();
  seats.forEach((_, i) => bodies.mesh.setColorAt(i, kit.set(KITS[Math.floor(hash(i) * KITS.length)])));
  const heads = swarm(scene, seats.length, '#e6b08a');
  const arms = swarm(scene, seats.length, '#e6b08a');

  return (front, party, t) => {
    seats.forEach((seat, i) => {
      const gap = Math.atan2(Math.sin(seat.angle - front), Math.cos(seat.angle - front));
      const wave = Math.exp(-(gap * gap) / 0.09);
      const cheer = party * Math.abs(Math.sin(t * 9 + hash(i) * 6.3));
      const up = Math.max(wave, cheer);
      const y = seat.y + up * 0.5;
      bodies.set(i, seat.x, y + 0.2, seat.z, 0.3, 0.4 + up * 0.15, 0.3);
      heads.set(i, seat.x, y + 0.55 + up * 0.08, seat.z, 0.2);
      const raised = up > 0.35 ? 1 : 0;
      arms.set(i, seat.x, y + 0.85 + up * 0.1, seat.z, raised * 0.34, raised * 0.18, raised * 0.08);
    });
    [bodies, heads, arms].forEach((s) => s.commit());
  };
}

// Where the ball is, as [fraction of clip, x, y, z]. The last pass is the shot into the far goal.
const MOVE = [
  [0, 0, 0.3, 4], [0.09, -6, 0.3, 1], [0.19, -6.5, 0.3, -5], [0.29, 1, 0.3, -3],
  [0.39, 6.5, 0.3, -7], [0.47, 6, 0.3, -11], [0.54, 0.6, 0.3, -10], [GOAL_AT, -2.1, 1.7, -16.2],
  [0.66, -2.1, 0.3, -16.4], [0.9, -2.1, 0.3, -16.4], [1, 0, 0.3, 4],
];

function ballAt(u) {
  let i = 0;
  while (i < MOVE.length - 2 && u > MOVE[i + 1][0]) i += 1;
  const a = MOVE[i];
  const b = MOVE[i + 1];
  const k = span(u, a[0], b[0]);
  const lob = (i === 3 || i === 5) ? Math.sin(k * Math.PI) * 2.2 : 0;
  return [lerp(a[1], b[1], k), lerp(a[2], b[2], k) + lob, lerp(a[3], b[3], k)];
}

function squads(scene) {
  const runs = MOVE.slice(0, 7).map(([at, x, , z], i) => ({ at, x, z: z + 0.5, from: [x * 0.7, z + 4 + hash(i) * 2] }));
  const attackers = runs.map((run, i) => ({ run, man: person(scene, '#e63946', i, 1.15) }));
  const defenders = Array.from({ length: 7 }, (_, i) => ({
    man: person(scene, '#1d4ed8', i + 50, 1.15),
    home: [-6 + i * 2, -9 + (i % 3) * 2.4],
  }));
  const keeper = person(scene, '#ffd166', 90, 1.2);
  const farKeeper = person(scene, '#8ac926', 91, 1.2);
  farKeeper.position.set(0, 0, 14.6);
  farKeeper.rotation.y = Math.PI;

  return (u, rock, t) => {
    const party = span(u, GOAL_AT, GOAL_AT + 0.04) * (1 - span(u, 0.9, 0.97));
    attackers.forEach(({ run, man }, i) => {
      const k = smooth(span(u, run.at - 0.14, run.at)) * (1 - smooth(span(u, 0.92, 1)));
      let x = lerp(run.from[0], run.x, k);
      let z = lerp(run.from[1], run.z, k);
      const huddle = smooth(span(u, GOAL_AT + 0.02, 0.76)) * (1 - smooth(span(u, 0.9, 0.99)));
      x = lerp(x, -6.5 + (i % 4) * 0.8, huddle);
      z = lerp(z, -12 + Math.floor(i / 4) * 0.9, huddle);
      man.position.set(x, party * Math.abs(Math.sin(t * 8 + i)) * 0.6, z);
      man.rotation.y = Math.atan2(rock[0] - x, rock[2] - z);
      pose(man, party > 0.5 ? 0 : Math.sin(t * 9 + i) * 0.45, party);
    });
    defenders.forEach(({ man, home }, i) => {
      const pull = 0.35 * Math.sin(Math.PI * span(u, 0, 0.8));
      const x = lerp(home[0], rock[0], pull);
      const z = lerp(home[1], rock[2], pull);
      man.position.set(x, 0, z);
      man.rotation.y = Math.atan2(rock[0] - x, rock[2] - z);
      pose(man, Math.sin(t * 8 + i * 2) * 0.35 * (1 - party), 0);
    });
    const dive = smooth(span(u, 0.55, GOAL_AT)) * (1 - smooth(span(u, 0.86, 0.94)));
    keeper.position.set(dive * 2.1, Math.sin(dive * Math.PI) * 0.8, -14.7);
    keeper.rotation.z = -dive * 1.35;
    pose(keeper, 0, dive);
  };
}

export default function matchday(scene, { seconds }) {
  island(scene, 31, 45, '#6b7186', '#565b6e');
  pitch(scene);
  const farNet = goal(scene, -15.5);
  goal(scene, 15.5);
  const fans = crowd(scene);
  const players = squads(scene);
  const rock = ball(scene, 0.34, '#ffffff');
  const confetti = swarm(scene, 160, '#ffd166');
  for (const x of [-14.5, 14.5]) for (const z of [-21, 21]) {
    box(scene, 0.25, 8, 0.25, '#c8ccd8', x, 0, z);
    box(scene, 1.8, 0.9, 0.3, '#fffbe0', x, 8, z);
  }

  return {
    title: 'MATCHDAY',
    subtitle: '1,720 fans  •  one goal',
    sky: ['#0b1d4a', '#3a5ba8'],
    view: { w: 31, d: 45, tall: 7, yaw: 0.34, pitch: 0.82 },
    info: { fans: seatPositions().length, goals: 1 },
    update(t) {
      const u = t / seconds;
      const at = ballAt(u);
      rock.position.set(...at);
      rock.rotation.x = t * -9;
      players(u, at, t);
      const party = span(u, GOAL_AT, GOAL_AT + 0.03) * (1 - span(u, 0.86, 0.95));
      const laps = Math.max(1, Math.round(seconds / 6));
      fans(u * Math.PI * 2 * laps, party, t);
      const bulge = Math.sin(span(u, GOAL_AT, GOAL_AT + 0.1) * Math.PI);
      farNet(bulge * 1.1, -2.1, 1.7);
      const fall = span(u, GOAL_AT, 0.98);
      for (let i = 0; i < 160; i += 1) {
        const size = fall > 0 && fall < 1 ? 0.18 : 0;
        confetti.set(i, -13 + hash(i) * 26 + Math.sin(t * 3 + i) * 0.4, 11 - fall * (9 + hash(i + 5) * 4),
          -19 + hash(i + 200) * 22, size, size * 0.2, size);
      }
      confetti.commit();
    },
    overlay(ctx, t, width, height) {
      const scored = t / seconds >= GOAL_AT && t / seconds < 0.96;
      ctx.textAlign = 'center';
      ctx.font = `900 ${width * 0.055}px "Arial Black", sans-serif`;
      ctx.fillStyle = scored ? '#ffd166' : '#ffffff';
      ctx.fillText(scored ? 'GOAL!  1 - 0' : '0 - 0', width / 2, height * 0.18);
    },
  };
}
