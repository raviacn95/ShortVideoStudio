"""
generate_apex_thumbnails.py
Generates S-Tier Apex Thumbnails for all major productions:
1. The Rescue of the 33 Chilean Miners
2. Dubai: From Desert to Global City
3. Chandrayaan-3 Historic Moon Landing
"""
from __future__ import annotations

from pathlib import Path
from short_video_pipeline.neural_thumbnail_studio import thumbnail_studio

ROOT = Path(__file__).resolve().parent


def generate_all():
    print("=" * 70)
    print("🎨 GENERATING S-TIER APEX THUMBNAILS (NEURAL THUMBNAIL STUDIO)")
    print("=" * 70)

    # 1. Chilean Miners
    print("\n[1/3] Rendering Chilean Miners Apex Cover...")
    bg1 = ROOT / "assets" / "chilean_miners" / "shot_01a_San_José_Mine_Collapse_Site_in_A.jpg"
    hero1 = ROOT / "assets" / "chilean_miners" / "shot_06b_Mario_Sepúlveda_Emerges_Cheering.jpg"
    cache1 = ROOT / "assets" / "chilean_miners" / "hero_mario_cutout.png"
    artifact1 = ROOT / "assets" / "chilean_miners" / "shot_03a_President_Piñera_Holding_the_Red.jpg"
    out1 = ROOT / "The_Rescue_Of_The_33_Chilean_Miners_Apex_Cover.jpg"

    thumbnail_studio.build_apex_thumbnail(
        bg_path=bg1,
        hero_path=hero1,
        cutout_cache_path=cache1,
        out_path=out1,
        title_line1="69 DAYS",
        title_line2="BURIED ALIVE?",
        highlight_color=(250, 204, 21),
        rim_glow_color=(245, 158, 11),
        badge_text="REAL ARCHIVE • SAN JOSÉ MINE",
        badge_color=(239, 68, 68),
        big_metric="700 METERS UNDERGROUND",
        sub_metric="33 TRAPPED • ZERO CASUALTIES",
        curiosity_artifact_path=artifact1,
        hero_scale=1.12,
        hero_y_offset=120,
    )

    # 2. Dubai Transformation
    print("\n[2/3] Rendering Dubai Apex Cover...")
    bg2 = ROOT / "assets" / "dubai_verified" / "shot_02a_Modern_Downtown_Dubai_Skyline_&_.jpg"
    hero2 = ROOT / "assets" / "dubai_verified" / "shot_03a_His_Highness_Sheikh_Rashid_bin_S.jpg"
    cache2 = ROOT / "assets" / "dubai_verified" / "sheikh_rashid_cutout.png"
    artifact2 = ROOT / "assets" / "dubai_verified" / "shot_01a_Deira_Clock_Tower_Under_Construc.jpg"
    out2 = ROOT / "Dubai_Desert_To_Global_City_Apex_Cover.jpg"

    thumbnail_studio.build_apex_thumbnail(
        bg_path=bg2,
        hero_path=hero2,
        cutout_cache_path=cache2,
        out_path=out2,
        title_line1="50 YEARS AGO",
        title_line2="JUST SAND?",
        highlight_color=(250, 204, 21),
        rim_glow_color=(56, 189, 248),
        badge_text="THE 50-YEAR MIRACLE • AUDACIOUS VISION",
        badge_color=(245, 158, 11),
        big_metric="<1% OIL GDP TODAY",
        sub_metric="THE SECRET THAT BUILT DUBAI",
        curiosity_artifact_path=artifact2,
        hero_scale=1.05,
        hero_y_offset=100,
    )

    # 3. Chandrayaan-3
    print("\n[3/3] Rendering Chandrayaan-3 Apex Cover...")
    bg3 = ROOT / "assets" / "chandrayaan" / "moon_south_pole.jpg"
    hero3 = ROOT / "assets" / "chandrayaan" / "vikram_lander_moon.jpg"
    cache3 = ROOT / "assets" / "chandrayaan" / "vikram_lander_cutout.png"
    artifact3 = ROOT / "assets" / "chandrayaan" / "chandrayaan3_launch.jpg"
    out3 = ROOT / "Chandrayaan_3_Historic_Moon_Landing_Apex_Cover.jpg"

    thumbnail_studio.build_apex_thumbnail(
        bg_path=bg3,
        hero_path=hero3,
        cutout_cache_path=cache3,
        out_path=out3,
        title_line1="SOUTH POLE",
        title_line2="IMPOSSIBLE?",
        highlight_color=(56, 189, 248),
        rim_glow_color=(34, 197, 94),
        badge_text="WORLD RECORD • ISRO HISTORIC TOUCHDOWN",
        badge_color=(34, 197, 94),
        big_metric="₹615 CRORE BUDGET",
        sub_metric="FIRST NATION IN HUMAN HISTORY",
        curiosity_artifact_path=artifact3,
        hero_scale=1.10,
        hero_y_offset=110,
    )

    print("\n" + "=" * 70)
    print("✅ All 3 S-Tier Apex Covers generated successfully!")
    print("=" * 70)


if __name__ == "__main__":
    generate_all()
