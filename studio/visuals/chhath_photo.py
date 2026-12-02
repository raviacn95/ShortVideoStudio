"""Photoreal Chhath shots of one woman. Not a drawn parallax plate."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

from studio.ffmpeg import ffmpeg_bin, run
from studio.learner import guide, record

ROOT = Path(__file__).resolve().parents[2]
JOB = ROOT / "jobs" / "chhath"
STILLS = JOB / "stills" / "photo"
HOST = "https://image.pollinations.ai"
SEED = 41
BIBLE = """SAME CHARACTER IN ALL SHOTS.

A 28-year-old Bihari woman from rural Bihar, medium-brown skin, oval face, large expressive dark-brown eyes, straight nose, soft jawline, small red bindi, bright vermilion sindoor along the hair parting, traditional gold nose ring on left nostril, simple gold earrings, natural lips, black hair tied in a low bun.

Wearing the same deep-red Banarasi sari with gold border in every shot. Matching red blouse. Traditional Chhath Puja appearance. Holding a bamboo soop basket containing fruits, sugarcane, coconut and offerings.

Location remains the same in every shot:
Ganga riverbank during Chhath Puja, Bihar, India.

Visual style:
Photorealistic, cinematic photography, ultra-detailed face, realistic skin texture, natural Indian features, documentary realism, National Geographic photography style, 85mm lens, shallow depth of field, volumetric lighting, 8k quality.

Character consistency requirements:
same woman,
same face,
same age,
same nose ring,
same eyes,
same bindi,
same sindoor,
same hairstyle,
same red Banarasi sari,
same jewelry,
same basket.

No character changes.
No face changes.
No wardrobe changes.
No hairstyle changes.
No extra people."""
SHOTS = [
    "From behind, a rural Bihari woman in a deep-red Banarasi silk saree and red blouse walks toward the Ganga before dawn, black hair in a low bun, light fog, photoreal, no other people.",
    "Close-up of her feet entering shallow Ganga water, deep-red saree hem and reflection, gentle ripples, dawn fog, photoreal, no other people.",
    "Close-up of a bamboo soop of thekua, sugarcane, banana and coconut in her hands, deep-red saree, riverbank, photoreal, no other people.",
    "She lights a small clay diya, warm flame on her face, deep-red saree, low bun, red bindi, night river, photoreal, no other people.",
    "She stands waist-deep in the Ganga, hands folded, deep-red saree, low bun, dusk water, photoreal, no other people.",
    "Night, she waits beside a lit diya, calm river reflections, deep-red saree, photoreal, no other people.",
    "First dawn light on the Ganga, she stands in a deep-red saree, horizon turning orange, photoreal, no other people.",
    "Golden sunrise on the river, light on her face, deep-red saree, low bun, photoreal, no other people.",
    "She offers the bamboo soop toward the rising sun, deep-red saree, Ganga ghat, photoreal, no other people.",
]
HERO = STILLS / "chhath_character.png"
# z0, z1, horizontal pixels, vertical pixels, low-angle bias, handheld pixels. Not one shared zoom.
MOVES = [
    (1.02, 1.028, 0, -10, 0, 0),
    (1.04, 1.05, 18, 0, 16, 0),
    (1.00, 1.05, 0, 0, 0, 0),
    (1.04, 1.04, 0, 0, 0, 4),
    (1.05, 1.06, 14, 0, 0, 2),
    (1.06, 1.03, 0, 0, 0, 1),
    (1.04, 1.06, 0, -24, 0, 0),
    (1.05, 1.16, 0, 22, 0, 0),
    (1.10, 1.04, 0, -32, 0, 0),
]
REAL = [
    ("Ganges ghat Varanasi", ("ghat", "ganga", "ganges", "varanasi")),
    ("Ganges river Varanasi", ("ganga", "ganges", "varanasi")),
    ("thekua Indian sweets", ("sweet", "mithai", "thekua", "prasad", "indian")),
    ("diya oil lamp", ("diya", "diya", "lamp", "deepak")),
    ("Ganges aarti Varanasi", ("aarti", "aarti", "ganges", "ganga", "puja", "varanasi")),
    ("diya lamps ghat night", ("diya", "lamp", "ghat", "ganga", "ganges")),
    ("sunrise Ganges Varanasi", ("ganges", "ganga", "varanasi")),
    ("sunrise Ganges river", ("ganges", "ganga", "varanasi")),
    ("sun worship Ganges", ("ganges", "ganga", "sun", "surya", "chhath")),
]
_SKIP = ("boat", "bonny", "dune", "bryce", "angel", "colour", "color", "painting", "logo", "icon", "map", "svg")
DURATIONS = [5, 5, 5, 5, 8, 7, 5, 6, 4]
MOTIONS = ["cloth", "water", "hold", "flame", "water", "flame", "wind", "blink", "cloth"]
GRADES = [
    "eq=gamma=1.04:saturation=1.06,colorbalance=rs=0.03:gs=0.01:bs=-0.03",
    "eq=gamma=1.03:saturation=1.05,colorbalance=rs=0.02:bs=-0.02",
    "eq=gamma=1.05:saturation=1.08,colorbalance=rs=0.04:gs=0.02:bs=-0.04",
    "eq=gamma=1.06:saturation=1.1,colorbalance=rs=0.06:gs=0.02:bs=-0.05",
    "eq=gamma=1.04:saturation=1.06,colorbalance=rs=0.04:bs=-0.03",
    "eq=gamma=0.9:saturation=0.82,colorbalance=bs=0.04:rs=-0.02",
    "eq=gamma=1.08:saturation=1.05,colorbalance=rs=0.03:gs=0.02:bs=-0.02",
    "eq=gamma=1.1:saturation=1.18,colorbalance=rs=0.08:gs=0.03:bs=-0.08",
    "eq=gamma=1.08:saturation=1.14,colorbalance=rs=0.07:gs=0.03:bs=-0.06",
]


def _spans() -> list[tuple[str, float, float]]:
    retain = JOB / "doc" / "retain"
    rows = []
    cursor = 0.0
    for path in sorted(retain.glob("[0-9][0-9].wav")):
        with wave.open(str(path)) as handle:
            seconds = handle.getnframes() / handle.getframerate()
        rows.append((path.with_suffix(".txt").read_text(encoding="utf-8").strip(), cursor, cursor + seconds + 0.18))
        cursor += seconds + 0.18
    if not rows:
        raise RuntimeError("chhath narration missing")
    return rows


# The full bible is kept above. Flux ignores it past the first clauses and returns a gown or a t-shirt.
# shortcut: send the visual facts only, under one URL path; upgrade when a model accepts the long text.
LOCK = (
    "SAME CHARACTER IN ALL SHOTS. Photoreal Indian woman, rural Bihar, age 28, medium-brown skin, "
    "oval face, large dark-brown eyes, straight nose, small red bindi, vermilion sindoor, "
    "gold nose ring on the left nostril, small gold earrings, black hair in a low bun, "
    "deep-red Banarasi silk saree with gold border and pallu, matching red blouse, "
    "bamboo soop of fruit sugarcane and coconut, Ganga riverbank at Chhath dawn, "
    "National Geographic 85mm. No extra people. "
)


def _prompt(scene: str) -> str:
    # Scene leads. A bible-first URL made Flux return the same studio portrait for every shot.
    text = scene if "no other people" in scene else scene + " Deep-red Banarasi saree, low bun, Ganga, photoreal, no other people."
    assert "no other people" in text and "saree" in text
    return text


def _fetch(prompt: str, dest: Path, seed: int = SEED, reference: Path | None = None) -> tuple[int, int]:
    if dest.is_file() and dest.stat().st_size > 20_000:
        return _size(dest)
    if reference is not None and reference.is_file():
        from adapters.ipadapter import condition
        if condition(reference, prompt, dest, seed):
            return _size(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    params = {
        "width": "1080", "height": "1920", "nologo": "true", "seed": str(seed), "model": "flux",
        "negative": "t-shirt, gown, western dress, studio backdrop, blonde hair, strapless dress",
    }
    data = None
    headers = {"User-Agent": "ShortVideoStudio/1"}
    if reference is not None and reference.is_file():
        params["model"] = "kontext"
        params["strength"] = "0.4"
        data = reference.read_bytes()
        headers["Content-Type"] = "application/octet-stream"
    url = f"{HOST}/{urllib.parse.quote(prompt)}?{urllib.parse.urlencode(params)}"
    last = "pollinations: no image"
    for attempt in range(12):
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                blob = resp.read()
            if len(blob) < 8000 or blob[:1] in {b"<", b"{"}:
                last = f"pollinations: bad body {len(blob)}"
                time.sleep(10)
                continue
            raw = dest.with_suffix(".raw.jpg")
            raw.write_bytes(blob)
            run(["-i", str(raw), "-vf", "crop=in_w:in_h-80:0:0,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920", "-q:v", "2", str(dest)])
            raw.unlink(missing_ok=True)
            return _size(dest)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            last = f"pollinations: HTTP {exc.code}"
            if data is not None and exc.code not in {402, 429, 503}:
                data = None
                headers.pop("Content-Type", None)
                params["model"] = "flux"
                params.pop("strength", None)
                url = f"{HOST}/{urllib.parse.quote(prompt)}?{urllib.parse.urlencode(params)}"
                last = "pollinations: reference unsupported, text bible only"
                continue
            if exc.code not in {402, 429, 503} or attempt == 11:
                raise RuntimeError(last) from exc
            wait = 46
            hit = re.search(r"retry after (\d+)", body.lower())
            if hit:
                wait = int(hit.group(1)) + 1
            time.sleep(wait)
        except TimeoutError:
            last = "pollinations: timeout"
            if attempt == 11:
                raise RuntimeError(last)
            time.sleep(8)
    raise RuntimeError(last)


def _size(path: Path) -> tuple[int, int]:
    probe = __import__("shutil").which("ffprobe")
    out = __import__("subprocess").run(
        [probe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout.strip().split(",")
    return int(out[0]), int(out[1])


def _shot(still: Path, dest: Path, seconds: float, index: int) -> None:
    if dest.is_file() and dest.stat().st_size > 1000:
        return
    z0, z1, dx, dy, y_bias, hand = MOVES[index]
    frames = max(2, int(round(seconds * 30)))
    along = f"on/{frames - 1}"
    zoom = f"({z0:.4f}+({z1 - z0:.4f})*({along}))"
    run([
        "-loop", "1", "-i", str(still),
        "-vf",
        "format=yuv420p,"
        f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)+({dx})*({along})+({hand})*sin(on/7)':"
        f"y='ih/2-(ih/zoom/2)+({dy})*({along})+({y_bias})+({hand})*sin(on/5)':"
        f"d={frames}:s=1080x1920:fps=30,{GRADES[index]}",
        "-frames:v", str(frames), "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        str(dest),
    ])


def _bed(dest: Path, seconds: float) -> None:
    if dest.is_file() and dest.stat().st_size > 1000:
        return
    run([
        "-f", "lavfi", "-t", f"{seconds:.3f}", "-i", "anoisesrc=color=brown:amplitude=0.35:sample_rate=48000",
        "-f", "lavfi", "-t", f"{seconds:.3f}", "-i", "sine=frequency=523:sample_rate=48000",
        "-filter_complex",
        "[0:a]lowpass=700,volume=0.22[w];"
        "[1:a]volume=0.04,afade=t=in:d=0.4,afade=t=out:st=1.2:d=2.4,apad=whole_dur="
        f"{seconds:.3f}[b];[w][b]amix=inputs=2:duration=first[a]",
        "-map", "[a]", str(dest),
    ])


def _commons(query: str, dest: Path, must: tuple[str, ...]) -> dict[str, str]:
    import json as _json
    import urllib.parse
    import urllib.request

    params = {
        "action": "query", "generator": "search", "gsrsearch": query, "gsrnamespace": "6",
        "gsrlimit": "12", "prop": "imageinfo", "iiprop": "url", "iiurlwidth": "1920", "format": "json",
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "ShortVideoStudio/1.0 (chhath stills)"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        pages = ((_json.loads(resp.read().decode("utf-8")).get("query") or {}).get("pages") or {})
    for page in pages.values():
        title = str(page.get("title") or "")
        blob = title.lower()
        if any(word in blob for word in _SKIP) or not any(word in blob for word in must):
            continue
        info = (page.get("imageinfo") or [{}])[0]
        img = str(info.get("thumburl") or info.get("url") or "")
        if not img.startswith("https://"):
            continue
        down = urllib.request.Request(img, headers={"User-Agent": "ShortVideoStudio/1.0 (chhath stills)"})
        with urllib.request.urlopen(down, timeout=90) as src, dest.open("wb") as out:
            out.write(src.read())
        if dest.stat().st_size <= 32:
            continue
        page_url = "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        return {"query": query, "source": "wikimedia", "license": "see-page", "page": page_url, "title": title}
    raise OSError(f"no matching commons photo for {query!r}")


def _real(query: str, dest: Path, must: tuple[str, ...]) -> dict[str, str]:
    """Download a real photo, then the shot editor crops and grades it."""
    if dest.is_file() and dest.stat().st_size > 20_000:
        return {"query": query, "source": "cached"}
    raw = dest.with_suffix(".src.jpg")
    credit = _commons(query, raw, must)
    run(["-i", str(raw), "-vf", "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920", "-q:v", "2", str(dest)])
    return credit


def render() -> int:
    record("chhath_world", {"fault": "drawn_figure", "source": "shapes"})
    rules = guide()
    assert rules.get("source") == "photoreal"
    spans = _spans()
    total = spans[-1][1]
    assert DURATIONS == [5, 5, 5, 5, 8, 7, 5, 6, 4]
    assert len(REAL) == len(SHOTS) == len(MOTIONS)
    assert MOVES[3][0] == MOVES[3][1]
    assert MOVES[5][1] < MOVES[5][0] and MOVES[8][1] < MOVES[8][0]
    assert MOVES[2][1] - MOVES[2][0] > MOVES[0][1] - MOVES[0][0]
    folder = STILLS / "real"
    folder.mkdir(parents=True, exist_ok=True)
    credits = []
    sizes = []
    for index, (query, must) in enumerate(REAL):
        print(f"photo {index} {query}", flush=True)
        still = folder / f"{index:02d}.jpg"
        credits.append(_real(query, still, must))
        sizes.append(_size(still))
    (JOB / "real_credits.json").write_text(json.dumps(credits), encoding="utf-8")
    assert all(min(size) >= 720 for size in sizes), sizes
    made = []
    for index, _shot_text in enumerate(SHOTS):
        still = folder / f"{index:02d}.jpg"
        clip = folder / f"{index:02d}.mp4"
        _shot(still, clip, DURATIONS[index], index)
        made.append(clip)
    listing = folder / "list.txt"
    listing.write_text("".join(f"file '{path.as_posix()}'\n" for path in made), encoding="utf-8")
    silent = folder / "silent.mp4"
    run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(silent)])
    voice = JOB / "doc" / "world" / "voice.wav"
    if not voice.is_file():
        from studio.visuals.ghat import _voice
        _voice(spans, voice)
    bed = folder / "bed.wav"
    _bed(bed, total)
    drone = ROOT / "jobs" / "raga-tunes" / "yaman_loop.wav"
    final = JOB / "chhath_vertical_real.mp4"
    drone_in = ["-stream_loop", "-1", "-i", str(drone)] if drone.is_file() else []
    mix = "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[v];[2:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.35[b];"
    if drone.is_file():
        mix += "[3:a]volume=0.08,aformat=sample_rates=48000:channel_layouts=stereo[d];[v][b][d]amix=inputs=3:duration=first:dropout_transition=0[a]"
    else:
        mix += "[v][b]amix=inputs=2:duration=first:dropout_transition=0[a]"
    run(["-i", str(silent), "-i", str(voice), "-i", str(bed), *drone_in, "-filter_complex", mix, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", str(final)])
    from studio.visuals.shot_plan import write_plan
    write_plan(JOB / "shot_plan.json", folder / "00.jpg", list(SHOTS), MOTIONS, SEED)
    saved = record("chhath_photo", {"source": "photoreal", "shots": len(SHOTS), "seconds": round(total, 1), "seed": SEED})
    print(json.dumps({"file": str(final), "seconds": round(total, 1), "source": saved.get("source")}))
    return 0
