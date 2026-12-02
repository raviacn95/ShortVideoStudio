"""
upgrade_all_front_displays.py
=============================================================================
Autonomous batch processor applying the Magical Front Display Engine (MFDE)
across all primary documentary productions in ShortVideoStudio.
"""
from pathlib import Path
from short_video_pipeline.magical_front_display_engine import (
    MagicalFrontDisplayEngine,
    FrontDisplayConfig,
)

ROOT = Path(__file__).resolve().parent

def run_all():
    engine = MagicalFrontDisplayEngine()

    configs = [
        # 1. THE RESCUE OF THE 33 CHILEAN MINERS
        FrontDisplayConfig(
            topic_id="chilean_miners",
            headline_top="69 DAYS",
            headline_accent="BURIED ALIVE?",
            big_metric_callout="700m UNDERGROUND",
            sub_metric_label="33 MEN • 0 CASUALTIES • SAN JOSÉ MINE",
            badge_hud="REAL ARCHIVE • SAN JOSÉ MINE",
            badge_color=(239, 68, 68),
            bg_primary_path=ROOT / "assets" / "chilean_miners" / "shot_01a_San_José_Mine_Collapse_Site_in_A.jpg",
            hero_subject_path=ROOT / "assets" / "chilean_miners" / "shot_06b_Mario_Sepúlveda_Emerges_Cheering.jpg",
            hero_cutout_cache_path=ROOT / "assets" / "chilean_miners" / "hero_mario_cutout.png",
            curiosity_artifact_path=ROOT / "assets" / "chilean_miners" / "shot_03a_President_Piñera_Holding_the_Red.jpg",
            key_rim_color=(255, 184, 0),   # Golden Amber
            fill_rim_color=(0, 240, 255),  # Electric Cyan
            accent_text_color=(250, 204, 21),
            hero_scale=1.14,
            hero_y_offset=130,
            emotional_quote="TELL MY DAUGHTER I NEVER GAVE UP — DAY 17 HOPE: 0%",
            particle_fx_style="dust",
            ocular_catchlights=True,
            film_halation=True,
            output_filename="The_Rescue_Of_The_33_Chilean_Miners_Magical_Front.jpg",
        ),

        # 2. DUBAI: DESERT TO GLOBAL CITY (DIAGONAL SPLIT REALITY)
        FrontDisplayConfig(
            topic_id="dubai_transformation",
            headline_top="1970 DESERT",
            headline_accent="VS 2026 DUBAI",
            big_metric_callout="< 1% OIL REVENUE",
            sub_metric_label="FROM BARREN SANDS TO 828m SKYSCRAPERS",
            badge_hud="HISTORICAL TRANSFORMATION EVIDENCE",
            badge_color=(245, 158, 11),
            bg_primary_path=ROOT / "assets" / "dubai_verified" / "shot_01a_Deira_Clock_Tower_Under_Construc.jpg",
            bg_secondary_split_path=ROOT / "assets" / "dubai_verified" / "shot_02a_Modern_Downtown_Dubai_Skyline_&_.jpg",
            split_label_left="1965 DESERT",
            split_label_right="2026 METROPOLIS",
            hero_subject_path=ROOT / "assets" / "dubai_verified" / "shot_03a_His_Highness_Sheikh_Rashid_bin_S.jpg",
            hero_cutout_cache_path=ROOT / "assets" / "dubai_verified" / "sheikh_rashid_cutout.png",
            curiosity_artifact_path=ROOT / "assets" / "dubai_verified" / "shot_08a_Burj_Khalifa_Tower_Under_Constru.jpg",
            key_rim_color=(255, 215, 0),   # Solar Gold
            fill_rim_color=(0, 240, 255),  # Cyan
            accent_text_color=(0, 240, 255),
            hero_scale=1.08,
            hero_y_offset=150,
            emotional_quote="THEY SAID A DESERT CAN NEVER BE A METROPOLIS",
            particle_fx_style="sand_gold",
            ocular_catchlights=True,
            film_halation=True,
            output_filename="Dubai_Desert_To_Global_City_Magical_Front.jpg",
        ),

        # 3. CHANDRAYAAN-3 MOON LANDING
        FrontDisplayConfig(
            topic_id="chandrayaan_3",
            headline_top="MOON SOUTH POLE",
            headline_accent="WHY OTHERS FAILED",
            big_metric_callout="₹615 CRORE BUDGET",
            sub_metric_label="SHIV SHAKTI POINT • FIRST IN HUMAN HISTORY",
            badge_hud="ISRO HISTORIC LUNAR TELEMETRY",
            badge_color=(56, 189, 248),
            bg_primary_path=ROOT / "assets" / "chandrayaan" / "moon_south_pole.jpg",
            hero_subject_path=ROOT / "assets" / "chandrayaan" / "vikram_lander_moon.jpg",
            hero_cutout_cache_path=ROOT / "assets" / "chandrayaan" / "vikram_lander_cutout.png",
            curiosity_artifact_path=ROOT / "assets" / "chandrayaan" / "pragyan_rover_tracks.jpg",
            key_rim_color=(255, 184, 0),
            fill_rim_color=(56, 189, 248),
            accent_text_color=(250, 204, 21),
            hero_scale=1.12,
            hero_y_offset=120,
            emotional_quote="AFTER CHANDRAYAAN-2 CRASHED IN TEARS... WE CONQUERED",
            particle_fx_style="regolith",
            ocular_catchlights=True,
            film_halation=True,
            output_filename="Chandrayaan_3_Historic_Moon_Landing_Magical_Front.jpg",
        ),

        # 4. WHY SKYSCRAPERS ARE DESIGNED TO SWAY (DIAGONAL SPLIT REALITY)
        FrontDisplayConfig(
            topic_id="skyscraper_sway",
            headline_top="WHY BUILDINGS",
            headline_accent="MUST SWAY 1.5 METERS",
            big_metric_callout="660 TONNE DAMPER",
            sub_metric_label="TAIPEI 101 • SURVIVES 250 KM/H TYPHOONS",
            badge_hud="PHYSICAL ENGINEERING ARCHIVE",
            badge_color=(239, 68, 68),
            bg_primary_path=ROOT / "assets" / "skyscraper_sway" / "taipei_101_tower.jpg",
            bg_secondary_split_path=ROOT / "assets" / "skyscraper_sway" / "taipei_101_damper_sphere.jpg",
            split_label_left="TYPHOON WINDS",
            split_label_right="660T PENDULUM",
            key_rim_color=(255, 184, 0),
            fill_rim_color=(0, 240, 255),
            accent_text_color=(250, 204, 21),
            emotional_quote="89TH FLOOR: 150 MPH WINDS — THE PENDULUM SAVING 10,000 LIVES",
            particle_fx_style="dust",
            ocular_catchlights=False,
            film_halation=True,
            output_filename="Why_Skyscrapers_Are_Designed_To_Sway_Magical_Front.jpg",
        ),

        # 5. WHY ROMAN CONCRETE GETS STRONGER WITH AGE (DIAGONAL SPLIT REALITY)
        FrontDisplayConfig(
            topic_id="roman_concrete",
            headline_top="ROMAN CONCRETE",
            headline_accent="SELF-HEALS IN 2,000 YRS",
            big_metric_callout="2,000 YEARS OLD",
            sub_metric_label="PANTHEON UNREINFORCED DOME • ZERO STEEL",
            badge_hud="MATERIAL SCIENCE REVELATION",
            badge_color=(245, 158, 11),
            bg_primary_path=ROOT / "assets" / "roman_concrete" / "modern_cracked_concrete.jpg",
            bg_secondary_split_path=ROOT / "assets" / "roman_concrete" / "pantheon_interior.jpg",
            curiosity_artifact_path=ROOT / "assets" / "roman_concrete" / "roman_concrete_macro.jpg",
            split_label_left="MODERN CONCRETE",
            split_label_right="2000-YR ROMAN DOME",
            key_rim_color=(255, 184, 0),
            fill_rim_color=(34, 197, 94),
            accent_text_color=(250, 204, 21),
            emotional_quote="EMPIRES FELL TO DUST. THEIR WALLS STILL HEAL THEMSELVES.",
            particle_fx_style="dust",
            ocular_catchlights=False,
            film_halation=True,
            output_filename="Why_Roman_Concrete_Gets_Stronger_With_Age_Magical_Front.jpg",
        ),

        # 6. THE HUNTING WIVES (SEASON 1 ARC - DIAGONAL SPLIT REALITY)
        FrontDisplayConfig(
            topic_id="hunting_wives",
            headline_top="HUNTING WIVES",
            headline_accent="WHO PULLED THE TRIGGER?",
            big_metric_callout="SEASON 1 CLIMAX",
            sub_metric_label="EAST TEXAS MYSTERY • 1 CRIME, 5 SUSPECTS",
            badge_hud="NETFLIX DRAMA INVESTIGATION",
            badge_color=(239, 68, 68),
            bg_primary_path=ROOT / "assets" / "hunting_wives" / "luxury_texas_mansion.jpg",
            bg_secondary_split_path=ROOT / "assets" / "hunting_wives" / "crime_scene_investigation.jpg",
            curiosity_artifact_path=ROOT / "assets" / "hunting_wives" / "police_sheriff_cruiser.jpg",
            key_rim_color=(255, 42, 85),
            fill_rim_color=(0, 240, 255),
            accent_text_color=(255, 42, 85),
            emotional_quote="SOME SECRETS DON'T STAY BURIED IN DEEP EAST TEXAS",
            particle_fx_style="rain_fog",
            ocular_catchlights=False,
            film_halation=True,
            output_filename="The_Hunting_Wives_Season_1_Magical_Front.jpg",
        ),
    ]

    generated_paths = []
    for cfg in configs:
        out_p = engine.build_magical_front_display(cfg)
        generated_paths.append(out_p)

    print(f"\n🎉 Successfully generated {len(generated_paths)} Magical Front Display Images!")
    return generated_paths

if __name__ == "__main__":
    run_all()
