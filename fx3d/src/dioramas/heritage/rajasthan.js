// Rajasthan: Hawa Mahal, Amer, Udaipur, Mehrangarh, Jaisalmer, Jal Mahal, Umaid Bhawan.
import { THREE, ball, box, cyl, group, hash } from '../lib.js';
import { arcade, arch, bastion, chhatri, crenels, cupola, jharokha, onion, rampart, steps, windows } from './kit.js';
import { birds, boats, camels, carriages, elephants, flag, fountains, kites, peacock, procession, rickshaws, visitors } from './life.js';
import { bush, cypress, monument, palm, water } from './stage.js';

const PINK = '#d9735f';
const ROSE = '#e79484';
const CREAM = '#f3e6cc';
const GOLDSTONE = '#d9a24e';
const DARK = '#5a2a24';
/** The five colours of the Jodhpur and Jaipur royal standard, used as palace pennants. */
const PENNANT = ['#e63946', '#f4a261', '#2a9d8f'];

export const hawamahal = monument({
  title: 'HAWA MAHAL', titleHi: 'हवा महल',
  subtitle: 'Jaipur · 1799 · palace of winds', subtitleHi: 'जयपुर · 1799 · हवाओं का महल',
  sky: ['#1d7fbf', '#ffdcb8'], ground: '#c98f6b', soil: '#9b5f45', tall: 17, yaw: 0.24, orbit: 0.24,
}, (s) => {
  const g = s.solid;
  // A tall, shallow pink screen: five storeys of little bay windows, stepping in towards a crown.
  const tiers = [[17, 11], [17, 11], [13.4, 9], [9.2, 6], [5.2, 3]];
  tiers.forEach(([w, bays], level) => {
    const y = level * 2.3;
    const face = -5.6;
    box(g, w, 2.3, 1.5, PINK, 0, y, -6.35);
    box(g, w + 0.2, 0.14, 1.7, CREAM, 0, y + 2.24, -6.35);
    for (let i = 0; i < bays; i += 1) {
      const x = (i - (bays - 1) / 2) * (w / bays);
      if (level === 0) arch(g, 0.85, 1.7, DARK, x, 0.1, face + 0.03);
      else {
        jharokha(g, x, y + 0.5, face, 1.2, ROSE, '#c25645', DARK);
        arch(g, 0.18, 0.3, CREAM, x, y + 1.9, face + 0.62);
      }
      if (level > 0) cupola(g, 0.3, PINK, x, y + 2.38, -6.1, 1.15, CREAM);
    }
  });
  for (let i = 0; i < 3; i += 1) onion(g, 0.85 - Math.abs(i - 1) * 0.25, PINK, (i - 1) * 1.7, 11.6, -6.35, CREAM);
  for (const side of [-1, 1]) {
    box(g, 2.2, 3.6, 2.2, '#cf6b58', side * 9.7, 0, -6.2);
    windows(g, 2, 2, 0.95, 1.5, 0.5, 0.95, DARK, side * 9.7, 0.5, -5.08);
    chhatri(g, side * 9.7, 3.6, -6.2, 0.9, CREAM, PINK);
  }
  flag(s, 0, 12.9, -6.35, { colors: PENNANT, pole: 2.4, width: 1.8 });

  box(s.base, 22, 0.05, 5.4, '#6b6f78', 0, 0, 3);
  for (let x = -10; x <= 10; x += 2.4) box(s.base, 1, 0.07, 0.14, '#ffe066', x, 0, 3);
  for (let i = 0; i < 6; i += 1) {
    const x = -9 + i * 3.6;
    box(g, 1.8, 0.9, 1.2, '#8d5a3b', x, 0, 9.6);
    box(g, 2.3, 0.14, 1.9, ['#e63946', '#ffb703', '#118ab2'][i % 3], x, 2.0, 9.6).rotation.x = 0.18;
    for (let n = 0; n < 5; n += 1) ball(g, 0.18, ['#fb5607', '#ffbe0b', '#8338ec'][n % 3], x - 0.6 + n * 0.3, 1.05, 9.9);
  }
  rickshaws(s, [[-9, 1.8], [9, 1.8], [10, 3], [9, 4.3], [-9, 4.3], [-10, 3]], { count: 5 });
  elephants(s, [[-8, -1.6], [8, -1.6], [8, -0.4], [-8, -0.4]], { count: 2, size: 0.75 });
  visitors(s, [[-9, 7.4, 9, 7.4], [9, 11.8, -9, 11.8], [-5, -2.8, 5, -2.8]], { per: 3 });
  kites(s, { count: 8, height: 13, spread: 9 });
  birds(s, { count: 10, height: 12, radius: 8, color: '#8d99ae' });
});

function hill(parent, x, z, w, d, h, colors) {
  [1, 0.86, 0.72].forEach((k, i) => {
    const rock = cyl(parent, w * k * 0.42, w * k * 0.52, h / 3, colors[i], x, (i * h) / 3, z, 9);
    rock.scale.z = d / w;
    rock.rotation.y = i * 0.35;
  });
}

export const amer = monument({
  title: 'AMER FORT', titleHi: 'आमेर क़िला',
  subtitle: 'Jaipur · begun 1592', subtitleHi: 'जयपुर · 1592 से निर्माण',
  sky: ['#5e8fd0', '#ffd9a0'], ground: '#b99566', soil: '#8a6442', tall: 16,
}, (s) => {
  const g = s.solid;
  hill(g, 0, -7.5, 22, 12, 4.5, ['#8d7355', '#9c8160', '#ad9270']);
  const wall = '#e9c987';
  rampart(g, 13, 2.2, wall, 0, 4.5, -4.2);
  arcade(g, 9, 1.35, 0.7, 1.3, '#8a5a3b', 0, 4.7, -3.78);
  for (const x of [-7, 7]) { bastion(g, 1.2, 3.4, wall, x, 4.2, -4.4); chhatri(g, x, 7.8, -4.4, 0.9, CREAM); }
  box(g, 10.5, 2.4, 4, '#f1d79a', 0, 4.5, -8);
  windows(g, 8, 2, 1.25, 1.1, 0.6, 0.85, '#8a5a3b', 0, 4.8, -5.98);
  box(g, 4, 1.8, 3, CREAM, -1.6, 6.9, -8.4);
  arcade(g, 5, 0.75, 0.5, 1.2, '#8a5a3b', -1.6, 7.0, -6.88);
  for (const x of [-5, -3.6, 0.4, 2.6, 5]) chhatri(g, x, x > -3 && x < 0 ? 8.7 : 6.9, -6.8, 0.85, CREAM);
  onion(g, 0.9, CREAM, -1.6, 8.7, -8.4);
  box(g, 2.4, 3.6, 2, '#f6dfa6', 3.8, 4.5, -4.6);
  arch(g, 1.5, 2.6, '#c1121f', 3.8, 4.5, -3.58);
  arch(g, 1.0, 1.9, '#4a2c1d', 3.8, 4.5, -3.56);
  for (let i = 0; i < 9; i += 1) rampart(g, 1.6, 0.6, '#c9a86f', -10 + i * 1.15, i * 0.46, -1.9);
  for (let i = 0; i < 26; i += 1) bush(g, -10 + hash(i) * 20, -12.5 + hash(i + 9) * 2.5, 0.9, '#6a8d4a', 1.4);
  flag(s, -1.6, 10, -8.4, { colors: PENNANT, pole: 2.2, width: 1.7 });

  water(s, 0, 7.6, 20, 9.4, { color: '#4d8f9c', rim: '#c9a86f' });
  box(g, 6, 0.5, 3, '#7fb069', -5.5, 0, 5.5);
  for (let i = 0; i < 8; i += 1) bush(g, -7.8 + i * 0.66, 5.5, 0.7, i % 2 ? '#2d6a4f' : '#e76f51', 0.3);
  boats(s, [[3, 5], [8, 7], [6, 11], [0, 10], [0, 6]], { count: 3 });
  elephants(s, [[-9, 0.4], [9, 0.4], [9, 1.8], [-9, 1.8]], { count: 3, size: 0.72 });
  birds(s, { count: 10, height: 12, radius: 9 });
});

function mansion(parent, x, y, z, w, h, d, color) {
  box(parent, w, h, d, color, x, y, z);
  box(parent, w + 0.2, 0.18, d + 0.2, '#fffaf0', x, y + h, z);
  windows(parent, Math.max(1, Math.floor(w / 0.8)), Math.max(1, Math.floor(h / 1.15)), 0.75, 1.1, 0.4, 0.68, '#8a6a55', x, y + 0.3, z + d / 2 + 0.02);
}

export const udaipur = monument({
  title: 'CITY PALACE', titleHi: 'सिटी पैलेस',
  subtitle: 'Udaipur · on Lake Pichola · 1559', subtitleHi: 'उदयपुर · पिछोला झील · 1559',
  sky: ['#6a4c93', '#ffcb8e'], ground: '#a89072', soil: '#7d654c', tall: 14, orbit: 0.26,
}, (s) => {
  const g = s.solid;
  for (let i = 0; i < 6; i += 1) cyl(g, 0, 3.6, 4 + hash(i) * 2.5, '#7a6a8f', -9 + i * 3.7, 0, -13, 6);
  box(g, 21, 1.8, 4.5, '#d8c39c', 0, 0, -8);
  arcade(g, 14, 1.45, 0.75, 1.2, '#8a6a55', 0, 0.2, -5.73);
  const blocks = [[-8.4, 3.4, 3.2], [-5, 3, 5], [-1.8, 3.4, 6.4], [1.8, 3.4, 5.6], [5.2, 3, 4.4], [8.4, 3.4, 3]];
  blocks.forEach(([x, w, h], i) => {
    mansion(g, x, 1.8, -8.4, w, h, 3, i % 2 ? '#f8ecd2' : CREAM);
    chhatri(g, x - w * 0.3, 1.98 + h, -7.6, 0.75, CREAM, '#fffaf0');
    chhatri(g, x + w * 0.3, 1.98 + h, -7.6, 0.75, CREAM, '#fffaf0');
    if (i % 2 === 0) cupola(g, w * 0.28, '#fffaf0', x, 1.98 + h, -9);
  });
  flag(s, -1.8, 8.4, -8.8, { colors: PENNANT, pole: 2.4, width: 1.7 });

  water(s, 0, 4.2, 21, 18.4, { color: '#3b7ea1', rim: '#d8c39c' });
  box(g, 8.4, 0.5, 5, '#fffaf0', -2.6, 0, 3.4);
  mansion(g, -2.6, 0.5, 3.2, 6.4, 1.5, 3.2, '#fffaf0');
  for (const x of [-5.4, 0.2]) chhatri(g, x, 2.15, 3.8, 0.9, '#fffaf0');
  mansion(g, -2.6, 2.18, 2.6, 2.6, 1.1, 2, '#fffaf0');
  onion(g, 0.65, '#fffaf0', -2.6, 3.4, 2.6);
  for (const x of [-5.6, -0.2, 0.9]) palm(g, x, 4.9, 0.55, 0.5);
  boats(s, [[-8, 0], [4, -1.5], [8, 4], [5, 11], [-5, 11.5], [-9, 6]], { count: 5 });
  birds(s, { count: 14, height: 9, radius: 8 });
});

const BLUES = ['#4a7fd4', '#6fa0e8', '#3d6bc0', '#9cc3f5', '#f4f1de'];

export const mehrangarh = monument({
  title: 'MEHRANGARH', titleHi: 'मेहरानगढ़',
  subtitle: 'Jodhpur · 1459 · above the blue city', subtitleHi: 'जोधपुर · 1459 · नीले शहर के ऊपर',
  sky: ['#f4845f', '#ffe3a8'], ground: '#c9a57a', soil: '#8f6a45', tall: 18,
}, (s) => {
  const g = s.solid;
  hill(g, 0, -8, 21, 11, 7.2, ['#9a6347', '#a86f50', '#b87c5a']);
  const stone = '#c9744f';
  rampart(g, 15, 2.2, stone, 0, 7, -5.4);
  for (const x of [-8, -3, 3.4, 8]) bastion(g, 1.45, 4.6, stone, x, 5.4, -5.2);
  box(g, 11, 3.2, 4, '#d98c62', 0, 7.2, -8.4);
  windows(g, 9, 2, 1.15, 1.35, 0.55, 1.0, DARK, 0, 7.8, -6.38);
  for (let i = 0; i < 7; i += 1) jharokha(g, -4.5 + i * 1.5, 9.3, -6.4, 0.9, '#e5a377', CREAM, DARK);
  for (const x of [-4.4, -1.5, 1.5, 4.4]) chhatri(g, x, 10.4, -7.4, 0.85, '#e5a377', CREAM);
  flag(s, 0, 10.4, -9, { colors: PENNANT, pole: 3, width: 2.2 });

  let n = 0;
  for (let row = 0; row < 7; row += 1) {
    for (let col = 0; col < 12; col += 1) {
      n += 1;
      const x = -10.2 + col * 1.85 + hash(n) * 0.35;
      const z = 0 + row * 1.75 + hash(n + 1) * 0.3;
      if (Math.abs(x) < 1.1) continue;
      const h = 0.8 + hash(n + 2) * 1.2;
      box(g, 1.45, h, 1.4, BLUES[Math.floor(hash(n + 3) * BLUES.length)], x, 0, z);
      box(g, 0.3, 0.45, 0.04, '#1d3557', x, h * 0.35, z + 0.72);
    }
  }
  box(s.base, 1.9, 0.05, 15, '#d9c29a', 0, 0, 5.6);
  visitors(s, [[-0.4, -0.8, -0.4, 12.5], [0.4, 12.5, 0.4, -0.8]], { per: 5, size: 0.8 });
  kites(s, { count: 10, height: 8, spread: 9, z: 6 });
  birds(s, { count: 9, height: 14, radius: 9, color: '#5d4037', z: -7 });
});

export const jaisalmer = monument({
  title: 'JAISALMER FORT', titleHi: 'जैसलमेर क़िला',
  subtitle: 'the golden fort · 1156', subtitleHi: 'सोनार क़िला · 1156',
  sky: ['#e76f51', '#ffe29a'], ground: '#e9c46a', soil: '#bd8f45', tall: 15,
}, (s) => {
  const g = s.solid;
  hill(g, 0, -7, 21, 12, 2.7, ['#b98a45', '#c4964e', '#cfa258']);
  for (let i = 0; i < 9; i += 1) {
    const a = Math.PI * (i / 8);
    bastion(g, 1.35, 3.2, GOLDSTONE, -Math.cos(a) * 9, 2.4, -7.4 + Math.sin(a) * 4);
  }
  rampart(g, 16, 2, '#cf9744', 0, 2.7, -4.8);
  const towers = [[-5.4, 3, 2.4], [-2.6, 2.4, 3.8], [0.2, 2.8, 3], [3.2, 2.4, 4.4], [5.8, 2.4, 2.6]];
  for (const [x, w, h] of towers) {
    box(g, w, h, 2.6, '#e3b25e', x, 3.4, -8);
    windows(g, 2, Math.floor(h / 1.2), 1.0, 1.15, 0.45, 0.75, '#7a521f', x, 3.8, -6.68);
    jharokha(g, x, 3.4 + h - 1.1, -6.7, 0.95, '#efc778', '#e3b25e', '#7a521f');
    chhatri(g, x, 3.4 + h, -8, 1.05, '#efc778');
  }
  box(g, 2.2, 3, 1.4, '#e3b25e', -0.4, 0, -2.4);
  arch(g, 1.4, 2.3, '#5a3a12', -0.4, 0, -1.68);
  flag(s, 3.2, 8.4, -8.6, { colors: PENNANT, pole: 2.4, width: 1.7 });

  for (let i = 0; i < 11; i += 1) {
    const dune = cyl(g, 0, 2 + hash(i) * 2.2, 0.5 + hash(i + 1) * 0.8, '#f1ce7a', -9 + hash(i + 2) * 18, 0, 3 + hash(i + 3) * 9, 20);
    dune.castShadow = false;
  }
  for (const [x, z] of [[-9.5, 0], [9.5, -0.5], [8.8, 11.8]]) palm(g, x, z, 0.9);
  camels(s, [[-8, 2], [7, 2], [9, 6], [5, 9.5], [-6, 9], [-9, 5]], { count: 6, y: 0.3 });
  visitors(s, [[-0.4, -0.6, -0.4, 1.6], [-7, 12.5, 6, 12.5]], { per: 2 });
  birds(s, { count: 8, height: 11, radius: 9, color: '#6d4c41' });
});

export const jalmahal = monument({
  title: 'JAL MAHAL', titleHi: 'जल महल',
  subtitle: 'Jaipur · the water palace', subtitleHi: 'जयपुर · पानी के बीच महल',
  sky: ['#355c9a', '#ffc6a8'], ground: '#8aa36a', soil: '#5e7347', tall: 12, orbit: 0.34,
}, (s) => {
  const g = s.solid;
  for (let i = 0; i < 7; i += 1) cyl(g, 0, 3.2, 3.2 + hash(i + 4) * 3, i % 2 ? '#5f7a5a' : '#6f8a66', -9.4 + i * 3.1, 0, -12.8, 7);
  water(s, 0, 2.4, 21, 21.6, { color: '#3f7fa0', rim: '#b9a888' });
  const z = -1.5;
  box(g, 13.6, 0.7, 7, '#c9a982', 0, 0, z);
  box(g, 12.4, 2.4, 5.8, '#dfa879', 0, 0.7, z);
  arcade(g, 11, 1.08, 0.7, 1.8, '#6b4a33', 0, 0.8, z + 2.92);
  box(g, 12.8, 0.25, 6.2, CREAM, 0, 3.1, z);
  box(g, 7.4, 1.5, 3.6, '#e8b78a', 0, 3.35, z);
  arcade(g, 7, 0.95, 0.55, 1.1, '#6b4a33', 0, 3.45, z + 1.82);
  for (const x of [-5.7, 5.7]) {
    for (const dz of [-2.4, 2.4]) {
      cyl(g, 0.85, 0.85, 3.2, '#d99c6e', x, 0.7, z + dz, 8);
      chhatri(g, x, 3.9, z + dz, 0.95, CREAM, '#e07a5f');
    }
  }
  box(g, 3, 0.9, 2.2, CREAM, 0, 4.85, z);
  onion(g, 0.9, CREAM, 0, 5.75, z);
  for (const x of [-2.6, 2.6]) chhatri(g, x, 4.85, z, 0.8, CREAM, '#e07a5f');
  for (let i = 0; i < 14; i += 1) bush(g, -5 + i * 0.75, z - 1.9, 0.75, '#3f7d4e', 3.3);
  boats(s, [[-8, 4], [0, 5.5], [8, 4], [8.5, 10], [0, 11.5], [-8.5, 9]], { count: 5 });
  birds(s, { count: 16, height: 7, radius: 8 });
});

export const umaidbhawan = monument({
  title: 'UMAID BHAWAN', titleHi: 'उम्मेद भवन',
  subtitle: 'Jodhpur · royal palace · 1943', subtitleHi: 'जोधपुर · राजमहल · 1943',
  sky: ['#457b9d', '#fbe3c0'], ground: '#6aa84f', tall: 14,
}, (s) => {
  const g = s.solid;
  const stone = '#e0ac74';
  box(g, 19.5, 3.4, 4.6, stone, 0, 0, -7);
  windows(g, 17, 2, 1.1, 1.5, 0.55, 1.1, '#6b4a33', 0, 0.35, -4.68);
  for (const x of [-9, -4.4, 4.4, 9]) {
    cyl(g, 1.15, 1.2, 5.4, '#e8b981', x, 0, -5.2, 12);
    windows(g, 1, 3, 0, 1.6, 0.5, 1.0, '#6b4a33', x, 0.6, -3.98);
    chhatri(g, x, 5.4, -5.2, 1.25, '#e8b981');
  }
  box(g, 7.4, 4.6, 5.2, '#e8b981', 0, 0, -6.8);
  windows(g, 5, 2, 1.35, 1.9, 0.75, 1.5, '#6b4a33', 0, 0.5, -4.18);
  for (let i = 0; i < 6; i += 1) cyl(g, 0.2, 0.22, 3.2, CREAM, -3 + i * 1.2, 1.1, -3.75, 10);
  box(g, 7.2, 0.45, 1.1, CREAM, 0, 4.3, -3.9);
  steps(g, 7.6, 4, 0.27, 0.5, CREAM, 0, 0, -1.9);
  cyl(g, 2.6, 2.8, 2, stone, 0, 4.6, -7.4, 20);
  windows(g, 4, 1, 0.8, 0, 0.45, 1.1, '#6b4a33', 0, 5.0, -4.65);
  cupola(g, 2.65, '#eebd85', 0, 6.6, -7.4, 1.25);
  flag(s, 0, 10, -7.4, { colors: PENNANT, pole: 2, width: 1.6 });

  box(s.base, 20, 0.05, 3, '#d9c29a', 0, 0, 0.8);
  box(s.base, 3, 0.05, 11, '#d9c29a', 0, 0, 7.6);
  water(s, -5.6, 6.6, 6, 4.6, { rim: CREAM });
  water(s, 5.6, 6.6, 6, 4.6, { rim: CREAM });
  fountains(s, [[-5.6, 6.6], [5.6, 6.6]], { height: 1.9, drops: 30 });
  for (let x = -9.5; x <= 9.5; x += 2.1) if (Math.abs(x) > 2) cypress(g, x, 11.4, 0.9);
  carriages(s, [[-8, 0.1], [8, 0.1], [9, 0.8], [8, 1.6], [-8, 1.6], [-9, 0.8]], { count: 3 });
  visitors(s, [[-1, 3, -1, 12.6], [1, 12.6, 1, 3]], { per: 3 });
  peacock(s, -3, 10.4, { turn: 0.2 });
  peacock(s, 3.2, 3.4, { turn: -0.3 });
  birds(s, { count: 10, height: 11, radius: 9 });
});
