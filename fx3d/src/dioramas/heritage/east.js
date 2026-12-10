// East, north and centre: Victoria Memorial, Golden Temple, Konark, Khajuraho, Sanchi, Rani ki Vav.
import { THREE, ball, box, cyl, group, hash } from '../lib.js';
import { GOLD, arcade, arch, chhatri, crenels, cupola, finial, onion, shikhara, steps, wheel, windows } from './kit.js';
import { birds, boats, carriages, fountains, peacock, procession, visitors } from './life.js';
import { bush, cypress, monument, palm, water } from './stage.js';

const MARBLE = '#f5f1e8';
const SHADE = '#b3aa9c';
const SANDSTONE = '#d9a671';
const CARVED = '#b97f4f';

export const victoria = monument({
  title: 'VICTORIA MEMORIAL', titleHi: 'विक्टोरिया मेमोरियल',
  subtitle: 'Kolkata · opened 1921', subtitleHi: 'कोलकाता · 1921 में खुला',
  sky: ['#4f7cac', '#fbd9c0'], ground: '#69a357', tall: 16,
}, (s) => {
  const g = s.solid;
  const z = -7;
  box(g, 18, 0.9, 7, SHADE, 0, 0, z);
  box(g, 15, 3.4, 4.6, MARBLE, 0, 0.9, z);
  windows(g, 11, 2, 1.25, 1.55, 0.6, 1.2, SHADE, 0, 1.1, z + 2.32);
  for (const x of [-7.6, 7.6]) {
    box(g, 2.8, 5, 5, MARBLE, x, 0.9, z);
    windows(g, 2, 3, 1.1, 1.4, 0.65, 1.0, SHADE, x, 1.2, z + 2.52);
    cyl(g, 1.05, 1.1, 0.9, MARBLE, x, 5.9, z, 8);
    cupola(g, 1.1, '#e6e0d2', x, 6.8, z, 1.1);
  }
  box(g, 6, 4.8, 5.6, MARBLE, 0, 0.9, z + 0.2);
  arch(g, 2.6, 3.8, SHADE, 0, 0.9, z + 3.02);
  for (const x of [-2.6, -1.9, 1.9, 2.6]) cyl(g, 0.16, 0.18, 3.8, MARBLE, x, 0.9, z + 3.15, 10);
  box(g, 6.4, 0.5, 6, MARBLE, 0, 5.7, z + 0.2);
  cyl(g, 2.5, 2.7, 2.2, MARBLE, 0, 6.2, z, 24);
  for (let i = 0; i < 10; i += 1) {
    const a = (i / 10) * Math.PI;
    cyl(g, 0.12, 0.12, 2, MARBLE, -Math.cos(a) * 2.75, 6.2, z + Math.sin(a) * 2.75, 8);
  }
  cupola(g, 2.7, '#e6e0d2', 0, 8.4, z, 1.15, null);
  cyl(g, 0.55, 0.75, 0.9, MARBLE, 0, 11.4, z, 12);
  for (const x of [-3, 3]) chhatri(g, x, 6.2, z + 2.2, 0.95, MARBLE);
  // The bronze angel turns on top of the dome.
  const angel = group(s.scene, 0, 12.3, z);
  cyl(angel, 0.08, 0.34, 1.1, '#6b5b3e', 0, 0, 0, 8);
  ball(angel, 0.16, '#6b5b3e', 0, 1.25, 0);
  for (const side of [-1, 1]) box(angel, 0.7, 0.1, 0.18, '#6b5b3e', side * 0.4, 0.85, 0).rotation.z = side * 0.4;
  s.animate((u) => { angel.rotation.y = u * Math.PI * 2 * s.loops; });

  water(s, 0, 3.6, 11, 6.6, { color: '#497f8c', rim: MARBLE });
  box(s.base, 22, 0.05, 3, '#c9b8a0', 0, 0, 9.6);
  for (const x of [-9, -7, 7, 9]) for (const pz of [0.6, 4, 7]) bush(g, x, pz, 1.4, '#2f7d4a');
  carriages(s, [[-9, 8.9], [9, 8.9], [10, 9.6], [9, 10.6], [-9, 10.6], [-10, 9.6]], { count: 3, horse: true });
  visitors(s, [[-6.4, 0, -6.4, 7.6], [6.4, 7.6, 6.4, 0], [-9, 12.4, 9, 12.4]], { per: 3 });
  birds(s, { count: 14, height: 13, radius: 8, z: -6 });
});

export const goldentemple = monument({
  title: 'GOLDEN TEMPLE', titleHi: 'स्वर्ण मंदिर',
  subtitle: 'Harmandir Sahib · Amritsar · 1604', subtitleHi: 'श्री हरमंदिर साहिब · अमृतसर · 1604',
  sky: ['#27477a', '#ffcf99'], ground: '#ece7da', soil: '#b9b09c', tall: 13, orbit: 0.28,
}, (s) => {
  const g = s.solid;
  const gold = '#e8b738';
  const deep = '#c9952a';
  box(g, 21, 2.4, 2.6, MARBLE, 0, 0, -12.4);
  windows(g, 17, 1, 1.2, 0, 0.7, 1.4, SHADE, 0, 0.3, -11.08);
  for (const x of [-9.4, -3.4, 3.4, 9.4]) { box(g, 1.8, 0.9, 1.8, MARBLE, x, 2.4, -12.4); cupola(g, 0.9, MARBLE, x, 3.3, -12.4); }
  cupola(g, 1.2, gold, 0, 2.4, -12.4);
  water(s, 0, 0.6, 17.6, 20.4, { color: '#2f6f86', rim: MARBLE });
  box(g, 1.8, 0.35, 8, MARBLE, 0, 0, 6.9);
  for (let z = 3.4; z < 10.8; z += 1.2) for (const x of [-0.85, 0.85]) {
    cyl(g, 0.06, 0.08, 0.9, gold, x, 0.35, z, 8);
    ball(g, 0.14, '#fff2c2', x, 1.35, z);
  }
  const z = -0.6;
  box(g, 7.6, 0.5, 7, MARBLE, 0, 0, z);
  box(g, 6, 2.4, 5.6, MARBLE, 0, 0.5, z);
  arcade(g, 5, 1.15, 0.7, 1.7, SHADE, 0, 0.6, z + 2.82);
  box(g, 6.3, 2.2, 5.9, gold, 0, 2.9, z);
  arcade(g, 7, 0.85, 0.5, 1.5, deep, 0, 3.15, z + 2.97);
  crenels(g, 6.3, gold, 0, 5.1, z + 2.8, 0, 0.24);
  for (const x of [-2.7, 2.7]) for (const dz of [-2.5, 2.5]) chhatri(g, x, 5.1, z + dz, 0.85, gold);
  box(g, 3.4, 1.7, 3.2, gold, 0, 5.1, z);
  arcade(g, 3, 0.95, 0.6, 1.1, deep, 0, 5.35, z + 1.62);
  onion(g, 1.5, gold, 0, 6.8, z);
  for (const x of [-1.4, 1.4]) for (const dz of [-1.3, 1.3]) onion(g, 0.32, gold, x, 6.8, z + dz);
  box(g, 2.2, 3.2, 1.4, MARBLE, 0, 0, 11.6);
  arch(g, 1.3, 2.4, SHADE, 0, 0, 12.32);
  cupola(g, 0.9, gold, 0, 3.2, 11.6);
  visitors(s, [[-10, -10.4, -10, 12], [10, 12, 10, -10.4], [-9, 12.4, -2, 12.4], [2, 12.4, 9, 12.4]], { per: 4, size: 0.75 });
  visitors(s, [[-0.35, 3.2, -0.35, 10.6], [0.35, 10.6, 0.35, 3.2]], { y: 0.35, per: 3, size: 0.65 });
  birds(s, { count: 14, height: 9, radius: 8 });
});

export const konark = monument({
  title: 'KONARK', titleHi: 'कोणार्क',
  subtitle: 'Sun Temple · Odisha · 13th century', subtitleHi: 'सूर्य मंदिर · ओडिशा · 13वीं सदी',
  sky: ['#c8553d', '#ffd97d'], ground: '#a9b26a', tall: 14, yaw: 0.42,
}, (s) => {
  const g = s.solid;
  const z = -5;
  box(g, 14, 2.6, 8.4, CARVED, 0, 0, z);
  box(g, 14.4, 0.3, 8.8, SANDSTONE, 0, 2.6, z);
  box(g, 7.4, 3, 6, SANDSTONE, -0.6, 2.9, z);
  arch(g, 1.6, 2.4, '#4f2f1a', -0.6, 2.9, z + 3.02);
  windows(g, 6, 1, 1.15, 0, 0.45, 1.8, CARVED, -0.6, 3.4, z + 3.04);
  let y = 5.9;
  [[8.4, 4], [6.6, 3], [4.8, 3]].forEach(([w, tiers]) => {
    for (let i = 0; i < tiers; i += 1) {
      const k = w - i * 0.5;
      box(g, k, 0.28, k * 0.82, i % 2 ? SANDSTONE : CARVED, -0.6, y, z);
      y += 0.42;
    }
    box(g, w * 0.55, 0.5, w * 0.45, CARVED, -0.6, y - 0.1, z);
    y += 0.4;
  });
  cyl(g, 1.2, 1.4, 0.5, SANDSTONE, -0.6, y, z, 16);
  cupola(g, 1, CARVED, -0.6, y + 0.5, z, 0.9);
  steps(g, 2.6, 7, 0.4, 0.42, SANDSTONE, 8.6, 0, z + 3);
  // The twelve-pair wheels of the sun's chariot; the near ones slowly turn.
  const turning = [-5.6, -2.9, -0.2, 2.5, 5.2].map((x) => wheel(s.scene, 1.15, '#8a5a34', x, 1.35, z + 4.45));
  s.animate((u) => turning.forEach((w) => { w.rotation.z = -u * Math.PI * 2; }), turning.length);
  for (let i = 0; i < 26; i += 1) box(g, 0.3, 0.7, 0.14, SANDSTONE, -6.8 + i * 0.54, 1.9, z + 4.22);
  // Horses straining forward, heads tossing.
  const horses = [-0.8, 0.9, 2.6, 4.3].map((x, i) => {
    const horse = group(s.scene, x + 3.4, 0, 3 + i * 0.35);
    box(horse, 0.7, 0.8, 1.6, '#c99a68', 0, 1, 0).rotation.x = -0.35;
    horse.neck = group(horse, 0, 1.9, 0.65);
    box(horse.neck, 0.35, 1, 0.35, '#c99a68', 0, 0, 0);
    box(horse.neck, 0.38, 0.4, 0.75, '#c99a68', 0, 0.85, 0.2);
    for (const side of [-0.24, 0.24]) {
      box(horse, 0.16, 1.1, 0.16, '#a8764a', side, 0, -0.55);
      box(horse, 0.16, 0.9, 0.16, '#a8764a', side, 0.8, 0.95).rotation.x = -0.9;
    }
    box(horse, 1.1, 0.2, 2.1, CARVED, 0, 0, 0);
    return horse;
  });
  s.animate((u) => horses.forEach((horse, i) => {
    horse.neck.rotation.x = 0.3 + Math.sin(u * Math.PI * 2 * s.loops * 3 + i) * 0.28;
  }), horses.length);
  for (const [x, pz] of [[-9.4, -11], [-6, -12], [8.8, -11], [9.6, 8], [-9.4, 8]]) palm(g, x, pz, 1.25);
  box(s.base, 18, 0.05, 3, '#d9bd8c', 0, 0, 8.4);
  visitors(s, [[-9, 7.6, 9, 7.6], [9, 9.2, -9, 9.2], [-8, 2.6, -1, 2.6]], { per: 4 });
  birds(s, { count: 14, height: 11, radius: 9, color: '#4e342e' });
});

function nagara(g, x, z, size) {
  box(g, 4.6 * size, 1.5 * size, 6.4 * size, CARVED, x, 0, z);
  box(g, 3.4 * size, 2.2 * size, 4.6 * size, SANDSTONE, x, 1.5 * size, z - 0.3 * size);
  windows(g, 3, 1, 1.05 * size, 0, 0.5 * size, 1.4 * size, '#6b4023', x, 1.9 * size, z + 2.02 * size);
  const y = 3.7 * size;
  shikhara(g, 1.5 * size, 7 * size, SANDSTONE, x, y, z - 1.4 * size, CARVED);
  for (const side of [-1, 1]) {
    shikhara(g, 0.75 * size, 4 * size, SANDSTONE, x + side * 1.2 * size, y, z - 1.2 * size, CARVED);
    shikhara(g, 0.5 * size, 2.6 * size, SANDSTONE, x + side * 1.5 * size, y, z - 0.2 * size, CARVED);
  }
  shikhara(g, 0.85 * size, 3.4 * size, SANDSTONE, x, y, z + 0.3 * size, CARVED);
  shikhara(g, 0.7 * size, 2.2 * size, SANDSTONE, x, y, z + 1.6 * size, CARVED);
  steps(g, 1.6 * size, 4, 0.36 * size, 0.4 * size, SANDSTONE, x, 0, z + 4.6 * size);
}

export const khajuraho = monument({
  title: 'KHAJURAHO', titleHi: 'खजुराहो',
  subtitle: 'Chandela temples · 950–1050', subtitleHi: 'चंदेल मंदिर · 950–1050',
  sky: ['#6d597a', '#ffb88c'], ground: '#73a35b', tall: 15, orbit: 0.34,
}, (s) => {
  const g = s.solid;
  nagara(g, -1.2, -5, 1.25);
  nagara(g, -7.8, -7.6, 0.75);
  nagara(g, 6.8, -2.6, 0.85);
  box(s.base, 2.4, 0.05, 12, '#d9bd8c', -1.2, 0, 7);
  water(s, 5.6, 7.6, 7, 6, { color: '#4c8c86', rim: SANDSTONE });
  for (const [x, z] of [[-9, 3], [-7, 8], [-9, 11.5], [9.4, 1], [-5, 12], [9, -10]]) bush(g, x, z, 2, '#2f7d4a');
  visitors(s, [[-1.8, 1.4, -1.8, 12.6], [-0.6, 12.6, -0.6, 1.4], [-8, 2, -4, 6]], { per: 3 });
  peacock(s, -5.4, 5.4, { turn: 0.35 });
  peacock(s, 3, 2.4, { turn: -0.3 });
  fountains(s, [[5.6, 7.6]], { height: 1.4 });
  birds(s, { count: 16, height: 12, radius: 8, color: '#2f9e44' });
});

export const sanchi = monument({
  title: 'SANCHI STUPA', titleHi: 'साँची स्तूप',
  subtitle: 'begun in the 3rd century BCE', subtitleHi: 'निर्माण ईसा पूर्व तीसरी सदी से',
  sky: ['#4895c9', '#ffe5b9'], ground: '#9aae62', tall: 13, orbit: 0.4,
}, (s) => {
  const g = s.solid;
  const stone = '#c9a680';
  const z = -3.4;
  cyl(g, 7.2, 7.4, 1.5, '#b38d66', 0, 0, z, 36);
  cupola(g, 6, stone, 0, 1.5, z, 0.92, null);
  const top = 1.5 + 6 * 0.92;
  box(g, 2.6, 0.8, 2.6, '#b38d66', 0, top - 0.2, z);
  cyl(g, 0.12, 0.12, 2.6, '#8a6a49', 0, top + 0.6, z, 8);
  [1.2, 0.9, 0.62].forEach((r, i) => cyl(g, r, r, 0.18, stone, 0, top + 1.2 + i * 0.65, z, 20));
  for (let i = 0; i < 48; i += 1) {
    const a = (i / 48) * Math.PI * 2;
    if (Math.abs(a - Math.PI / 2) < 0.22) continue;
    cyl(g, 0.13, 0.13, 1.2, '#d8b992', Math.cos(a) * 8.6, 0, z + Math.sin(a) * 8.6, 6);
    const rail = box(g, 1.15, 0.2, 0.16, '#d8b992', Math.cos(a + 0.065) * 8.6, 1.05, z + Math.sin(a + 0.065) * 8.6);
    rail.rotation.y = -(a + 0.065) - Math.PI / 2;
  }
  // The carved gateway: two posts and three curving lintels.
  for (const x of [-1.9, 1.9]) {
    box(g, 0.6, 6, 0.6, '#d8b992', x, 0, 7);
    for (let i = 0; i < 6; i += 1) box(g, 0.75, 0.16, 0.75, '#b38d66', x, 0.7 + i * 0.85, 7);
  }
  for (let i = 0; i < 3; i += 1) {
    const y = 3.8 + i * 0.95;
    box(g, 6, 0.38, 0.42, '#d8b992', 0, y, 7);
    for (const side of [-1, 1]) {
      const curl = cyl(g, 0.36, 0.36, 0.44, '#b38d66', side * 3.1, 0, 7, 12);
      curl.rotation.x = Math.PI / 2;
      curl.position.y = y + 0.19;
    }
  }
  cyl(g, 0.45, 0.45, 0.2, GOLD, 0, 6.2, 7, 16).rotation.x = Math.PI / 2;
  box(s.base, 3, 0.05, 8, '#d9c29a', 0, 0, 9.4);
  for (const [x, pz] of [[-9.6, 8], [-8, 11.6], [9.6, 8], [8, 11.6], [-9.8, -12], [9.8, -12]]) bush(g, x, pz, 2.2, '#4f8a4b');
  procession(s, [[0, 6], [-7, 3], [-9.4, -3], [-6, -10.4], [0, -12.6], [6, -10.4], [9.4, -3], [7, 3]], {
    count: 18, colors: ['#d1621b', '#b23a1e', '#e07a1f'],
  });
  visitors(s, [[-0.8, 8, -0.8, 13], [0.8, 13, 0.8, 8]], { per: 2 });
  birds(s, { count: 12, height: 11, radius: 8 });
});

export const ranikivav = monument({
  title: 'RANI KI VAV', titleHi: 'रानी की वाव',
  subtitle: "the queen's stepwell · Patan · 11th century", subtitleHi: 'रानी की बावड़ी · पाटन · 11वीं सदी',
  sky: ['#3f88a6', '#ffe1b0'], tall: 8, pitch: 0.82, orbit: 0.16, zoom: 1.02,
}, (s) => {
  const g = s.solid;
  const stone = '#d6a876';
  const deep = '#a8764e';
  // The ground is a frame around the well, so the steps can go down into it.
  const bank = (w, d, x, z) => { box(s.base, w, 0.6, d, '#86a860', x, -0.6, z); box(s.base, w - 0.2, 3.4, d - 0.2, '#8a5a3b', x, -4, z); };
  bank(3.6, 28, -9.2, 0);
  bank(3.6, 28, 9.2, 0);
  bank(14.8, 3.6, 0, -12.2);
  bank(14.8, 6, 0, 11);
  box(s.base, 14.8, 0.4, 18.4, deep, 0, -4.4, -1.2);
  for (let level = 0; level < 3; level += 1) {
    const y = -4 + level * 1.33;
    const inset = (2 - level) * 1.25;
    const back = -10.4 + inset;
    const half = 7.4 - inset;
    box(g, half * 2, 1.33, 0.9, level % 2 ? stone : '#c99668', 0, y, back);
    for (let i = 0; i <= 10; i += 1) {
      const x = -half + 0.3 + (i * (half * 2 - 0.6)) / 10;
      cyl(g, 0.16, 0.2, 1.1, '#ecc797', x, y, back + 0.7, 8);
      if (i < 10) arch(g, 0.55, 0.9, '#6b4529', x + (half - 0.3) / 10, y + 0.1, back + 0.47);
    }
    box(g, half * 2, 0.23, 1.5, '#ecc797', 0, y + 1.1, back + 0.4);
    for (const side of [-1, 1]) {
      box(g, 0.9, 1.33, 15.4 - inset * 2, level % 2 ? stone : '#c99668', side * half, y, -2.7 + inset * 0.2);
      windows(g, Math.floor(13 - inset * 2), 1, 1.1, 0, 0.5, 0.9, '#6b4529', side * (half - 0.47), y + 0.1, -2.7, -side * Math.PI / 2);
    }
  }
  for (let i = 0; i < 12; i += 1) box(g, 9.8 - 0.1 * i, 0.34 * (i + 1), 0.46, i % 2 ? stone : '#ecc797', 0, -4, 1.6 + i * 0.52);
  water(s, 0, -3.4, 8.8, 8.6, { color: '#2f8f83', rim: null, level: -3.9, mirror: false });
  for (const x of [-8.6, 8.6]) for (const z of [-8, -2, 4]) chhatri(g, x, 0, z, 0.95, stone);
  for (const [x, z] of [[-9.6, 11.4], [9.6, 11.4], [-9.4, -12], [9.4, -12]]) bush(g, x, z, 2, '#2f7d4a');
  visitors(s, [[-9.8, -10, -9.8, 10], [9.8, 10, 9.8, -10], [-7, 10, 7, 10], [-6, -12, 6, -12]], { per: 3 });
  visitors(s, [[-3.4, 1.2, 3.4, 1.2]], { y: -3.7, per: 3, size: 0.75 });
  peacock(s, -5, 12.2, { turn: 0.2 });
  birds(s, { count: 14, height: 5, radius: 6, color: '#2f9e44' });
});
