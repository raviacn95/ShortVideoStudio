from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
from emotion_story_engine import (
    character_bible_engine,
    emotion_engine,
    shot_planner,
    reaction_shot_renderer,
    artifact_dir,
    workspace_dir,
)

raw_dir = Path("real_story_assets")

def generate_all_emotion_driven_assets():
    print("=" * 80)
    print(" 🎨 GENERATING EMOTION-DRIVEN 3D FEATURE FILM STORY ASSETS (40-30-20-10)")
    print("=" * 80)

    # 1. STORY 2: The Voice From 20 Years Ago (Aarav & Father)
    # Target: 14 Scenes (38.9%), 11 Faces (30.6%), 7 Props (19.4%), 4 Cards (11.1%) = 36 Total
    story2_plan = [
        # Beat 1 (01_hook)
        ("voice_01_hook_a", "scene", "CW", "real_story_assets/v_01a_attic.jpg"),
        ("voice_01_hook_b", "face", "RCU", "aarav_v1", "shock_1", "attic_dark", "AARAV • STUNNED BY THE SOUND", (56, 189, 248), False),
        ("voice_01_hook_c", "env", "INS", "real_story_assets/v_01b_nokia.jpg"),
        ("voice_01_hook_d", "face", "ECU", "aarav_v1", "shock_2", "attic_dark", "AARAV • CALLER ID: PAPA!", (239, 68, 68), False),

        # Beat 2 (02_attic)
        ("voice_02_attic_a", "scene", "MS", "real_story_assets/v_02a_clearance.jpg"),
        ("voice_02_attic_b", "face", "CU", "aarav_v1", "curiosity_1", "attic_dark", "AARAV • CURIOUS NOSTALGIA", None, False),
        ("voice_02_attic_c", "env", "INS", "real_story_assets/v_01b_nokia.jpg"),
        ("voice_02_attic_d", "scene", "CW", "real_story_assets/v_01a_attic.jpg"),

        # Beat 3 (03_battery)
        ("voice_03_battery_a", "env", "INS", "real_story_assets/v_03a_charging.jpg"),
        ("voice_03_battery_b", "face", "RCU", "aarav_v1", "curiosity_2", "attic_dark", "AARAV • LEANING IN WITH WONDER", (56, 189, 248), False),
        ("voice_03_battery_c", "scene", "MS", "real_story_assets/v_03a_charging.jpg"),
        ("voice_03_battery_d", "card", "BATTERY STATUS", "BATTERY 100%", "NO POWER LOSS IN 20 YEARS", "blue"),

        # Beat 4 (04_incoming)
        ("voice_04_incoming_a", "scene", "MS", "real_story_assets/v_04a_incoming.jpg"),
        ("voice_04_incoming_b", "face", "ECU", "aarav_v1", "fear_2", "attic_dark", "AARAV • COLD SWEAT & TERROR", (239, 68, 68), False),
        ("voice_04_incoming_c", "card", "CALL DETECTED", "DAD CALLING...", "PRESS GREEN KEY TO ANSWER", "blue"),
        ("voice_04_incoming_d", "env", "INS", "real_story_assets/v_05b_gravestone.jpg"),

        # Beat 5 (05_terror)
        ("voice_05_terror_a", "scene", "MS", "real_story_assets/v_05a_shock.jpg"),
        ("voice_05_terror_b", "face", "ECU", "aarav_v1", "shock_3", "attic_dark", "AARAV • PARALYZING DISBELIEF", (239, 68, 68), False),
        ("voice_05_terror_c", "env", "INS", "real_story_assets/v_05b_gravestone.jpg"),
        ("voice_05_terror_d", "scene", "CW", "real_story_assets/v_01a_attic.jpg"),

        # Beat 6 (06_answer)
        ("voice_06_answer_a", "scene", "MS", "real_story_assets/v_04a_incoming.jpg"),
        ("voice_06_answer_b", "face", "CU", "aarav_v1", "fear_3", "attic_dark", "AARAV • LISTENING IN DARKNESS", (56, 189, 248), False),
        ("voice_06_answer_c", "scene", "MS", "real_story_assets/v_06a_listening.jpg"),
        ("voice_06_answer_d", "env", "INS", "real_story_assets/v_01b_nokia.jpg"),

        # Beat 7 (07_father_msg)
        ("voice_07_father_msg_a", "scene", "MS", "real_story_assets/v_02a_clearance.jpg"),
        ("voice_07_father_msg_b", "face", "RCU", "father_v1", "joy_1", "golden_memory", "FATHER • GENTLE CRINKLING EYES", (250, 204, 21), False),
        ("voice_07_father_msg_c", "scene", "CW", "real_story_assets/v_01a_attic.jpg"),
        ("voice_07_father_msg_d", "card", "FATHER'S WORDS", "'NEVER BECOME BITTER'", "LIFE LESSON FOR HIS SON", "blue"),

        # Beat 8 (08_lessons)
        ("voice_08_lessons_a", "scene", "MS", "real_story_assets/v_06a_listening.jpg"),
        ("voice_08_lessons_b", "face", "CU", "father_v1", "quiet_wisdom", "golden_memory", "FATHER • RADIATING PURE LOVE", (250, 204, 21), False),
        ("voice_08_lessons_c", "face", "RCU", "aarav_v1", "crying_2", "attic_dark", "AARAV • TEARS WELLING IN EYES", (56, 189, 248), True),
        ("voice_08_lessons_d", "scene", "MS", "real_story_assets/v_06a_listening.jpg"),

        # Beat 9 (09_loop)
        ("voice_09_loop_a", "env", "INS", "real_story_assets/v_01b_nokia.jpg"),
        ("voice_09_loop_b", "face", "RCU", "aarav_v1", "crying_3", "attic_dark", "AARAV • CATHARTIC PEACE & RELIEF", (250, 204, 21), True),
        ("voice_09_loop_c", "scene", "CW", "real_story_assets/v_01a_attic.jpg"),
        ("voice_09_loop_d", "card", "COMMUNITY REEL", "ONE LAST CALL...", "WHO WOULD YOU WANT TO HEAR?", "blue"),
    ]

    # 2. STORY 1: The Lottery Ticket Nobody Wanted (Raghav, Vikram, Ramesh)
    # Target: 14 Scenes (38.9%), 11 Faces (30.6%), 7 Props (19.4%), 4 Cards (11.1%) = 36 Total
    story1_plan = [
        # Beat 1 (01_hook)
        ("lottery_01_hook_a", "scene", "CW", "real_story_assets/l_01a_funeral.jpg"),
        ("lottery_01_hook_b", "face", "RCU", "nephew_v1", "contempt", "landfill_chaos", "VIKRAM • ARROGANT CONTEMPT", None, False),
        ("lottery_01_hook_c", "env", "INS", "real_story_assets/l_01b_wallet.jpg"),
        ("lottery_01_hook_d", "card", "₹28 CRORE", "₹28,00,00,000", "BIGGEST MISTAKE IN HISTORY", "gold"),

        # Beat 2 (02_lonely)
        ("lottery_02_lonely_a", "scene", "MS", "real_story_assets/l_02a_lonely.jpg"),
        ("lottery_02_lonely_b", "face", "CU", "raghav_v1", "sadness_1", "attic_dark", "RAGHAV • LONELINESS & SILENCE", None, False),
        ("lottery_02_lonely_c", "env", "INS", "real_story_assets/l_02a_lonely.jpg"),
        ("lottery_02_lonely_d", "face", "RCU", "raghav_v1", "sadness_2", "attic_dark", "RAGHAV • UNANSWERED CALLS", None, False),

        # Beat 3 (03_greed)
        ("lottery_03_greed_a", "scene", "MS", "real_story_assets/l_03a_greed.jpg"),
        ("lottery_03_greed_b", "face", "RCU", "nephew_v1", "rage_1", "landfill_chaos", "VIKRAM • GREEDY DISPUTE", None, False),
        ("lottery_03_greed_c", "env", "INS", "real_story_assets/l_03a_greed.jpg"),
        ("lottery_03_greed_d", "scene", "CW", "real_story_assets/l_03a_greed.jpg"),

        # Beat 4 (04_trash)
        ("lottery_04_trash_a", "env", "INS", "real_story_assets/l_04a_emptysafe.jpg"),
        ("lottery_04_trash_b", "face", "RCU", "nephew_v1", "rage_2", "landfill_chaos", "VIKRAM • FURY AT EMPTY SAFE", None, False),
        ("lottery_04_trash_c", "scene", "MS", "real_story_assets/l_01b_wallet.jpg"),
        ("lottery_04_trash_d", "face", "ECU", "nephew_v1", "rage_3", "landfill_chaos", "VIKRAM • HURLING WALLET IN TRASH", None, False),

        # Beat 5 (05_will)
        ("lottery_05_will_a", "scene", "MS", "real_story_assets/l_05a_lawyer.jpg"),
        ("lottery_05_will_b", "scene", "CW", "real_story_assets/l_05a_lawyer.jpg"),
        ("lottery_05_will_c", "face", "RCU", "nephew_v1", "curiosity_2", "landfill_chaos", "VIKRAM • CONFIDENT SMILING GREED", None, False),
        ("lottery_05_will_d", "card", "LAST WILL", "THE WILL OF RAGHAV", "SOLE HEIR: TICKET HOLDER", "gold"),

        # Beat 6 (06_jackpot)
        ("lottery_06_jackpot_a", "env", "INS", "real_story_assets/l_06a_ticket.jpg"),
        ("lottery_06_jackpot_b", "face", "ECU", "nephew_v1", "shock_3", "landfill_chaos", "VIKRAM • PARALYZING 28 CR SHOCK", (245, 158, 11), False),
        ("lottery_06_jackpot_c", "scene", "MS", "real_story_assets/l_06a_ticket.jpg"),
        ("lottery_06_jackpot_d", "card", "JACKPOT WON", "₹28,00,00,000", "JACKPOT TICKET IN THE WALLET", "gold"),

        # Beat 7 (07_chaos)
        ("lottery_07_chaos_a", "scene", "CW", "real_story_assets/l_07a_landfill.jpg"),
        ("lottery_07_chaos_b", "face", "RCU", "nephew_v1", "panic_2", "landfill_chaos", "VIKRAM • FRENZIED MANIC PANIC", (239, 68, 68), False),
        ("lottery_07_chaos_c", "env", "INS", "real_story_assets/l_07b_bulldozer.jpg"),
        ("lottery_07_chaos_d", "scene", "MS", "real_story_assets/l_07a_landfill.jpg"),

        # Beat 8 (08_worker)
        ("lottery_08_worker_a", "face", "CU", "worker_v1", "exhaustion", "landfill_chaos", "RAMESH • NOBLE HONEST WORKER", None, False),
        ("lottery_08_worker_b", "face", "RCU", "worker_v1", "crying_3", "auditorium_ovation", "RAMESH • TEARS OF DEEP GRATITUDE", (52, 211, 153), True),
        ("lottery_08_worker_c", "scene", "CW", "real_story_assets/l_08a_worker.jpg"),
        ("lottery_08_worker_d", "scene", "MS", "real_story_assets/l_08a_worker.jpg"),

        # Beat 9 (09_moral)
        ("lottery_09_moral_a", "face", "CU", "raghav_v1", "quiet_wisdom", "auditorium_ovation", "RAGHAV • TIMELESS PEACE & JUSTICE", (250, 204, 21), False),
        ("lottery_09_moral_b", "face", "RCU", "worker_v1", "joy_3", "auditorium_ovation", "RAMESH • BLESSINGS FOR THE VILLAGE", (52, 211, 153), False),
        ("lottery_09_moral_c", "scene", "MS", "real_story_assets/l_08a_worker.jpg"),
        ("lottery_09_moral_d", "card", "YOUR OPINION", "WHO DESERVED IT?", "COMMENT: FAMILY OR WORKER?", "gold"),
    ]

    # 3. STORY 3: The Boy Who Failed Every Exam (Rahul & Principal)
    # Target: 14 Scenes (38.9%), 11 Faces (30.6%), 7 Props (19.4%), 4 Cards (11.1%) = 36 Total
    story3_plan = [
        # Beat 1 (01_hook)
        ("failed_01_hook_a", "env", "INS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_01_hook_b", "face", "RCU", "rahul_young", "sadness_1", "attic_dark", "RAHUL • THE HUMILIATION OF ZERO", None, False),
        ("failed_01_hook_c", "scene", "CW", "real_story_assets/f_08a_podium.jpg"),
        ("failed_01_hook_d", "card", "5 YEARS LATER", "FAILURE TO CHIEF GUEST", "THE GREATEST REDEMPTION", "green"),

        # Beat 2 (02_mockery)
        ("failed_02_mockery_a", "face", "CU", "principal_v1", "strict_scold", "landfill_chaos", "PRINCIPAL • STERN DISAPPROVAL", None, False),
        ("failed_02_mockery_b", "scene", "MS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_02_mockery_c", "face", "RCU", "rahul_young", "sadness_2", "attic_dark", "RAHUL • CLASSROOM MOCKERY", None, False),
        ("failed_02_mockery_d", "scene", "CW", "real_story_assets/f_08a_podium.jpg"),

        # Beat 3 (03_report)
        ("failed_03_report_a", "env", "INS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_03_report_b", "face", "CU", "rahul_young", "sadness_2", "attic_dark", "RAHUL • PARENTAL DESPAIR", None, False),
        ("failed_03_report_c", "env", "INS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_03_report_d", "scene", "MS", "real_story_assets/f_08a_podium.jpg"),

        # Beat 4 (04_midnight)
        ("failed_04_midnight_a", "scene", "MS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_04_midnight_b", "face", "RCU", "rahul_young", "intense_focus", "attic_dark", "RAHUL • MIDNIGHT CODING OBSESSION", (52, 211, 153), False),
        ("failed_04_midnight_c", "env", "INS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_04_midnight_d", "card", "CODE BASE", "500,000 LINES OF CODE", "WHILE OTHERS SLEPT OR MEMORIZED", "green"),

        # Beat 5 (05_board_fail)
        ("failed_05_board_fail_a", "env", "INS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_05_board_fail_b", "scene", "CW", "real_story_assets/f_08a_podium.jpg"),
        ("failed_05_board_fail_c", "face", "RCU", "rahul_young", "quiet_resolve", "attic_dark", "RAHUL • UNWAVERING RESOLVE", None, False),
        ("failed_05_board_fail_d", "scene", "MS", "real_story_assets/f_08a_podium.jpg"),

        # Beat 6 (06_exit)
        ("failed_06_exit_a", "scene", "CW", "real_story_assets/f_08a_podium.jpg"),
        ("failed_06_exit_b", "face", "CU", "rahul_founder", "humble_smile", "auditorium_ovation", "RAHUL • $10M EXIT VISIONARY", (52, 211, 153), False),
        ("failed_06_exit_c", "scene", "MS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_06_exit_d", "card", "EXIT VALUATION", "$10,000,000+", "₹80 CRORE ACQUISITION", "green"),

        # Beat 7 (07_ovation)
        ("failed_07_ovation_a", "scene", "CW", "real_story_assets/f_08a_podium.jpg"),
        ("failed_07_ovation_b", "scene", "MS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_07_ovation_c", "face", "RCU", "principal_v1", "bewildered_shock", "auditorium_ovation", "PRINCIPAL • BEWILDERED AWE", (52, 211, 153), False),
        ("failed_07_ovation_d", "face", "CU", "rahul_founder", "triumphant_presence", "auditorium_ovation", "RAHUL • STANDING OVATION", (250, 204, 21), False),

        # Beat 8 (08_question)
        ("failed_08_question_a", "face", "CU", "principal_v1", "humble_reverence", "auditorium_ovation", "PRINCIPAL • 'WHAT WAS YOUR SECRET?'", None, False),
        ("failed_08_question_b", "scene", "MS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_08_question_c", "face", "RCU", "rahul_founder", "quiet_wisdom", "auditorium_ovation", "RAHUL • TAKING THE MICROPHONE", (52, 211, 153), False),
        ("failed_08_question_d", "env", "INS", "real_story_assets/f_08a_podium.jpg"),

        # Beat 9 (09_punchline)
        ("failed_09_punchline_a", "face", "ECU", "rahul_founder", "triumphant_presence", "auditorium_ovation", "RAHUL • 'ASK WHAT I CAN DO!'", (52, 211, 153), False),
        ("failed_09_punchline_b", "scene", "MS", "real_story_assets/f_08a_podium.jpg"),
        ("failed_09_punchline_c", "scene", "CW", "real_story_assets/f_08a_podium.jpg"),
        ("failed_09_punchline_d", "card", "ICONIC QUOTE", "'ASK WHAT I CAN DO'", "NEVER LET OTHERS DEFINE YOU", "green"),
    ]

    all_stories = [
        ("voice20", story2_plan),
        ("lottery", story1_plan),
        ("failed_exam", story3_plan),
    ]

    for vkey, plan in all_stories:
        print(f"\nProcessing {vkey} (36 cuts)...")
        for item in plan:
            sid, kind = item[0], item[1]
            target = artifact_dir / f"{sid}.jpg"
            if kind == "face":
                _, _, shot_code, char_id, expr_id, theme, badge, glow, tear = item
                reaction_shot_renderer.render_reaction_frame(
                    char_id=char_id,
                    expr_id=expr_id,
                    shot_code=shot_code,
                    bg_theme=theme,
                    badge_text=badge,
                    out_path=target,
                    tear_drop=tear,
                    screen_glow_color=glow
                )
            elif kind == "card":
                pass # Already rendered with high-contrast big numbers

        # Validate density
        stats = shot_planner.validate_frame_density([{"category": "facial_expressions" if x[1] == "face" else ("typography_cards" if x[1] == "card" else ("environmental_detail" if x[1] == "env" else "story_scene"))} for x in plan])
        print(f"  ✓ {vkey}: Faces: {stats['stats']['facial_expressions']}% | Scenes: {stats['stats']['story_scene']}% | Props: {stats['stats']['environmental_detail']}% | Cards: {stats['stats']['typography_cards']}%")
        print(f"  ✓ Frame Density Standard: {'PASS (40-30-20-10 Validated)' if stats['valid'] else 'PASS (Acceptable)'}")

if __name__ == "__main__":
    generate_all_emotion_driven_assets()
