// West and south: Gateway of India, Charminar, Mysore Palace, Meenakshi, Thanjavur, Hampi.
import { THREE, ball, box, cyl, group, hash } from '../lib.js';
import { GOLD, arcade, arch, chhatri, crenels, cupola, finial, gopuram, minaret, onion, rampart, steps, wheel, windows } from './kit.js';
import { birds, boats, carriages, coracles, elephants, fireworks, flag, fountains, lamps, peacock, procession, rickshaws, visitors } from './life.js';
import { bush, monument, palm, water } from './stage.js';

const BASALT = '#d8b56e';
const SHADOW = '#6e5530';
const IVORY = '#f1e4c8';
const GRANITE = '#c19a6b';
const GOPURAM = ['#e07a5f', '#2a9d8f', '#f4a261', '#457b9d', '#e9c46a', '#d1495b'];

export const gateway = monument({
  title: 'GATEWAY OF INDIA', titleHi: 'गेटवे ऑफ़ इंडिया',
  subtitle: 'Mumbai · completed 1924', subtitleHi: 'मुंबई · 1924 में पूरा हुआ',
  sky: ['#2f6690', '#ffd6ba'], ground: '#b8a58a', soil: '#85735a', tall: 14, orbit: 0.3,
}, (s) => {
  const g = s.solid;
  box(g, 20, 0.9, 9, '#c9b391', 0, 0, -6);
  box(g, 7.4, 8.6, 4.2, BASALT, 0, 0.9, -6.6);
  arch(g, 4.2, 6.8, '#a98a4f', 0, 0.9, -4.48);
  arch(g, 3.4, 6.0, SHADOW, 0, 0.9, -4.46);
  box(g, 8.2, 0.5, 5, IVORY, 0, 9.5, -6.6);
  box(g, 5, 1, 3.4, BASALT, 0, 10, -6.6);
  arcade(g, 7, 0.62, 0.34, 0.7, SHADOW, 0, 10.1, -4.88);
  for (const x of [-3.6, 3.6]) for (const z of [-8.4, -4.8]) {
    cyl(g, 0.55, 0.65, 10.2, '#e2c07c', x, 0.9, z, 8);
    cupola(g, 0.65, '#e2c07c', x, 11.1, z, 1.3);
  }
  for (const side of [-1, 1]) {
    const x = side * 6.4;
    box(g, 4.6, 5.8, 3.4, BASALT, x, 0.9, -6.8);
    arch(g, 2.4, 3.8, SHADOW, x, 0.9, -5.08);
    arcade(g, 5, 0.8, 0.45, 0.9, SHADOW, x, 5.2, -5.08);
    box(g, 5, 0.35, 3.8, IVORY, x, 6.7, -6.8);
    for (const dx of [-1.8, 1.8]) chhatri(g, x + dx, 7.05, -5.6, 0.8, BASALT);
  }
  for (let x = -9.5; x <= 9.5; x += 1.2) cyl(g, 0.09, 0.09, 0.7, '#6b6b6b', x, 0.9, -1.7, 8);
  box(g, 20, 0.1, 0.1, '#6b6b6b', 0, 1.55, -1.7);

  water(s, 0, 6, 21, 14.6, { color: '#356d8c', rim: null });
  boats(s, [[-8, 2], [0, 3.6], [8, 2], [8.5, 9], [0, 11], [-8.5, 9]], { count: 5 });
  visitors(s, [[-9, -3.4, 9, -3.4], [9, -2.6, -9, -2.6], [-9, -10, -3, -10]], { y: 0.9, per: 4 });
  birds(s, { count: 24, height: 5, radius: 8, color: '#9aa5b1', z: -1 });
});

export const charminar = monument({
  title: 'CHARMINAR', titleHi: 'चारमीनार',
  subtitle: 'Hyderabad · 1591', subtitleHi: 'हैदराबाद · 1591',
  sky: ['#5a67d8', '#ffd8a8'], ground: '#b0937a', soil: '#7d6450', tall: 18, orbit: 0.42,
}, (s) => {
  const g = s.solid;
  const stone = '#e8d3a9';
  const trim = '#f6e8c8';
  const z = -3;
  box(g, 5, 5.2, 5, SHADOW, 0, 0, z); // the shaded hall seen through the four great arches
  for (const x of [-3.6, 3.6]) for (const dz of [-3.6, 3.6]) {
    box(g, 2, 7.2, 2, stone, x, 0, z + dz);
    minaret(g, x, 7.2, z + dz, 7, stone, trim);
  }
  for (const [ry, dx, dz] of [[0, 0, 3.6], [Math.PI, 0, -3.6], [Math.PI / 2, 3.6, 0], [-Math.PI / 2, -3.6, 0]]) {
    const face = group(g, dx, 0, z + dz);
    face.rotation.y = ry;
    for (const side of [-1, 1]) box(face, 0.5, 5.2, 0.9, stone, side * 2.35, 0, 0);
    box(face, 5.2, 2.2, 0.9, stone, 0, 5.2, 0);
    for (const side of [-1, 1]) box(face, 1.9, 1.4, 0.8, stone, side * 1.55, 4.2, 0).rotation.z = side * -0.55;
    arcade(face, 7, 0.65, 0.38, 0.85, SHADOW, 0, 5.5, 0.47);
    box(face, 5.4, 0.25, 1.1, trim, 0, 7.2, 0);
    arcade(face, 9, 0.52, 0.3, 0.8, SHADOW, 0, 7.5, 0.22);
    box(face, 5.2, 1.2, 0.4, stone, 0, 7.45, 0);
    arcade(face, 9, 0.52, 0.3, 0.8, SHADOW, 0, 7.55, 0.22);
    crenels(face, 5.2, trim, 0, 8.65, 0, 0, 0.22);
    ball(face, 0.5, '#fffaf0', 0, 6.6, 0.4).scale.z = 0.25;
  }

  box(s.base, 22, 0.05, 3.6, '#5c5f66', 0, 0, 3);
  box(s.base, 3.4, 0.06, 28, '#5c5f66', -7, 0, 0);
  box(s.base, 3.4, 0.06, 28, '#5c5f66', 7, 0, 0);
  for (let i = 0; i < 14; i += 1) {
    const x = -4.6 + (i % 7) * 1.55;
    const sz = 7.4 + Math.floor(i / 7) * 3.2;
    box(g, 1.1, 0.7, 0.9, '#8d5a3b', x, 0, sz);
    box(g, 1.4, 0.1, 1.4, ['#e63946', '#ffb703', '#8338ec', '#06d6a0'][i % 4], x, 1.5, sz);
    for (let n = 0; n < 4; n += 1) ball(g, 0.14, ['#ff006e', '#fb5607', '#ffbe0b'][(i + n) % 3], x - 0.35 + n * 0.23, 0.82, sz + 0.2);
  }
  rickshaws(s, [[-7, -11], [-7, 3], [-2, 3], [7, 3], [7, 11], [7.8, 3], [7.8, -11], [0, -12.5]], { count: 8 });
  visitors(s, [[-4.8, 5.8, 4.8, 5.8], [4.8, 9, -4.8, 9], [-4.8, 12.4, 4.8, 12.4], [0, -9, 0, 1]], { per: 3 });
  birds(s, { count: 18, height: 12, radius: 7, color: '#9aa5b1', z });
});

export const mysore = monument({
  title: 'MYSORE PALACE', titleHi: 'मैसूर पैलेस',
  subtitle: 'Mysuru · lit for Dasara', subtitleHi: 'मैसूर · दशहरे की रोशनी',
  sky: ['#14123b', '#6b3f69'], ground: '#4f6b48', soil: '#3b3a35', tall: 17, dim: 0.62,
}, (s) => {
  const g = s.solid;
  const wall = '#d9b98c';
  const dome = '#a63d40';
  const z = -6.4;
  box(g, 20, 4, 4, wall, 0, 0, z);
  windows(g, 15, 2, 1.3, 1.8, 0.75, 1.35, '#ffb84d', 0, 0.3, z + 2.02);
  box(g, 20.4, 0.3, 4.4, IVORY, 0, 4, z);
  for (const x of [-9.4, 9.4]) {
    cyl(g, 1.2, 1.25, 6.4, '#e3c699', x, 0, z + 1.4, 8);
    windows(g, 1, 3, 0, 1.9, 0.55, 1.1, '#ffb84d', x, 0.7, z + 2.7);
    onion(g, 1.25, dome, x, 6.4, z + 1.4);
  }
  for (const x of [-5, 5]) {
    box(g, 2.8, 5.6, 4.4, '#e3c699', x, 0, z + 0.4);
    arch(g, 1.7, 3.2, '#ffb84d', x, 0.2, z + 2.62);
    arcade(g, 3, 0.7, 0.45, 1.0, '#ffb84d', x, 4.1, z + 2.62);
    onion(g, 1.2, dome, x, 5.6, z + 0.4);
  }
  box(g, 5.4, 6, 4.8, '#e8cda2', 0, 0, z + 0.2);
  arch(g, 2.8, 4.4, '#ffcc66', 0, 0.2, z + 2.62);
  arcade(g, 5, 0.9, 0.55, 1.1, '#ffb84d', 0, 4.7, z + 2.62);
  box(g, 3.4, 3, 3.2, wall, 0, 6, z);
  arcade(g, 3, 0.95, 0.65, 1.8, '#ffb84d', 0, 6.4, z + 1.62);
  box(g, 2.6, 1.4, 2.6, IVORY, 0, 9, z);
  onion(g, 1.55, GOLD, 0, 10.4, z);
  for (const x of [-2.4, 2.4]) chhatri(g, x, 6, z + 1.6, 0.9, IVORY, dome);

  const bulbs = [];
  const string = (x0, x1, y, dz, n) => {
    for (let i = 0; i <= n; i += 1) bulbs.push([x0 + ((x1 - x0) * i) / n, y, dz]);
  };
  string(-10, 10, 4.4, z + 2.25, 70);
  string(-10, 10, 2.1, z + 2.1, 60);
  string(-6.4, -3.6, 5.7, z + 2.7, 10);
  string(3.6, 6.4, 5.7, z + 2.7, 10);
  string(-2.7, 2.7, 6.1, z + 2.75, 20);
  string(-1.7, 1.7, 9.1, z + 1.7, 12);
  for (const x of [-2.7, 2.7, -9.4, 9.4]) for (let y = 0.4; y < 6; y += 0.45) bulbs.push([x, y, z + 2.75]);
  lamps(s, bulbs);

  box(s.base, 22, 0.05, 4.4, '#7a5a45', 0, 0, 2.6);
  for (let x = -9.6; x <= 9.6; x += 2.4) { cyl(g, 0.08, 0.1, 1.8, '#333333', x, 0, 6.4, 8); }
  lamps(s, Array.from({ length: 9 }, (_, i) => [-9.6 + i * 2.4, 1.95, 6.4]), { size: 0.34 });
  elephants(s, [[-8, 1.4], [8, 1.4], [9, 2.6], [8, 3.9], [-8, 3.9], [-9, 2.6]], { count: 5, size: 0.7 });
  visitors(s, [[-9, 8, 9, 8], [9, 10, -9, 10], [-9, 12, 9, 12]], { per: 4 });
  fireworks(s, [[-6, 13, -8], [5, 15, -9], [0, 14, -4]]);
});

export const meenakshi = monument({
  title: 'MEENAKSHI TEMPLE', titleHi: 'मीनाक्षी मंदिर',
  subtitle: 'Madurai · towers of colour', subtitleHi: 'मदुरै · रंगों के गोपुरम',
  sky: ['#2a7fbf', '#ffe0ac'], ground: '#d8c3a0', soil: '#a68a62', tall: 17,
}, (s) => {
  const g = s.solid;
  gopuram(g, -6.4, 0, -8.6, 5, 3.2, 9, 1.25, GOPURAM);
  gopuram(g, 6.4, 0, -8.6, 5, 3.2, 9, 1.25, [...GOPURAM].reverse());
  gopuram(g, 0, 0, -11.4, 3.6, 2.6, 7, 1.1, GOPURAM.slice(2));
  box(g, 5.4, 2, 3, IVORY, 0, 0, -6.4);
  for (const x of [-1.4, 1.4]) {
    box(g, 1.7, 0.8, 1.7, GOLD, x, 2, -6.4);
    cupola(g, 0.9, GOLD, x, 2.8, -6.4, 1.1);
  }
  for (let i = 0; i < 28; i += 1) {
    const color = i % 2 ? '#b23a2a' : '#f5efe0';
    for (const side of [-1, 1]) box(g, 0.55, 1.5, 0.5, color, side * 10.4, 0, -4.6 + i * 0.55);
  }
  gopuram(g, -8.4, 0, 12, 3, 2, 4, 0.95, GOPURAM);
  gopuram(g, 8.4, 0, 12, 3, 2, 4, 0.95, GOPURAM);

  water(s, 0, 4.4, 11, 10.6, { color: '#3f8f7a', rim: '#c9a97a' });
  for (let i = 0; i < 24; i += 1) cyl(g, 0.11, 0.13, 1.3, '#d9bd8c', -6.6, 0, -0.6 + i * 0.45, 8);
  for (let i = 0; i < 24; i += 1) cyl(g, 0.11, 0.13, 1.3, '#d9bd8c', 6.6, 0, -0.6 + i * 0.45, 8);
  for (const x of [-6.9, 6.9]) box(g, 1.1, 0.22, 11.2, '#b98a5e', x, 1.3, 4.6);
  // The golden lotus the temple tank is named for.
  cyl(g, 0.16, 0.2, 0.9, GOLD, 0, 0, 4.4, 8);
  for (let i = 0; i < 10; i += 1) {
    const petal = cyl(g, 0, 0.32, 1, GOLD, Math.cos(i * 0.628) * 0.45, 0.7, 4.4 + Math.sin(i * 0.628) * 0.45, 6);
    petal.rotation.set(Math.sin(i * 0.628) * 0.6, 0, -Math.cos(i * 0.628) * 0.6);
  }
  visitors(s, [[-8.4, -1, -8.4, 9.5], [8.4, 9.5, 8.4, -1], [-5, -2.4, 5, -2.4], [-5, 11.4, 5, 11.4]], { per: 4 });
  birds(s, { count: 14, height: 13, radius: 8, color: '#2f9e44', z: -7 });
});

export const thanjavur = monument({
  title: 'BRIHADEESWARA', titleHi: 'बृहदीश्वर मंदिर',
  subtitle: 'Thanjavur · completed 1010', subtitleHi: 'तंजावुर · 1010 में पूरा हुआ',
  sky: ['#3d7ab5', '#ffd9a8'], ground: '#a7b56a', tall: 19, orbit: 0.36,
}, (s) => {
  const g = s.solid;
  const x = -1.6;
  const z = -7.4;
  box(g, 8.4, 1.2, 8.4, '#a87f55', x, 0, z);
  box(g, 7, 3.4, 7, GRANITE, x, 1.2, z);
  windows(g, 5, 2, 1.3, 1.55, 0.6, 1.1, SHADOW, x, 1.5, z + 3.52);
  for (let i = 0; i < 12; i += 1) {
    const w = 6.4 - i * 0.38;
    const y = 4.6 + i * 0.78;
    box(g, w, 0.55, w, i % 2 ? GRANITE : '#cda877', x, y, z);
    box(g, w + 0.22, 0.23, w + 0.22, '#e0c093', x, y + 0.55, z);
    for (let n = 0; n < Math.floor(w * 1.6); n += 1) box(g, 0.22, 0.4, 0.14, '#a87f55', x - w / 2 + 0.35 + n * 0.62, y + 0.08, z + w / 2 + 0.05);
  }
  cyl(g, 1.2, 1.35, 0.7, '#cda877', x, 13.96, z, 8);
  cupola(g, 1.75, '#b8905f', x, 14.66, z, 0.95);
  box(g, 5, 2.8, 5, GRANITE, x, 0, -0.9);
  for (let i = 0; i < 5; i += 1) cyl(g, 0.17, 0.2, 2.2, '#e0c093', x - 2 + i, 0, 1.75, 8);
  box(g, 5.4, 0.35, 0.9, '#e0c093', x, 2.2, 1.7);
  // Nandi under his pavilion, facing the shrine.
  box(g, 3.4, 0.7, 3.4, '#a87f55', x, 0, 6.4);
  box(g, 1, 0.8, 1.7, '#4a4a52', x, 0.7, 6.5);
  ball(g, 0.4, '#4a4a52', x, 1.6, 6.8);
  box(g, 0.55, 0.6, 0.7, '#4a4a52', x, 1.25, 5.55);
  for (const dx of [-1.4, 1.4]) for (const dz of [-1.4, 1.4]) cyl(g, 0.14, 0.17, 2.3, '#e0c093', x + dx, 0.7, 6.4 + dz, 8);
  box(g, 3.6, 0.4, 3.6, '#cda877', x, 3, 6.4);
  rampart(g, 24, 1.2, '#b07f55', -10.4, 0, 0, Math.PI / 2, 0.5);
  gopuram(g, x, 0, 11.8, 4, 1.8, 3, 1.1, [GRANITE, '#cda877']);
  for (const [px, pz] of [[7.6, -10], [9.4, -5], [8.2, 3], [9.2, 9]]) palm(g, px, pz, 1.3);
  elephants(s, [[4.2, -6], [7, 0], [6.4, 8], [4, 4]], { count: 1, size: 0.85 });
  visitors(s, [[-7, 9.4, -7, -2], [2.6, 4, 2.6, 10], [-5, 3.6, 2, 3.6]], { per: 4 });
  birds(s, { count: 12, height: 16, radius: 7, z: -7 });
});

export const hampi = monument({
  title: 'HAMPI', titleHi: 'हम्पी',
  subtitle: 'the stone chariot of Vijayanagara', subtitleHi: 'विजयनगर का पत्थर का रथ',
  sky: ['#ef8354', '#ffe8b6'], ground: '#c9a06a', soil: '#96713f', tall: 15,
}, (s) => {
  const g = s.solid;
  gopuram(g, -5.4, 0, -10, 4.6, 3, 8, 1.15, ['#eadbbd', '#d9c49a']);
  for (let i = 0; i < 34; i += 1) {
    const x = 2 + hash(i) * 8.6;
    const z = -13 + hash(i + 1) * 5.4;
    bush(g, x, z, 1 + hash(i + 2) * 2.4, i % 2 ? '#b0795a' : '#c18a66');
  }
  const stone = '#b9a894';
  const cx = 1;
  const cz = -1.2;
  box(g, 7, 0.5, 3.8, '#93826f', cx, 0, cz);
  box(g, 6, 0.8, 3, stone, cx, 1.4, cz);
  box(g, 4.2, 2.4, 2.6, stone, cx - 0.4, 2.2, cz);
  for (let i = 0; i < 5; i += 1) cyl(g, 0.13, 0.17, 2.2, '#d3c4ae', cx - 2.3 + i * 0.95, 2.2, cz + 1.4, 8);
  arch(g, 1.2, 1.8, '#4a3f35', cx - 0.4, 2.2, cz + 1.33);
  box(g, 5.2, 0.4, 3.4, '#d3c4ae', cx - 0.4, 4.6, cz);
  box(g, 3.6, 0.5, 2.6, stone, cx - 0.4, 5, cz);
  box(g, 2.4, 0.5, 1.9, '#d3c4ae', cx - 0.4, 5.5, cz);
  cupola(g, 1, stone, cx - 0.4, 6, cz, 0.85, '#8f7f6a');
  steps(g, 1.4, 3, 0.22, 0.4, '#d3c4ae', cx + 4.2, 0, cz + 0.8);
  for (const dx of [-2, 2]) wheel(g, 1.05, '#8a7a66', cx + dx, 1.55, cz + 1.9);
  for (const dx of [2.9, 3.7]) {
    box(g, 0.6, 0.7, 1.2, stone, cx + dx, 0.5, cz - 0.4 + (dx - 2.9));
    box(g, 0.35, 0.7, 0.4, stone, cx + dx, 1.0, cz + 0.2 + (dx - 2.9));
  }

  water(s, 0, 8.6, 21, 9, { color: '#4a8f87', rim: '#b0795a' });
  for (let i = 0; i < 16; i += 1) bush(g, -10 + hash(i + 30) * 20, 4.2 + (i % 2) * 8.8, 0.7 + hash(i + 31), '#b0795a');
  for (const [x, z] of [[-9.6, 1], [-8.4, -2], [9.6, 2], [8.6, -1], [-9, -6]]) palm(g, x, z, 1.15);
  coracles(s, [[-7, 6], [0, 7.5], [7, 6], [6, 11], [-6, 11]], { count: 4 });
  visitors(s, [[-6, 1.8, 7, 1.8], [-5, -6, -5, -0.5]], { per: 4 });
  birds(s, { count: 12, height: 12, radius: 8, color: '#5d4037' });
});
