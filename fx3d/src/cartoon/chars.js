// Jointed 3D cartoon characters. Every character comes from the same builder, so Babua and Gori
// look identical in every shot; villagers reuse it with different palettes.
import * as THREE from "three";
import { toon, part, sphere, limb, checkTexture, stripeTexture } from "./toon.js";

const SKIN = { babua: 0xc98a5a, gori: 0xd9a276, tan: 0xb87a4c, light: 0xe0b085, dark: 0x9c6440 };
const HAIR = 0x15100e;
const GOLD = 0xf2b632;

function eyes(head, white = 0xffffff) {
  const set = new THREE.Group();
  const out = [];
  for (const s of [-1, 1]) {
    const eye = new THREE.Group();
    eye.position.set(s * 0.17, 0.08, 0.38);
    eye.add(sphere(0.105, toon(white), 0.008, 1, 1.18, 0.55));
    const pupil = sphere(0.062, toon(0x1b0f0c), 0, 1, 1.1, 0.5);
    pupil.position.z = 0.04;
    const shine = sphere(0.022, new THREE.MeshBasicMaterial({ color: 0xffffff }), 0);
    shine.position.set(0.02, 0.025, 0.075);
    eye.add(pupil, shine);
    out.push(eye);
    set.add(eye);
  }
  head.add(set);
  return out;
}

function brows(head, color = HAIR) {
  const out = [];
  for (const s of [-1, 1]) {
    const b = part(new THREE.BoxGeometry(0.15, 0.03, 0.04), toon(color), 0.004);
    b.position.set(s * 0.17, 0.24, 0.4);
    head.add(b);
    out.push(b);
  }
  return out;
}

function mouth(head) {
  const smile = part(new THREE.TorusGeometry(0.085, 0.014, 6, 14, Math.PI), toon(0x4a1a18), 0);
  smile.rotation.z = Math.PI;
  smile.position.set(0, -0.11, 0.405);
  const open = sphere(0.075, toon(0x5a1414), 0.006, 1.25, 1, 0.4);
  open.position.set(0, -0.15, 0.4);
  const tongue = sphere(0.04, toon(0xe0607a), 0, 1.2, 0.6, 0.3);
  tongue.position.set(0, -0.06, 0.06);
  open.add(tongue);
  head.add(smile, open);
  return { smile, open };
}

function legs(hips, rig, pant, shoe, shortSkirt = false) {
  for (const [name, s] of [["L", 1], ["R", -1]]) {
    const leg = new THREE.Group();
    leg.position.set(s * 0.15, 0, 0);
    leg.add(limb(0.115, 0.34, pant));
    const shin = new THREE.Group();
    shin.position.y = -0.4;
    shin.add(limb(0.1, 0.32, pant));
    const foot = part(new THREE.BoxGeometry(0.2, 0.09, 0.36), shoe, 0.012);
    foot.position.set(0, -0.44, 0.07);
    const toes = sphere(0.085, toon(SKIN.tan), 0.01, 1, 0.55, 1);
    toes.position.set(0, -0.4, 0.12);
    shin.add(foot, toes);
    leg.add(shin);
    hips.add(leg);
    rig["leg" + name] = leg;
    rig["shin" + name] = shin;
    rig["foot" + name] = foot;
  }
}

function arms(torso, rig, sleeve, skin, sleeveLen = 0.3, bangles = false) {
  for (const [name, s] of [["L", 1], ["R", -1]]) {
    const arm = new THREE.Group();
    arm.position.set(s * 0.31, 0.42, 0);
    arm.add(sphere(0.105, sleeve, 0.012));
    arm.add(limb(0.088, 0.28, sleeve));
    const fore = new THREE.Group();
    fore.position.y = -0.34;
    fore.add(limb(0.075, 0.26, sleeveLen > 0.3 ? sleeve : skin));
    const hand = sphere(0.1, skin, 0.012);
    hand.position.y = -0.38;
    fore.add(hand);
    if (bangles) for (let i = 0; i < 3; i++) {
      const ring = part(new THREE.TorusGeometry(0.085, 0.014, 6, 16), toon(i % 2 ? 0xd8262f : GOLD), 0);
      ring.rotation.x = Math.PI / 2;
      ring.position.y = -0.27 - i * 0.025;
      fore.add(ring);
    }
    arm.add(fore);
    torso.add(arm);
    rig["arm" + name] = arm;
    rig["fore" + name] = fore;
    rig["hand" + name] = hand;
  }
}

function jhumka(side) {
  const g = new THREE.Group();
  const gold = toon(0xf5c542, { emissive: 0x3a2400 });
  const stud = sphere(0.032, gold, 0.004);
  const bell = part(new THREE.ConeGeometry(0.075, 0.13, 14), gold, 0.006);
  bell.rotation.x = Math.PI;
  bell.position.y = -0.1;
  const rim = part(new THREE.TorusGeometry(0.073, 0.01, 6, 16), toon(0xffffff), 0);
  rim.rotation.x = Math.PI / 2;
  rim.position.y = -0.165;
  const drop = sphere(0.022, toon(0xd8262f), 0.003);
  drop.position.y = -0.2;
  g.add(stud, bell, rim, drop);
  g.userData.side = side;
  return g;
}
export const makeJhumka = jhumka;

export function buildBabua(opts = {}) {
  const rig = {};
  const root = new THREE.Group();
  const hips = new THREE.Group();
  hips.position.y = 1.0;
  root.add(hips);
  const jeans = toon(0x24457a);
  hips.add(part(new THREE.CapsuleGeometry(0.22, 0.12, 6, 14), jeans, 0.014));
  legs(hips, rig, jeans, toon(0x6b3d1d));
  const torso = new THREE.Group();
  torso.position.y = 0.06;
  hips.add(torso);
  const shirtMat = toon(0xffffff, { map: checkTexture("#d62b32", "#f6efe0", 4) });
  const chest = part(new THREE.CapsuleGeometry(0.255, 0.34, 6, 16), shirtMat, 0.014);
  chest.position.y = 0.26;
  torso.add(chest);
  arms(torso, rig, shirtMat, toon(SKIN.babua), 0.3);
  const neck = new THREE.Group();
  neck.position.y = 0.64;
  torso.add(neck);
  const scarf = part(new THREE.TorusGeometry(0.2, 0.07, 10, 20), toon(0xd81f2a), 0.01);
  scarf.rotation.x = Math.PI / 2;
  scarf.position.y = -0.02;
  const tail = new THREE.Group();
  tail.position.set(0.1, -0.05, 0.19);
  const tailMesh = part(new THREE.BoxGeometry(0.15, 0.5, 0.035), toon(0xd81f2a, { map: stripeTexture("#d81f2a", "#ffcf3a", 10, false) }), 0.008);
  tailMesh.position.y = -0.25;
  tail.add(tailMesh);
  neck.add(scarf, tail);
  rig.scarfTail = tail;
  const head = new THREE.Group();
  head.position.y = 0.62;
  torso.add(head);
  const skin = toon(SKIN.babua);
  const skull = sphere(0.44, skin, 0.018, 1, 0.94, 0.98);
  skull.position.y = 0.4;
  head.add(skull);
  const faceHolder = new THREE.Group();
  faceHolder.position.y = 0.4;
  head.add(faceHolder);
  rig.eyes = eyes(faceHolder);
  rig.brows = brows(faceHolder);
  const nose = sphere(0.05, toon(0xb9774a), 0.006);
  nose.position.set(0, -0.02, 0.43);
  faceHolder.add(nose);
  Object.assign(rig, mouth(faceHolder));
  for (const s of [-1, 1]) {
    const ear = sphere(0.08, skin, 0.01, 0.55, 1, 0.9);
    ear.position.set(s * 0.43, 0, 0);
    faceHolder.add(ear);
  }
  const hair = part(new THREE.SphereGeometry(0.47, 24, 16, 0, Math.PI * 2, 0, 1.6), toon(HAIR), 0.012);
  hair.position.y = 0.43;
  hair.rotation.x = -0.9;
  head.add(hair);
  const quiff = part(new THREE.CapsuleGeometry(0.14, 0.22, 6, 12), toon(HAIR), 0.01);
  quiff.position.set(0, 0.88, 0.2);
  quiff.rotation.x = -1.1;
  head.add(quiff);
  const stubble = part(new THREE.SphereGeometry(0.43, 20, 12, 0, Math.PI * 2, 2.25, 0.6), toon(0x4a3a30, { transparent: true, opacity: 0.4 }), 0);
  stubble.position.y = 0.4;
  head.add(stubble);
  const glasses = new THREE.Group();
  for (const s of [-1, 1]) {
    const lens = part(new THREE.CylinderGeometry(0.115, 0.115, 0.03, 20), toon(0x111118), 0.006);
    lens.rotation.x = Math.PI / 2;
    lens.position.set(s * 0.17, 0, 0);
    glasses.add(lens);
  }
  const bridge = part(new THREE.BoxGeometry(0.1, 0.025, 0.03), toon(0x111118), 0);
  glasses.add(bridge);
  head.add(glasses);
  rig.glasses = glasses;
  const pocket = new THREE.Group();
  pocket.position.set(-0.2, 0.15, 0.24);
  torso.add(pocket);
  rig.pocket = pocket;
  Object.assign(rig, { root, hips, torso, head, kind: "babua", faceHolder, baseY: 1.0 });
  return rig;
}

export function buildGori(opts = {}) {
  const rig = {};
  const root = new THREE.Group();
  const hips = new THREE.Group();
  hips.position.y = 1.0;
  root.add(hips);
  const skin = toon(SKIN.gori);
  legs(hips, rig, skin, toon(GOLD));
  const profile = [[0.16, -0.95], [0.4, -0.95], [0.55, -0.7], [0.52, -0.45], [0.38, -0.15], [0.26, 0.05], [0.24, 0.12]].map(([x, y]) => new THREE.Vector2(x, y));
  const sariMat = toon(0xd0202a, { side: THREE.DoubleSide, map: stripeTexture("#d0202a", "#e02f3a", 12, true) });
  const skirt = part(new THREE.LatheGeometry(profile, 26), sariMat, 0.014);
  hips.add(skirt);
  const hem = part(new THREE.TorusGeometry(0.55, 0.035, 8, 30), toon(GOLD, { emissive: 0x3a2200 }), 0.006);
  hem.rotation.x = Math.PI / 2;
  hem.position.y = -0.82;
  hips.add(hem);
  rig.skirt = skirt;
  const torso = new THREE.Group();
  torso.position.y = 0.08;
  hips.add(torso);
  const blouse = toon(0xf0b020);
  const chest = part(new THREE.CapsuleGeometry(0.225, 0.3, 6, 16), blouse, 0.014);
  chest.position.y = 0.26;
  torso.add(chest);
  arms(torso, rig, blouse, skin, 0.22, true);
  const sash = part(new THREE.TorusGeometry(0.255, 0.05, 8, 24, Math.PI * 1.35), toon(0xd0202a), 0.008);
  sash.rotation.set(Math.PI / 2 - 0.5, 0, 0.6);
  sash.position.set(0, 0.34, 0);
  torso.add(sash);
  // pallu: a subdivided cloth strip from the shoulder; chars animate its vertices each frame
  const palluGeo = new THREE.PlaneGeometry(0.55, 1.5, 6, 14);
  palluGeo.translate(0, -0.75, 0);
  const pallu = new THREE.Mesh(palluGeo, toon(0xd0202a, { side: THREE.DoubleSide, map: stripeTexture("#d0202a", "#f2b632", 16, false) }));
  const palluHolder = new THREE.Group();
  palluHolder.position.set(0.1, 0.62, -0.2);
  palluHolder.add(pallu);
  torso.add(palluHolder);
  rig.pallu = pallu;
  rig.palluBase = Float32Array.from(palluGeo.attributes.position.array);
  const neck = new THREE.Group();
  neck.position.y = 0.64;
  torso.add(neck);
  const head = new THREE.Group();
  head.position.y = 0.62;
  torso.add(head);
  const skull = sphere(0.44, skin, 0.018, 1, 0.94, 0.98);
  skull.position.y = 0.4;
  head.add(skull);
  const faceHolder = new THREE.Group();
  faceHolder.position.y = 0.4;
  head.add(faceHolder);
  rig.eyes = eyes(faceHolder);
  for (const s of [-1, 1]) {
    const lash = part(new THREE.BoxGeometry(0.16, 0.018, 0.03), toon(0x0d0808), 0);
    lash.position.set(s * 0.17, 0.2, 0.395);
    lash.rotation.z = -s * 0.2;
    faceHolder.add(lash);
  }
  rig.brows = brows(faceHolder);
  const nose = sphere(0.045, toon(0xc58a5e), 0.006);
  nose.position.set(0, -0.02, 0.43);
  faceHolder.add(nose);
  const bindi = sphere(0.032, new THREE.MeshBasicMaterial({ color: 0xc8102e }), 0);
  bindi.position.set(0, 0.17, 0.43);
  faceHolder.add(bindi);
  for (const s of [-1, 1]) {
    const cheek = sphere(0.06, toon(0xe58080, { transparent: true, opacity: 0.55 }), 0, 1.2, 0.7, 0.3);
    cheek.position.set(s * 0.26, -0.07, 0.36);
    faceHolder.add(cheek);
  }
  Object.assign(rig, mouth(faceHolder));
  const hair = part(new THREE.SphereGeometry(0.48, 24, 16, 0, Math.PI * 2, 0, 1.75), toon(HAIR), 0.012);
  hair.position.set(0, 0.43, -0.04);
  hair.rotation.x = -0.85;
  head.add(hair);
  const bun = sphere(0.19, toon(HAIR), 0.01);
  bun.position.set(0, 0.78, -0.3);
  head.add(bun);
  const flower = sphere(0.07, toon(0xffffff), 0.006);
  flower.position.set(0.2, 0.74, -0.28);
  head.add(flower);
  const braid = new THREE.Group();
  braid.position.set(0, 0.5, -0.4);
  rig.braid = [];
  let parent = braid;
  for (let i = 0; i < 5; i++) {
    const seg = new THREE.Group();
    seg.position.y = i === 0 ? 0 : -0.2;
    seg.add(limb(0.07 - i * 0.006, 0.14, toon(HAIR), 0.01));
    parent.add(seg);
    rig.braid.push(seg);
    parent = seg;
  }
  head.add(braid);
  rig.jhumkaL = jhumka(1);
  rig.jhumkaR = jhumka(-1);
  rig.jhumkaL.position.set(0.43, 0.32, 0);
  rig.jhumkaR.position.set(-0.43, 0.32, 0);
  head.add(rig.jhumkaL, rig.jhumkaR);
  for (const s of [-1, 1]) {
    const ear = sphere(0.075, skin, 0.01, 0.55, 1, 0.9);
    ear.position.set(s * 0.43, 0.4, 0);
    head.add(ear);
  }
  Object.assign(rig, { root, hips, torso, head, kind: "gori", faceHolder, baseY: 1.0 });
  return rig;
}

const KURTA = [0xf2e8c8, 0x3aa17a, 0xf0a030, 0x4a7fd0, 0xe8d0f0];
const SARI = [0xd04a8a, 0x2f9a8a, 0xe08a20, 0x6a4ad0, 0xc03030];

export function buildVillager(index, role = "dancer") {
  const rig = {};
  const root = new THREE.Group();
  const hips = new THREE.Group();
  hips.position.y = 1.0;
  root.add(hips);
  const woman = index % 2 === 1;
  const skinCol = [SKIN.tan, SKIN.light, SKIN.dark, SKIN.babua][index % 4];
  const skin = toon(skinCol);
  const cloth = toon(woman ? SARI[index % SARI.length] : KURTA[index % KURTA.length]);
  const trouser = toon(woman ? SARI[(index + 2) % SARI.length] : [0xffffff, 0x2a2a3a, 0xc8b898][index % 3]);
  legs(hips, rig, trouser, toon(0x4a2a18));
  if (woman) {
    const profile = [[0.16, -0.9], [0.38, -0.9], [0.5, -0.62], [0.36, -0.2], [0.24, 0.1]].map(([x, y]) => new THREE.Vector2(x, y));
    hips.add(part(new THREE.LatheGeometry(profile, 22), toon(SARI[index % SARI.length], { side: THREE.DoubleSide }), 0.012));
  } else {
    hips.add(part(new THREE.CapsuleGeometry(0.22, 0.1, 6, 12), trouser, 0.012));
  }
  const torso = new THREE.Group();
  torso.position.y = 0.06;
  hips.add(torso);
  const chest = part(new THREE.CapsuleGeometry(0.25, 0.34, 6, 14), cloth, 0.012);
  chest.position.y = 0.26;
  torso.add(chest);
  arms(torso, rig, cloth, skin, 0.3, woman);
  const head = new THREE.Group();
  head.position.y = 0.62;
  torso.add(head);
  const skull = sphere(0.44, skin, 0.016, 1, 0.94, 0.98);
  skull.position.y = 0.4;
  head.add(skull);
  const faceHolder = new THREE.Group();
  faceHolder.position.y = 0.4;
  head.add(faceHolder);
  rig.eyes = eyes(faceHolder);
  rig.brows = brows(faceHolder);
  Object.assign(rig, mouth(faceHolder));
  const hairCol = index % 5 === 4 ? 0xe8e8e8 : HAIR;
  if (!woman && index % 3 === 0) {
    const turban = part(new THREE.SphereGeometry(0.5, 20, 14, 0, Math.PI * 2, 0, 1.6), toon([0xe85a20, 0xf0c020, 0xd02a3a][index % 3]), 0.012);
    turban.position.y = 0.42;
    turban.rotation.x = -0.25;
    head.add(turban);
  } else {
    const hair = part(new THREE.SphereGeometry(0.47, 22, 14, 0, Math.PI * 2, 0, woman ? 1.75 : 1.5), toon(hairCol), 0.01);
    hair.position.y = 0.43;
    hair.rotation.x = woman ? -0.85 : -0.8;
    head.add(hair);
  }
  if (!woman && index % 4 === 2) {
    const mustache = part(new THREE.CapsuleGeometry(0.03, 0.18, 4, 8), toon(hairCol), 0);
    mustache.rotation.z = Math.PI / 2;
    mustache.position.set(0, -0.07, 0.42);
    faceHolder.add(mustache);
  }
  if (role === "dhol") {
    const barrel = part(new THREE.CylinderGeometry(0.17, 0.17, 0.62, 16), toon(0x9a5a28, { map: stripeTexture("#b0642a", "#8a4a20", 6, false) }), 0.012);
    barrel.rotation.z = Math.PI / 2;
    barrel.position.set(0, 0.25, 0.32);
    for (const s of [-1, 1]) {
      const skinHead = part(new THREE.CylinderGeometry(0.19, 0.19, 0.03, 16), toon(0xf4ead0), 0.008);
      skinHead.rotation.z = Math.PI / 2;
      skinHead.position.set(s * 0.32, 0.25, 0.32);
      torso.add(skinHead);
    }
    torso.add(barrel);
    rig.dholak = barrel;
  }
  Object.assign(rig, { root, hips, torso, head, kind: role, faceHolder, baseY: 1.0, woman });
  return rig;
}
