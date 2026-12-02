"""One kids cut of Momo: miss counter, reward, four lessons, duration from the file."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_spec = importlib.util.spec_from_file_location("roman", ROOT / "scripts" / "render_roman_doc.py")
assert _spec and _spec.loader
roman = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(roman)

from studio.ffmpeg import ffmpeg_bin, run

JOB = ROOT / "jobs" / "cute-dog"
STILLS = JOB / "stills"
WORK = JOB / "best"
W, H, FPS = 1080, 1920, 30
FONT = roman.FONT


def _sfx(kind: str, dest: Path, seconds: float = 0.35) -> None:
    if dest.is_file() and dest.stat().st_size > 80:
        return
    tone = {
        "boing": "sine=frequency=520:sample_rate=48000,asetrate=48000*0.72,aresample=48000,volume=0.35",
        "pop": "anoisesrc=color=white:amplitude=0.8:sample_rate=48000,lowpass=1800,afade=t=out:d=0.12,volume=0.28",
        "woof": "anoisesrc=color=brown:amplitude=0.9:sample_rate=48000,lowpass=400,volume=0.3",
        "whoosh": "anoisesrc=color=pink:amplitude=0.5:sample_rate=48000,highpass=900,afade=t=out:st=0.12:d=0.16,volume=0.22",
        "sparkle": "sine=frequency=1760:sample_rate=48000,tremolo=12:0.8,volume=0.18",
        "bell": "sine=frequency=880:sample_rate=48000,afade=t=out:d=0.45,volume=0.28",
    }[kind]
    src, af = tone.split(",", 1)
    run(["-f", "lavfi", "-t", f"{seconds:.3f}", "-i", src, "-af", af, str(dest)])


def _say(text: str, dest: Path) -> float:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.is_file():
        roman._narrate(text, dest)
    return roman._dur(dest)


def _card(dest: Path, lines: list[tuple[str, str]], bg: tuple[int, int, int], seconds: float, count: bool = False) -> None:
    from PIL import Image, ImageDraw, ImageFont

    frames = max(int(seconds * FPS), FPS)
    fonts = {
        "big": ImageFont.truetype(str(FONT), 120),
        "mid": ImageFont.truetype(str(FONT), 72),
        "small": ImageFont.truetype(str(FONT), 48),
    }
    proc = subprocess.Popen([
        ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-t", f"{seconds:.3f}", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        str(dest),
    ], stdin=subprocess.PIPE)
    assert proc.stdin
    for i in range(frames):
        image = Image.new("RGB", (W, H), bg)
        draw = ImageDraw.Draw(image)
        y = H * 0.32
        bob = int(8 * __import__("math").sin(i / 4))
        shown = lines
        if count:
            number = min(9, 1 + int((i / max(frames - 1, 1)) * 9))
            shown = [(f"MISS {number}", "big"), ("Oops!", "mid")]
        for text, size in shown:
            font = fonts[size]
            box = draw.textbbox((0, 0), text, font=font)
            draw.text(((W - (box[2] - box[0])) / 2, y + bob), text, font=font, fill=(255, 248, 230))
            y += 140
        if "GOT IT" in "".join(t for t, _ in lines):
            for n in range(18):
                draw.ellipse((80 + (n * 53 + i * 7) % 980, 160 + (n * 97) % 1500, 100 + (n * 53 + i * 7) % 980, 180 + (n * 97) % 1500), fill=[(255, 214, 80), (255, 90, 120), (120, 210, 255), (170, 255, 140)][n % 4])
        proc.stdin.write(image.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(dest.name)


def _with_audio(video: Path, voice: Path | None, sfx: Path, dest: Path, seconds: float, music_boost: float = 0.0) -> None:
    music = roman._music()
    inputs = ["-i", str(video), "-i", str(sfx), "-stream_loop", "-1", "-i", str(music)]
    if voice:
        inputs[2:2] = ["-i", str(voice)]
        graph = (
            f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=whole_dur={seconds:.3f},volume=1[v];"
            f"[2:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=whole_dur={seconds:.3f},volume=0.45[s];"
            f"[3:a]volume={0.22 + music_boost:.2f},atrim=0:{seconds:.3f}[m];"
            "[v][s][m]amix=inputs=3:duration=first:dropout_transition=0[a]"
        )
    else:
        graph = (
            f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=whole_dur={seconds:.3f},volume=0.45[s];"
            f"[2:a]volume={0.18 + music_boost:.2f},atrim=0:{seconds:.3f}[m];"
            "[s][m]amix=inputs=2:duration=first:dropout_transition=0[a]"
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    run([*inputs, "-filter_complex", graph, "-map", "0:v", "-map", "[a]", "-t", f"{seconds:.3f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", str(dest)])


def _title(src: Path, text: str, dest: Path) -> None:
    work = WORK / "titles"
    work.mkdir(parents=True, exist_ok=True)
    (work / "t.txt").write_text(text, encoding="utf-8")
    font = work / "arial.ttf"
    if not font.is_file():
        font.write_bytes(FONT.read_bytes())
    subprocess.run([
        ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
        "-vf", "drawtext=fontfile=arial.ttf:textfile=t.txt:fontsize=64:fontcolor=white:borderw=4:bordercolor=black:x=80:y=220",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        str(dest),
    ], cwd=work, check=True)


def _stamp(src: Path, text: str, dest: Path) -> None:
    work = WORK / "stamp"
    work.mkdir(parents=True, exist_ok=True)
    (work / "dur.txt").write_text(text, encoding="utf-8")
    font = work / "arial.ttf"
    if not font.is_file():
        font.write_bytes(FONT.read_bytes())
    subprocess.run([
        ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
        "-vf", "drawtext=fontfile=arial.ttf:textfile=dur.txt:fontsize=42:fontcolor=white:borderw=3:bordercolor=black:x=(w-text_w)/2:y=120:enable='gte(t,0)'",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy",
        str(dest),
    ], cwd=work, check=True)


def main() -> int:
    voice = WORK / "voice"
    clips = WORK / "clips"
    fx = WORK / "sfx"
    for folder in (voice, clips, fx):
        folder.mkdir(parents=True, exist_ok=True)
    for name in ("boing", "pop", "woof", "whoosh", "sparkle", "bell"):
        _sfx(name, fx / f"{name}.wav", 0.45 if name in {"bell", "sparkle"} else 0.28)

    misses = _say("Oops! One more try! I can do it!", voice / "misses.wav")
    friend = _say("What should Momo do? Ask a friend.", voice / "friend.wav")
    rest = _say("Rest is part of learning.", voice / "rest.wav")
    win = _say("Got it! Remember when Momo missed nine times? Now Momo can catch it.", voice / "win.wav")
    end = _say("Which lesson helped Momo most? Try again. Ask a friend. Rest. Or be kind.", voice / "end.wav")

    parts: list[Path] = []
    counter = clips / "counter.mp4"
    _card(counter, [], (40, 24, 16), max(misses, 2.8), count=True)
    shot = clips / "counter_a.mp4"
    _with_audio(counter, voice / "misses.wav", fx / "boing.wav", shot, max(misses, 2.8))
    parts.append(shot)

    steps = [
        ("03.jpg", "Small throw", 1.06, "pop"),
        ("05.jpg", "Bigger throw", 1.1, "whoosh"),
        ("19.jpg", "High throw", 1.14, "whoosh"),
        ("01.jpg", "Far throw", 1.16, "woof"),
    ]
    for index, (photo, label, zoom, sound) in enumerate(steps, start=1):
        raw = clips / f"throw_{index}.mp4"
        titled = clips / f"throw_{index}_t.mp4"
        roman._glide(STILLS / photo, raw, 1.6, W, H, zoom)
        _title(raw, label, titled)
        out = clips / f"throw_{index}_a.mp4"
        _with_audio(titled, None, fx / f"{sound}.wav", out, 1.6)
        parts.append(out)

    pause = clips / "pause.mp4"
    _card(pause, [("What should", "mid"), ("Momo do?", "big")], (20, 40, 70), 1.0)
    pause_a = clips / "pause_a.mp4"
    _with_audio(pause, None, fx / "pop.wav", pause_a, 1.0)
    parts.append(pause_a)
    again = clips / "again.mp4"
    _card(again, [("TRY AGAIN!", "big")], (255, 196, 40), 1.3)
    again_a = clips / "again_a.mp4"
    _with_audio(again, None, fx / "bell.wav", again_a, 1.3)
    parts.append(again_a)

    pal = clips / "friend.mp4"
    roman._glide(STILLS / "portrait_06.jpg", pal, friend + 0.2, W, H, 1.05)
    pal_a = clips / "friend_a.mp4"
    _with_audio(pal, voice / "friend.wav", fx / "woof.wav", pal_a, friend + 0.2)
    parts.append(pal_a)

    shade = clips / "rest.mp4"
    roman._glide(STILLS / "11.jpg", shade, rest + 0.2, W, H, 1.03)
    shade_a = clips / "rest_a.mp4"
    _with_audio(shade, voice / "rest.wav", fx / "sparkle.wav", shade_a, rest + 0.2)
    parts.append(shade_a)

    catch = clips / "catch.mp4"
    roman._glide(STILLS / "14.jpg", catch, max(win, 3.2), W, H, 1.02)
    catch_a = clips / "catch_a.mp4"
    _with_audio(catch, voice / "win.wav", fx / "sparkle.wav", catch_a, max(win, 3.2), music_boost=0.2)
    parts.append(catch_a)
    reward = clips / "reward.mp4"
    _card(reward, [("GOT IT!", "big")], (150, 40, 110), 1.8)
    reward_a = clips / "reward_a.mp4"
    _with_audio(reward, None, fx / "bell.wav", reward_a, 1.8, music_boost=0.28)
    parts.append(reward_a)

    question = clips / "ask.mp4"
    _card(question, [("Which lesson?", "mid"), ("Try  Ask", "small"), ("Rest  Kind", "small")], (20, 70, 50), max(end, 3.4))
    ask_a = clips / "ask_a.mp4"
    _with_audio(question, voice / "end.wav", fx / "bell.wav", ask_a, max(end, 3.4))
    parts.append(ask_a)

    listing = WORK / "list.txt"
    listing.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    silent = WORK / "body.mp4"
    run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(silent)])
    seconds = int(round(roman._dur(silent)))
    final = JOB / "momo_best.mp4"
    _stamp(silent, f"Momo learned it in {seconds} seconds", final)
    actual = int(round(roman._dur(final)))
    assert actual == seconds, f"duration card says {seconds}, file is {actual}"
    meta = {"file": str(final), "seconds": actual, "card": f"Momo learned it in {seconds} seconds", "lessons": ["try again", "ask a friend", "rest", "be kind"]}
    (JOB / "momo_best.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
