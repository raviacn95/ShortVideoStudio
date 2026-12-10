"""Cinematic scene clips for drama reels (ported from the crime-reel producer).

One scene = one spoken line, but up to two shots: the second picture cuts in on a word
edge, so the picture changes every ~1.5 s like the old 30-cut edits. Each act gets its own
look (colour grade + camera effect) and a scene can carry a big callout card ("26 FAKE CBI").
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

from studio.ffmpeg import ffmpeg_bin, hw_args
from studio.visuals.frame import cover_crop, crisp_frame_scale, crisp_grade

# BGR gains blended into the graded frame, plus the camera effect the act uses.
LOOKS: dict[str, dict[str, Any]] = {
    "crisis": {"gain": (0.85, 0.9, 1.25), "mix": 0.35, "fx": "shake"},  # hook: hot red, handheld shake
    "cold": {"gain": (1.25, 1.05, 0.85), "mix": 0.30, "fx": "drift"},   # tension: steel blue
    "gold": {"gain": (0.75, 1.05, 1.3), "mix": 0.35, "fx": "pulse"},    # payoff: warm gold, beat pulse
    "natural": {"gain": (1.0, 1.0, 1.0), "mix": 0.0, "fx": "drift"},
    # "Lighting tells time" (VIRAL_SHORTS_BIBLE): noon -> sunset -> tungsten -> moonlight twist.
    "noon": {"gain": (0.95, 1.0, 1.08), "mix": 0.25, "fx": "drift"},     # harsh white sun
    "sunset": {"gain": (0.7, 0.95, 1.35), "mix": 0.40, "fx": "drift"},   # golden hour
    "tungsten": {"gain": (0.6, 0.85, 1.25), "mix": 0.35, "fx": "pulse"},  # warm interior
    "moon": {"gain": (1.35, 1.0, 0.7), "mix": 0.45, "fx": "drift"},      # cool blue twist
}
SHAKE_PX = 0.006      # shake amplitude as a share of frame width
SHAKE_DECAY_S = 0.9   # the shake settles after the first moments of a shot
PULSE_DEPTH = 0.012   # pulse zoom depth
PULSE_HZ = 1.6        # roughly the drum pulse of the drama score
CALLOUT_TOP = 0.19    # callout card centre (share of height): box top stays below the y=260 safe line (VIRAL_SHORTS_BIBLE)
CALLOUT_FADE_S = 0.18
MIN_SHOT_S = 0.7      # never cut to a shot shorter than this
# Film post pass (what React Postprocessing would add, done once per still on the CPU):
BLOOM_THRESHOLD = 200  # highlights above this glow
BLOOM_STRENGTH = 0.22
VIGNETTE = 0.38        # corner darkening
ABERRATION_PX = 2      # red/blue fringe at the edges
GRAIN = 6              # ffmpeg temporal noise strength (encoder side: far cheaper than per-frame numpy)


def apply_look(image: Any, look: str) -> Any:
    import numpy as np

    spec = LOOKS.get(look) or LOOKS["natural"]
    if not spec["mix"]:
        return image
    tinted = np.clip(image.astype(np.float32) * np.array(spec["gain"], dtype=np.float32), 0, 255)
    out = image.astype(np.float32) * (1 - spec["mix"]) + tinted * spec["mix"]
    return np.clip(out, 0, 255).astype(np.uint8)


def film_pass(image: Any) -> Any:
    """Bloom, chromatic aberration and vignette on a still (static, so applied once, not per frame)."""
    import cv2
    import numpy as np

    img = image.astype(np.float32)
    bright = np.clip(img - BLOOM_THRESHOLD, 0, 255) * (255 / (255 - BLOOM_THRESHOLD))
    sigma = max(4.0, image.shape[1] / 90)
    img = img + cv2.GaussianBlur(bright, (0, 0), sigma) * BLOOM_STRENGTH
    if ABERRATION_PX:
        img[:, :, 2] = np.roll(img[:, :, 2], ABERRATION_PX, axis=1)
        img[:, :, 0] = np.roll(img[:, :, 0], -ABERRATION_PX, axis=1)
    h, w = image.shape[:2]
    y, x = np.ogrid[-1:1:complex(0, h), -1:1:complex(0, w)]
    mask = 1 - VIGNETTE * np.clip((x * x + y * y) / 2, 0, 1) ** 1.5
    return np.clip(img * mask[:, :, None], 0, 255).astype(np.uint8)


def camera(t: float, seconds: float, fx: str, zoom: float, width: int, seed: int) -> tuple[float, float, float]:
    """(scale, dx, dy) for one frame of a shot."""
    scale = crisp_frame_scale(t, seconds, zoom)
    if fx == "shake":
        amp = SHAKE_PX * width * math.exp(-t / SHAKE_DECAY_S)
        return scale, amp * math.sin(t * 37 + seed), amp * math.cos(t * 29 + seed * 2)
    if fx == "pulse":
        return scale + PULSE_DEPTH * max(0.0, math.sin(2 * math.pi * PULSE_HZ * t)), 0.0, 0.0
    return scale, 0.0, 0.0


def shot_times(seconds: float, cut_at: float | None, shots: int) -> list[tuple[float, float]]:
    """[(start, length)] for each shot; a cut too close to either end is dropped."""
    if shots < 2 or cut_at is None or cut_at < MIN_SHOT_S or seconds - cut_at < MIN_SHOT_S:
        return [(0.0, seconds)]
    return [(0.0, cut_at), (cut_at, seconds - cut_at)]


CALLOUT_FONT = "Nirmala UI"   # libass + HarfBuzz shape Devanagari conjuncts; plain PIL here cannot


def _ass_colour(rgb: tuple[int, int, int], alpha: int = 0) -> str:
    r, g, b = rgb
    return f"&H{alpha:02X}{b:02X}{g:02X}{r:02X}"


# HUD card colours (VIRAL_SHORTS_BIBLE): red #FF3B30 for failure, yellow #FFD60A with dark text for data / reveal.
CALLOUT_TONES = {"fail": ((255, 255, 255), (255, 59, 48)), "data": ((17, 17, 17), (255, 214, 10))}
HUD_BAND = (260 / 1920, 520 / 1920)  # the card stays in the upper third, y 260-520 on 1080x1920


def callout_tone(text: str, hint: str | None = None) -> str:
    """"data" for numbers and reveals, else "fail" (the red card)."""
    import re

    return "data" if hint == "reveal" or re.search(r"\d", text) else "fail"


def callout_layer(text: str, width: int, height: int, tone: str = "fail") -> Any:
    """BGR card, alpha and box: bold text on a coloured box in the upper third, drawn by libass."""
    import tempfile

    import cv2
    import numpy as np

    size = max(24, int(width * 0.11))  # watch: 0.085 read as small next to the captions
    pad = max(8, int(width * 0.025))
    ink, box_rgb = CALLOUT_TONES.get(tone) or CALLOUT_TONES["fail"]
    style = (
        f"Style: Card,{CALLOUT_FONT},{size},{_ass_colour(ink)},{_ass_colour(ink)},"
        f"{_ass_colour(box_rgb)},{_ass_colour(box_rgb)},1,0,0,0,100,100,0,0,3,{pad},0,8,40,40,"
        f"{int(height * CALLOUT_TOP) - size // 2},1"
    )
    ass = "\n".join([
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {width}", f"PlayResY: {height}", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
        "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        style, "",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        f"Dialogue: 0,0:00:00.00,0:00:05.00,Card,,0,0,0,,{text}", "",
    ])
    with tempfile.TemporaryDirectory() as tmp:
        sub, png = Path(tmp) / "card.ass", Path(tmp) / "card.png"
        sub.write_text(ass, encoding="utf-8")
        escaped = str(sub).replace("\\", "/").replace(":", r"\:")
        proc = subprocess.run(
            [ffmpeg_bin(), "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black@0.0:s={width}x{height},format=rgba", "-vf", f"ass='{escaped}':alpha=1", "-frames:v", "1", str(png)],
            capture_output=True, text=True,
        )
        rgba = cv2.imread(str(png), cv2.IMREAD_UNCHANGED) if proc.returncode == 0 else None
    if rgba is None or rgba.ndim != 3 or rgba.shape[2] != 4 or not rgba[:, :, 3].any():
        raise RuntimeError(f"callout render failed: {proc.stderr.strip()[:200]}")
    ys, xs = np.nonzero(rgba[:, :, 3])
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    box = rgba[y0:y1, x0:x1]  # blend only the card's box, not the whole frame
    top, bottom = int(height * HUD_BAND[0]), int(height * HUD_BAND[1])
    shift = max(top - y0, 0) - max(y1 - bottom, 0) if (y1 - y0) <= bottom - top else top - y0
    y0, y1 = y0 + shift, y1 + shift  # keep the card inside the HUD band whatever the font size
    return box[:, :, :3].astype(np.float32), box[:, :, 3:4].astype(np.float32) / 255.0, (x0, y0, x1, y1)


def cinema_clip(stills: list[Path], dest: Path, seconds: float, width: int, height: int, fps: int, quality: str, *, cut_at: float | None = None, look: str = "natural", callout: str = "", zoom: float = 0.06, fx: str | None = None, tone_hint: str | None = None) -> None:
    import cv2
    import numpy as np

    frames0 = []
    for still in stills[:2]:
        image = cv2.imread(str(still), cv2.IMREAD_COLOR)
        if image is None:
            raise RuntimeError(f"unreadable still: {still}")
        frames0.append(film_pass(apply_look(crisp_grade(cover_crop(image, width, height)), look)))
    cv2.imwrite(str(dest.with_name(dest.stem + ".fit.jpg")), frames0[0])
    shots = shot_times(seconds, cut_at, len(frames0))
    fx = fx or str((LOOKS.get(look) or LOOKS["natural"])["fx"])  # a fail beat forces the micro-shake
    overlay = callout_layer(callout, width, height, callout_tone(callout, tone_hint)) if callout else None
    total = max(int(round(seconds * fps)), fps)
    crf = "18" if quality == "final" else "23"
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0", "-an", *(["-vf", f"noise=alls={GRAIN}:allf=t"] if GRAIN else []), "-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-pix_fmt", "yuv420p", str(dest)]

    def frames():
        for i in range(total):
            t = i / fps
            k = 1 if len(shots) > 1 and t >= shots[1][0] else 0
            start, length = shots[k]
            scale, dx, dy = camera(t - start, length, fx, zoom, width, k + 1)
            matrix = cv2.getRotationMatrix2D((width / 2, height / 2), 0, scale)
            matrix[0, 2] += dx
            matrix[1, 2] += dy
            frame = cv2.warpAffine(frames0[k], matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            if overlay is not None:
                rgb, alpha, (x0, y0, x1, y1) = overlay
                a = alpha * min(1.0, t / CALLOUT_FADE_S)
                region = frame[y0:y1, x0:x1].astype(np.float32)
                frame[y0:y1, x0:x1] = (region * (1 - a) + rgb * a).astype(np.uint8)
            yield frame.tobytes()

    fast = hw_args(cmd)
    for attempt in ([fast, cmd] if fast != cmd else [cmd]):  # GPU encode first, the same call on the CPU if it refuses
        try:
            _pipe_encode(attempt, frames())
            return
        except (RuntimeError, OSError):
            if attempt is cmd:
                raise


def _pipe_encode(cmd: list[str], chunks: Any) -> None:
    """Stream raw frames into one ffmpeg encode; raises RuntimeError with ffmpeg's message on failure."""
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for chunk in chunks:
            proc.stdin.write(chunk)
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        if proc.wait(timeout=180) != 0:
            raise RuntimeError(err.strip() or "cinema clip failed")
    finally:
        if proc.poll() is None:
            proc.kill()
