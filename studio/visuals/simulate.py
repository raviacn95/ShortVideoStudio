from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np

from studio.ffmpeg import ffmpeg_bin


def _cv2():
    import cv2

    return cv2

# Each beat is its own parametric shot. Camera points are Bézier controls in pixels.
SHOTS = (
    {"kite": True, "wind": False, "room": True, "birds": 0, "p0": (0, 40), "p1": (12, -10), "p2": (-8, -70), "climb": 80},
    {"kite": True, "wind": False, "room": False, "birds": 0, "p0": (0, 20), "p1": (30, -40), "p2": (-20, -110), "climb": 140},
    {"kite": True, "wind": False, "room": False, "birds": 0, "p0": (-40, 30), "p1": (0, 0), "p2": (50, -40), "climb": 60},
    {"kite": True, "wind": False, "room": False, "birds": 0, "p0": (10, 50), "p1": (-20, 10), "p2": (0, -90), "climb": 100},
    {"kite": True, "wind": True, "room": False, "birds": 0, "p0": (0, 80), "p1": (20, -20), "p2": (-10, -180), "climb": 220},
    {"kite": False, "wind": True, "room": False, "birds": 5, "p0": (-70, 10), "p1": (0, -20), "p2": (90, -30), "climb": 20},
    {"kite": True, "wind": False, "room": False, "birds": 2, "p0": (20, 10), "p1": (-10, -30), "p2": (0, -80), "climb": 90},
    {"kite": True, "wind": False, "room": False, "birds": 1, "p0": (-20, 0), "p1": (16, -40), "p2": (8, -100), "climb": 120},
)


def bezier(t: float, p0: float, p1: float, p2: float) -> float:
    u = 1.0 - t
    return u * u * p0 + 2.0 * u * t * p1 + t * t * p2


def sway(t: float, amp: float, omega: float) -> float:
    return amp * math.sin(omega * t)


def layer_shift(cam: float, depth: str) -> float:
    return cam * {"back": 0.28, "mid": 0.72, "fore": 1.15}[depth]


def finish_filter() -> str:
    return "noise=alls=8:allf=t,vignette=PI/4,eq=contrast=1.08:saturation=1.14:gamma=0.97,tblend=all_mode=average,format=yuv420p"


def render_still(still: Path, dest: Path, seconds: float, scene: int, width: int = 1080, height: int = 1920, fps: int = 30) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shot = SHOTS[scene] if 0 <= scene < len(SHOTS) else SHOTS[0]
    frames = max(int(round(max(seconds, 1.2) * fps)), fps)
    back, mid, fore = _depth_layers(still, width, height)
    mid_a = _band(height, width, 0.22, 0.78)
    fore_a = _band(height, width, 0.58, 1.0)
    kite = _kite_sprite()
    rng = np.random.default_rng(2000 + scene)
    dust = np.stack([rng.uniform(0, width, 48), rng.uniform(0, height, 48)], axis=1)
    proc = _encoder(dest, width, height, fps)
    assert proc.stdin is not None
    try:
        for i in range(frames):
            t = i / max(frames - 1, 1)
            sec = i / fps
            cam_x = bezier(t, shot["p0"][0], shot["p1"][0], shot["p2"][0])
            cam_y = bezier(t, shot["p0"][1], shot["p1"][1], shot["p2"][1])
            picture = _shift(back, layer_shift(cam_x, "back"), layer_shift(cam_y, "back"))
            moved = _shift(mid, layer_shift(cam_x, "mid"), layer_shift(cam_y, "mid"))
            picture = picture * (1 - mid_a) + moved * mid_a
            front = _shift(fore, layer_shift(cam_x, "fore"), layer_shift(cam_y, "fore"))
            picture = picture * (1 - fore_a) + front * fore_a
            if shot["kite"]:
                kx = width * 0.5 + sway(sec, 64, 2.4) + cam_x
                ky = height * 0.62 - t * float(shot["climb"]) + sway(sec, 22, 3.1)
                picture = _paste(picture, _spin(kite, sway(sec, 12, 2.2)), kx, ky)
            dust[:, 0] = (dust[:, 0] + rng.normal(6, 2, dust.shape[0])) % width
            dust[:, 1] = (dust[:, 1] + rng.normal(-4, 2, dust.shape[0])) % height
            _specks(picture, dust)
            proc.stdin.write(np.clip(picture, 0, 255).astype(np.uint8).tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        if proc.wait(timeout=180) != 0:
            raise RuntimeError(err.strip() or "parallax render failed")
    finally:
        if proc.poll() is None:
            proc.kill()


def _encoder(dest: Path, width: int, height: int, fps: int) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0", "-an", "-vf", finish_filter(), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(dest)],
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _depth_layers(still: Path, width: int, height: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    cv2 = _cv2()
    image = cv2.imread(str(still), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"unreadable still {still}")
    scale = max(width / image.shape[1], height / image.shape[0])
    sized = cv2.resize(image, (max(width, int(image.shape[1] * scale)), max(height, int(image.shape[0] * scale))))
    y0 = max(0, (sized.shape[0] - height) // 2)
    x0 = max(0, (sized.shape[1] - width) // 2)
    plate = sized[y0:y0 + height, x0:x0 + width].astype(np.float32)
    back = cv2.GaussianBlur(plate, (0, 0), 16)
    return back, plate, plate.copy()


def _band(height: int, width: int, start: float, end: float) -> np.ndarray:
    mask = np.zeros((height, width, 1), np.float32)
    y0, y1 = int(height * start), int(height * end)
    if y1 <= y0:
        return mask
    mask[y0:y1, :, 0] = np.linspace(0.15, 1.0, y1 - y0, dtype=np.float32)[:, None]
    return mask


def _backdrop(w: int, h: int, room: bool, scene: int) -> np.ndarray:
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    img = np.zeros((h, w, 3), np.float32)
    if room:
        img[:] = (48, 42, 62)
        img[int(h * 0.14):int(h * 0.46), int(w * 0.22):int(w * 0.78)] = (220, 170, 110)
        img[int(h * 0.74):] = (32, 36, 52)
        return img
    top = (200, 140, 80) if scene < 5 else (210, 150, 90)
    bottom = (90, 70, 40) if scene not in {2, 3} else (40, 90, 30)
    img = np.array(top, np.float32) * (1 - yy) + np.array(bottom, np.float32) * yy
    return np.broadcast_to(img, (h, w, 3)).copy()


def _midground(w: int, h: int, scene: int) -> np.ndarray:
    cv2 = _cv2()
    layer = np.zeros((h, w, 3), np.float32)
    if scene in {2, 3, 7}:
        layer[int(h * 0.62):] = (30, 80, 24)
    if scene == 3:
        for x in (180, 420, 760, 900):
            pts = np.array([[x, int(h * 0.78)], [x + 70, int(h * 0.42)], [x + 140, int(h * 0.78)]], np.int32)
            cv2.fillConvexPoly(layer, pts, (20, 70, 28))
    return layer


def _kite_sprite() -> np.ndarray:
    cv2 = _cv2()
    w, h = 180, 240
    img = np.zeros((h, w, 4), np.uint8)
    cx, cy = w // 2, 90
    pts = np.array([[cx, 16], [cx + 70, cy], [cx, cy + 80], [cx - 70, cy]], np.int32)
    cv2.fillConvexPoly(img, pts, (49, 42, 214, 235))
    cv2.line(img, (cx, 16), (cx, cy + 80), (240, 240, 255, 255), 2, cv2.LINE_AA)
    cv2.line(img, (cx - 70, cy), (cx + 70, cy), (240, 240, 255, 255), 2, cv2.LINE_AA)
    for i in range(6):
        cv2.circle(img, (cx + (i % 2) * 8 - 4, cy + 88 + i * 16), 5, (60, 60, 230, 230), -1, cv2.LINE_AA)
    return img


def _bird_sprite() -> np.ndarray:
    cv2 = _cv2()
    img = np.zeros((36, 64, 4), np.uint8)
    cv2.line(img, (4, 20), (32, 8), (40, 40, 40, 230), 3, cv2.LINE_AA)
    cv2.line(img, (32, 8), (60, 22), (40, 40, 40, 230), 3, cv2.LINE_AA)
    return img


def _spin(sprite: np.ndarray, degrees: float) -> np.ndarray:
    cv2 = _cv2()
    h, w = sprite.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), degrees, 1)
    return cv2.warpAffine(sprite, matrix, (w, h))


def _shift(img: np.ndarray, dx: float, dy: float) -> np.ndarray:
    cv2 = _cv2()
    matrix = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, matrix, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REFLECT)


def _paste(dst: np.ndarray, sprite: np.ndarray, x: float, y: float) -> np.ndarray:
    h, w = sprite.shape[:2]
    x0, y0 = int(x - w / 2), int(y - h / 2)
    x1, y1 = x0 + w, y0 + h
    sx0 = max(0, -x0)
    sy0 = max(0, -y0)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(dst.shape[1], x1), min(dst.shape[0], y1)
    if x1 <= x0 or y1 <= y0:
        return dst
    src = sprite[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    alpha = src[..., 3:4].astype(np.float32) / 255.0
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - alpha) + src[..., :3].astype(np.float32) * alpha
    return dst


def _flock(picture: np.ndarray, bird: np.ndarray, count: int, sec: float, cam_x: float) -> np.ndarray:
    h, w = picture.shape[:2]
    for n in range(count):
        x = (w * (0.15 + 0.14 * n) + sec * (40 + 10 * n) + cam_x) % (w + 80) - 40
        y = h * (0.22 + 0.06 * n) + sway(sec + n, 18, 1.7)
        picture = _paste(picture, bird, x, y)
    return picture


def _specks(picture: np.ndarray, dust: np.ndarray) -> None:
    xs = dust[:, 0].astype(np.int32)
    ys = dust[:, 1].astype(np.int32)
    picture[ys, xs] = (230, 230, 240)


def _wind_kernel() -> np.ndarray:
    kernel = np.zeros((1, 9), np.float32)
    kernel[0] = np.exp(-((np.arange(9) - 4) ** 2) / 8)
    kernel /= kernel.sum()
    return kernel
