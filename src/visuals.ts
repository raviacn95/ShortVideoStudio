import sharp from 'sharp';
import * as fs from 'node:fs';
import * as path from 'node:path';

const PALETTES = [
  ['#0f0c29', '#302b63', '#24243e'],
  ['#141e30', '#243b55', '#1a1a2e'],
  ['#200122', '#6f0000', '#000000'],
  ['#0f2027', '#203a43', '#2c5364'],
  ['#232526', '#414345', '#000000'],
  ['#1a2a6c', '#b21f1f', '#fdbb2d'],
];

export async function createSceneBackground(outPng: string, index: number): Promise<void> {
  const [c1, c2, c3] = PALETTES[index % PALETTES.length];
  const w = 1080;
  const h = 1920;

  const svg = `
<svg width="${w}" height="${h}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:${c1}"/>
      <stop offset="55%" style="stop-color:${c2}"/>
      <stop offset="100%" style="stop-color:${c3}"/>
    </linearGradient>
    <radialGradient id="v" cx="50%" cy="35%" r="70%">
      <stop offset="0%" style="stop-color:#ffffff;stop-opacity:0.12"/>
      <stop offset="100%" style="stop-color:#000000;stop-opacity:0"/>
    </radialGradient>
  </defs>
  <rect width="100%" height="100%" fill="url(#g)"/>
  <rect width="100%" height="100%" fill="url(#v)"/>
  <circle cx="${200 + (index * 137) % 800}" cy="${400 + (index * 89) % 900}" r="280" fill="#ffffff" opacity="0.04"/>
</svg>`;

  await sharp(Buffer.from(svg)).png().toFile(outPng);
}

export function assPathForFfmpeg(assFile: string): string {
  return assFile.replace(/\\/g, '/').replace(/:/g, '\\:');
}

export function ensureDir(dir: string): void {
  fs.mkdirSync(dir, { recursive: true });
}

export function projectPath(...parts: string[]): string {
  return path.join(process.cwd(), ...parts);
}
