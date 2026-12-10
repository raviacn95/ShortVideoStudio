"""Documentary style engine: validate a beat spec, render frames in parallel, mux with foley (and optional voice).

    python scripts/docstyles/build.py check  SPEC.json
    python scripts/docstyles/build.py frames SPEC.json [--workers N] [--fps 30] [--at 1.5,9.0]   # --at = test frames only
    python scripts/docstyles/build.py video  SPEC.json [--voice voice.wav] [--out DIR]

Output names carry the topic+beat hash (out/<topic>_<hash>/...), so frames from another documentary are never reused.
The page contract is `loadSpec(spec)`, `seekTo(seconds)`, `TOTAL_DURATION`; every style draws purely from time.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import foley  # noqa: E402
import spec as specmod  # noqa: E402

ROOT = HERE.parents[1]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


THREE_MODULE = "vendor/anidoodle/skills/anidoodle/engine/vendor/three/three.module.js"


def serve_root(root: Path):
    """Local HTTP server for the page, assets and three.js (ES modules cannot be imported from file://)."""
    import functools
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args):  # noqa: D401
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def abs_assets(spec: dict, base: Path, origin: str) -> dict:
    from urllib.parse import quote
    out = {}
    for key, p in spec.get("assets", {}).items():
        path = (Path(p) if Path(p).is_absolute() else base / p).resolve()
        out[key] = f"{origin}/{quote(path.relative_to(ROOT).as_posix())}"
    return out


def render_frames(spec: dict, base: Path, frames: list[int], out: Path, fps: int) -> int:
    from playwright.sync_api import sync_playwright
    server = serve_root(ROOT)
    origin = f"http://127.0.0.1:{server.server_address[1]}"
    page_spec = {**spec, "assets": abs_assets(spec, base, origin), "three_url": f"{origin}/{THREE_MODULE}"}
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as play:
        browser = play.chromium.launch(args=["--allow-file-access-from-files", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{origin}/scripts/docstyles/page.html")
        page.evaluate("spec => loadSpec(spec)", page_spec)
        for i in frames:
            page.evaluate("t => seekTo(t)", i / fps)
            data = page.evaluate("document.getElementById('c').toDataURL('image/jpeg', 0.92)")
            (out / f"{i:05d}.jpg").write_bytes(base64.b64decode(data.split(",", 1)[1]))
        browser.close()
    server.shutdown()
    if errors:
        print("PAGE ERROR", errors[:3])
        return 1
    return 0


def _worker(args: tuple) -> int:
    """One Chromium per subprocess (Playwright's sync API is not thread-safe)."""
    spec_path, frames, out, fps = args
    proc = subprocess.run([sys.executable, str(Path(__file__)), "_chunk", spec_path, out, str(fps), ",".join(map(str, frames))],
                          capture_output=True, text=True, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if proc.returncode or "PAGE ERROR" in proc.stdout:
        print((proc.stdout + proc.stderr)[-500:], file=sys.stderr)
    return proc.returncode


def main(argv: list[str]) -> int:
    if argv and argv[0] == "_chunk":
        _, spec_path, out, fps, frames = argv
        spec_file = Path(spec_path)
        return render_frames(load(spec_file), spec_file.parent, [int(x) for x in frames.split(",") if x], Path(out), int(fps))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "frames", "video"])
    ap.add_argument("spec", type=Path)
    ap.add_argument("--workers", type=int, default=max(2, min(8, (os.cpu_count() or 8) - 4)))
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--at", help="comma list of seconds: render only these test frames")
    ap.add_argument("--voice", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "runs" / "docstyles")
    a = ap.parse_args(argv)
    spec_path = a.spec.resolve()
    spec = load(spec_path)
    errors, warnings = specmod.check(spec, spec_path.parent)
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    if errors:
        return 1
    tag = f"{spec['topic_id']}_{specmod.spec_hash(spec)}"
    total = max(b["start"] + b["dur"] for b in spec["beats"])
    print(f"{spec['topic_id']}: {len(spec['beats'])} beats, {total:.1f}s, hash {specmod.spec_hash(spec)}")
    if a.cmd == "check":
        return 0
    out = a.out / tag
    frames_dir = out / "frames"
    if a.at:
        picks = [int(float(x) * a.fps) for x in a.at.split(",")]
        code = render_frames(spec, spec_path.parent, picks, out / "test", a.fps)
        print(f"test frames in {out / 'test'}")
        return code
    n = int(total * a.fps)
    todo = [i for i in range(n) if not (frames_dir / f"{i:05d}.jpg").is_file()]
    size = max(20, -(-len(todo) // (a.workers * 3))) if todo else 1
    chunks = [(str(spec_path), todo[k:k + size], str(frames_dir), a.fps) for k in range(0, len(todo), size)]
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        codes = list(pool.map(_worker, chunks))
    missing = [i for i in range(n) if not (frames_dir / f"{i:05d}.jpg").is_file()]
    print(f"{n - len(missing)}/{n} frames ({len(todo)} drawn, {n - len(todo)} reused)")
    if missing or any(codes):
        return 1
    if a.cmd == "frames":
        return 0
    wav = foley.render_foley(spec, out / "foley.wav")
    silent = out / "silent.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(a.fps), "-i", str(frames_dir / "%05d.jpg"), "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", str(silent)], check=True)
    final = out / f"{tag}.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", str(wav)]
    if a.voice:
        cmd += ["-i", str(a.voice), "-filter_complex", "[1:a]volume=0.8[f];[2:a][f]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    subprocess.run(cmd + ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(final)], check=True)
    print(f"wrote {final}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
