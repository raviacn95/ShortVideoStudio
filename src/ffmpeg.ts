import { spawnSync } from 'node:child_process';
import ffmpegStatic from 'ffmpeg-static';
import ffprobeStatic from 'ffprobe-static';

export function ffmpegPath(): string {
  const p = process.env.FFMPEG_PATH || ffmpegStatic;
  if (!p) throw new Error('FFmpeg not found. Set FFMPEG_PATH or reinstall ffmpeg-static.');
  return p;
}

export function ffprobePath(): string {
  const p = process.env.FFPROBE_PATH || ffprobeStatic.path;
  if (!p) throw new Error('FFprobe not found.');
  return p;
}

export function runFfmpeg(args: string[], label = 'ffmpeg'): void {
  const result = spawnSync(ffmpegPath(), args, { stdio: 'inherit', encoding: 'utf8' });
  if (result.status !== 0) {
    throw new Error(`${label} failed with exit code ${result.status}`);
  }
}

export function probeDurationSeconds(file: string): number {
  const result = spawnSync(
    ffprobePath(),
    ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', file],
    { encoding: 'utf8' },
  );
  if (result.status !== 0) throw new Error(`ffprobe failed for ${file}`);
  return Math.max(0.1, parseFloat(result.stdout.trim()) || 0.1);
}
