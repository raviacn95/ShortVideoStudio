"""
generate_hunting_wives_audio.py
Synthesizes 10 dramatic true-crime / thriller narration beats for The Hunting Wives Season 1
using Edge-TTS (en-US-ChristopherNeural) with cinematic pacing and suspenseful pauses.
Total duration: ~3.5 minutes (Max 4 minutes).
"""
from __future__ import annotations

import asyncio
from pathlib import Path
import edge_tts

out_dir = Path("assets/hunting_wives/audio")
out_dir.mkdir(parents=True, exist_ok=True)

BEATS = [
    {
        "id": "beat_01",
        "text": "When Sophie O'Neil moved from Boston to the deep pine forests of East Texas, she thought she was saving her family. Her husband Graham took an architectural job with local multi-millionaire Jed Banks. But behind the manicured lawns and polite smiles, Pine Ridge was hiding a dark, suffocating secret that would cost a young girl her life.",
        "rate": "+0%",
    },
    {
        "id": "beat_02",
        "text": "Enter Margo Banks. Magnetic, filthy rich, and fiercely predatory. Margo took bored, isolated Sophie under her wing, introducing her to the town's most exclusive clique: The Hunting Wives. On the surface, they were glamorous Texas housewives. But in reality, they were an armed secret society driven by bourbon, adrenaline, and danger.",
        "rate": "+0%",
    },
    {
        "id": "beat_03",
        "text": "Every weekend, the wives vanished deep into a secluded hunting cabin in the woods. Target practice by day with twelve-gauge shotguns; wild, drug-fueled debauchery by night. Sophie was completely intoxicated by the freedom—firing rifles into the Texas dusk and feeling alive for the first time in years.",
        "rate": "+0%",
    },
    {
        "id": "beat_04",
        "text": "Margo wasn't just recruiting a friend; she was hunting prey. Soon, their intense bond blurred into a passionate, reckless sexual affair. Sophie fell completely under Margo's spell, sneaking away from her husband Graham and young son for clandestine midnight rendezvous at Margo's luxury lakehouse.",
        "rate": "+0%",
    },
    {
        "id": "beat_05",
        "text": "Behind closed doors, Margo was playing a far more dangerous game. She was secretly sleeping with Brad—the teenage son of her fellow hunting wife, Jill. When Brad's teenage girlfriend, Abby Jackson, discovered that Margo was pregnant with Brad's child and had an abortion, Abby threatened to blow Margo's entire empire to pieces.",
        "rate": "+0%",
    },
    {
        "id": "beat_06",
        "text": "It all erupted during an explosive, drunken lakehouse party. Alcohol, jealousy, and betrayal pushed tensions past the breaking point. Sophie was fed heavy drinks until she completely blacked out. And in the chaotic darkness of that night, Sophie's personal registered firearm mysteriously vanished from her bag.",
        "rate": "+0%",
    },
    {
        "id": "beat_07",
        "text": "Dawn broke over the East Texas pines, and a brutal discovery sent shockwaves through the town: teenage Abby Jackson was found lying dead in the dirt near the hunting cabin, a fatal bullet wound straight through her chest. The small town's polished veneer shattered instantly.",
        "rate": "+0%",
    },
    {
        "id": "beat_08",
        "text": "The sheriff launched an intense homicide investigation, and all evidence pointed straight at Sophie. Ballistics confirmed the fatal bullet came from Sophie's missing gun, and Sophie had zero memory of the blackout night. Margo played the role of the weeping, innocent socialite, expertly framing Sophie as an unstable outsider.",
        "rate": "+0%",
    },
    {
        "id": "beat_09",
        "text": "Facing life in prison, Sophie stopped panicking and began investigating. She pieced together Abby's phone records, Brad's secret confession, and the clinic timeline. The horrifying truth was exposed: Sophie was never Margo's lover—she was Margo's designated scapegoat. Margo had stolen Sophie's gun and pulled the trigger on Abby to silence the blackmail.",
        "rate": "+0%",
    },
    {
        "id": "beat_10",
        "text": "In a final, electrifying showdown, Sophie confronted Margo as police sirens echoed across the lake. Margo's narcissistic kingdom collapsed into handcuffs. Sophie escaped with her life and salvaged her family—forever scarred by the chilling truth that when you hunt with the wives, you are always the prey.",
        "rate": "+0%",
    },
]


async def generate_beat(beat_info: dict) -> None:
    bid = beat_info["id"]
    text = beat_info["text"]
    rate = beat_info["rate"]
    dest_mp3 = out_dir / f"{bid}.mp3"
    print(f"Synthesizing {bid}: {text[:50]}...")
    comm = edge_tts.Communicate(text=text, voice="en-US-ChristopherNeural", rate=rate)
    await comm.save(str(dest_mp3))
    print(f"  ✓ Saved {dest_mp3.name} ({dest_mp3.stat().st_size:,} bytes)")


async def main():
    print("=" * 65)
    print("🎙️ GENERATING DRAMATIC AUDIO FOR THE HUNTING WIVES (10 SCENES)")
    print("=" * 65)
    for b in BEATS:
        await generate_beat(b)
    print("\n✅ All 10 audio beats generated successfully!")


if __name__ == "__main__":
    asyncio.run(main())
