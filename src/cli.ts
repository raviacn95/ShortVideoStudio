#!/usr/bin/env node
import 'dotenv/config';
import * as fs from 'node:fs';
import * as path from 'node:path';
import { Command } from 'commander';
import { renderShortVideo } from './render.js';
import { projectPath } from './visuals.js';

const program = new Command();

program
  .name('short-video')
  .description('Render a 9:16 vertical short (1080x1920) from a text script')
  .option('-s, --script <text>', 'Narration script (replaces {USER_SCRIPT})')
  .option('-f, --file <path>', 'Read script from a text file')
  .option('-o, --output <path>', 'Output MP4 path', 'output/short.mp4')
  .option('--voice <id>', 'Edge TTS voice id', process.env.TTS_VOICE || 'en-IN-PrabhatNeural')
  .option('--music <path>', 'Background music MP3 (default: auto from library)')
  .option('--mood <mood>', 'Music mood: upbeat, cinematic, funk, dance, energetic', 'upbeat')
  .option('--duration <sec>', 'Target duration hint (45-60)', '52')
  .action(async (opts) => {
    let script = opts.script || '';
    if (opts.file) {
      script = fs.readFileSync(path.resolve(opts.file), 'utf8');
    }
    script = script.trim();
    if (!script) {
      console.error('Provide --script "..." or --file script.txt');
      process.exit(1);
    }

    ensureOutputDir(opts.output);
    await renderShortVideo({
      script,
      output: opts.output,
      voice: opts.voice,
      musicPath: opts.music,
      musicMood: opts.mood,
      targetDurationSec: Number(opts.duration) || 52,
    });
  });

function ensureOutputDir(out: string): void {
  const dir = path.dirname(path.resolve(out));
  fs.mkdirSync(dir, { recursive: true });
}

program.parse();
