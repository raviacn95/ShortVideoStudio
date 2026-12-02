"""
update_pipeline_scripts.py
Injects automated ready-to-post Instagram captions & short summaries
into all master production pipelines:
- produce_ai_moon_supercomputer_video.py
- produce_nasa_moon_base_video.py
- produce_chilean_miners_video.py
"""
from pathlib import Path

def update_file(filepath: Path, topic: str, facts: list, big_nums: list, hook: str):
    text = filepath.read_text(encoding="utf-8")
    
    inject_code = f"""
    # 7. Generate Ready-to-Post Instagram Package & Short Summary
    from short_video_pipeline.social_caption_engine import social_caption_engine
    ig_pkg = social_caption_engine.generate_post_package(
        topic="{topic}",
        key_facts={facts!r},
        big_numbers={big_nums!r},
        emotional_hook={hook!r},
    )
    social_caption_engine.auto_export_and_display(ig_pkg, OUTPUT_MP4, print_to_terminal=True)
"""
    # Find insertion point before elapsed = time.time() - t_start
    target = "elapsed = time.time() - t_start"
    if target in text and "social_caption_engine" not in text:
        text = text.replace(target, inject_code.strip() + "\n\n    " + target)
        filepath.write_text(text, encoding="utf-8")
        print(f"✓ Injected auto-caption display into {filepath.name}")
    else:
        print(f"Already updated or target not found in {filepath.name}")

# 1. Update AI Moon Supercomputer
update_file(
    Path("produce_ai_moon_supercomputer_video.py"),
    "The First AI Supercomputer on the Moon",
    [
        "Astrolab's FLIP rover carries HPE Spaceborne Computer-4 to the Moon.",
        "Earth-Moon speed-of-light delay is 2.6 seconds roundtrip, forcing AI to navigate crater hazards autonomously.",
        "Survives -130°C cryogenic night and intense cosmic radiation without fluid cooling.",
        "Processes data locally for 20 distinct NASA CLPS scientific payloads.",
    ],
    ["384,000 KM FROM EARTH", "2.6s SPEED-OF-LIGHT LAG", "-130°C TO +120°C EXTREMES"],
    "WHAT HAPPENS WHEN AI MAKES DECISIONS 384,000 KM FROM EARTH?",
)

# 2. Update NASA Moon Base Plan
update_file(
    Path("produce_nasa_moon_base_video.py"),
    "NASA's Moon Base Plan",
    [
        "Artemis Base Camp is positioned on Shackleton Crater rim with peaks of 90% perpetual sunlight.",
        "Craters contain billions of tonnes of pure water ice to produce rocket fuel and oxygen.",
        "A 40-kilowatt fission nuclear reactor powers the colony through the 14-day freezing lunar night.",
        "Robotic 3D printers melt lunar regolith dust into radiation-proof living bunkers.",
    ],
    ["40 KW NUCLEAR POWER", "89°S SHACKLETON RIM", "100+ TONNE PAYLOADS"],
    "NASA IS NO LONGER TRYING TO VISIT THE MOON. IT'S TRYING TO LIVE THERE.",
)

# 3. Update Chilean Miners
update_file(
    Path("produce_chilean_miners_video.py"),
    "The Rescue of the 33 Chilean Miners",
    [
        "33 miners trapped 700 meters underground for 69 days in pitch darkness.",
        "Survived on only 2 spoons of tuna every 48 hours for the first 17 days.",
        "The Fénix 2 steel capsule was only 54 cm wide, hauled up through 700m of solid rock.",
        "Watched live by over 1 billion people across the globe with zero casualties.",
    ],
    ["700 METERS UNDERGROUND", "69 DAYS TRAPPED", "54 CM CAPSULE WIDTH"],
    "FOR 69 DAYS, THE WORLD THOUGHT THEY WERE GONE.",
)
