"""Animated science diagrams drawn in code: the mechanism on screen, not just a photo.

A beat with ``diagram: {type: ...}`` renders one of these over its (darkened) scene
image. Everything stays in the top ~56% of the frame so the captions stay readable.

Types (all coordinates are 0..1 fractions of the frame):
  stat     {value, label, sub}                         big number counts up
  compare  {left: {title, color, lines}, right: {...}} two panels, A vs B
  flow     {nodes: [{label, x, y}], color, loop}       particles travel the path
  pulse    {label, note, flat_at, color}               heart trace that flatlines
  ring     {fraction, label, sub, color}               proportion ring fills up
Every type also takes an optional ``title`` shown at the top.
"""
from __future__ import annotations

import math
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any

from studio.ffmpeg import ffmpeg_bin

TYPES = ("stat", "compare", "flow", "pulse", "ring")
TOP, BOTTOM = 0.08, 0.56  # diagram band; captions sit at ~0.64
WHITE = (255, 255, 255)
ACCENT = (40, 200, 255)  # BGR gold, matches the caption highlight
_FONTS = ("assets/fonts/Montserrat-ExtraBold.ttf", "C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "DejaVuSans-Bold.ttf")


def hex_bgr(value: Any, default: tuple[int, int, int]) -> tuple[int, int, int]:
    text = str(value or "").lstrip("#")
    if len(text) != 6:
        return default
    r, g, b = (int(text[i:i + 2], 16) for i in (0, 2, 4))
    return (b, g, r)


def ease(t: float, start: float, length: float = 0.35) -> float:
    """0 before start, smooth 0->1 over length seconds."""
    u = min(max((t - start) / max(length, 1e-3), 0.0), 1.0)
    return u * u * (3 - 2 * u)


@lru_cache(maxsize=8)
def _font(size: int) -> Any:
    from PIL import ImageFont

    for path in _FONTS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


@lru_cache(maxsize=256)
def sprite(text: str, size: int, color: tuple[int, int, int] = WHITE) -> Any:
    """Text as a BGRA array with a soft dark outline, cached per (text, size, colour)."""
    import numpy as np
    from PIL import Image, ImageDraw

    font = _font(size)
    box = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), text, font=font, stroke_width=max(2, size // 14))
    w, h = box[2] - box[0] + 8, box[3] - box[1] + 8
    img = Image.new("RGBA", (max(w, 1), max(h, 1)), (0, 0, 0, 0))
    rgb = (color[2], color[1], color[0])
    ImageDraw.Draw(img).text((4 - box[0], 4 - box[1]), text, font=font, fill=rgb + (255,), stroke_width=max(2, size // 14), stroke_fill=(0, 0, 0, 220))
    arr = np.array(img)
    return arr[:, :, [2, 1, 0, 3]]


def blit(frame: Any, spr: Any, cx: float, cy: float, alpha: float) -> None:
    """Alpha-blend a sprite centred at pixel (cx, cy)."""
    if alpha <= 0:
        return
    h, w = spr.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    fx0, fy0 = max(x0, 0), max(y0, 0)
    fx1, fy1 = min(x0 + w, frame.shape[1]), min(y0 + h, frame.shape[0])
    if fx1 <= fx0 or fy1 <= fy0:
        return
    part = spr[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0].astype("float32")
    a = part[:, :, 3:4] / 255.0 * alpha
    region = frame[fy0:fy1, fx0:fx1].astype("float32")
    frame[fy0:fy1, fx0:fx1] = (region * (1 - a) + part[:, :, :3] * a).astype("uint8")


def panel(frame: Any, x0: int, y0: int, x1: int, y1: int, alpha: float, tint: tuple[int, int, int] = (20, 14, 10)) -> None:
    import cv2

    if alpha <= 0:
        return
    over = frame.copy()
    cv2.rectangle(over, (x0, y0), (x1, y1), tint, -1, cv2.LINE_AA)
    cv2.addWeighted(over, 0.72 * alpha, frame, 1 - 0.72 * alpha, 0, frame)


def background(still: Path | None, width: int, height: int) -> Any:
    """Scene image, darkened and softened so the diagram reads; a deep gradient if there is none."""
    import cv2
    import numpy as np

    if still is not None and Path(still).is_file():
        from studio.visuals.frame import cover_crop

        image = cv2.imread(str(still), cv2.IMREAD_COLOR)
        if image is not None:
            from studio.visuals.frame import crisp_grade

            sharp = crisp_grade(cover_crop(image, width, height)).astype("float32")
            dark = cv2.GaussianBlur(sharp, (0, 0), 8) * 0.22
            # Diagram band dark and soft; fades into the real, sharp image under the captions.
            ramp = np.clip((np.arange(height, dtype="float32") / height - BOTTOM) / 0.12, 0, 1)[:, None, None]
            return (dark * (1 - ramp) + sharp * ramp).astype("uint8")
    ramp = np.linspace(0, 1, height, dtype="float32")[:, None, None]
    top, bottom = np.array([60, 30, 12], "float32"), np.array([20, 8, 4], "float32")
    return np.broadcast_to(top * (1 - ramp) + bottom * ramp, (height, width, 3)).astype("uint8").copy()


# ---- diagram types: each draws one frame at time t -------------------------------------

def _stat(frame: Any, spec: dict[str, Any], t: float, w: int, h: int) -> None:
    value = str(spec.get("value", ""))
    color = hex_bgr(spec.get("color"), ACCENT)
    shown = value
    if value.isdigit():
        shown = str(round(int(value) * ease(t, 0.1, 0.6)))
    blit(frame, sprite(shown, int(w * 0.36), color), w / 2, h * 0.27 - 30 * (1 - ease(t, 0.1)), ease(t, 0.1, 0.25))
    blit(frame, sprite(str(spec.get("label", "")).upper(), int(w * 0.085)), w / 2, h * 0.42, ease(t, 0.5))
    if spec.get("sub"):
        blit(frame, sprite(str(spec["sub"]), int(w * 0.042)), w / 2, h * 0.49, ease(t, 0.9))


def _compare(frame: Any, spec: dict[str, Any], t: float, w: int, h: int) -> None:
    import cv2

    for side, (key, start) in enumerate((("left", 0.1), ("right", 0.7))):
        info = spec.get(key) or {}
        color = hex_bgr(info.get("color"), ACCENT)
        x0 = int(w * (0.05 + side * 0.47))
        x1 = x0 + int(w * 0.43)
        a = ease(t, start)
        panel(frame, x0, int(h * 0.12), x1, int(h * 0.55), a)
        cx = (x0 + x1) / 2
        blit(frame, sprite(str(info.get("title", "")).upper(), int(w * 0.06)), cx, h * 0.16, a)
        beat = 1 + 0.08 * math.sin(t * 6.5) * a
        cv2.circle(frame, (int(cx), int(h * 0.27)), int(w * 0.085 * beat * a) + 1, color, -1, cv2.LINE_AA)
        for i, line in enumerate(info.get("lines") or []):
            blit(frame, sprite(str(line), int(w * 0.04)), cx, h * (0.38 + i * 0.05), ease(t, start + 0.3 + 0.25 * i))
    blit(frame, sprite("VS", int(w * 0.07), ACCENT), w / 2, h * 0.27, ease(t, 0.55))


def _flow(frame: Any, spec: dict[str, Any], t: float, w: int, h: int, seconds: float) -> None:
    import cv2

    nodes = [(float(n.get("x", 0.5)) * w, (TOP + float(n.get("y", 0.5)) * (BOTTOM - TOP)) * h, str(n.get("label", ""))) for n in spec.get("nodes") or []]
    if len(nodes) < 2:
        return
    color = hex_bgr(spec.get("color"), (255, 140, 60))
    path = [(x, y) for x, y, _ in nodes] + ([nodes[0][:2]] if spec.get("loop") else [])
    lengths = [math.dist(a, b) for a, b in zip(path, path[1:])]
    total = sum(lengths) or 1.0
    drawn = ease(t, 0.15, min(1.2, seconds * 0.4)) * total
    run = 0.0
    for (a, b), seg in zip(zip(path, path[1:]), lengths):
        part = min(max(drawn - run, 0.0), seg) / (seg or 1)
        if part > 0:
            end = (a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part)
            cv2.line(frame, tuple(map(int, a)), tuple(map(int, end)), color, max(2, w // 108), cv2.LINE_AA)
        run += seg
    for k in range(9):  # blood cells travelling the drawn path
        d = ((t * 0.32 + k / 9) % 1.0) * total
        if d > drawn:
            continue
        acc = 0.0
        for (a, b), seg in zip(zip(path, path[1:]), lengths):
            if acc + seg >= d:
                u = (d - acc) / (seg or 1)
                cv2.circle(frame, (int(a[0] + (b[0] - a[0]) * u), int(a[1] + (b[1] - a[1]) * u)), max(2, w // 83), (60, 60, 240), -1, cv2.LINE_AA)
                break
            acc += seg
    for i, (x, y, label) in enumerate(nodes):
        a = ease(t, 0.1 + 0.3 * i)
        radius = int(w * 0.043 * a) + 1
        cv2.circle(frame, (int(x), int(y)), radius, color, -1, cv2.LINE_AA)
        cv2.circle(frame, (int(x), int(y)), radius, WHITE, max(1, w // 270), cv2.LINE_AA)
        blit(frame, sprite(label.upper(), int(w * 0.045)), x, y + h * 0.047, a)


def _pulse(frame: Any, spec: dict[str, Any], t: float, w: int, h: int, seconds: float) -> None:
    import cv2

    color = hex_bgr(spec.get("color"), (90, 230, 80))
    flat_at = float(spec.get("flat_at", 0.55)) * seconds
    base_y, amp = h * 0.33, h * 0.08
    x_left, x_right = w * 0.06, w * 0.94
    head = x_left + (x_right - x_left) * min(t / max(seconds * 0.92, 0.1), 1.0)
    points = []
    for x in range(int(x_left), int(head), 4):
        when = (x - x_left) / (x_right - x_left) * seconds * 0.92
        phase = (when * 1.3) % 1.0
        y = base_y
        if when < flat_at:
            if 0.30 < phase < 0.34:
                y -= amp * 1.0
            elif 0.34 <= phase < 0.38:
                y += amp * 0.45
            elif 0.50 < phase < 0.60:
                y -= amp * 0.22 * math.sin((phase - 0.5) / 0.1 * math.pi)
        points.append((x, int(y)))
    if len(points) > 1:
        import numpy as np

        cv2.polylines(frame, [np.array(points, dtype="int32")], False, color, 8, cv2.LINE_AA)
        cv2.circle(frame, points[-1], 14, WHITE, -1, cv2.LINE_AA)
    blit(frame, sprite(str(spec.get("label", "")).upper(), int(w * 0.06)), w / 2, h * 0.17, ease(t, 0.1))
    stopped = ease(t, flat_at, 0.3)
    if spec.get("note"):
        blit(frame, sprite(str(spec["note"]).upper(), int(w * 0.075), (60, 60, 255)), w / 2, h * 0.47, stopped)


def _ring(frame: Any, spec: dict[str, Any], t: float, w: int, h: int) -> None:
    import cv2

    color = hex_bgr(spec.get("color"), ACCENT)
    frac = min(max(float(spec.get("fraction", 0.5)), 0.0), 1.0)
    fill = frac * ease(t, 0.2, 1.1)
    center, radius = (int(w / 2), int(h * 0.29)), int(w * 0.25)
    cv2.circle(frame, center, radius, (80, 80, 80), 38, cv2.LINE_AA)
    if fill > 0:
        cv2.ellipse(frame, center, (radius, radius), -90, 0, 360 * fill, color, 38, cv2.LINE_AA)
    blit(frame, sprite(f"{round(fill * 100)}%", int(w * 0.13), WHITE), center[0], center[1], ease(t, 0.2))
    blit(frame, sprite(str(spec.get("label", "")), int(w * 0.048)), w / 2, h * 0.49, ease(t, 0.7))
    if spec.get("sub"):
        blit(frame, sprite(str(spec["sub"]), int(w * 0.036)), w / 2, h * 0.535, ease(t, 1.0))


def draw(frame: Any, spec: dict[str, Any], t: float, seconds: float) -> None:
    h, w = frame.shape[:2]
    kind = spec.get("type")
    if spec.get("title"):
        blit(frame, sprite(str(spec["title"]).upper(), int(w * 0.05), ACCENT), w / 2, h * 0.075, ease(t, 0.0, 0.25))
    if kind == "stat":
        _stat(frame, spec, t, w, h)
    elif kind == "compare":
        _compare(frame, spec, t, w, h)
    elif kind == "flow":
        _flow(frame, spec, t, w, h, seconds)
    elif kind == "pulse":
        _pulse(frame, spec, t, w, h, seconds)
    elif kind == "ring":
        _ring(frame, spec, t, w, h)


def diagram_clip(spec: dict[str, Any], still: Path | None, dest: Path, seconds: float, width: int, height: int, fps: int, quality: str, motion: dict | None = None) -> None:
    """Render a diagram scene: slow push-in on the darkened scene image, diagram animating on top."""
    import cv2

    base = background(still, width, height)
    frames = max(int(round(seconds * fps)), fps)
    crf = "18" if quality == "final" else "23"
    dest.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-pix_fmt", "yuv420p", str(dest)],
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None
    try:
        for i in range(frames):
            t = i / fps
            scale = 1 + 0.05 * t / max(seconds, 0.01)
            matrix = cv2.getRotationMatrix2D((width / 2, height / 2), 0, scale)
            frame = cv2.warpAffine(base, matrix, (width, height), borderMode=cv2.BORDER_REFLECT_101)
            draw(frame, spec, t, seconds)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        if proc.wait(timeout=240) != 0:
            raise RuntimeError(err.strip() or "diagram clip failed")
    finally:
        if proc.poll() is None:
            proc.kill()


def valid(spec: Any) -> bool:
    return isinstance(spec, dict) and spec.get("type") in TYPES
