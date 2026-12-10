"""Render an animated diorama template to a vertical MP4. Drawn by code, rendered on the CPU.

    python scripts/render_diorama.py taj
    python scripts/render_diorama.py all --seconds 8 --fps 24          # all 24 heritage sites
    python scripts/render_diorama.py hawamahal --lang hi
    python scripts/render_diorama.py mysore --stills 0,120,240
    python scripts/render_diorama.py classic                           # the four non-heritage scenes
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "fx3d" / "dist" / "dioramas.js"
OUT_DIR = ROOT / "runs" / "dioramas"
HERITAGE = ("taj", "redfort", "qutub", "humayun", "fatehpursikri",
            "hawamahal", "amer", "udaipur", "mehrangarh", "jaisalmer", "jalmahal", "umaidbhawan",
            "gateway", "charminar", "mysore", "meenakshi", "thanjavur", "hampi",
            "victoria", "goldentemple", "konark", "khajuraho", "sanchi", "ranikivav")
CLASSIC = ("blockparty", "matchday", "grandprix", "harbour")
TEMPLATES = HERITAGE + CLASSIC
GROUPS = {"all": HERITAGE, "classic": CLASSIC}
# CPU only: SwiftShader draws the WebGL scene in software, so no graphics card is used or needed.
CHROMIUM_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-gpu-compositing"]


def _size(text: str) -> tuple[int, int]:
    try:
        width, height = (int(part) for part in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"size must look like 1080x1920, not {text!r}") from None
    if not all(120 <= side <= 3840 and side % 2 == 0 for side in (width, height)):
        raise argparse.ArgumentTypeError("each side must be even and between 120 and 3840")
    return width, height


def _within(kind: type, low: float, high: float):
    def convert(text: str):
        value = kind(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"must be between {low} and {high}")
        return value
    return convert


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("template", choices=(*TEMPLATES, *GROUPS))
    parser.add_argument("--lang", choices=("en", "hi"), default="en", help="headline language (heritage scenes)")
    parser.add_argument("--seconds", type=_within(float, 1, 120), default=12.0)
    parser.add_argument("--fps", type=_within(int, 1, 60), default=30)
    parser.add_argument("--size", type=_size, default=(1080, 1920))
    parser.add_argument("--title", help="replace the scene's headline")
    parser.add_argument("--subtitle", help="replace the line under the headline")
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--stills", help="comma-separated frame numbers: save JPEGs instead of a video")
    args = parser.parse_args(argv)
    args.templates = GROUPS.get(args.template, (args.template,))
    return args


class Scene:
    def __init__(self, page, info: dict) -> None:
        self.page = page
        self.info = info

    def frame(self, index: int) -> bytes:
        url = self.page.evaluate("i => window.diorama.frame(i)", index)
        return base64.b64decode(url.split(",", 1)[1])


@contextlib.contextmanager
def browser_session():
    """One headless Chromium for many scenes: closing it is by far the slowest step."""
    from playwright.sync_api import sync_playwright

    if not BUNDLE.is_file():
        raise SystemExit("Bundle missing. Run: npm --prefix fx3d run build:dioramas")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=CHROMIUM_ARGS)
        try:
            yield browser
        finally:
            browser.close()


@contextlib.contextmanager
def open_scene(name: str, *, width: int, height: int, fps: int, seconds: float,
               title: str | None = None, subtitle: str | None = None, lang: str = "en", browser=None):
    """A loaded scene. Pass a browser_session() browser to reuse it, or one is made for this scene."""
    owned = browser_session() if browser is None else contextlib.nullcontext(browser)
    with owned as chromium:
        page = chromium.new_page(viewport={"width": width, "height": height})
        try:
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)[:600]))
            page.set_content("<!doctype html><html><body style='margin:0'></body></html>")
            page.add_script_tag(content=BUNDLE.read_text(encoding="utf-8"), type="module")
            page.wait_for_function("() => window.diorama !== undefined", timeout=60_000)
            options = {"template": name, "width": width, "height": height, "fps": fps, "seconds": seconds,
                       "title": title, "subtitle": subtitle, "lang": lang}
            info = page.evaluate("o => window.diorama.init(o)", options)
            if errors:
                raise RuntimeError(f"{name}: {errors[0]}")
            yield Scene(page, info)
        finally:
            page.close()


def encode_command(ffmpeg: str, fps: int, target: Path) -> list[str]:
    return [ffmpeg, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-i", "-",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(target)]


def render_video(scene: Scene, total: int, fps: int, target: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg not found on PATH")
    process = subprocess.Popen(encode_command(ffmpeg, fps, target), stdin=subprocess.PIPE)
    try:
        for index in range(total):
            process.stdin.write(scene.frame(index))
    finally:
        process.stdin.close()
        code = process.wait()
    if code:
        raise SystemExit(f"ffmpeg failed with exit code {code}")


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    width, height = args.size
    args.out.mkdir(parents=True, exist_ok=True)
    with browser_session() as browser:
        for name in args.templates:
            started = time.time()
            suffix = "" if args.lang == "en" else f"_{args.lang}"
            with open_scene(name, width=width, height=height, fps=args.fps, seconds=args.seconds,
                            title=args.title, subtitle=args.subtitle, lang=args.lang, browser=browser) as scene:
                if args.stills:
                    for index in (int(part) for part in args.stills.split(",")):
                        target = args.out / f"{name}{suffix}_{index:05d}.jpg"
                        target.write_bytes(scene.frame(index))
                else:
                    target = args.out / f"{name}{suffix}.mp4"
                    render_video(scene, round(args.seconds * args.fps), args.fps, target)
            print(f"{name}: {target} ({time.time() - started:.0f}s)", flush=True)

if __name__ == "__main__":
    main()
