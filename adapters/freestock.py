from __future__ import annotations

import json
import os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from typing import TYPE_CHECKING, Any, Callable

from studio.pipeline import FatalStageError
from studio.visuals.cinema import cinema_clip
from studio.visuals.bundle import load_script, render_size, scene_hash, write_manifest
from studio.visuals.credits import load, row, write
from studio.visuals.diagram import diagram_clip
from studio.visuals.diagram import valid as valid_diagram
from studio.visuals.frame import crisp_clip, living_clip, story_plate
from studio.voice.wavutil import duration_s
from studio.visuals.freestock import save_pinned, save_still
from studio.visuals.motion import motion_for, word_offset
from studio.visuals.route import scene_provider
from studio.visuals.stills import kenburns, make_still

if TYPE_CHECKING:
    from studio.jobs import Job
    from studio.pipeline import RunContext, Stage


class FreeStock:
    """Free commercial stills (Pexels photos, else Openverse CC0/PDM) when a scene needs a picture."""

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Job, stage: Stage, ctx: RunContext) -> dict[str, str]:
        import os

        script = load_script(job)
        beats = script.get("beats") or []
        if not beats:
            raise FatalStageError("freestock: script has no beats")
        key = os.environ.get("PEXELS_API_KEY", "").strip()
        w, h, fps = render_size(ctx)
        clips = job.dir / "clips"
        stills = clips / "stills"
        scenes = []
        credits = []
        look = (script.get("bible") or {}).get("look") or {}
        seed = int(look.get("seed", 0))
        quality = "draft" if ctx.dry_run or ctx.quality != "final" else "final"
        palette = list(ctx.cfg.brand.get("palette") or ["#0F0F14", "#FF3D7F"])
        prior = {int(item.get("id", -1)): item for item in load(clips / "credits.json")}
        last = len(beats) - 1
        used: set[str] = set()  # one picture per scene: no still repeats inside a reel
        renders: list[Render] = []  # pictures are picked in order; the clips render in parallel below
        style = series_style(self.options, script.get("series"))
        ai_hits = _prefetch_ai(beats, stills, seed, style)  # all AI stills at once, while nothing else waits
        crisp = script.get("series") in (self.options.get("crisp_series") or [])  # documentary look, not storybook
        clip_fn = crisp_clip if crisp else living_clip
        cinema = script.get("series") in (self.options.get("cinema_series") or [])  # drama: 2 shots/line, act looks, callouts
        looks = (self.options.get("act_looks") or {}).get(script.get("series")) or {}
        b_hits = (_prefetch_b(beats, stills, seed, style) if _keyed() else _punch_b(beats, stills, ai_hits)) if cinema else {}
        for index, beat in enumerate(beats):
            sid = int(beat.get("id", 0))
            query = _query(beat)
            still = stills / f"{sid:02d}.jpg"
            fitted = stills / f"{sid:02d}.fit.jpg"
            dest = clips / f"{sid:02d}.mp4"
            choice = scene_provider(beat, self.options, "freestock")
            motion = motion_for(beat, self.options)
            trace = query
            if dest.is_file() and dest.stat().st_size > 32 and choice not in {"freestock", "stock", "kenburns"}:
                kept = prior.get(sid) or row(sid, query, choice, "provider-terms")
                credits.append(kept)
                source, license_name = str(kept.get("source")), str(kept.get("license"))
            elif choice == "kenburns":
                color = palette[sid % len(palette)]
                make_still(still, w, h, color, palette[(sid + 2) % len(palette)])
                source, license_name = "kenburns", "original"
                credits.append(row(sid, query, source, license_name))
                renders.append((kenburns, (still, dest, float(beat["duration"]), w, h, fps, 1.10, quality), {}))
            else:
                spec = beat.get("still") if isinstance(beat.get("still"), dict) else {}
                hit = None
                if beat.get("ai_prompt") and not spec.get("url"):
                    hit = ai_hits.get(sid) or _ai_still(beat, still, seed + sid, style)  # one more try once the burst is over
                try:
                    if hit is None:
                        hit = save_pinned(spec, still) if spec.get("url") else _save_any(_queries(beat, query), still, key, used)
                except OSError as exc:
                    hit = _ai_still({**beat, "ai_prompt": beat.get("ai_prompt") or query}, still, seed + sid, style)
                    if hit is None:
                        raise FatalStageError(f"freestock: no free commercial image for {query!r}: {exc}") from exc
                if not crisp:
                    renders.append((story_plate, (still, fitted, w, h), {}))
                source, license_name = hit.source, hit.license
                credits.append(row(sid, query, source, license_name, hit.creator, hit.page, hit.title))
                trace = f"{hit.url}|{hit.title}"
                _sync_hit(job, beats, index, motion)
                seconds = _spoken(job, beat, index, last)
                if valid_diagram(beat.get("diagram")):  # animated science diagram over this scene's image
                    renders.append((diagram_clip, (beat["diagram"], still, dest, seconds, w, h, fps, quality), {}))
                elif cinema:
                    shots = [still, *([b_hits[sid]] if sid in b_hits else [])]
                    renders.append((cinema_clip, (shots, dest, seconds, w, h, fps, quality), {
                        "cut_at": cut_point(job, beats, index) if len(shots) > 1 else None,
                        "look": str(beat.get("look") or looks.get(str(beat.get("role") or ""), "natural")),
                        "callout": str(beat.get("callout") or ""),
                        "zoom": float((self.options.get("cinema_zoom") or {}).get(script.get("series"), motion.get("zoom", 0.06))),
                        "fx": "shake" if _fail_beat(beat) else None,
                        "tone_hint": "reveal" if beat.get("role") in ("payoff", "cta") else None,
                    }))
                else:
                    renders.append((clip_fn, (still, dest, seconds), {"width": w, "height": h, "fps": fps, "quality": quality, "motion": dict(motion)}))
            prompt = str(beat.get("visual_prompt") or "")
            scenes.append({
                "id": sid,
                "file": dest.name,
                "role": beat.get("role"),
                "duration": float(beat["duration"]),
                "seed": seed,
                "prompt_hash": scene_hash(prompt, str(beat.get("negative_prompt") or ""), seed),
                "source": source,
                "license": license_name,
                "motion": motion["name"],
                "trace_id": scene_hash(trace, motion["name"], sid),
            })
        render_parallel(renders, heavy=quality == "final")
        write(clips / "credits.json", credits)
        write_manifest(job, scenes, provider="freestock", status="done")
        return {"manifest": "clips/manifest.json", "credits": "clips/credits.json"}


Render = tuple[Callable[..., None], tuple[Any, ...], dict[str, Any]]
_MAX_WORKERS = 8        # draft clips: ~50 MB of frame buffers per worker
_MAX_WORKERS_FINAL = 4  # 1080x1920 frames: ~4x the memory per worker


def _call(task: Render) -> None:
    fn, args, kwargs = task
    fn(*args, **kwargs)


def render_parallel(tasks: list[Render], *, heavy: bool = False) -> None:
    """Run independent per-scene renders on separate cores; serial for one task or one core."""
    cap = _MAX_WORKERS_FINAL if heavy else _MAX_WORKERS
    workers = max(1, min(len(tasks), cap, (os.cpu_count() or 2) - 1))
    if workers == 1:
        for task in tasks:
            _call(task)
        return
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for _ in pool.map(_call, tasks):  # re-raises the first failure
            pass


def _sync_hit(job: Job, beats: list[dict[str, Any]], index: int, motion: dict[str, Any]) -> None:
    needle = str(motion.get("sync") or "")
    words_path = job.dir / "audio" / "voice_words.json"
    if not needle or not words_path.is_file():
        return
    words = json.loads(words_path.read_text(encoding="utf-8")).get("words") or []
    start = 0.0
    for i, beat in enumerate(beats):
        wav = job.dir / "audio" / "beats" / f"{int(beat.get('id', i)):02d}.wav"
        dur = duration_s(wav) if wav.is_file() else float(beat["duration"])
        if i == index:
            hit = word_offset(words, start, start + dur, needle)
            if hit is not None:
                motion["hit_s"] = round(hit, 3)
            return
        start += dur + (0.0 if i == len(beats) - 1 else 0.1)


def _spoken(job: Job, beat: dict[str, Any], index: int, last: int) -> float:
    wav = job.dir / "audio" / "beats" / f"{int(beat.get('id', index)):02d}.wav"
    if wav.is_file():
        from studio.voice.wavutil import line_gaps

        gaps = [*line_gaps(job.dir / "audio", last), 0.0]
        return max(0.8, duration_s(wav) + gaps[min(index, last)])
    return float(beat["duration"])


def _queries(beat: dict[str, Any], query: str) -> list[str]:
    """The prompt query, then the beat's subject cut down word by word ("a b c" -> "a b" -> "a").

    When the prompt already starts with the subject, the prompt search is skipped: it
    only adds shot words ("striking establishing shot") that stock sites do not index,
    and every beat would pay for its own uncached search.
    """
    subject = str(beat.get("visual_query") or "").strip()
    out = [] if subject and query.lower().startswith(subject.lower()) else [query]
    shot = str(beat.get("stock_query") or "").strip()  # per-line search terms from the script writer
    if shot:
        words = shot.split()
        out = [" ".join(words[:n]) for n in range(len(words), 1, -1)] + [w for w in out if w not in shot]
    words = subject.replace(",", " ").split()
    for size in range(min(len(words), 3), 0, -1):
        text = " ".join(words[:size])
        if len(text) > 3 and text not in out:
            out.append(text)
    return out


def _save_any(queries: list[str], dest: Any, key: str, used: set[str]) -> Any:
    last: OSError = OSError("no free commercial image")
    for pool in (used, None):  # fresh pictures first; repeat one only if the topic has run out
        for text in queries:
            try:
                return save_still(text, dest, key, pool)
            except OSError as exc:
                last = exc
    raise last


AI_CACHE = Path(__file__).resolve().parents[1] / "data" / "ai_cache"  # same prompt + seed -> same picture, free re-renders
AI_WORKERS_KEYED = 5  # a key runs at most 5 requests at once (account limit until a $2 credit pack)
PUNCH_CROP = 0.8      # second shot without a key: the same still, 80% crop = a close-up cut


def _keyed() -> bool:
    """A fast free source is set up (Cloudflare daily quota or a Pollinations key): fetch in parallel."""
    from adapters.ai_stills import fast

    return fast()


def ai_workers() -> int:
    """Parallel fetches: anonymous Pollinations serves one image per 45 s, so more workers only collide."""
    return AI_WORKERS_KEYED if _keyed() else 1


def series_style(options: dict[str, Any], series: Any) -> str:
    """The series' AI prompt template, with its locked character token in front of every prompt."""
    style = (options.get("ai_styles") or {}).get(series) or PHOTO_STYLE
    token = (options.get("character_tokens") or {}).get(series)
    if token:  # one locked character description in every prompt, so the hero never drifts between shots
        style = style.replace("{prompt}", str(token).replace("{", "(").replace("}", ")") + ", {prompt}", 1)
    return style


def ai_prompt_text(style: str | None, prompt: str) -> str:
    return (style or PHOTO_STYLE).format(prompt=prompt)[:900]


def ai_cache_file(text: str) -> Path:
    import hashlib

    return AI_CACHE / (hashlib.sha1(text.encode()).hexdigest()[:16] + ".jpg")


def punch_still(src: Path, dest: Path, crop: float = PUNCH_CROP) -> Path:
    """A tighter framing of the same picture, biased to the upper-middle where faces and action sit."""
    import cv2

    image = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"unreadable still: {src}")
    h, w = image.shape[:2]
    cw, ch = int(w * crop), int(h * crop)
    x0 = (w - cw) // 2
    y0 = max(0, min(h - ch, int(h * 0.42 - ch / 2)))
    cv2.imwrite(str(dest), image[y0:y0 + ch, x0:x0 + cw], [cv2.IMWRITE_JPEG_QUALITY, 92])
    return dest


def _punch_b(beats: list[dict[str, Any]], stills: Path, ai_hits: dict[int, Any]) -> dict[int, Any]:
    """Second shots with no second request: {scene id: punch-in still} for beats the writer gave two images."""
    out: dict[int, Any] = {}
    for beat in beats:
        sid = int(beat.get("id", 0))
        src = stills / f"{sid:02d}.jpg"
        if beat.get("ai_prompt_b") and sid in ai_hits and src.is_file():
            out[sid] = punch_still(src, stills / f"{sid:02d}b.jpg")
    return out
# Series can swap the look via the visuals option ai_styles {series: template with {prompt}}.
def _fail_beat(beat: dict[str, Any]) -> bool:
    """A failure or impact line gets a micro-shake whatever the act look (VIRAL_SHORTS_BIBLE)."""
    from studio.story.viral_rules import word_tone

    return beat.get("sfx") == "boom" or any(word_tone(w) == "fail" for w in str(beat.get("line") or "").split())


PHOTO_STYLE = "Photoreal photograph, vertical 9:16, {prompt}. Sharp focus, natural light, rich colour, no text, no watermark, no logo."


def _prefetch_b(beats: list[dict[str, Any]], stills: Any, seed: int, style: str | None) -> dict[int, Any]:
    """Second-shot stills (beat ai_prompt_b) -> {scene id: path}; a failed one just means one shot."""
    from concurrent.futures import ThreadPoolExecutor

    wanted = [(int(b.get("id", 0)), b) for b in beats if b.get("ai_prompt_b")]
    if not wanted:
        return {}
    stills.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=ai_workers()) as pool:
        futures = {sid: (stills / f"{sid:02d}b.jpg", pool.submit(_ai_still, {**b, "ai_prompt": b["ai_prompt_b"]}, stills / f"{sid:02d}b.jpg", seed + 100 + sid, style)) for sid, b in wanted}
    return {sid: path for sid, (path, f) in futures.items() if f.result() is not None}


def cut_point(job: Job, beats: list[dict[str, Any]], index: int) -> float | None:
    """Seconds into a line where the second shot cuts in: the word start nearest mid-line."""
    path = job.dir / "audio" / "voice_words.json"
    words = (json.loads(path.read_text(encoding="utf-8")).get("words") or []) if path.is_file() else []
    counts = [len(str(b.get("line") or "").split()) for b in beats]
    first = sum(counts[:index])
    mine = words[first:first + counts[index]] if index < len(counts) else []
    if len(mine) < 3:
        return None
    t0, t1 = float(mine[0]["start"]), float(mine[-1]["end"])
    middle = (t0 + t1) / 2
    best = min(mine[1:-1], key=lambda w: abs(float(w["start"]) - middle))
    return round(float(best["start"]) - t0, 3)


def _prefetch_ai(beats: list[dict[str, Any]], stills: Any, seed: int, style: str | None = None) -> dict[int, Any]:
    """Fetch every scene's AI still in parallel; scenes that fail are retried one by one later."""
    from concurrent.futures import ThreadPoolExecutor

    wanted = [(int(b.get("id", 0)), b) for b in beats if b.get("ai_prompt") and not (isinstance(b.get("still"), dict) and b["still"].get("url"))]
    if not wanted:
        return {}
    stills.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=ai_workers()) as pool:
        futures = {sid: pool.submit(_ai_still, beat, stills / f"{sid:02d}.jpg", seed + sid, style) for sid, beat in wanted}
    return {sid: f.result() for sid, f in futures.items() if f.result() is not None}


def _ai_still(beat: dict[str, Any], dest: Any, seed: int, style: str | None = None) -> Any:
    """Free AI still (FLUX schnell: Cloudflare free quota, else Pollinations) for a scene stock cannot show.

    Returns None when every free source is unreachable, so the caller can use stock instead.
    """
    from types import SimpleNamespace

    from adapters.ai_stills import SOURCES, fetch, source_of

    prompt = ai_prompt_text(style, beat["ai_prompt"])
    import hashlib
    import shutil

    # Keyed by prompt alone, so reordering or removing lines never re-fetches a picture.
    cached = ai_cache_file(prompt)
    legacy = AI_CACHE / (hashlib.sha1(f"{prompt}|{seed}".encode()).hexdigest()[:16] + ".jpg")
    used = source_of(cached)
    try:
        if not cached.is_file() and legacy.is_file():
            shutil.copyfile(legacy, cached)
        if not cached.is_file():
            AI_CACHE.mkdir(parents=True, exist_ok=True)
            used = fetch(prompt, seed, cached, attempts=3)
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cached, dest)
    except Exception:  # noqa: BLE001 - every free source down or rate-limited: stock takes over
        return None
    source, page = SOURCES[used]
    return SimpleNamespace(source=source, license="provider-terms", creator="AI (FLUX.1 schnell)",
                           page=page, title=prompt[:80], url=f"{used}:{seed}")


def _query(beat: dict[str, Any]) -> str:
    text = str(beat.get("visual_prompt") or beat.get("line") or "daylight")
    return " ".join(text.split()[:6]) or "daylight"
