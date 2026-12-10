#!/usr/bin/env python3
"""A narrated story cut full screen from the heritage animations: voice, word captions, music.

    python scripts/make_heritage_story.py chidiya

Stories live in configs/heritage.yaml. Output: runs/heritage_story/<name>/final.mp4.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adapters.cinematic_shim.shaping import speech_weight  # noqa: E402
from adapters.heritage_film import diorama_module, load_sites  # noqa: E402
from studio.assemble.ass import build_ass  # noqa: E402
from studio.assemble.licenses import license_problem  # noqa: E402

LEAD, TAIL, ENDING = 0.45, 0.4, 2.0   # seconds before and after each line; the last scene holds longer
FADE = 0.35                           # crossfade between scenes
PHRASE = 5                            # most words on screen at once
# The voice pauses at punctuation; count the pause as extra letters so later words are not early.
PAUSE = {"।": 5, "?": 5, "!": 5, ".": 5, ",": 3}
CLIP_SECONDS, FPS = 8, 30             # the animations loop, so a longer scene just plays on
# Captions sit in the open sky between the headline and the monument, clear of the app's buttons.
BRAND = {"captions": {"size": 90, "position": 0.235, "words_min": 1, "words_max": PHRASE, "stroke_width": 8},
         "caption_box": {"x0": 70, "x1": 1010, "y0": 300, "y1": 640}}


def load_story(name: str) -> dict[str, Any]:
    stories = load_sites().get("stories") or {}
    if name not in stories:
        raise ValueError(f"unknown story {name!r}; choose from: {', '.join(stories)}")
    return stories[name]


def timeline(spoken: list[float]) -> list[dict[str, float]]:
    """Scene start, length and voice start for each line, from the length of its recording."""
    plan, clock = [], 0.0
    for index, seconds in enumerate(spoken):
        length = round(LEAD + seconds + (ENDING if index == len(spoken) - 1 else TAIL), 3)
        plan.append({"start": round(clock, 3), "seconds": length, "voice_at": round(clock + LEAD, 3)})
        clock += length
    return plan


def word_times(line: str, at: float, seconds: float) -> list[dict[str, Any]]:
    """Share a line's recording between its words by how long each takes to say."""
    words = line.split()
    weights = [max(1, speech_weight(word)) + PAUSE.get(word[-1], 0) for word in words]
    out, clock = [], at
    for word, weight in zip(words, weights):
        length = seconds * weight / sum(weights)
        out.append({"word": word, "start": clock, "end": clock + length})
        clock += length
    return out


def phrases(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Break a line at sentence ends, then into even groups, so no word flashes up on its own."""
    sentences, current = [], []
    for word in words:
        current.append(word)
        if word["word"][-1] in "।?!.":
            sentences.append(current)
            current = []
    out = []
    for sentence in sentences + ([current] if current else []):
        count = -(-len(sentence) // PHRASE)
        size, extra = divmod(len(sentence), count)
        start = 0
        for index in range(count):
            end = start + size + (index < extra)
            out.append(sentence[start:end])
            start = end
    return out


def captions(lines: list[list[dict[str, Any]]]) -> str:
    """One ASS file, built line by line so no caption runs across two scenes."""
    built = [build_ass(phrase, 1080, 1920, BRAND, "Nirmala UI") for words in lines for phrase in phrases(words)]
    extra = [row for text in built[1:] for row in text.splitlines(keepends=True) if row.startswith("Dialogue:")]
    return built[0] + "".join(extra)


def ffmpeg_command(clips: list[Path], voices: list[Path], music: Path, plan: list[dict[str, float]],
                   out: Path) -> list[str]:
    """Crossfade the clips, burn captions.ass (read from the working folder), mix voice over music."""
    count = len(clips)
    total = plan[-1]["start"] + plan[-1]["seconds"]
    command = ["ffmpeg", "-v", "error", "-y"]
    for index, clip in enumerate(clips):
        length = plan[index]["seconds"] + (FADE if index < count - 1 else 0)
        command += ["-stream_loop", "-1", "-t", f"{length:.3f}", "-i", str(clip)]
    for voice in voices:
        command += ["-i", str(voice)]
    command += ["-stream_loop", "-1", "-t", f"{total:.3f}", "-i", str(music)]

    graph = [f"[{i}:v]fps={FPS},settb=AVTB,format=yuv420p[v{i}]" for i in range(count)]
    last = "v0"
    for i in range(1, count):
        graph.append(f"[{last}][v{i}]xfade=transition=fade:duration={FADE}:offset={plan[i]['start'] - FADE:.3f}[x{i}]")
        last = f"x{i}"
    graph.append(f"[{last}]subtitles=captions.ass,fade=t=out:st={total - 0.4:.3f}:d=0.4[video]")
    for i in range(count):
        delay = round(plan[i]["voice_at"] * 1000)
        graph.append(f"[{count + i}:a]aresample=48000,adelay={delay}:all=1[s{i}]")
    graph.append("".join(f"[s{i}]" for i in range(count))
                 + f"amix=inputs={count}:normalize=0,apad=whole_dur={total:.3f},asplit[voice][key]")
    graph.append(f"[{2 * count}:a]aresample=48000,volume=0.22,afade=t=in:d=0.8,"
                 f"afade=t=out:st={total - 1.5:.3f}:d=1.5[bed]")
    graph.append("[bed][key]sidechaincompress=threshold=0.03:ratio=5:attack=20:release=400[ducked]")
    graph.append("[voice][ducked]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[audio]")
    return command + ["-filter_complex", ";".join(graph), "-map", "[video]", "-map", "[audio]",
                      "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                      "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)]


def render_clips(folder: Path, scenes: list[dict[str, Any]]) -> list[Path]:
    rd = diorama_module()
    folder.mkdir(parents=True, exist_ok=True)
    clips = []
    with rd.browser_session() as browser:
        for scene in scenes:
            target = folder / f"{scene['site']}.mp4"
            with rd.open_scene(scene["site"], width=1080, height=1920, fps=FPS, seconds=CLIP_SECONDS,
                               title=scene.get("title"), subtitle=scene.get("subtitle"), lang="hi",
                               browser=browser) as opened:
                rd.render_video(opened, CLIP_SECONDS * FPS, FPS, target)
            print(f"animation: {scene['site']}", flush=True)
            clips.append(target)
    return clips


def record_lines(folder: Path, scenes: list[dict[str, Any]], voice: str) -> list[float]:
    """One recording per line with the silence trimmed off, so captions stay in step."""
    import numpy as np
    import soundfile as sf

    from adapters import tts_kokoro
    from studio.config import load_config

    engine = tts_kokoro._engine(str(tts_kokoro.model_dir_for(load_config())))
    folder.mkdir(parents=True, exist_ok=True)
    lengths = []
    for index, scene in enumerate(scenes):
        target = folder / f"{index:02d}.wav"
        tts_kokoro._speak(engine, scene["hi"], target, voice, 1.0)
        samples, rate = sf.read(str(target), dtype="float32")
        loud = np.flatnonzero(np.abs(samples) > 0.01)
        if loud.size:
            samples = samples[max(0, loud[0] - rate // 50): loud[-1] + rate // 20]
        sf.write(str(target), samples, rate, subtype="PCM_16")
        lengths.append(len(samples) / rate)
    return lengths


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("story")
    parser.add_argument("--reuse", action="store_true", help="keep animations already rendered for this story")
    parser.add_argument("--out", type=Path, default=ROOT / "runs" / "heritage_story")
    args = parser.parse_args(argv)

    story = load_story(args.story)
    scenes = story["scenes"]
    music = ROOT / "assets" / "music" / story["music"]
    problem = license_problem(music)
    if problem:
        raise SystemExit(f"music {music.name}: {problem}")
    folder = (args.out / args.story).resolve()
    folder.mkdir(parents=True, exist_ok=True)

    clips = [folder / "clips" / f"{scene['site']}.mp4" for scene in scenes]
    if not (args.reuse and all(clip.is_file() for clip in clips)):
        clips = render_clips(folder / "clips", scenes)
    lengths = record_lines(folder / "voice", scenes, story["voice"])
    plan = timeline(lengths)
    words = [word_times(scene["hi"], at["voice_at"], length) for scene, at, length in zip(scenes, plan, lengths)]
    (folder / "captions.ass").write_text(captions(words), encoding="utf-8-sig")
    voices = [folder / "voice" / f"{index:02d}.wav" for index in range(len(scenes))]
    final = folder / "final.mp4"
    subprocess.run(ffmpeg_command(clips, voices, music, plan, final), cwd=folder, check=True)

    credit = json.loads(music.with_suffix(".license.json").read_text(encoding="utf-8")).get("attribution", "")
    (folder / "description.txt").write_text(
        "\n".join([" ".join(scene["hi"] for scene in scenes), "", credit]) + "\n", encoding="utf-8")
    print(f"{final} ({plan[-1]['start'] + plan[-1]['seconds']:.1f}s)")


if __name__ == "__main__":
    main()
