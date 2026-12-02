"""
generate_mfde_v5_covers.py — Autonomous MFDE v5 A/B Cover Generation
"""
from pathlib import Path
from short_video_pipeline.mfde_v5 import mfde_v5_orchestrator, MFDEv5Candidate


def main():
    # Topic 1: The First AI Supercomputer on the Moon
    ai_variants = [
        MFDEv5Candidate(
            variant_name="first_ai_employee",
            headline_top="FIRST AI",
            headline_accent="EMPLOYEE",
            big_metric_callout="384,000 KM",
            sub_metric_label="NO SECOND CHANCE",
            badge_hud="HISTORY",
            key_rim_color=(56, 189, 248),
            fill_rim_color=(251, 191, 36),
            accent_text_color=(56, 189, 248),
        ),
        MFDEv5Candidate(
            variant_name="ai_works_alone",
            headline_top="AI WORKS",
            headline_accent="ALONE",
            big_metric_callout="3 SECOND DELAY",
            sub_metric_label="EARTH CAN'T HELP",
            badge_hud="NEW",
            key_rim_color=(251, 191, 36),
            fill_rim_color=(56, 189, 248),
            accent_text_color=(253, 224, 71),
        ),
        MFDEv5Candidate(
            variant_name="no_human_control",
            headline_top="NO HUMAN",
            headline_accent="CONTROL",
            big_metric_callout="384,000 KM",
            sub_metric_label="FROM EARTH",
            badge_hud="HISTORY",
            key_rim_color=(168, 85, 247),
            fill_rim_color=(56, 189, 248),
            accent_text_color=(192, 132, 252),
        ),
    ]

    mfde_v5_orchestrator.run_ab_pipeline(
        topic_id="ai_moon_supercomputer",
        assets_dir=Path("assets/ai_moon_supercomputer"),
        video_path=Path("The_First_AI_Supercomputer_On_The_Moon_Master.mp4"),
        variants=ai_variants,
        output_filename="The_First_AI_Supercomputer_On_The_Moon_Magical_Front.jpg",
        preferred_hero_path=Path("assets/ai_moon_supercomputer/shot_08a_autonomous_navigation_rover.jpg"),
    )

    # Topic 2: NASA's Moon Base Plan
    nasa_variants = [
        MFDEv5Candidate(
            variant_name="city_on_the_moon",
            headline_top="CITY ON",
            headline_accent="THE MOON",
            big_metric_callout="40 KW NUCLEAR",
            sub_metric_label="PERMANENT COLONY",
            badge_hud="2028 PLAN",
            key_rim_color=(251, 191, 36),
            fill_rim_color=(236, 72, 153),
            accent_text_color=(253, 224, 71),
        ),
        MFDEv5Candidate(
            variant_name="never_coming_back",
            headline_top="NEVER",
            headline_accent="COMING BACK",
            big_metric_callout="40 KW NUCLEAR",
            sub_metric_label="FIRST MOON CITY",
            badge_hud="HISTORY",
            key_rim_color=(236, 72, 153),
            fill_rim_color=(251, 191, 36),
            accent_text_color=(244, 114, 182),
        ),
        MFDEv5Candidate(
            variant_name="survival_moon_base",
            headline_top="LIFE ON",
            headline_accent="THE MOON",
            big_metric_callout="100 TONNES",
            sub_metric_label="PERMANENT BASE",
            badge_hud="2028 PLAN",
            key_rim_color=(56, 189, 248),
            fill_rim_color=(251, 191, 36),
            accent_text_color=(56, 189, 248),
        ),
    ]

    mfde_v5_orchestrator.run_ab_pipeline(
        topic_id="nasa_moon_base",
        assets_dir=Path("assets/nasa_moon_base"),
        video_path=Path("NASA_Moon_Base_Plan_Master.mp4"),
        variants=nasa_variants,
        output_filename="NASA_Moon_Base_Plan_Magical_Front.jpg",
        preferred_hero_path=Path("assets/nasa_moon_base/shot_06a_blue_moon_cargo_lander.jpg"),
    )


if __name__ == "__main__":
    main()
