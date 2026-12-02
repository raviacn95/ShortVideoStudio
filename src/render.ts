import * as fs from 'node:fs';
import * as path from 'node:path';
import { buildWordCues, writeAssFile, type CaptionCue } from './captions.js';
import { ffmpegPath, probeDurationSeconds, runFfmpeg } from './ffmpeg.js';
import { FINISH_A, FINISH_V, audioSeconds, run, type Config, type Shot } from './pipeline.js';
import { kiteParams, RENDERER_VERSION, renderKite } from './renderer.js';
import { parseScript, type Scene } from './script.js';
import { synthesizeSpeech } from './tts.js';
import { assPathForFfmpeg, createSceneBackground, ensureDir, projectPath } from './visuals.js';
import { resolveMusicPath } from './music-library.js';

export interface RenderOptions {
  script: string;
  output: string;
  workDir?: string;
  voice?: string;
  musicPath?: string;
  musicMood?: string;
  targetDurationSec?: number;
}

export async function renderShortVideo(opts: RenderOptions): Promise<string> {
  const voice = opts.voice || process.env.TTS_VOICE || 'en-IN-PrabhatNeural';
  const workDir = opts.workDir || projectPath('.work', `render-${Date.now()}`);
  ensureDir(workDir);
  ensureDir(path.dirname(path.resolve(opts.output)));

  const scenes = parseScript(opts.script, opts.targetDurationSec ?? 52);
  console.log(`Scenes: ${scenes.length} (hook + body + CTA)`);
  if (/\bkite\b/i.test(opts.script)) {
    return renderKiteVideo(opts, scenes, voice, workDir);
  }

  const sceneFiles: string[] = [];
  const allCues: CaptionCue[] = [];
  let timeline = 0;
  const transitionSec = 0.35;

  for (const scene of scenes) {
    const id = `scene-${scene.index}`;
    const bg = path.join(workDir, `${id}.png`);
    const audio = path.join(workDir, `${id}.mp3`);
    const ass = path.join(workDir, `${id}.ass`);
    const mp4 = path.join(workDir, `${id}.mp4`);

    await createSceneBackground(bg, scene.index);
    console.log(`[${scene.index + 1}/${scenes.length}] TTS: ${scene.text.slice(0, 60)}...`);
    synthesizeSpeech(scene.text, audio, voice);

    let duration = probeDurationSeconds(audio);
    // Hook: cap first scene pacing for fast open; CTA slightly longer
    if (scene.role === 'hook') duration = Math.min(duration, 4.5);
    if (scene.role === 'cta') duration = Math.max(duration, 3.5);

    const cues = buildWordCues(scene.text, timeline, timeline + duration, scene.role === 'hook' || scene.role === 'cta');
    if (scene.role === 'cta') {
      cues.forEach((c) => (c.emphasis = true));
    }
    allCues.push(...cues);
    writeAssFile(cues, ass);

    const assEsc = assPathForFfmpeg(ass);
    const zoom = scene.role === 'hook' ? 1.08 : 1.05;
    const vf = [
      `scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920`,
      `zoompan=z='min(zoom+0.0012,${zoom})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=${Math.ceil(duration * 30)}:s=1080x1920:fps=30`,
      `ass='${assEsc}'`,
    ].join(',');

    runFfmpeg(
      [
        '-loop', '1', '-i', bg,
        '-i', audio,
        '-vf', vf,
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '192k', '-ar', '44100',
        '-t', String(duration),
        '-shortest', '-y', mp4,
      ],
      `scene ${scene.index + 1}`,
    );

    sceneFiles.push(mp4);
    timeline += duration - transitionSec;
  }

  const concatList = path.join(workDir, 'concat.txt');
  fs.writeFileSync(concatList, sceneFiles.map((f) => `file '${f.replace(/'/g, "'\\''")}'`).join('\n'));

  const stitched = path.join(workDir, 'stitched.mp4');
  runFfmpeg(['-f', 'concat', '-safe', '0', '-i', concatList, '-c', 'copy', '-y', stitched], 'concat');

  let totalDur = probeDurationSeconds(stitched);
  const minDur = 45;
  const maxDur = 60;
  if (totalDur < minDur) {
    const padded = path.join(workDir, 'padded.mp4');
    const padBy = Math.min(maxDur - totalDur, minDur - totalDur);
    console.log(`Padding ${padBy.toFixed(1)}s to reach ${minDur}s minimum...`);
    runFfmpeg(
      [
        '-i', stitched,
        '-vf', `tpad=stop_mode=clone:stop_duration=${padBy}`,
        '-af', `apad=pad_dur=${padBy}`,
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '192k', '-y', padded,
      ],
      'pad duration',
    );
    fs.copyFileSync(padded, stitched);
    totalDur = probeDurationSeconds(stitched);
  }
  console.log(`Stitched duration: ${totalDur.toFixed(1)}s`);

  const music = resolveMusicPath(opts.musicPath, opts.musicMood ?? 'upbeat', opts.script.slice(0, 80));
  if (music) {
    console.log(`Background music: ${path.basename(music)}`);
  }
  const output = path.resolve(opts.output);

  if (music && fs.existsSync(music)) {
    mixMusic(stitched, music, output, totalDur);
  } else {
    console.log('No background music in library. Run: npm run music:download');
    runFfmpeg(
      [
        '-i', stitched,
        '-vf', FINISH_V, '-af', FINISH_A,
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
        '-y', output,
      ],
      'final encode',
    );
  }

  console.log(`\nDone: ${output}`);
  console.log(`Resolution: 1080x1920 | H.264/AAC | ~${totalDur.toFixed(0)}s`);
  return output;
}

async function renderKiteVideo(opts: RenderOptions, scenes: Scene[], voice: string, workDir: string): Promise<string> {
  const shots: Shot[] = [];
  const allCues: CaptionCue[] = [];
  let timeline = 0;
  const pad = 0.1;
  for (const scene of scenes) {
    const audio = path.join(workDir, `scene-${scene.index}.mp3`);
    console.log(`[${scene.index + 1}/${scenes.length}] TTS: ${scene.text.slice(0, 60)}...`);
    synthesizeSpeech(scene.text, audio, voice);
    const duration = audioSeconds(audio) + pad;
    shots.push({
      id: `scene-${scene.index}`,
      line: scene.text,
      audio,
      seed: 424242 + scene.index,
      params: kiteParams(scene.text),
    });
    const cues = buildWordCues(scene.text, timeline, timeline + duration, scene.role === 'hook' || scene.role === 'cta');
    if (scene.role === 'cta') cues.forEach((c) => (c.emphasis = true));
    allCues.push(...cues);
    timeline += duration;
  }
  const stitched = path.join(workDir, 'stitched.mp4');
  const cfg: Config = { width: 1080, height: 1920, fps: 30, workDir, out: stitched, pad };
  await run(shots, cfg, renderKite, RENDERER_VERSION);
  const ass = path.join(workDir, 'captions.ass');
  writeAssFile(allCues, ass);
  const captioned = path.join(workDir, 'captioned.mp4');
  runFfmpeg(
    ['-i', stitched, '-vf', `ass='${assPathForFfmpeg(ass)}'`, '-c:a', 'copy', '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p', '-y', captioned],
    'captions',
  );
  const totalDur = probeDurationSeconds(captioned);
  const music = resolveMusicPath(opts.musicPath, opts.musicMood ?? 'upbeat', opts.script.slice(0, 80));
  const output = path.resolve(opts.output);
  if (music && fs.existsSync(music)) mixMusic(captioned, music, output, totalDur);
  else runFfmpeg(['-i', captioned, '-c', 'copy', '-movflags', '+faststart', '-y', output], 'final copy');
  console.log(`\nDone: ${output}`);
  return output;
}

function mixMusic(video: string, music: string, output: string, duration: number): void {
  runFfmpeg(
    [
      '-i', video,
      '-stream_loop', '-1', '-i', music,
      '-filter_complex',
      `[1:a]volume=0.18,afade=t=out:st=${Math.max(0, duration - 2)}:d=2[music];[0:a][music]amix=inputs=2:duration=first:dropout_transition=2[aout]`,
      '-map', '0:v', '-map', '[aout]',
      '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
      '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
      '-t', String(duration),
      '-y', output,
    ],
    'music mix',
  );
}

export { ffmpegPath };
