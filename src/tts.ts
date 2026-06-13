import { spawnSync } from 'node:child_process';
import * as path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');

export function synthesizeSpeech(text: string, outMp3: string, voice: string): void {
  const py = process.env.PYTHON || 'python';
  const script = path.join(root, 'scripts', 'tts.py');
  const result = spawnSync(py, [script, text, voice, outMp3], { encoding: 'utf8' });
  if (result.status !== 0) {
    throw new Error(
      `TTS failed. Install Python deps: pip install -r requirements.txt\n${result.stderr || result.stdout}`,
    );
  }
}
