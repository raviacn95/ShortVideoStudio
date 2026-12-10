"""Render the fx3d overlays (Three.js + Rapier + postprocessing) headless, frame by frame.

The bundle (fx3d/dist/bundle.js, `npm run build` in fx3d/) runs in Playwright Chromium with
software WebGL, so it needs no GPU. Each frame comes back as a transparent PNG; physics steps
exactly 1/fps per frame, so a re-render gives the same pictures.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from studio.ffmpeg import run

EFFECTS = frozenset({"title", "petals"})
CHROMIUM_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


def bundle_path(root: Path) -> Path:
    return Path(root) / "fx3d" / "dist" / "bundle.js"


def cached_frames(root: Path, effect: str, seconds: float, width: int, height: int, fps: int, *, text: str = "", seed: int = 7) -> Path:
    """Folder of frames for these options under data/fx3d_cache (deterministic, so safe to reuse)."""
    import hashlib

    bundle = bundle_path(root)
    key = json.dumps([effect, round(seconds, 3), width, height, fps, text, seed, bundle.stat().st_mtime if bundle.is_file() else 0], ensure_ascii=False)
    folder = Path(root) / "data" / "fx3d_cache" / hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    done = folder / "done.json"
    if not done.is_file():
        n = render_frames(root, folder, effect, seconds, width, height, fps, text=text, seed=seed)
        done.write_text(json.dumps({"frames": n, "effect": effect}), encoding="utf-8")
    return folder


def render_frames(root: Path, dest: Path, effect: str, seconds: float, width: int, height: int, fps: int, *, text: str = "", seed: int = 7) -> int:
    """Write dest/0000.png ... and return the frame count."""
    if effect not in EFFECTS:
        raise ValueError(f"unknown fx3d effect: {effect}")
    bundle = bundle_path(root)
    if not bundle.is_file():
        raise FileNotFoundError(f"{bundle} missing: run `npm install && npm run build` in fx3d/")
    from playwright.sync_api import sync_playwright

    dest.mkdir(parents=True, exist_ok=True)
    total = max(1, int(round(seconds * fps)))
    opts = {"effect": effect, "width": width, "height": height, "fps": fps, "text": text, "seed": seed}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=CHROMIUM_ARGS)
        try:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.set_content("<!doctype html><html><body style='margin:0;background:transparent'></body></html>")
            page.add_script_tag(content=bundle.read_text(encoding="utf-8"), type="module")
            page.wait_for_function("() => window.fx !== undefined", timeout=60000)
            page.evaluate(f"async () => {{ await document.fonts.load(\"bold 170px 'Nirmala UI'\"); return window.fx.init({json.dumps(opts)}); }}")
            for i in range(total):
                url = page.evaluate("i => window.fx.frame(i)", i)
                (dest / f"{i:04d}.png").write_bytes(base64.b64decode(url.split(",", 1)[1]))
        finally:
            browser.close()
    return total


def overlay_args(layers: list[tuple[Path, float]], fps: int) -> tuple[list[str], list[str]]:
    """ffmpeg inputs and filter steps that lay each PNG sequence over [0:v] from its start time."""
    inputs: list[str] = []
    steps: list[str] = []
    last = "0:v"
    for k, (folder, start) in enumerate(layers, start=1):
        inputs += ["-framerate", str(fps), "-i", str(folder / "%04d.png")]
        steps.append(f"[{k}:v]format=rgba,setpts=PTS+{start:.3f}/TB[fx{k}]")
        out = f"v{k}"
        steps.append(f"[{last}][fx{k}]overlay=0:0:eof_action=pass:format=auto[{out}]")
        last = out
    return inputs, steps


def composite(video: Path, layers: list[tuple[Path, float]], dest: Path, fps: int, crf: int = 16) -> None:
    """Lay the overlays on the joined video (before captions and grain are added in the mux)."""
    if not layers:
        raise ValueError("no fx3d layers")
    inputs, steps = overlay_args(layers, fps)
    last = f"v{len(layers)}"
    run(["-i", str(video), *inputs, "-filter_complex", ";".join(steps),
         "-map", f"[{last}]", "-an", "-c:v", "libx264", "-preset", "fast", "-crf", str(crf), "-pix_fmt", "yuv420p", str(dest)])


def plan(spec: dict[Any, Any], starts: list[float], spoken: list[float]) -> list[tuple[int, str, str, float, float]]:
    """[(scene, effect, text, start_s, seconds)] from {scene: effect | {effect, text, seconds}}."""
    out = []
    for key, value in (spec or {}).items():
        scene = int(key)
        if not 0 <= scene < len(starts):
            continue
        item = value if isinstance(value, dict) else {"effect": str(value)}
        effect = str(item.get("effect") or "")
        if effect not in EFFECTS:
            continue
        seconds = float(item.get("seconds") or spoken[scene] + (spoken[scene + 1] if scene + 1 < len(spoken) else 0.0))
        out.append((scene, effect, str(item.get("text") or ""), starts[scene], seconds))
    return sorted(out, key=lambda x: x[3])
