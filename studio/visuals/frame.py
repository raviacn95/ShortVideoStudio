from __future__ import annotations

import subprocess
from pathlib import Path

from studio.ffmpeg import ffmpeg_bin, run


def encode(quality: str) -> list[str]:
    if quality == "final":
        return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-maxrate", "16M", "-bufsize", "32M", "-pix_fmt", "yuv420p"]  # intermediate clip: re-encoded by assemble
    return ["-c:v", "libx264", "-preset", "fast", "-crf", "23", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p"]


def contain_filter(width: int, height: int, fps: int) -> str:
    return _pad(width, height) + f",fps={fps},format=yuv420p"


def _pad(width: int, height: int) -> str:
    return (
        f"[0:v]format=yuv444p,scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=20:1,eq=brightness=0.06:saturation=1.35[bg];"
        f"[0:v]format=yuv444p,scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2"
    )


def cartoon_screen(src: Path, dest: Path, width: int, height: int) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    drawn = dest.with_name(dest.stem + ".ink.jpg")
    if not _opencv_cartoon(src, drawn):
        run(["-i", str(src), "-filter_complex", _cartoon(), "-frames:v", "1", str(drawn)])
    contain_still(drawn, dest, width, height)
    drawn.unlink(missing_ok=True)


def _opencv_cartoon(src: Path, dest: Path) -> bool:
    try:
        import cv2
    except ImportError:
        return False
    img = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if img is None:
        return False
    height, width = img.shape[:2]
    scale = 720 / max(height, width)
    if scale < 1:
        img = cv2.resize(img, (max(2, int(width * scale)), max(2, int(height * scale))), interpolation=cv2.INTER_AREA)
    smooth = cv2.edgePreservingFilter(img, flags=1, sigma_s=50, sigma_r=0.25)
    ink = cv2.stylization(smooth, sigma_s=40, sigma_r=0.15)
    base = cv2.addWeighted(smooth, 0.72, ink, 0.28, 0)
    hsv = cv2.cvtColor(base, cv2.COLOR_BGR2HSV).astype("float32")
    hsv[:, :, 1] = (hsv[:, :, 1] * 1.55).clip(0, 255)
    hsv[:, :, 2] = (hsv[:, :, 2] * 1.22 + 28).clip(0, 255)
    painted = cv2.cvtColor(hsv.astype("uint8"), cv2.COLOR_HSV2BGR)
    dest.parent.mkdir(parents=True, exist_ok=True)
    return bool(cv2.imwrite(str(dest), painted))


PUNCH_MIN_S = 2.2   # beats at least this long get a mid-beat punch-in, so the picture changes every ~1.1-1.6 s
PUNCH_SCALE = 1.14  # how far the punch-in jumps (a jump cut, not a slow zoom)


def cover_crop(image, width: int, height: int):
    """Scale to fill the whole 9:16 frame and centre-crop: no painted bands, no blur bars."""
    import cv2

    src_h, src_w = image.shape[:2]
    scale = max(width / src_w, height / src_h)
    size = (max(width, round(src_w * scale)), max(height, round(src_h * scale)))
    resized = cv2.resize(image, size, interpolation=cv2.INTER_CUBIC if scale > 1 else cv2.INTER_AREA)
    x0, y0 = (size[0] - width) // 2, (size[1] - height) // 2
    return resized[y0:y0 + height, x0:x0 + width]


def crisp_grade(image):
    """Documentary grade: local contrast and a light sharpen, colours left true."""
    import cv2

    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    lab[:, :, 0] = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8)).apply(lab[:, :, 0])
    graded = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    soft = cv2.GaussianBlur(graded, (0, 0), 1.2)
    return cv2.addWeighted(graded, 1.35, soft, -0.35, 0)


def crisp_frame_scale(t: float, seconds: float, zoom: float) -> float:
    """Slow push-in, plus one jump-cut punch-in halfway through longer beats."""
    u = min(max(t / max(seconds, 0.01), 0.0), 1.0)
    scale = 1 + zoom * u
    if seconds >= PUNCH_MIN_S and t >= seconds / 2:
        scale *= PUNCH_SCALE
    return scale


def crisp_clip(still: Path, dest: Path, seconds: float, width: int, height: int, fps: int, quality: str, motion: dict | None = None) -> None:
    """Full-frame, sharp, true-colour clip for explainers: push-in plus a mid-beat punch-in."""
    import cv2

    image = cv2.imread(str(still), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"unreadable still: {still}")
    frame0 = crisp_grade(cover_crop(image, width, height))
    cv2.imwrite(str(dest.with_name(dest.stem + ".fit.jpg")), frame0)
    preset = motion or {}
    zoom = float(preset.get("zoom", 0.06))
    pan = float(preset.get("pan", 0))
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
            scale = crisp_frame_scale(t, seconds, zoom)
            shift = pan * min(t / max(seconds, 0.01), 1.0)
            matrix = cv2.getRotationMatrix2D((width / 2 + shift, height / 2), 0, scale)
            frame = cv2.warpAffine(frame0, matrix, (width, height), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        if proc.wait(timeout=180) != 0:
            raise RuntimeError(err.strip() or "crisp clip failed")
    finally:
        if proc.poll() is None:
            proc.kill()


def story_plate(src: Path, dest: Path, width: int, height: int) -> None:
    """Grade the photo and fill 9:16 with a feathered sky or ground, not a blur bar."""
    import cv2

    image = cv2.imread(str(src), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"unreadable still: {src}")
    plate = _compose(_grade(image), width, height, seed=src.stat().st_size)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(dest), plate):
        raise RuntimeError(f"could not write plate: {dest}")


def _grade(image):
    import cv2
    import numpy as np

    height, width = image.shape[:2]
    scale = 1400 / max(height, width)
    if scale < 1:
        image = cv2.resize(image, (max(2, int(width * scale)), max(2, int(height * scale))), interpolation=cv2.INTER_AREA)
    smooth = cv2.edgePreservingFilter(image, flags=1, sigma_s=60, sigma_r=0.35)
    base = cv2.addWeighted(smooth, 0.62, image, 0.38, 0).astype(np.float32)
    hsv = cv2.cvtColor(base.astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.22, 0, 255)
    hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 1.06 + 14, 0, 255)
    painted = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    painted[:, :, 2] = np.clip(painted[:, :, 2] * 1.03 + 4, 0, 255)
    return painted.astype(np.uint8)


def _compose(image, width: int, height: int, seed: int):
    import cv2
    import numpy as np

    src_h, src_w = image.shape[:2]
    fitted = cv2.resize(image, (width, max(2, int(src_h * width / src_w))), interpolation=cv2.INTER_AREA)
    if fitted.shape[0] >= height:
        y0 = max(0, (fitted.shape[0] - height) // 2)
        return fitted[y0:y0 + height, :width]
    canvas = np.zeros((height, width, 3), dtype=np.float32)
    top = (height - fitted.shape[0]) // 2
    _extend(canvas, fitted, top, seed)
    yy, xx = np.mgrid[0:height, 0:width]
    glow = np.exp(-((xx - width * 0.72) ** 2 + (yy - height * 0.08) ** 2) / (2 * (width * 0.42) ** 2))
    canvas += glow.astype(np.float32)[..., None] * np.array([12, 28, 48], dtype=np.float32)
    return np.clip(canvas, 0, 255).astype(np.uint8)


def _extend(canvas, fitted, top: int, seed: int) -> None:
    import cv2

    height = canvas.shape[0]
    photo = fitted.astype("float32")
    photo_h = photo.shape[0]
    bottom = top + photo_h
    if top > 0:
        canvas[:top] = _band(photo[: max(24, photo_h // 6)], top, canvas.shape[1], seed, sky=True)
    if bottom < height:
        canvas[bottom:] = _band(photo[-max(24, photo_h // 6):], height - bottom, canvas.shape[1], seed + 1, sky=False)
    canvas[top:bottom] = photo
    if top > 0:
        _soften_seam(canvas, top)
    if bottom < height:
        _soften_seam(canvas, bottom)


def _soften_seam(canvas, y: int) -> None:
    import cv2
    import numpy as np

    radius = 90
    y0 = max(0, y - radius)
    y1 = min(canvas.shape[0], y + radius)
    patch = canvas[y0:y1]
    soft = cv2.GaussianBlur(patch, (0, 0), 22)
    dist = np.abs(np.arange(y0, y1) - y).astype("float32")
    weight = np.clip(1 - dist / radius, 0, 1)[:, None, None]
    canvas[y0:y1] = patch * (1 - weight) + soft * weight


def _band(strip, band_h: int, width: int, seed: int, sky: bool):
    import cv2
    import numpy as np

    color = np.median(strip.reshape(-1, 3), axis=0).astype(np.float32)
    stretched = cv2.flip(cv2.resize(strip, (width, max(band_h, 2)), interpolation=cv2.INTER_LINEAR), 0)
    stretched = cv2.GaussianBlur(stretched, (0, 0), max(36, band_h / 5)).astype(np.float32)
    far = np.clip(color * (1.12 if sky else 0.9) + (16 if sky else 0), 0, 255)
    steps = np.linspace(0, 1, stretched.shape[0], dtype=np.float32)[:, None, None]
    wash = far * (1 - steps) + color * steps if sky else color * (1 - steps) + far * steps
    band = np.clip(stretched * 0.28 + wash * 0.72, 0, 255)
    blue = float(color[0]) > float(color[2]) + 15 and float(color[0]) > 80
    if sky and blue:
        band = _clouds(band, width, seed)
    return band[:band_h]


def _clouds(band, width: int, seed: int):
    import cv2
    import numpy as np

    band_h = band.shape[0]
    rng = np.random.default_rng(seed)
    cover = np.zeros((band_h, width), dtype=np.float32)
    yy, xx = np.ogrid[:band_h, :width]
    for _ in range(6):
        cx = int(rng.integers(0, width))
        cy = int(rng.integers(0, max(band_h, 1)))
        rx = int(rng.integers(max(width // 7, 8), max(width // 3, 9)))
        ry = int(rng.integers(max(band_h // 10, 6), max(band_h // 3, 7)))
        blob = np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2))
        cover = np.maximum(cover, blob * float(rng.uniform(0.35, 0.7)))
    cover = cv2.GaussianBlur(cover, (0, 0), 16)
    white = np.array([250, 252, 255], dtype=np.float32)
    return band * (1 - cover[..., None] * 0.8) + white * (cover[..., None] * 0.8)


def living_clip(still: Path, dest: Path, seconds: float, width: int, height: int, fps: int, quality: str, motion: dict | None = None) -> None:
    """Eased zoom with a slower sky, a nearer foreground, drifting clouds, and a soft sky glow."""
    import cv2
    import numpy as np

    plate = dest.with_name(dest.stem + ".plate.jpg")
    story_plate(still, plate, width, height)
    image = cv2.imread(str(plate), cv2.IMREAD_COLOR)
    if image is None:
        cartoon_clip(still, dest, seconds, fps, quality)
        return
    image = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(dest.with_name(dest.stem + ".fit.jpg")), image)
    pad = 64
    big = cv2.copyMakeBorder(image, pad, pad, pad, pad, cv2.BORDER_REFLECT_101)
    frames = max(int(round(seconds * fps)), fps)
    span = max(frames - 1, 1)
    sky_mask = np.zeros((height, 1, 1), dtype=np.float32)
    sky_band = int(height * 0.28)
    sky_mask[:sky_band, 0, 0] = np.linspace(0.4, 0, sky_band)
    ground_mask = np.zeros((height, 1, 1), dtype=np.float32)
    ground_band = int(height * 0.14)
    ground_mask[-ground_band:, 0, 0] = np.linspace(0, 0.28, ground_band)
    glow = np.zeros((height, width), dtype=np.float32)
    glow_h = int(height * 0.42)
    glow[:glow_h] = np.linspace(1, 0, glow_h, dtype=np.float32)[:, None]
    top = image[:60].mean(axis=(0, 1))
    skyward = top[0] > top[2] + 12 and top[0] > 90
    clouds = _cloud_layer(height, width, still.stat().st_size) if skyward and str((motion or {}).get("name")) not in {"birds", "trees", "room", "grass"} else None
    sun = np.array([8, 18, 36], dtype=np.float32)
    white = np.array([250, 252, 255], dtype=np.float32)
    dest.parent.mkdir(parents=True, exist_ok=True)
    preset = motion or {}
    zoom = float(preset.get("zoom", 0.05))
    sway = float(preset.get("sway", 4))
    sky_shift = float(preset.get("sky_shift", 18))
    ground_shift = float(preset.get("ground_shift", 10))
    pan = float(preset.get("pan", 0))
    tilt = float(preset.get("tilt", 0))
    glow_amt = float(preset.get("glow", 1))
    wash = float(preset.get("wash", 0))
    crf = "18" if quality == "final" else "23"
    proc = subprocess.Popen(
        [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-pix_fmt", "yuv420p", str(dest)],
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None
    try:
        for i in range(frames):
            t = i / fps
            u = i / span
            ease = u * u * (3 - 2 * u)
            hit = preset.get("hit_s")
            arrive = _land(t, float(hit)) if hit is not None else ease
            drift_x = int(np.sin(t * 0.4) * sway + pan * arrive)
            drift_y = int(np.sin(t * 0.28) * sway * 0.75 + tilt * arrive)
            frame = _layer(big, width, height, pad, max(0.9, 1 + zoom * arrive), drift_x, drift_y)
            sky = _layer(big, width, height, pad, max(0.92, 1 + zoom * 0.4 * arrive), int(np.sin(t * 0.16) * sky_shift + pan * arrive), int(np.sin(t * 0.11) * sky_shift * 0.4 + tilt * arrive))
            ground = _layer(big, width, height, pad, max(0.9, 1 + zoom * 1.3 * arrive), int(np.sin(t * 0.16) * -ground_shift), int(np.sin(t * 0.2) * ground_shift * 0.5))
            picture = frame * (1 - sky_mask) + sky * sky_mask
            picture = picture * (1 - ground_mask) + ground * ground_mask
            if clouds is not None:
                cover = np.roll(clouds, int((t if hit is None else max(0.0, t - float(hit))) * 22) % width, axis=1)[..., None]
                picture = picture * (1 - cover) + white * cover
            kick = 0.0 if hit is None else pow(2.718, -((t - float(hit)) ** 2) / 0.05) * 16
            pulse = _pulse(t, None if hit is None else float(hit))
            picture *= 1.08 + 0.14 * pulse
            picture += glow[..., None] * sun * glow_amt * (0.75 + 0.25 * np.sin(t * 0.45))
            picture += kick + pulse * np.array([4, 16, 28], dtype=np.float32)
            _accent(picture, arrive, width, height)
            if wash and hit is not None:
                white_mix = wash * max(0.0, (t - float(hit)) / 1.4)
                picture = picture * (1 - min(white_mix, 1)) + 255 * min(white_mix, 1)
            elif wash:
                white_mix = wash * max(0.0, (ease - 0.55) / 0.45)
                picture = picture * (1 - white_mix) + 255 * white_mix
            proc.stdin.write(np.clip(picture, 0, 255).astype(np.uint8).tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        if proc.wait(timeout=180) != 0:
            raise RuntimeError(err.strip() or "living clip failed")
    finally:
        if proc.poll() is None:
            proc.kill()
        plate.unlink(missing_ok=True)


def _pulse(t: float, hit: float | None) -> float:
    if hit is None:
        return 0.0
    return pow(2.718, -((t - hit) ** 2) / 0.08)


def _accent(picture, arrive: float, width: int, height: int) -> None:
    import numpy as np

    if arrive <= 0.02:
        return
    y0 = max(0, int(height * 0.16))
    x0 = max(0, int(width * 0.06))
    bar = max(1, int(arrive * width * 0.22))
    gold = np.array([0, 212, 255], dtype=np.float32)
    picture[y0:y0 + 10, x0:x0 + bar] = picture[y0:y0 + 10, x0:x0 + bar] * 0.2 + gold * 0.8


def _land(t: float, hit: float, span: float = 1.1) -> float:
    if hit <= 0:
        return 1.0
    start = max(0.0, hit - span)
    if t <= start:
        return 0.0
    u = min(1.0, (t - start) / span)
    return u * u * u * (u * (u * 6 - 15) + 10)


def _layer(big, width: int, height: int, pad: int, zoom: float, shift_x: int, shift_y: int):
    import cv2

    crop_w = max(2, int(round(width / zoom)))
    crop_h = max(2, int(round(height / zoom)))
    x = int(np_clip(pad + (width - crop_w) / 2 + shift_x, 0, big.shape[1] - crop_w))
    y = int(np_clip(pad + (height - crop_h) / 2 + shift_y, 0, big.shape[0] - crop_h))
    return cv2.resize(big[y:y + crop_h, x:x + crop_w], (width, height), interpolation=cv2.INTER_LINEAR).astype("float32")


def np_clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _cloud_layer(height: int, width: int, seed: int):
    import cv2
    import numpy as np

    cover = np.zeros((height, width), dtype=np.float32)
    rng = np.random.default_rng(seed)
    limit = int(height * 0.36)
    yy, xx = np.ogrid[:height, :width]
    for _ in range(5):
        cx = int(rng.integers(0, width))
        cy = int(rng.integers(0, max(limit // 2, 1)))
        rx = int(rng.integers(width // 8, width // 4))
        ry = int(rng.integers(max(limit // 12, 8), max(limit // 5, 9)))
        blob = np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2))
        cover = np.maximum(cover, blob * float(rng.uniform(0.18, 0.4)))
    cover[limit:] = 0
    return cv2.GaussianBlur(cover, (0, 0), 18)


def cartoon_clip(still: Path, dest: Path, seconds: float, fps: int, quality: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    run([
        "-loop", "1", "-i", str(still),
        "-t", f"{seconds:.3f}",
        "-r", str(fps),
        "-vf", f"fps={fps},format=yuv420p",
        "-an",
        *encode(quality),
        str(dest),
    ])


def _cartoon() -> str:
    return (
        "[0:v]split[a][b];"
        "[a]bilateral=sigmaS=8:sigmaR=0.15,eq=saturation=1.55:contrast=1.15[flat];"
        "[b]edgedetect=low=0.08:high=0.18,format=gray,lut=y='if(gt(val,24),255,0)'[ea];"
        "color=c=black:s=16x16[c];"
        "[c][flat]scale2ref[black][flat2];"
        "[black][ea]alphamerge[line];"
        "[flat2][line]overlay,format=yuvj420p"
    )


def contain_still(src: Path, dest: Path, width: int, height: int) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    run([
        "-i", str(src),
        "-filter_complex", _pad(width, height) + ",format=yuv420p",
        "-frames:v", "1",
        str(dest),
    ])


def fit_clip(src: Path, dest: Path, seconds: float, width: int, height: int, fps: int, quality: str) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    run([
        "-i", str(src),
        "-t", f"{seconds:.3f}",
        "-filter_complex", contain_filter(width, height, fps),
        "-an",
        *encode(quality),
        str(dest),
    ])
