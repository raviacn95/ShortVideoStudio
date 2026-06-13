import { listMusicTracks, loadMusicManifest } from './music-library.js';

const manifest = loadMusicManifest();
if (!manifest) {
  console.log('No music library. Run: npm run music:download');
  process.exit(1);
}

console.log(`\n${manifest.attribution}\n`);
console.log(`Tracks (${manifest.tracks.length}):\n`);
for (const t of listMusicTracks()) {
  console.log(`  [${t.mood}] ${t.title} (${t.file})`);
}
