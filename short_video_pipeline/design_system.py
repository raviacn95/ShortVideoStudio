"""
design_system.py — Tokenized 9:16 Visual Design System & Data Chart Renderer
============================================================================
Combines `meta/astryx` + `google-labs-code/stitch-skills` (agent-ready design
tokens and deterministic UI primitives) with `tradermonty/claude-trading-skills`
(clean financial/metric chart cards) under ShortVideoStudio AGENTS.md geometry:

- Canvas: 1080x1920 vertical 9:16
- Vignette base: #0B131E
- Safe Zone: x <= 930px, y <= 1480px (bottom 22% & right 14% kept completely clear)
- Devanagari caption zone: x = 75px, y = 1200..1480px, max_width = 880px
- Top-left HUD badge anchor: (70, 90)
- Zero emoji / zero tofu box guarantee (ASCII tags + font glyph check for ₹)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Any, Sequence

from PIL import Image, ImageDraw, ImageFont


EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF]+",
    flags=re.UNICODE,
)


@dataclass(frozen=True)
class DesignTokens:
    canvas_w: int = 1080
    canvas_h: int = 1920
    bg_hex: str = "#0B131E"
    bg_rgb: tuple[int, int, int] = (11, 19, 30)
    card_bg_rgb: tuple[int, int, int] = (15, 25, 39)
    slate_line_rgb: tuple[int, int, int] = (42, 60, 82)
    text_primary_rgb: tuple[int, int, int] = (241, 245, 249)
    text_muted_rgb: tuple[int, int, int] = (148, 163, 184)
    cyan_rgb: tuple[int, int, int] = (56, 189, 248)
    amber_rgb: tuple[int, int, int] = (245, 158, 11)
    danger_rgb: tuple[int, int, int] = (239, 68, 68)
    emerald_rgb: tuple[int, int, int] = (34, 197, 94)

    # AGENTS.md Safe Zone & Anchor Geometry
    safe_x_min: int = 70
    safe_x_max: int = 930
    safe_y_min: int = 90
    safe_y_max: int = 1480
    caption_x: int = 75
    caption_y_min: int = 1200
    caption_y_max: int = 1480
    caption_max_w: int = 880
    badge_x: int = 70
    badge_y: int = 90
    big_number_pt: int = 156


TOKENS = DesignTokens()

TONE_MAP: dict[str, tuple[int, int, int]] = {
    "cyan": TOKENS.cyan_rgb,
    "amber": TOKENS.amber_rgb,
    "danger": TOKENS.danger_rgb,
    "emerald": TOKENS.emerald_rgb,
    "neutral": TOKENS.text_muted_rgb,
}


def load_font(preferred: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        preferred,
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/consolab.ttf",
        "C:/Windows/Fonts/Nirmala.ttc",
        "C:/Windows/Fonts/arialbd.ttf",
    ]
    for path in candidates:
        p = Path(path)
        if p.exists():
            try:
                if path.lower().endswith(".ttc"):
                    return ImageFont.truetype(path, size, index=1)
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def sanitize_ascii_tag(text: str) -> str:
    """Strips Unicode emojis that render as tofu boxes in PIL without an emoji font."""
    cleaned = EMOJI_RE.sub("", text or "").strip()
    return re.sub(r"\s{2,}", " ", cleaned)


def ensure_safe_currency(text: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont) -> str:
    """Replaces ₹ with 'RS ' if the target font lacks the Rupee glyph (prevents tofu boxes)."""
    out = sanitize_ascii_tag(text)
    if "₹" not in out:
        return out
    try:
        mask = font.getmask("₹")
        bbox = mask.getbbox()
        if bbox is not None and (bbox[2] - bbox[0]) > 2:
            return out
    except Exception:
        pass
    return out.replace("₹ ", "RS ").replace("₹", "RS ")


def draw_top_badge(
    im: Image.Image,
    label: str,
    tone: str = "cyan",
    sublabel: str | None = None,
) -> Image.Image:
    """Draws the unified AGENTS.md top-left HUD badge at (x=70, y=90) inside safe width."""
    draw = ImageDraw.Draw(im)
    color = TONE_MAP.get(tone, TOKENS.cyan_rgb)
    f_badge = load_font("C:/Windows/Fonts/consolab.ttf", 26)
    safe_label = ensure_safe_currency(label.upper(), f_badge)

    pad_x, pad_y = 22, 14
    tb = draw.textbbox((0, 0), safe_label, font=f_badge)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    dot_d = 14
    box_w = min(TOKENS.safe_x_max - TOKENS.badge_x, pad_x * 2 + dot_d + 14 + tw)
    box_h = th + pad_y * 2
    x0, y0 = TOKENS.badge_x, TOKENS.badge_y

    draw.rounded_rectangle(
        [(x0, y0), (x0 + box_w, y0 + box_h)],
        radius=12,
        fill=(11, 19, 30),
        outline=color,
        width=2,
    )
    dot_y = y0 + (box_h - dot_d) // 2
    draw.ellipse([(x0 + pad_x, dot_y), (x0 + pad_x + dot_d, dot_y + dot_d)], fill=color)
    draw.text((x0 + pad_x + dot_d + 12, y0 + pad_y - 2), safe_label, fill=TOKENS.text_primary_rgb, font=f_badge)

    if sublabel:
        f_sub = load_font("C:/Windows/Fonts/consolab.ttf", 22)
        safe_sub = ensure_safe_currency(sublabel, f_sub)
        draw.text((x0 + 4, y0 + box_h + 10), safe_sub, fill=color, font=f_sub)
    return im


def render_big_number_card(
    out_path: str | Path,
    metric_text: str,
    headline: str,
    subline: str = "",
    tone: str = "amber",
    badge: str = "[ KEY METRIC ]",
) -> Path:
    """Renders a 1080x1920 Big Number typography card (140-180px) inside safe zones."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (TOKENS.canvas_w, TOKENS.canvas_h), TOKENS.bg_rgb)
    draw = ImageDraw.Draw(im)
    color = TONE_MAP.get(tone, TOKENS.amber_rgb)

    # Subtle grid lines
    for gx in range(70, 940, 120):
        draw.line([(gx, 220), (gx, 1140)], fill=(20, 31, 46), width=1)
    for gy in range(220, 1150, 120):
        draw.line([(70, gy), (930, gy)], fill=(20, 31, 46), width=1)

    draw_top_badge(im, badge, tone=tone)

    # Central card kept within x=[70, 930], y=[300, 1080] (above caption zone y=1200)
    draw.rounded_rectangle(
        [(70, 300), (930, 1080)],
        radius=26,
        fill=TOKENS.card_bg_rgb,
        outline=color,
        width=3,
    )

    f_head = load_font("C:/Windows/Fonts/segoeuib.ttf", 44)
    safe_head = ensure_safe_currency(headline.upper(), f_head)
    draw.text((115, 360), safe_head, fill=TOKENS.text_muted_rgb, font=f_head)

    pt = TOKENS.big_number_pt
    f_big = load_font("C:/Windows/Fonts/impact.ttf", pt)
    safe_metric = ensure_safe_currency(metric_text.upper(), f_big)
    while pt > 96:
        f_big = load_font("C:/Windows/Fonts/impact.ttf", pt)
        safe_metric = ensure_safe_currency(metric_text.upper(), f_big)
        bbox = draw.textbbox((0, 0), safe_metric, font=f_big)
        if (bbox[2] - bbox[0]) <= 780:
            break
        pt -= 10
    draw.text((115, 520), safe_metric, fill=color, font=f_big)

    if subline:
        f_sub = load_font("C:/Windows/Fonts/segoeuib.ttf", 36)
        safe_sub = ensure_safe_currency(subline, f_sub)
        draw.text((115, 770), safe_sub, fill=TOKENS.text_primary_rgb, font=f_sub)

    im.save(out, quality=94)
    return out


def render_financial_comparison_chart(
    out_path: str | Path,
    title: str,
    bars: Sequence[dict[str, Any]],
    unit: str = "",
    badge: str | None = "[ FINANCIAL TRACE ]",
    subtitle: str = "",
    top_y: int = 220,
) -> Path:
    """
    Renders a dark-slate horizontal bar comparison chart (claude-trading-skills pattern)
    inside safe zones (x=70..930, y=220..1120), ideal for scam payoffs, budgets, or deltas.
    Each item in `bars`: {"label": str, "value": float, "display": str, "tone": "cyan|amber|danger|emerald"}
    """
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (TOKENS.canvas_w, TOKENS.canvas_h), TOKENS.bg_rgb)
    draw = ImageDraw.Draw(im)

    if badge:
        draw_top_badge(im, badge, tone="cyan")

    bottom_y = min(1140, top_y + 820)
    draw.rounded_rectangle(
        [(70, top_y), (930, bottom_y)],
        radius=24,
        fill=TOKENS.card_bg_rgb,
        outline=TOKENS.slate_line_rgb,
        width=2,
    )

    f_title = load_font("C:/Windows/Fonts/segoeuib.ttf", 44)
    f_sub = load_font("C:/Windows/Fonts/consolab.ttf", 26)
    f_label = load_font("C:/Windows/Fonts/segoeuib.ttf", 32)
    f_val = load_font("C:/Windows/Fonts/consolab.ttf", 34)

    draw.text((105, top_y + 35), ensure_safe_currency(title.upper(), f_title), fill=TOKENS.text_primary_rgb, font=f_title)
    if subtitle or unit:
        meta = f"{subtitle} ({unit})".strip() if subtitle and unit else (subtitle or f"UNIT: {unit}")
        draw.text((105, top_y + 95), ensure_safe_currency(meta.upper(), f_sub), fill=TOKENS.cyan_rgb, font=f_sub)

    items = list(bars)[:5]
    max_val = max([float(b.get("value") or 0.0) for b in items] or [1.0])
    max_val = max(max_val, 1e-6)

    bar_x0 = 105
    bar_max_w = 780
    y_cursor = top_y + 175
    row_step = 135

    for item in items:
        lbl = ensure_safe_currency(str(item.get("label", "")), f_label)
        val = max(0.0, float(item.get("value") or 0.0))
        disp = ensure_safe_currency(str(item.get("display") or f"{val:g}"), f_val)
        tone = str(item.get("tone") or "cyan")
        col = TONE_MAP.get(tone, TOKENS.cyan_rgb)

        draw.text((bar_x0, y_cursor), lbl, fill=TOKENS.text_primary_rgb, font=f_label)
        # Value right-aligned inside safe x=890
        vb = draw.textbbox((0, 0), disp, font=f_val)
        draw.text((bar_x0 + bar_max_w - (vb[2] - vb[0]), y_cursor - 2), disp, fill=col, font=f_val)

        track_y0 = y_cursor + 48
        track_h = 36
        draw.rounded_rectangle([(bar_x0, track_y0), (bar_x0 + bar_max_w, track_y0 + track_h)], radius=10, fill=(22, 34, 52))
        fill_w = max(24, int(bar_max_w * (val / max_val)))
        draw.rounded_rectangle([(bar_x0, track_y0), (bar_x0 + fill_w, track_y0 + track_h)], radius=10, fill=col)

        y_cursor += row_step

    im.save(out, quality=94)
    return out


def export_design_tokens_json() -> dict[str, Any]:
    return {
        "system": "ShortVideoStudio-DesignSystem",
        "version": "1.0.0",
        "tokens": asdict(TOKENS),
        "tones": list(TONE_MAP.keys()),
    }
