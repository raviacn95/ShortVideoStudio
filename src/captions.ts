import * as fs from 'node:fs';

export interface CaptionCue {
  start: number;
  end: number;
  text: string;
  emphasis: boolean;
}

/** Build ASS subtitles with bold social-style captions (center, large). */
export function writeAssFile(cues: CaptionCue[], outPath: string): void {
  const header = `[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,Arial Black,72,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,4,2,2,40,40,320,1
Style: Body,Arial,58,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,3,1,2,40,40,280,1
Style: CTA,Arial Black,64,&H0000FFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,4,2,2,40,40,300,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
`;

  const lines = cues.map((c) => {
    const style = c.emphasis ? 'Hook' : 'Body';
    const safe = c.text.replace(/\\/g, '\\\\').replace(/\n/g, '\\N').replace(/[{}]/g, '');
    return `Dialogue: 0,${toAssTime(c.start)},${toAssTime(c.end)},${style},,0,0,0,,${safe}`;
  });

  fs.writeFileSync(outPath, header + lines.join('\n') + '\n', 'utf8');
}

function toAssTime(sec: number): string {
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  const cs = Math.floor((s - Math.floor(s)) * 100);
  return `${h}:${String(m).padStart(2, '0')}:${String(Math.floor(s)).padStart(2, '0')}.${String(cs).padStart(2, '0')}`;
}

/** Word-chunk captions for dynamic feel (~3 words per cue). */
export function buildWordCues(text: string, start: number, end: number, emphasis: boolean): CaptionCue[] {
  const words = text.split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];
  const chunkSize = words.length <= 6 ? 2 : 3;
  const chunks: string[] = [];
  for (let i = 0; i < words.length; i += chunkSize) {
    chunks.push(words.slice(i, i + chunkSize).join(' '));
  }
  const step = (end - start) / chunks.length;
  return chunks.map((t, i) => ({
    start: start + i * step,
    end: start + (i + 1) * step,
    text: t.toUpperCase(),
    emphasis: emphasis && i === 0,
  }));
}
