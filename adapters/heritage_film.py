"""Build a cinematic-film project about Indian heritage sites: story, voice and moving pictures.

Every picture is a diorama from fx3d (code-drawn, CPU-rendered), so there is nothing to license.
Narration lives in configs/heritage.yaml.
"""
from __future__ import annotations

import importlib.util
import io
import json
import shutil
from pathlib import Path
from typing import Any, Callable

import yaml

from adapters import cinematic_film

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("en", "hi")
LIVE_FPS = 15
LIVE_SECONDS = 6
# The part of a 9:16 diorama frame that holds the monument (top, bottom), as fractions of the height.
CROP = (0.17, 0.93)
VOICES = {"en": "am_michael", "hi": "hm_omega"}


def diorama_module() -> Any:
    spec = importlib.util.spec_from_file_location("render_diorama", ROOT / "scripts" / "render_diorama.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_sites(path: Path = ROOT / "configs" / "heritage.yaml") -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def story(sites: list[str], lang: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    """script.json for the engine: an opening line, one line per site, a closing question."""
    data = data or load_sites()
    if lang not in LANGS:
        raise ValueError(f"heritage_film: language must be one of {LANGS}, not {lang!r}")
    unknown = [site for site in sites if site not in data["sites"]]
    if not sites or unknown or len(set(sites)) != len(sites):
        raise ValueError(f"heritage_film: give each site once, from {', '.join(data['sites'])}; got {sites}")

    def line(number: int, text: str, **extra: str) -> dict[str, Any]:
        return {"id": number, "text": text, "spoken": text, **extra}

    middle = [line(n, data["sites"][site][lang], site=site, label=data["sites"][site][f"name_{lang}"])
              for n, site in enumerate(sites, start=2)]
    return {
        "title": data["film"][lang]["title"],
        "live_fps": LIVE_FPS,
        "takes": [
            {"take": "T01_open", "lines": [line(1, data["film"][lang]["open"])]},
            {"take": "T02_sites", "lines": middle},
            {"take": "T03_close", "lines": [line(len(sites) + 2, data["film"][lang]["close"])]},
        ],
    }


def write_narration(project: Path, script: dict[str, Any], speak: Callable[[str, Path], None]) -> None:
    """Record one clip per line and the segments file build_narration.py reads."""
    lines_dir = project / "audio" / "lines"
    lines_dir.mkdir(parents=True, exist_ok=True)
    segments = []
    for take in script["takes"]:
        for line in take["lines"]:
            speak(line["spoken"], lines_dir / f"seg{line['id']:02d}.wav")
            segments.append({"id": line["id"], "scene": take["take"], "caption": line["text"],
                             "vo": line["spoken"], "gap_after": 0.45})
    (project / "audio" / "segments.json").write_text(
        json.dumps({"segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")


def studio_voice(lang: str, cfg: Any) -> Callable[[str, Path], None]:
    """The studio's offline Kokoro voice."""
    from adapters import tts_kokoro

    engine = tts_kokoro._engine(str(tts_kokoro.model_dir_for(cfg)))

    def speak(text: str, dest: Path) -> None:
        tts_kokoro._speak(engine, text, dest, VOICES[lang], 1.05)

    return speak


def render_live_frames(project: Path, sites: list[str], *, width: int = 1080, height: int = 1920) -> None:
    """A short looping frame sequence per site, headline left blank (the film labels each print)."""
    from PIL import Image

    rd = diorama_module()
    with rd.browser_session() as browser:
        for site in sites:
            folder = project / "assets" / "live" / site
            folder.mkdir(parents=True, exist_ok=True)
            with rd.open_scene(site, width=width, height=height, fps=LIVE_FPS, seconds=LIVE_SECONDS,
                               title=" ", subtitle=" ", browser=browser) as scene:
                for index in range(LIVE_FPS * LIVE_SECONDS):
                    picture = Image.open(io.BytesIO(scene.frame(index)))
                    box = (0, int(height * CROP[0]), width, int(height * CROP[1]))
                    picture.crop(box).save(folder / f"{index:04d}.jpg", quality=90)


def build_project(project: Path, sites: list[str], lang: str, cfg: Any) -> Path:
    """Everything render_film() needs, in one folder."""
    script = story(sites, lang)
    project.mkdir(parents=True, exist_ok=True)
    (project / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copyfile(cinematic_film.SHIM / "heritage_scene.py", project / "scene.py")
    render_live_frames(project, sites)
    # Print() asks for each picture's size here; the frames all share one.
    from PIL import Image

    meta = {}
    for site in sites:
        with Image.open(project / "assets" / "live" / site / "0000.jpg") as first:
            meta[site] = {"w": first.width, "h": first.height, "kind": "color"}
    prep = project / "assets" / "prep" / "photos"
    prep.mkdir(parents=True, exist_ok=True)
    (prep / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    write_narration(project, script, studio_voice(lang, cfg))
    return project
