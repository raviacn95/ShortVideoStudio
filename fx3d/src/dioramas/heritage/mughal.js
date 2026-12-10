// Agra and Delhi: Taj Mahal, Red Fort, Qutub Minar, Humayun's Tomb, Fatehpur Sikri.
import { THREE, ball, box, cyl, group } from '../lib.js';
import { GOLD, arcade, arch, bastion, chhatri, crenels, minaret, onion, rampart, steps, windows } from './kit.js';
import { birds, flag, fountains, peacock, rickshaws, visitors } from './life.js';
import { bush, cypress, monument, palm, water } from './stage.js';

const MARBLE = '#f7f3ea';
const SHADE = '#b9aea0';
const RED = '#b04a32';
const DARK_RED = '#6e2a1d';

export const taj = monument({
  title: 'TAJ MAHAL', titleHi: 'ताज महल',
  subtitle: 'Agra · completed 1653', subtitleHi: 'आगरा · 1653 में पूरा हुआ',
  sky: ['#4a6fb5', '#ffd3a5'], ground: '#7fb069', tall: 15,
}, (s) => {
  const g = s.solid;
  box(g, 18, 1.1, 12, MARBLE, 0, 0, -7);
  arcade(g, 11, 1.55, 0.8, 0.8, SHADE, 0, 0.1, -0.98);
  for (const x of [-8.1, 8.1]) for (const z of [-12, -2]) minaret(g, x, 1.1, z, 10, MARBLE);
  box(g, 8.4, 5.2, 7, MARBLE, 0, 1.1, -7);
  for (const side of [-1, 1]) {
    const x = side * 4.45;
    box(g, 1.3, 5.2, 1.3, MARBLE, x, 1.1, -3.9).rotation.y = Math.PI / 4;
    for (const dx of [side * 2.9]) windows(g, 1, 2, 0, 2.3, 1.5, 2.0, SHADE, dx, 1.5, -3.47);
    cyl(g, 0.12, 0.12, 6.6, MARBLE, side * 2.1, 1.1, -3.4, 8);
    onion(g, 0.16, MARBLE, side * 2.1, 7.7, -3.4);
    windows(g, 2, 2, 1.9, 2.3, 1.2, 2.0, SHADE, side * 4.23, 1.5, -7, side * Math.PI / 2);
  }
  box(g, 4.1, 6.4, 0.4, MARBLE, 0, 1.1, -3.55);
  arch(g, 3.0, 5.2, SHADE, 0, 1.1, -3.33);
  arch(g, 1.4, 2.6, '#6b625a', 0, 1.1, -3.31);
  for (const x of [-2.9, 2.9]) for (const z of [-9.4, -4.8]) chhatri(g, x, 6.3, z, 1.15, MARBLE);
  cyl(g, 2.35, 2.45, 1.5, MARBLE, 0, 6.3, -7, 24);
  onion(g, 2.65, MARBLE, 0, 7.8, -7);

  water(s, 0, 6.4, 3.2, 12, { color: '#3f8fb0', rim: MARBLE });
  for (let z = 1.4; z < 12.5; z += 1.8) for (const x of [-2.7, 2.7]) cypress(g, x, z, 0.9);
  for (const x of [-7, 7]) for (const z of [2, 6, 10]) bush(s.base, x, z, 1.2);
  for (const x of [-4.2, 4.2]) box(s.base, 1.6, 0.05, 13, '#d9b79a', x, 0, 6.4);
  fountains(s, [[0, 3], [0, 6.4], [0, 9.8]]);
  visitors(s, [[-4.4, 0.5, -4.4, 12], [4.4, 12, 4.4, 0.5], [-9, 0.4, -5, 0.4], [5, 0.4, 9, 0.4]]);
  birds(s, { count: 12, height: 13, radius: 9, z: -6 });
});

export const redfort = monument({
  title: 'RED FORT', titleHi: 'लाल क़िला',
  subtitle: 'Delhi · completed 1648', subtitleHi: 'दिल्ली · 1648 में पूरा हुआ',
  sky: ['#2c7be5', '#ffe3b3'], ground: '#74a45b', tall: 15,
}, (s) => {
  const g = s.solid;
  for (const side of [-1, 1]) {
    rampart(g, 6, 3.6, RED, side * 7.9, 0, -4);
    arcade(g, 4, 1.35, 0.8, 1.9, DARK_RED, side * 7.9, 0.6, -3.58);
    bastion(g, 1.2, 4.6, RED, side * 10.4, 0, -4);
    chhatri(g, side * 10.4, 5.0, -4, 0.9, RED, MARBLE);
    cyl(g, 1.35, 1.5, 7.6, RED, side * 3.5, 0, -3.8, 8).rotation.y = Math.PI / 8;
    windows(g, 1, 4, 0, 1.7, 0.6, 1.0, DARK_RED, side * 3.5, 1.0, -2.38);
    chhatri(g, side * 3.5, 7.6, -3.8, 1.5, RED, MARBLE);
  }
  box(g, 5, 6.4, 2.4, RED, 0, 0, -4.4);
  arch(g, 3.0, 4.6, '#d9926f', 0, 0, -3.18);
  arch(g, 1.9, 3.1, '#3d150e', 0, 0, -3.16);
  arcade(g, 5, 0.8, 0.45, 0.8, DARK_RED, 0, 5.0, -3.18);
  for (let i = 0; i < 7; i += 1) {
    const x = (i - 3) * 0.72;
    box(g, 0.4, 0.5, 0.4, MARBLE, x, 6.4, -3.4);
    onion(g, 0.26, MARBLE, x, 6.9, -3.4);
  }
  crenels(g, 5, RED, 0, 6.4, -5.4);
  box(g, 18, 2.6, 5, '#c05a40', 0, 0, -10);
  for (const x of [-6, 0, 6]) {
    box(g, 3.4, 1.4, 2.4, MARBLE, x, 2.6, -10.5);
    arcade(g, 4, 0.7, 0.45, 0.9, SHADE, x, 2.8, -9.28);
    onion(g, 0.85, MARBLE, x, 4.0, -10.5);
  }
  flag(s, 0, 6.4, -4.6, { pole: 3.6, width: 2.8 });

  box(s.base, 22, 0.05, 3.4, '#555b66', 0, 0, 5.5);
  for (let x = -10; x <= 10; x += 2.6) box(s.base, 1.1, 0.07, 0.14, '#ffffff', x, 0, 5.5);
  box(s.base, 5, 0.06, 7, '#d9b79a', 0, 0, 0.2);
  for (const x of [-9, -6, 6, 9]) { bush(s.base, x, 1.5, 1.3); palm(g, x, 10.5, 1); }
  rickshaws(s, [[-9, 4.7], [9, 4.7], [9.8, 5.5], [9, 6.4], [-9, 6.4], [-9.8, 5.5]], { count: 6 });
  visitors(s, [[-1.4, -2.4, -1.4, 3.4], [1.4, 3.4, 1.4, -2.4], [-9, 8.4, 9, 8.4], [9, -0.8, 3.5, -0.8]]);
  birds(s, { count: 10, height: 11, radius: 8, color: '#f1f1f1' });
});

function qutubTower(g, x, z) {
  const tiers = [[2.0, 1.72, 5.6, RED], [1.62, 1.42, 4.2, '#bb5a3e'], [1.32, 1.16, 3.2, RED], [1.06, 0.94, 2.6, '#efe3cd'], [0.86, 0.72, 2.2, '#c46a4a']];
  let y = 0.6;
  cyl(g, 2.4, 2.5, 0.6, '#9c4a34', x, 0, z, 24);
  tiers.forEach(([bottom, top, h, color], n) => {
    cyl(g, top, bottom, h, color, x, y, z, 24);
    for (let i = 0; i < 16; i += 1) {
      const a = (i / 16) * Math.PI * 2;
      const r = (bottom + top) / 2;
      cyl(g, 0.11, 0.13, h, n === 3 ? '#e2d3b8' : '#a94730', x + Math.cos(a) * r, y, z + Math.sin(a) * r, 5);
    }
    y += h;
    cyl(g, top * 1.45, top * 1.05, 0.28, '#e8c9a8', x, y - 0.14, z, 24);
    cyl(g, top * 1.45, top * 1.45, 0.3, color, x, y + 0.14, z, 24);
    y += 0.34;
  });
  cyl(g, 0.45, 0.7, 0.9, '#efe3cd', x, y, z, 16);
}

export const qutub = monument({
  title: 'QUTUB MINAR', titleHi: 'क़ुतुब मीनार',
  subtitle: 'Delhi · begun around 1199', subtitleHi: 'दिल्ली · निर्माण लगभग 1199 से',
  sky: ['#3a86c8', '#f9e0bb'], ground: '#80a85c', tall: 22, orbit: 0.4,
}, (s) => {
  const g = s.solid;
  qutubTower(g, 2.4, -4);
  const screen = [[-8.6, 2.6, 5.6], [-5.4, 3.4, 8], [-2.2, 2.6, 5.6]];
  for (const [x, w, h] of screen) {
    for (const side of [-1, 1]) box(g, 0.55, h, 1, '#a8553b', x + side * (w / 2), 0, -8);
    box(g, w + 0.55, 0.8, 1, '#a8553b', x, h, -8);
    crenels(g, w, '#a8553b', x, h + 0.8, -8);
    for (const side of [-1, 1]) {
      box(g, w * 0.46, 0.7, 0.9, '#b86a4c', x + side * w * 0.3, h - 0.9, -8).rotation.z = side * -0.5;
    }
  }
  for (let i = 0; i < 6; i += 1) {
    const x = -9 + i * 1.5;
    cyl(g, 0.22, 0.26, 2 + (i % 3) * 0.5, '#c9977a', x, 0, -3, 8);
    box(g, 0.75, 0.2, 0.75, '#c9977a', x, 2 + (i % 3) * 0.5, -3);
  }
  cyl(g, 0.2, 0.28, 4.2, '#3d3a36', -4.5, 0.4, 2.2, 14);
  ball(g, 0.3, '#3d3a36', -4.5, 4.8, 2.2);
  cyl(s.base, 1.4, 1.5, 0.4, '#b08968', -4.5, 0, 2.2, 8);
  box(s.base, 2.6, 0.05, 17, '#d9b79a', 2.4, 0, 5.5);
  for (const [x, z] of [[8.5, -9], [9, -1], [8.8, 7], [-9, 8], [-7, 11.5]]) { bush(g, x, z, 2.1, '#40916c'); }
  visitors(s, [[1.6, -0.8, 1.6, 12.5], [3.2, 12.5, 3.2, -0.8], [-8.5, 5, -1, 5], [5, 3, 9, 10]]);
  birds(s, { count: 14, height: 14, radius: 6, color: '#2f9e44', z: -4 });
});

export const humayun = monument({
  title: "HUMAYUN'S TOMB", titleHi: 'हुमायूँ का मक़बरा',
  subtitle: 'Delhi · built around 1570', subtitleHi: 'दिल्ली · लगभग 1570 में बना',
  sky: ['#2a9d8f', '#ffe8c2'], ground: '#76a857', tall: 15,
}, (s) => {
  const g = s.solid;
  box(g, 18, 2.2, 11, '#a8452f', 0, 0, -7);
  arcade(g, 11, 1.6, 1.05, 1.7, DARK_RED, 0, 0.1, -1.48);
  box(g, 5, 4, 7, RED, 0, 2.2, -7);
  for (const x of [-5, 5]) {
    box(g, 4.6, 3.4, 7.4, RED, x, 2.2, -7);
    arch(g, 2.4, 2.9, MARBLE, x, 2.2, -3.28);
    arch(g, 1.7, 2.3, DARK_RED, x, 2.2, -3.26);
    chhatri(g, x - 1.2, 5.6, -4.4, 1.0, RED, MARBLE);
    chhatri(g, x + 1.2, 5.6, -4.4, 1.0, RED, MARBLE);
    chhatri(g, x, 5.6, -9.4, 1.3, RED, MARBLE);
  }
  box(g, 5.4, 4.8, 0.6, RED, 0, 2.2, -3.4);
  arch(g, 3.9, 4.2, MARBLE, 0, 2.2, -3.08);
  arch(g, 3.0, 3.6, DARK_RED, 0, 2.2, -3.06);
  arch(g, 1.2, 2.0, '#2d0f0a', 0, 2.2, -3.04);
  for (const x of [-2.9, 2.9]) {
    cyl(g, 0.1, 0.1, 5.8, MARBLE, x, 2.2, -3.1, 8);
    chhatri(g, x * 0.95, 6.2, -6, 0.8, RED, MARBLE);
  }
  cyl(g, 2.2, 2.35, 1.6, MARBLE, 0, 6.2, -7.2, 24);
  onion(g, 2.5, MARBLE, 0, 7.8, -7.2);

  water(s, 0, 6.8, 1.6, 12, { rim: '#c9674c' });
  water(s, -5.6, 6.8, 9, 1.2, { rim: '#c9674c', mirror: false });
  water(s, 5.6, 6.8, 9, 1.2, { rim: '#c9674c', mirror: false });
  for (const x of [-8, -4, 4, 8]) for (const z of [2.2, 11.2]) bush(g, x, z, 1.4, '#2d6a4f');
  for (const z of [1.5, 12.2]) for (const x of [-2, 2]) palm(g, x, z, 0.85);
  fountains(s, [[0, 6.8]], { height: 1.8, drops: 24 });
  visitors(s, [[-1.5, 0.2, -1.5, 12.6], [1.5, 12.6, 1.5, 0.2], [-9, 4.6, -2, 4.6], [2, 9, 9, 9]]);
  birds(s, { count: 10, height: 12, radius: 9, z: -6 });
});

export const fatehpursikri = monument({
  title: 'FATEHPUR SIKRI', titleHi: 'फ़तेहपुर सीकरी',
  subtitle: "Akbar's city · built from 1571", subtitleHi: 'अकबर की राजधानी · 1571 से निर्माण',
  sky: ['#e07a5f', '#ffe5b4'], ground: '#c9936a', soil: '#9b5f45', tall: 16,
}, (s) => {
  const g = s.solid;
  // Buland Darwaza on its broad flight of steps.
  steps(g, 9, 7, 0.34, 0.62, '#a3543b', -4.4, 0, 0.6);
  box(g, 8, 8.4, 3, RED, -4.4, 2.4, -5.4);
  box(g, 5.6, 7.8, 0.4, '#c4603f', -4.4, 2.4, -3.75);
  arch(g, 4.4, 6.6, MARBLE, -4.4, 2.4, -3.52);
  arch(g, 3.8, 6.0, DARK_RED, -4.4, 2.4, -3.5);
  arch(g, 1.6, 2.8, '#2d0f0a', -4.4, 2.4, -3.48);
  for (const side of [-1, 1]) windows(g, 1, 3, 0, 2.3, 0.8, 1.6, DARK_RED, -4.4 + side * 3.4, 2.9, -3.88);
  crenels(g, 8, RED, -4.4, 10.8, -4.1);
  for (let i = 0; i < 6; i += 1) chhatri(g, -7.6 + i * 1.28, 10.8, -4.9, 0.55, RED, MARBLE);
  for (const x of [-7.4, -1.4]) chhatri(g, x, 10.8, -6, 1.1, RED, MARBLE);
  // Panch Mahal: five open storeys, each smaller than the one below.
  [7.6, 6.2, 4.8, 3.4, 2].forEach((w, level) => {
    const y = level * 1.5;
    box(g, w + 0.6, 0.28, w * 0.7 + 0.6, '#b8573a', 5.4, y + 1.22, -4);
    for (let i = 0; i <= level * -1 + 5; i += 1) {
      const x = 5.4 - w / 2 + (i / (5 - level)) * w;
      for (const z of [-4 - w * 0.35, -4 + w * 0.35]) cyl(g, 0.14, 0.17, 1.22, RED, x, y, z, 8);
    }
  });
  chhatri(g, 5.4, 7.5, -4, 1.3, RED);

  water(s, 4.6, 6, 8, 6.4, { color: '#4f9d8f', rim: '#a3543b' });
  box(g, 2, 0.4, 2, RED, 4.6, 0, 6);
  box(g, 8, 0.16, 0.5, RED, 4.6, 0.24, 6);
  visitors(s, [[-9, 4, -1, 4], [-1, 8, -9, 8], [4.6, 2, 4.6, 5], [9.6, 1, 9.6, 12]], { per: 3 });
  peacock(s, -6.5, 10.5, { turn: 0.3 });
  peacock(s, 9, -9, { turn: -0.4 });
  birds(s, { count: 16, height: 13, radius: 8, color: '#8d99ae' });
});
