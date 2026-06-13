export interface Scene {
  index: number;
  text: string;
  role: 'hook' | 'body' | 'cta';
}

/** Split script into scenes; first = hook, last = CTA, middle = body. */
export function parseScript(raw: string, targetDurationSec = 52): Scene[] {
  const cleaned = raw.replace(/\{USER_SCRIPT\}/g, '').trim();
  const chunks = cleaned
    .split(/\n+|(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

  if (chunks.length === 0) {
    throw new Error('Script is empty. Pass --script or --file with your narration text.');
  }

  if (chunks.length === 1) {
    const words = chunks[0].split(/\s+/);
    const per = Math.max(1, Math.ceil(words.length / 4));
    const split: string[] = [];
    for (let i = 0; i < words.length; i += per) {
      split.push(words.slice(i, i + per).join(' '));
    }
    return tagScenes(split);
  }

  // Cap scene count so total duration stays ~45–60s (roughly 4–8s per scene)
  const maxScenes = Math.min(chunks.length, Math.max(5, Math.round(targetDurationSec / 7)));
  const merged = mergeToCount(chunks, maxScenes);
  return tagScenes(merged);
}

function mergeToCount(parts: string[], count: number): string[] {
  if (parts.length <= count) return parts;
  const out: string[] = [];
  const size = Math.ceil(parts.length / count);
  for (let i = 0; i < parts.length; i += size) {
    out.push(parts.slice(i, i + size).join(' '));
  }
  return out.slice(0, count);
}

function tagScenes(texts: string[]): Scene[] {
  return texts.map((text, index) => ({
    index,
    text,
    role: index === 0 ? 'hook' : index === texts.length - 1 ? 'cta' : 'body',
  }));
}
