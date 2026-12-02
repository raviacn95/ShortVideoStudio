"""
generate_mfde_v6_covers.py — Story-First MFDE v6 Cover Studio
"""
from pathlib import Path
from short_video_pipeline.mfde_v6 import hook_generator, story_scene_composer, StoryCoverSpec


def main():
    print("\n" + "=" * 72)
    print("🧠 MFDE v6 HOOK GENERATOR + CURIOSITY PENALTY")
    print("=" * 72)

    ai_hooks = hook_generator.generate_and_score_hooks(
        "First AI Supercomputer On Moon",
        ["384,000 km distance", "3s radio lag", "no human help"],
    )
    print("\nTopic 1 Top Hooks:")
    for h in ai_hooks[:4]:
        print(f"  ✓ '{h.line_top} / {h.line_accent}' -> {h.curiosity_score}/10 ({h.reason})")
    rejected_ai = [h for h in ai_hooks if h.rejected]
    for h in rejected_ai:
        print(f"  ✗ REJECTED '{h.line_top} / {h.line_accent}' -> {h.reason}")

    nasa_hooks = hook_generator.generate_and_score_hooks(
        "NASA Moon Base Plan",
        ["2028 permanent colony", "40 kW nuclear", "Shackleton crater"],
    )
    print("\nTopic 2 Top Hooks:")
    for h in nasa_hooks[:4]:
        print(f"  ✓ '{h.line_top} / {h.line_accent}' -> {h.curiosity_score}/10 ({h.reason})")
    for h in [h for h in nasa_hooks if h.rejected]:
        print(f"  ✗ REJECTED '{h.line_top} / {h.line_accent}' -> {h.reason}")

    # Topic 1: Rover + Moon Surface + Glowing Earth + Tiny Astronaut + AI LiDAR
    story_scene_composer.compose_story_cover(
        StoryCoverSpec(
            topic_id="ai_moon_supercomputer",
            headline_top="AI WORKS",
            headline_accent="ALONE",
            big_number="384,000 KM",
            sub_consequence="NO HUMAN HELP",
            badge_text="HISTORY",
            hero_source_path=Path("assets/nasa_moon_base/shot_08a_jaxa_pressurized_rover_toyota.jpg"),
            hero_cutout_cache=Path("assets/ai_moon_supercomputer/rover_cutout_v6_birefnet.png"),
            output_path=Path("The_First_AI_Supercomputer_On_The_Moon_Magical_Front.jpg"),
            accent_color=(56, 189, 248),
            rim_color=(56, 189, 248),
            sky_tint=(30, 110, 220),
            add_ai_lidar_beam=True,
            hero_elements=("rover", "astronaut", "earth_view", "big_number"),
        )
    )

    # Topic 2: Gold Lander + Moon Surface + Glowing Earth + Tiny Astronaut
    story_scene_composer.compose_story_cover(
        StoryCoverSpec(
            topic_id="nasa_moon_base",
            headline_top="LIVE HERE?",
            headline_accent="2028",
            big_number="40 KW NUCLEAR",
            sub_consequence="PERMANENT COLONY",
            badge_text="2028 PLAN",
            hero_source_path=Path("assets/nasa_moon_base/shot_06a_blue_moon_cargo_lander.jpg"),
            hero_cutout_cache=Path("assets/nasa_moon_base/hero_cutout_v5_birefnet.png"),
            output_path=Path("NASA_Moon_Base_Plan_Magical_Front.jpg"),
            accent_color=(253, 224, 71),
            rim_color=(251, 191, 36),
            sky_tint=(220, 130, 60),
            add_ai_lidar_beam=False,
            hero_elements=("spacecraft", "astronaut", "earth_view", "big_number"),
        )
    )


if __name__ == "__main__":
    main()
