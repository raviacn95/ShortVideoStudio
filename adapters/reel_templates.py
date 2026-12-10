"""Three 9:16 reel templates from artemnovitckii/claude-animation-skills (MIT): graph, map-route, stick-figure.

Pin: vendor/claude-animation-skills @ 53f914f7c694b4d4db707e34ebf9af5b3fc18814

Set up once:
    git clone https://github.com/artemnovitckii/claude-animation-skills vendor/claude-animation-skills
    git -C vendor/claude-animation-skills checkout 53f914f7c694b4d4db707e34ebf9af5b3fc18814
    npm --prefix vendor/claude-animation-skills/kit ci --ignore-scripts
    GSAP 3.12.5 (gsap.min.js, cdnjs) into vendor/claude-animation-skills/kit/vendor/
Also needs Node >= 22, FFmpeg and Google Chrome (or CHROME=path). Charts render through
hyperframes@0.8.34 via npx.

map-route draws an invented city: never present it as a real map.
A stick-figure reel folder holds JavaScript and Python that are executed: only render reels you trust.
Not used: install.sh, kit/setup.sh and the ElevenLabs voice script (paid).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "vendor" / "claude-animation-skills"
KIT = SRC / "kit"
SKILLS = SRC / "skills"
PIN = "53f914f7c694b4d4db707e34ebf9af5b3fc18814"
CREDIT = "Animation template: artemnovitckii/claude-animation-skills, MIT"
CHARTS = {  # template: (fields the user must supply, optional fields)
    "graph": (("label", "values"), ("labels", "final", "prefix", "suffix", "decimals", "dark", "hold")),
    "map-route": (("destination", "minutes", "distance"), ("unit", "places", "accent", "seed", "hold")),
}
SENTENCE_GAP_S = 0.25
CHROME_PATHS = (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")
# the engine's caption cleaner drops combining marks, which are the vowel signs in Hindi
_LATIN_ONLY, _KEEP_MARKS = r"[^\p{L}\p{N}% ]", r"[^\p{L}\p{M}\p{N}% ]"


def _template_dir() -> Path:
    return SKILLS / "stick-figure" / "engine" / "template"


def _chrome() -> str | None:
    return os.environ.get("CHROME") or next((p for p in CHROME_PATHS if Path(p).is_file()), None)


def ready() -> list[str]:
    """What is missing before a render can run. Empty means ready."""
    needed = (KIT / "anim.py", KIT / "vendor" / "gsap.min.js", KIT / "node_modules" / "playwright")
    missing = [f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path} (see adapters/reel_templates.py)"
               for path in needed if not path.exists()]
    missing += [f"{tool} is not on PATH" for tool in ("node", "npx", "ffmpeg", "ffprobe") if not shutil.which(tool)]
    if not _chrome():
        missing.append("Google Chrome not found; set CHROME to its path")
    return missing


def _require_ready() -> None:
    problems = ready()
    if problems:
        raise FileNotFoundError("reel_templates: " + "; ".join(problems))


def _env() -> dict[str, str]:
    env = {**os.environ, "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_TELEMETRY": "1", "PYTHONUTF8": "1",
           "NODE_PATH": str(KIT / "node_modules")}
    chrome = _chrome()
    return {**env, "CHROME": chrome} if chrome else env


def _run(command: list[str], *, cwd: Path | None = None, timeout_s: float) -> str:
    done = subprocess.run(command, cwd=cwd, env=_env(), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout_s)
    if done.returncode:
        raise RuntimeError(f"reel_templates: {Path(command[0]).name} failed\n{(done.stderr or done.stdout)[-1800:]}")
    return done.stdout


def check_spec(template: str, spec: dict[str, Any]) -> dict[str, Any]:
    """Only known fields; `out` and `template` are refused because they point the builder at any path."""
    if template not in CHARTS:
        raise ValueError(f"reel_templates: {template!r} is not one of {sorted(CHARTS)}")
    required, optional = CHARTS[template]
    unknown = sorted(set(spec) - set(required) - set(optional))
    if unknown:
        raise ValueError(f"reel_templates: {template} does not take {', '.join(unknown)}")
    missing = [name for name in required if spec.get(name) in (None, "", [])]
    if missing:
        raise ValueError(f"reel_templates: {template} needs your own {', '.join(missing)}")
    return dict(spec)


def render_chart(template: str, spec: dict[str, Any], output: Path, *, timeout_s: float = 900) -> Path:
    checked = check_spec(template, spec)
    _require_ready()
    output = output.resolve()
    work = output.parent / f".{output.stem}.reel"
    work.mkdir(parents=True, exist_ok=True)
    spec_path = work / f"{output.stem}.json"
    spec_path.write_text(json.dumps(checked, ensure_ascii=False), encoding="utf-8")
    _run([sys.executable, "-I", str(SKILLS / template / "build.py"), str(spec_path)], timeout_s=timeout_s)
    made = spec_path.with_suffix(".mp4")
    if not made.is_file() or made.stat().st_size < 1000:
        raise RuntimeError(f"reel_templates: {template} wrote no video")
    made.replace(output)
    return output


def new_reel(folder: Path, *, example: bool = False) -> Path:
    """Copy the stick-figure engine into a new folder. `example` keeps the finished pirate reel."""
    folder = folder.resolve()
    ignore = None if example else shutil.ignore_patterns("audio", "audio.py", "words.js")
    shutil.copytree(_template_dir(), folder, ignore=ignore)  # refuses an existing folder
    main_js = folder / "web" / "main.js"
    main_js.write_text(main_js.read_text(encoding="utf-8").replace(_LATIN_ONLY, _KEEP_MARKS), encoding="utf-8")
    (folder / "audio").mkdir(exist_ok=True)
    if example:
        shutil.copyfile(folder / "audio" / "vo_kokoro.wav", folder / "audio" / "vo.wav")
    return folder


def set_voice(reel: Path, voice_wav: Path, words_json: Path) -> int:
    """Use a studio voice (voice.wav + voice_words.json); script.json holds the same words, one sentence each."""
    script = json.loads((reel / "script.json").read_text(encoding="utf-8"))
    timed = json.loads(words_json.read_text(encoding="utf-8"))["words"]
    lines = [number for number, sentence in enumerate(script) for _ in sentence.split()]
    if len(lines) != len(timed):
        raise ValueError(f"reel_templates: the voice has {len(timed)} words but script.json has {len(lines)}")
    words = [{"w": w["word"], "s": w["start"], "e": w["end"], "line": line} for w, line in zip(timed, lines)]
    (reel / "audio").mkdir(exist_ok=True)
    shutil.copyfile(voice_wav, reel / "audio" / "vo.wav")
    (reel / "web" / "words.js").write_text(f"const WORDS={json.dumps(words, ensure_ascii=False)};", encoding="utf-8")
    (reel / "web" / "warp.js").write_text("window.WARP=null;\n", encoding="utf-8")  # shots are timed to this voice
    return len(words)


def speak_script(reel: Path, speak: Callable[[str, Path], None]) -> int:
    """Voice script.json with `speak(text, wav_path)`, one clip a sentence, and time the words from the clips."""
    import numpy as np
    import soundfile as sf

    from adapters.cinematic_shim.shaping import speech_weight

    script = json.loads((reel / "script.json").read_text(encoding="utf-8"))
    takes = reel / "audio" / "lines"
    takes.mkdir(parents=True, exist_ok=True)
    samples: list[Any] = []
    words: list[dict[str, Any]] = []
    rate, at = 0, 0.0
    for number, sentence in enumerate(script):
        take = takes / f"line{number:02d}.wav"
        speak(sentence, take)
        data, rate = sf.read(str(take))
        seconds = len(data) / rate
        weights = [max(1, speech_weight(word)) for word in sentence.split()]
        start = at
        for word, weight in zip(sentence.split(), weights):
            end = start + seconds * weight / sum(weights)
            words.append({"word": word, "start": round(start, 3), "end": round(end, 3)})
            start = end
        gap = 0.0 if number == len(script) - 1 else SENTENCE_GAP_S
        samples += [data, np.zeros((round(gap * rate), *data.shape[1:]))]
        at += seconds + gap
    voice, timed = takes / "voice.wav", takes / "voice_words.json"
    sf.write(str(voice), np.concatenate(samples), rate)
    timed.write_text(json.dumps({"words": words}, ensure_ascii=False), encoding="utf-8")
    return set_voice(reel, voice, timed)


def shot_groups(shots: int, workers: int) -> list[str]:
    count = max(1, min(workers, shots))
    return [",".join(str(i) for i in range(first, shots, count)) for first in range(count)]


def _render_shots(reel: Path, workers: int, timeout_s: float) -> Path:
    shots = (reel / "web" / "shots.js").read_text(encoding="utf-8").count("SHOTS.push")
    if not shots:
        raise ValueError("reel_templates: web/shots.js has no SHOTS.push")
    segments = reel / "seg"
    shutil.rmtree(segments, ignore_errors=True)
    segments.mkdir()
    # a .cjs copy: this repo's package.json says "type": "module", and the engine's script uses require()
    render_js = segments / "render.cjs"
    shutil.copyfile(SKILLS / "stick-figure" / "engine" / "tools" / "render.js", render_js)
    running = []
    for number, ids in enumerate(shot_groups(shots, workers)):
        log = (segments / f"log{number}.txt").open("w", encoding="utf-8")
        running.append((subprocess.Popen(["node", str(render_js), "segments", ids], cwd=reel, env=_env(),
                                         stdout=log, stderr=subprocess.STDOUT), log))
    try:
        for process, _ in running:
            process.wait(timeout=timeout_s)
    finally:
        for process, log in running:
            if process.poll() is None:
                process.kill()
            log.close()
    parts = [segments / f"shot_{i:02d}.mp4" for i in range(shots)]
    if not all(part.is_file() for part in parts):
        raise RuntimeError(f"reel_templates: a shot failed to render, see {segments}")
    listing = segments / "list.txt"
    listing.write_text("".join(f"file '{part.as_posix()}'\n" for part in parts), encoding="utf-8")
    silent = reel / "silent.mp4"
    _run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
          str(silent)], timeout_s=timeout_s)
    return silent


def _seconds(media: Path) -> float:
    return float(_run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                       str(media)], timeout_s=60).strip())


def render_reel(reel: Path, output: Path, *, workers: int = 4, timeout_s: float = 3600) -> Path:
    reel, output = reel.resolve(), output.resolve()
    needed = ("web/index.html", "web/shots.js", "web/words.js", "audio/vo.wav")
    missing = [name for name in needed if not (reel / name).is_file()]
    if missing:
        raise FileNotFoundError(f"reel_templates: {reel} is missing {', '.join(missing)}")
    _require_ready()
    sound = reel / "audio" / "vo.wav"
    if (reel / "audio.py").is_file():  # the reel's own music and effects
        _run([sys.executable, "-P", "audio.py"], cwd=reel, timeout_s=timeout_s)
        sound = reel / "audio" / "mix.wav"
    silent = _render_shots(reel, workers, timeout_s)
    voice_s, picture_s = _seconds(reel / "audio" / "vo.wav"), _seconds(silent)
    if picture_s < voice_s - 0.1:
        raise RuntimeError(f"reel_templates: the picture ({picture_s:.1f}s) ends before the voice "
                           f"({voice_s:.1f}s); lengthen the last shot in web/shots.js")
    output.parent.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-v", "error", "-y", "-i", str(silent), "-i", str(sound), "-map", "0:v", "-map", "1:a",
          "-c:v", "copy", "-af", "alimiter=limit=0.8:attack=2:release=60,loudnorm=I=-14:TP=-1.5:LRA=9",
          "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(output)],
         timeout_s=timeout_s)
    return output


class ReelTemplates:
    """Pipeline provider.

    job.params['reel_template'] ('graph' or 'map-route') with 'reel_spec', or job.params['stick_reel']
    (a reel folder). A dry run, or a job with neither, only records the pin.
    """

    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        template = job.params.get("reel_template")
        reel = job.params.get("stick_reel")
        if ctx.dry_run or not (template or reel):
            return {"reel_templates": PIN}
        if template:
            name = f"clips/{str(template).replace('-', '_')}.mp4"
            render_chart(str(template), dict(job.params.get("reel_spec") or {}), job.dir / name)
        else:
            name = "clips/stick_figure.mp4"
            render_reel(Path(str(reel)), job.dir / name)
        return {"reel_templates": name, "credit": CREDIT}
