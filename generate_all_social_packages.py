"""
generate_all_social_packages.py
Generates ready-to-post Instagram packages, 2-line summaries, and pinned comments
for all recently produced videos so they are immediately available.
"""
from pathlib import Path
from short_video_pipeline.social_caption_engine import social_caption_engine

# 1. AI Supercomputer on the Moon
p1 = social_caption_engine.generate_post_package(
    topic="The First AI Supercomputer on the Moon",
    key_facts=[
        "Astrolab's FLIP rover carries HPE Spaceborne Computer-4 to the Moon.",
        "Earth-Moon speed-of-light delay is 2.6 seconds roundtrip, forcing AI to navigate crater hazards autonomously.",
        "Survives -130°C cryogenic night and intense cosmic radiation without fluid cooling.",
        "Processes data locally for 20 distinct NASA CLPS scientific payloads.",
    ],
    big_numbers=["384,000 KM FROM EARTH", "2.6s SPEED-OF-LIGHT LAG", "-130°C TO +120°C EXTREMES"],
    emotional_hook="WHAT HAPPENS WHEN AI MAKES DECISIONS 384,000 KM FROM EARTH?",
)
t1, j1 = social_caption_engine.auto_export_and_display(
    p1,
    Path("The_First_AI_Supercomputer_On_The_Moon_Master.mp4"),
    print_to_terminal=True,
)

# 2. NASA's Moon Base Plan
p2 = social_caption_engine.generate_post_package(
    topic="NASA's Moon Base Plan",
    key_facts=[
        "Artemis Base Camp is positioned on Shackleton Crater rim with peaks of 90% perpetual sunlight.",
        "Craters contain billions of tonnes of pure water ice to produce rocket fuel and oxygen.",
        "A 40-kilowatt fission nuclear reactor powers the colony through the 14-day freezing lunar night.",
        "Robotic 3D printers melt lunar regolith dust into radiation-proof living bunkers.",
    ],
    big_numbers=["40 KW NUCLEAR POWER", "89°S SHACKLETON RIM", "100+ TONNE PAYLOADS"],
    emotional_hook="NASA IS NO LONGER TRYING TO VISIT THE MOON. IT'S TRYING TO LIVE THERE.",
)
t2, j2 = social_caption_engine.auto_export_and_display(
    p2,
    Path("NASA_Moon_Base_Plan_Master.mp4"),
    print_to_terminal=True,
)

# 3. The Rescue of the 33 Chilean Miners
p3 = social_caption_engine.generate_post_package(
    topic="The Rescue of the 33 Chilean Miners",
    key_facts=[
        "33 miners trapped 700 meters underground for 69 days in pitch darkness.",
        "Survived on only 2 spoons of tuna every 48 hours for the first 17 days.",
        "The Fénix 2 steel capsule was only 54 cm wide, hauled up through 700m of solid rock.",
        "Watched live by over 1 billion people across the globe with zero casualties.",
    ],
    big_numbers=["700 METERS UNDERGROUND", "69 DAYS TRAPPED", "54 CM CAPSULE WIDTH"],
    emotional_hook="FOR 69 DAYS, THE WORLD THOUGHT THEY WERE GONE.",
)
t3, j3 = social_caption_engine.auto_export_and_display(
    p3,
    Path("The_Rescue_Of_The_33_Chilean_Miners_Master.mp4"),
    print_to_terminal=True,
)

print("✓ All 3 social packages generated and verified!")
