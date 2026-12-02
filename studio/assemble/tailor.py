from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from studio.assemble.ass import font_file
from studio.ffmpeg import run
from studio.visuals.motion import contrast_ratio

YOUTUBE_LUFS = -14
INSTAGRAM_LUFS = -16
_PLATE = "#0F0F14"
_INK = "#FFFFFF"
_EXTRA = ["#kidsstory", "#storytime", "#childrensstory", "#courage", "#firstflight", "#bedtimestory"]


def distribution(script: dict[str, Any], brand: dict[str, Any]) -> dict[str, Any]:
    lines = [str(beat.get("line") or "") for beat in (script.get("beats") or []) if beat.get("line")]
    story = "\n".join(lines)
    tags = [str(tag) for tag in (script.get("hashtags") or [])]
    for tag in _EXTRA:
        if tag.lower() not in {item.lower() for item in tags} and len(tags) < 8:
            tags.append(tag)
    title = str(script.get("topic") or script.get("cover_text") or "Untitled")
    label = str(script.get("cover_text") or title)
    disclosure = str(script.get("disclosure") or brand.get("disclosure") or "AI-generated")
    opener = lines[0] if lines else title
    closer = lines[-1] if lines else ""
    pinned = f"{closer} {disclosure}".strip()
    return {
        "title": title,
        "description": story,
        "hashtags": tags,
        "thumbnail": "thumbnail.jpg",
        "thumbnail_label": label,
        "thumbnail_contrast": round(contrast_ratio(_INK, _PLATE), 2),
        "disclosure": disclosure,
        "posted": False,
        "platforms": {
            "youtube": {
                "file": "final-youtube.mp4",
                "lufs": YOUTUBE_LUFS,
                "privacy": "unlisted",
                "posted": False,
                "title": title,
                "description": f"{story}\n\n{disclosure}\n\nPlaylist: Original stories.\nEnd screen: add a subscribe card in YouTube Studio after the unlisted upload. No links are attached.",
                "tags": [tag.lstrip("#") for tag in tags],
                "playlist": "Original stories",
                "links": [],
                "pinned_comment": pinned,
                "checklist": [
                    "Upload final-youtube.mp4 as unlisted",
                    "Set the thumbnail with the dark title plate",
                    "Paste the description and leave links empty",
                    "Add it to the Original stories playlist",
                    "Add a subscribe end screen in Studio",
                    "Pin the comment, then watch the unlisted playback",
                ],
            },
            "instagram": {
                "file": "final-instagram.mp4",
                "lufs": INSTAGRAM_LUFS,
                "privacy": "unlisted",
                "posted": False,
                "cover": "thumbnail.jpg",
                "ai_label": True,
                "caption": f"{opener}\n{closer}\n{disclosure}\n{' '.join(tags)}".strip(),
                "first_comment": pinned,
                "checklist": [
                    "Use final-instagram.mp4 and the reel cover thumbnail",
                    "Paste the short caption and turn on the AI-generated label",
                    "Post to a private test only if the account allows it",
                    "Publish the first comment after the reel is up",
                    "Play it on a phone before any public share",
                ],
            },
            "linkedin": {
                "file": "final-wide.mp4",
                "privacy": "private",
                "posted": False,
                "caption": f"{title}\n\nAn original children's story about a first flight and the courage to try.\n\n{story}\n\n{disclosure}",
                "first_comment": pinned,
                "checklist": [
                    "Upload final-wide.mp4 as a private or draft post",
                    "Use the educational caption, not a career-advice rewrite",
                    "Keep the AI-generated line",
                    "Add the first comment after the private preview",
                    "Leave it private until playback looks right",
                ],
            },
        },
    }


def hold_unlisted(folder: Path, reason: str) -> None:
    payload = {
        "status": "held",
        "privacy": "unlisted",
        "posted": False,
        "media_id": None,
        "permalink": None,
        "reason": reason,
    }
    (folder / "publish.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_platforms(final: Path, folder: Path, brand: dict[str, Any], root: Path, script: dict[str, Any], width: int, height: int) -> dict[str, Any]:
    pack = distribution(script, brand)
    work = folder / "assemble" / "tailor"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    _name, font = font_file(root, brand)
    font_esc = _esc(font) if font else ""
    mark = work / "mark.txt"
    mark.write_text(pack["disclosure"], encoding="utf-8")
    intro = work / "intro.mp4"
    outro = work / "outro.mp4"
    _card(intro, width, height, 1.0, pack["title"], font_esc, 523)
    _card(outro, width, height, 1.2, pack["disclosure"], font_esc, 392)
    youtube = folder / "final-youtube.mp4"
    size = max(18, int(36 * height / 1920))
    margin = max(24, int(60 * width / 1080))
    top = max(24, int(160 * height / 1920))
    mark_esc = _esc(mark)
    draw = f"drawtext=fontfile='{font_esc}':textfile='{mark_esc}':fontsize={size}:fontcolor=white@0.92:borderw=3:bordercolor=black@0.7:x={margin}:y={top}"
    graph = f"[1:v]{draw}[story];[0:v][0:a][story][1:a][2:v][2:a]concat=n=3:v=1:a=1[v][a];[a]loudnorm=I={YOUTUBE_LUFS}:TP=-1.5:LRA=11[aout]"
    run([
        "-i", str(intro), "-i", str(final), "-i", str(outro),
        "-filter_complex", graph, "-map", "[v]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart",
        str(youtube),
    ])
    instagram = folder / "final-instagram.mp4"
    run([
        "-i", str(youtube), "-af", f"loudnorm=I={INSTAGRAM_LUFS}:TP=-1.5:LRA=11",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart",
        str(instagram),
    ])
    render_thumbnail(folder, brand, root, str(pack["thumbnail_label"]), width, height)
    credits = folder / "clips" / "credits.json"
    if credits.is_file():
        rows = json.loads(credits.read_text(encoding="utf-8"))
        pack["credits"] = [f"{row.get('id')}:{row.get('license')}" for row in rows if isinstance(row, dict)]
    (folder / "distribution.json").write_text(json.dumps(pack, indent=2), encoding="utf-8")
    return pack


def render_thumbnail(folder: Path, brand: dict[str, Any], root: Path, title: str, width: int, height: int) -> None:
    from PIL import Image, ImageDraw, ImageFont

    source = folder / "assemble" / "tailor" / "thumb-src.png"
    source.parent.mkdir(parents=True, exist_ok=True)
    clip = folder / "clips" / "00.mp4"
    if clip.is_file():
        run(["-ss", "0.5", "-i", str(clip), "-frames:v", "1", str(source)])
        image = Image.open(source).convert("RGB")
    else:
        image = Image.open(folder / "cover.jpg").convert("RGB")
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    _name, font_path = font_file(root, brand)
    size = max(48, int(96 * height / 1920))
    font = ImageFont.truetype(str(font_path), size) if font_path else ImageFont.load_default()
    canvas = image.convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    bbox = draw.textbbox((0, 0), title, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (width - tw) // 2
    y = (height - th) // 2
    pad = max(16, int(28 * width / 1080))
    plate = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(plate).rounded_rectangle([x - pad, y - pad, x + tw + pad, y + th + pad], radius=28, fill=(15, 15, 20, 220))
    canvas = Image.alpha_composite(canvas, plate)
    ImageDraw.Draw(canvas).text((x, y), title, font=font, fill=_INK)
    canvas.convert("RGB").save(folder / "thumbnail.jpg", quality=92)


def _card(dest: Path, width: int, height: int, seconds: float, text: str, font_esc: str, freq: int) -> None:
    label = dest.with_suffix(".txt")
    label.write_text(text, encoding="utf-8")
    draw = f"drawtext=fontfile='{font_esc}':textfile='{_esc(label)}':fontsize={max(24, int(72 * height / 1920))}:fontcolor=0xFFD400:borderw=4:bordercolor=0x0F0F14:x=(w-text_w)/2:y=(h-text_h)/2"
    run([
        "-f", "lavfi", "-i", f"color=c=0x0F0F14:s={width}x{height}:d={seconds}:r=30",
        "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000:duration={seconds}",
        "-filter_complex", "[1:a]aformat=channel_layouts=stereo,volume=-18dB[a]",
        "-vf", draw, "-map", "0:v", "-map", "[a]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "18",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest",
        str(dest),
    ])


def _esc(path: Path) -> str:
    return str(path).replace("\\", "/").replace(":", r"\:")
