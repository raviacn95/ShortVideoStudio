from __future__ import annotations

from pathlib import Path
import re
from playwright.sync_api import sync_playwright

try:
    from .config import BeatSpec, PipelineConfig
except (ImportError, ValueError):
    from config import BeatSpec, PipelineConfig


def split_hindi_caption_lines(text: str, max_chars_per_line: int = 22) -> list[str]:
    """Splits Hindi Devanagari text cleanly at word boundaries without mid-word matra breaks."""
    words = re.findall(r"\S+", text.strip())
    if not words:
        return []

    lines: list[str] = []
    current: list[str] = []
    current_len = 0

    for w in words:
        w_len = len(w)
        sep = 1 if current else 0
        if current and (current_len + sep + w_len > max_chars_per_line):
            lines.append(" ".join(current))
            current = [w]
            current_len = w_len
        else:
            current.append(w)
            current_len += sep + w_len

    if current:
        lines.append(" ".join(current))

    return lines[:3]


def render_harfbuzz_caption_pngs(
    beats: list[BeatSpec],
    cfg: PipelineConfig,
) -> dict[str, Path]:
    """
    Renders transparent 1080x1920 PNG subtitle overlays using headless Chromium
    so HarfBuzz shapes Devanagari matras and conjuncts properly via Nirmala UI / Noto Sans Devanagari.
    Also stamps job_id and topic_hash in filenames to prevent stale cache reuse.
    """
    caption_paths: dict[str, Path] = {}
    items: list[tuple[str, Path, list[str]]] = []

    for i, beat in enumerate(beats):
        lines = split_hindi_caption_lines(beat.narration_hi)
        out_png = cfg.job_dir / "captions" / f"{i:02d}_{beat.beat_id}_{cfg.job_id}_{cfg.topic_hash}.png"
        items.append((beat.beat_id, out_png, lines))

    html_template = """<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8" />
<style>
  html, body {
    margin: 0;
    padding: 0;
    width: 1080px;
    height: 1920px;
    background: transparent;
    overflow: hidden;
    font-family: "Nirmala UI", "Noto Sans Devanagari", "Mangal", sans-serif;
  }
  .caption-wrap {
    position: absolute;
    left: 64px;
    right: 64px;
    bottom: 240px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
  }
  .line {
    display: inline-block;
    background: rgba(10, 12, 16, 0.78);
    color: #ffffff;
    font-size: 54px;
    font-weight: 700;
    line-height: 1.32;
    padding: 10px 26px;
    border-radius: 16px;
    text-align: center;
    text-shadow: 0 3px 10px rgba(0, 0, 0, 0.85);
    border: 2px solid rgba(255, 255, 255, 0.14);
  }
</style>
</head>
<body>
  <div class="caption-wrap" id="wrap"></div>
</body>
</html>"""

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": cfg.width, "height": cfg.height},
            device_scale_factor=1,
        )
        page.set_content(html_template)

        for beat_id, out_png, lines in items:
            lines_html = "".join(f'<div class="line">{line}</div>' for line in lines)
            page.evaluate(f"document.getElementById('wrap').innerHTML = {lines_html!r};")
            page.screenshot(path=str(out_png), omit_background=True)
            caption_paths[beat_id] = out_png

        browser.close()

    return caption_paths
