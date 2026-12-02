from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
real_dir = Path("real_wiki_assets")

# Updated targets with zero emoji, clean ASCII tags, and unified positioning
TARGETS = [
    {
        "raw": real_dir / "real_wing_01a_a380_raw.jpg",
        "badge": "ACTUAL AIRCRAFT • AIRBUS A380",
        "accent": (56, 189, 248), # Sky blue
        "target_panel": "wing_01_hook_a.jpg",
    },
    {
        "raw": real_dir / "real_wing_02b_tank_raw.jpg",
        "badge": "REAL INSPECTION • WING FUEL TANK",
        "accent": (245, 158, 11), # Amber
        "target_panel": "wing_02_hollow_b.jpg",
    },
    {
        "raw": real_dir / "real_wing_05a_cabin_raw.jpg",
        "badge": "PASSENGER VIEW • CABIN & WING",
        "accent": (56, 189, 248), # Sky blue
        "target_panel": "wing_05_safety_a.jpg",
    },
    {
        "raw": real_dir / "real_win_01a_window_raw.jpg",
        "badge": "REAL EVIDENCE • PASSENGER WINDOW",
        "accent": (14, 165, 233), # Cyan
        "target_panel": "win_01_hook_a.jpg",
    },
    {
        "raw": real_dir / "real_win_07b_frost_raw.jpg",
        "badge": "REAL MACRO • ICE AT BREATHER HOLE",
        "accent": (56, 189, 248), # Cyan
        "target_panel": "win_07_moisture_b.jpg",
    },
    {
        "raw": real_dir / "comet_wreckage.png",
        "badge": "ARCHIVAL 1954 • COMET WRECKAGE",
        "accent": (239, 68, 68), # Red warning
        "target_panel": "win_08_comet_a.jpg",
    },
    {
        "raw": real_dir / "real_bird_01a_powerline_raw.jpg",
        "badge": "REAL PHENOMENON • BIRDS ON HIGH VOLTAGE",
        "accent": (250, 204, 21), # Electric yellow
        "target_panel": "bird_01_hook_a.jpg",
    },
    {
        "raw": real_dir / "real_bird_07b_diverter_raw.jpg",
        "badge": "REAL ENGINEERING • BIRD DIVERTER",
        "accent": (52, 211, 153), # Green
        "target_panel": "bird_07_spacing_b.jpg",
    },
    {
        "raw": real_dir / "real_bird_08b_faraday_raw.jpg",
        "badge": "LIVE INSPECTION • HELICOPTER POWERLINE",
        "accent": (250, 204, 21), # Electric yellow
        "target_panel": "bird_08_linemen_b.jpg",
    },
]


def process_cinematic_photo(raw_path: Path, badge_text: str, accent_rgb: tuple[int, int, int], out_path: Path, target_w: int = 1080, target_h: int = 1920):
    if not raw_path.exists():
        print(f"  Warning: Raw path {raw_path} not found.")
        return

    with Image.open(raw_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        fit_im = ImageOps.fit(im, (target_w, target_h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))

        # Consistent dark color grading: slight cool slate tone
        # Apply vignette
        vignette = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        draw_v = ImageDraw.Draw(vignette)

        # Top vignette (for HUD)
        for y in range(0, 260):
            prog = 1.0 - (y / 260.0)
            alpha = int(160 * (prog ** 1.3))
            draw_v.line([(0, y), (target_w, y)], fill=(8, 14, 22, alpha))

        # Bottom vignette (for subtitle safe zone)
        for y in range(1150, target_h):
            prog = (y - 1150) / float(target_h - 1150)
            alpha = int(220 * (prog ** 1.3))
            draw_v.line([(0, y), (target_w, y)], fill=(6, 12, 18, alpha))

        fit_rgba = fit_im.convert("RGBA")
        combined = Image.alpha_composite(fit_rgba, vignette).convert("RGB")

        # Draw Clean Unified HUD Badge at top-left: x=70, y=90
        # NO EMOJIS! Clean geometric dot + ASCII typography
        draw = ImageDraw.Draw(combined)
        px, py = 70, 90
        # Calculate width
        pill_w = max(480, len(badge_text) * 16 + 80)
        pill_h = 58

        # Glassmorphic dark badge background
        draw.rounded_rectangle(
            [px, py, px + pill_w, py + pill_h],
            radius=18,
            fill=(10, 18, 28),
            outline=accent_rgb,
            width=2
        )

        # Glowing status dot
        dot_cx, dot_cy = px + 28, py + pill_h // 2
        draw.ellipse([dot_cx - 6, dot_cy - 6, dot_cx + 6, dot_cy + 6], fill=accent_rgb)

        # Badge text
        draw.text((px + 52, py + 18), badge_text, fill=(248, 250, 252))

        combined.save(out_path, format="JPEG", quality=95)
        print(f"  ✓ Processed unified photo: {out_path.name}")


def main():
    print("="*70)
    print("RE-PROCESSING REAL WIKIMEDIA ASSETS WITH UNIFIED HUD & ZERO EMOJI")
    print("="*70)
    for t in TARGETS:
        out_panel = artifact_dir / t["target_panel"]
        process_cinematic_photo(t["raw"], t["badge"], t["accent"], out_panel)
    print("All real photos processed with zero emoji and unified documentary styling!")


if __name__ == "__main__":
    main()
