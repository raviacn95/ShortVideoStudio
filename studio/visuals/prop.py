"""Drawn gag props when Flux drops them. Same idea as lift._kite."""
from __future__ import annotations

from pathlib import Path

from studio.ffmpeg import run
from studio.visuals.lift import _write_png

# x/y are overlay fractions of leftover space; px is banana width.
_BANANA_SPOTS = (
    (0.38, 0.78, 240),
    (0.42, 0.76, 220),
    (0.28, 0.74, 200),
    (0.40, 0.70, 260),
    (0.58, 0.42, 160),
    (0.36, 0.80, 250),
)


def stamp_gag(still: Path, prompt: str, sid: int) -> Path:
    if "banana" not in prompt.lower() or not still.is_file():
        return still
    mashed = any(word in prompt.lower() for word in ("mash", "squish", "smash", "everywhere"))
    prop = still.parent / ("banana-mash.png" if mashed else "banana.png")
    if not prop.is_file():
        _write_png(prop, *_banana(mashed=mashed))
    xf, yf, width = _BANANA_SPOTS[sid % 6]
    dest = still.with_name(f"{still.stem}.gag.jpg")
    run([
        "-i", str(still),
        "-i", str(prop),
        "-filter_complex",
        f"[1:v]scale={width}:-1[p];[0:v][p]overlay=x=(W-w)*{xf}:y=(H-h)*{yf}:format=auto",
        "-q:v", "3",
        str(dest),
    ])
    return dest


def _banana(w: int = 320, h: int = 180, mashed: bool = False) -> tuple[int, int, bytes]:
    buf = bytearray(w * h * 4)

    def put(x: int, y: int, rgba: tuple[int, int, int, int]) -> None:
        if 0 <= x < w and 0 <= y < h:
            i = (y * w + x) * 4
            buf[i:i + 4] = bytes(rgba)

    def blob(cx: float, cy: float, rx: float, ry: float, color: tuple[int, int, int, int]) -> None:
        for y in range(h):
            for x in range(w):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                    put(x, y, color)

    yellow, brown = (255, 214, 70, 235), (120, 72, 28, 235)
    if mashed:
        blob(120, 90, 90, 50, yellow)
        blob(190, 110, 80, 40, yellow)
        blob(160, 70, 55, 35, yellow)
        blob(150, 100, 12, 8, brown)
        return w, h, bytes(buf)
    # crescent: big yellow oval minus a higher oval
    for y in range(h):
        for x in range(w):
            in_body = ((x - 170) / 130) ** 2 + ((y - 110) / 55) ** 2 <= 1
            bite = ((x - 175) / 110) ** 2 + ((y - 55) / 50) ** 2 <= 1
            if in_body and not bite:
                put(x, y, yellow)
    blob(48, 78, 14, 10, brown)
    return w, h, bytes(buf)
