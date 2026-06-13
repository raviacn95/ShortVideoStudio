import * as fs from 'node:fs';
import * as path from 'node:path';
import { projectPath } from './visuals.js';

export interface MusicTrack {
  id: string;
  title: string;
  file: string;
  mood: string;
  license: string;
  artist: string;
}

export interface MusicManifest {
  license: string;
  source: string;
  attribution: string;
  tracks: MusicTrack[];
}

export function loadMusicManifest(): MusicManifest | null {
  const manifestPath = projectPath('assets', 'music', 'manifest.json');
  if (!fs.existsSync(manifestPath)) return null;
  const raw = fs.readFileSync(manifestPath, 'utf8').replace(/^\uFEFF/, '');
  return JSON.parse(raw) as MusicManifest;
}

export function listMusicTracks(): MusicTrack[] {
  return loadMusicManifest()?.tracks ?? [];
}

/** Pick a track by mood keyword or random from library. */
export function pickMusicTrack(mood?: string, seed?: string): string | undefined {
  const tracks = listMusicTracks();
  if (tracks.length === 0) return undefined;

  let pool = tracks;
  if (mood) {
    const filtered = tracks.filter((t) => t.mood.toLowerCase().includes(mood.toLowerCase()));
    if (filtered.length > 0) pool = filtered;
  }

  if (seed) {
    let hash = 0;
    for (let i = 0; i < seed.length; i++) hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
    return projectPath('assets', 'music', pool[hash % pool.length].file);
  }

  const pick = pool[Math.floor(Math.random() * pool.length)];
  return projectPath('assets', 'music', pick.file);
}

export function resolveMusicPath(explicit?: string, mood = 'upbeat', seed?: string): string | undefined {
  if (explicit && fs.existsSync(explicit)) return path.resolve(explicit);
  const fromLib = pickMusicTrack(mood, seed);
  if (fromLib && fs.existsSync(fromLib)) return fromLib;
  const fallback = projectPath('assets', 'music', 'upbeat.mp3');
  if (fs.existsSync(fallback)) return fallback;
  return undefined;
}
