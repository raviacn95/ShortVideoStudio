from __future__ import annotations

import struct
import zlib
from pathlib import Path

from studio.ffmpeg import run

# One camera path per kite-story beat. rise climbs the frame. kite draws the missing object.
PATHS = (
    {"rise": 0.15, "kite": True, "kite_y": 0.58, "wind": False},
    {"rise": 0.45, "kite": True, "kite_y": 0.40, "wind": False},
    {"rise": 0.20, "kite": True, "kite_y": 0.48, "wind": False},
    {"rise": 0.60, "kite": True, "kite_y": 0.36, "wind": False},
    {"rise": 1.15, "kite": True, "kite_y": 0.26, "wind": True},
    {"rise": 0.25, "kite": False, "kite_y": 0.30, "wind": True},
    {"rise": 0.50, "kite": True, "kite_y": 0.34, "wind": False},
    {"rise": 0.70, "kite": True, "kite_y": 0.32, "wind": False},
)


def lift_filter(seconds: float, width: int, height: int, fps: int, rise: float, insert_kite: bool = True, wind: bool = False) -> tuple[str, int]:
    frames = max(int(round(max(seconds, 1.2) * fps)), fps)
    sway = 10 if rise > 0.5 else 22
    cut = int(height * 0.55)
    graph = (
        f"[0:v]scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,crop={width * 2}:{height * 2},split=2[slow][fast];"
        f"[slow]zoompan=z='min(1.08,1+0.0004*on)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2-{rise * 0.28:.2f}*on':d={frames}:s={width}x{height}:fps={fps}[bg];"
        f"[fast]zoompan=z='min(1.20,1.05+0.001*on)':x='(iw-iw/zoom)/2+{sway}*sin(on/18)':y='(ih-ih/zoom)/2+70-{rise:.2f}*on':d={frames}:s={width}x{height}:fps={fps}[fg];"
        f"[fg]crop={width}:{height - cut}:0:{cut}[fgc];"
        f"[bg][fgc]overlay=0:{cut}[layered]"
    )
    label = "layered"
    if insert_kite:
        graph += (
            f";[1:v]scale=210:260[kite];"
            f"[layered][kite]overlay=x='(W-w)/2+64*sin(2*PI*t)':y='H*{0.42:.2f}-({rise * 36:.1f})*t+28*sin(2*PI*t*0.7)':format=auto[held]"
        )
        label = "held"
    graph += f";[2:v]scale={width}:{height},format=rgba,colorchannelmixer=aa=0.45[dust];[{label}][dust]overlay=x='mod(t*24\\,W)-80':y='mod(-t*16\\,{height})-40'[aired]"
    label = "aired"
    if wind:
        graph += f";[{label}]tblend=all_mode=average[v]"
    else:
        graph += f";[{label}]format=yuv420p[v]"
    return graph, frames


def lift_clip(
    still: Path,
    dest: Path,
    seconds: float,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    rise: float = 0.4,
    insert_kite: bool = True,
    wind: bool = False,
) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    props = dest.parent / "_motion"
    kite, dust = _props(props)
    graph, frames = lift_filter(seconds, width, height, fps, rise, insert_kite, wind)
    run([
        "-loop", "1", "-i", str(still),
        "-loop", "1", "-i", str(kite),
        "-loop", "1", "-i", str(dust),
        "-filter_complex", graph,
        "-map", "[v]",
        "-frames:v", str(frames),
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        str(dest),
    ])


def _props(folder: Path) -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    kite, dust = folder / "kite.png", folder / "dust.png"
    if not kite.is_file():
        _write_png(kite, *_kite(220, 280))
    if not dust.is_file():
        _write_png(dust, *_dust(180, 320, 70))
    return kite, dust


def _kite(w: int, h: int) -> tuple[int, int, bytes]:
    buf = bytearray(w * h * 4)
    cx, cy = w // 2, int(h * 0.34)

    def put(x: int, y: int, rgba: tuple[int, int, int, int]) -> None:
        if 0 <= x < w and 0 <= y < h:
            i = (y * w + x) * 4
            buf[i:i + 4] = bytes(rgba)

    for y in range(h):
        for x in range(w):
            if abs(x - cx) / 70 + abs(y - cy) / 78 <= 1:
                red = (214, 48, 49, 235) if (x + y) % 18 < 9 else (255, 214, 90, 235)
                put(x, y, red)
            if abs(x - cx) <= 2 or abs(y - cy) <= 2 and abs(x - cx) < 70 and abs(y - cy) < 78:
                put(x, y, (255, 255, 255, 230))
    for i in range(8):
        tx, ty = cx + int((i % 2) * 10 - 5), cy + 78 + i * 14
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if dx * dx + dy * dy <= 16:
                    put(tx + dx, ty + dy, (232, 67, 70, 220))
    return w, h, bytes(buf)


def _dust(w: int, h: int, count: int) -> tuple[int, int, bytes]:
    buf = bytearray(w * h * 4)
    seed = 424242
    for n in range(count):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x, y = seed % w, (seed // w) % h
        i = (y * w + x) * 4
        buf[i:i + 4] = bytes((255, 248, 230, 170))
    return w, h, bytes(buf)


def _write_png(path: Path, w: int, h: int, rgba: bytes) -> None:
    raw = b"".join(b"\x00" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
