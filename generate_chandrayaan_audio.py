"""
generate_chandrayaan_audio.py
Synthesizes 9 high-retention Hindi narration beats using Edge-TTS (hi-IN-MadhurNeural)
with prosodic pacing and phoneticized Indian space acronyms.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
import edge_tts

out_dir = Path("assets/chandrayaan/audio")
out_dir.mkdir(parents=True, exist_ok=True)

BEATS = [
    {
        "id": "beat_01",
        "text": "हॉलीवुड एक नकली स्पेस फिल्म बनाने में आठ सौ करोड़ खर्च कर देता है, लेकिन भारत के इसरो ने सिर्फ 615 करोड़ में चांद के साउथ पोल पर इतिहास रच दिया!",
        "rate": "+2%",
    },
    {
        "id": "beat_02",
        "text": "चांद का दक्षिणी ध्रुव पूरी दुनिया के लिए सबसे बड़ा रहस्य था, जहां माइनस 200 डिग्री की जानलेवा ठंड और अरबों टन पानी की बर्फ छिपी है।",
        "rate": "+2%",
    },
    {
        "id": "beat_03",
        "text": "सीधे जाने के बजाय, इसरो ने पृथ्वी के गुरुत्वाकर्षण का इस्तेमाल करके चालीस दिनों का कॉस्मिक स्लिंगशॉट बनाया, जिससे नब्बे परसेंट ईंधन बच गया!",
        "rate": "+2%",
    },
    {
        "id": "beat_04",
        "text": "रॉकेट के ऊपरी हिस्से में लगा भारत का स्वदेशी सी-ई-20 क्रायोजेनिक इंजन, जो माइनस 253 डिग्री के तरल हाइड्रोजन पर दहाड़ता है।",
        "rate": "+2%",
    },
    {
        "id": "beat_05",
        "text": "तेईस अगस्त की शाम शुरू हुए पंद्रह मिनट्स ऑफ टेरर, जब विक्रम लैंडर को 1.68 किलोमीटर प्रति सेकंड की रफ्तार से शून्य पर लाना था!",
        "rate": "+2%",
    },
    {
        "id": "beat_06",
        "text": "विक्रम के ए-आई कैमरों ने सतह के गड्ढों को खुद स्कैन किया और शाम 6 बजकर 4 मिनट पर शिव शक्ति पॉइंट पर ऐतिहासिक टचडाउन किया!",
        "rate": "+2%",
    },
    {
        "id": "beat_07",
        "text": "लैंडर का रैंप खुला और प्रज्ञान रोवर ने चांद की मिट्टी पर पहली बार अशोक चक्र और इसरो के पहियों की अमिट छाप छोड़ दी!",
        "rate": "+2%",
    },
    {
        "id": "beat_08",
        "text": "रोवर के लेजर स्पेक्ट्रोस्कोप ने चांद पर सल्फर और ऑक्सीजन की पुष्टि कर दी, जिससे भविष्य के मानव मून बेस का रास्ता खुल गया!",
        "rate": "+2%",
    },
    {
        "id": "beat_09",
        "text": "भारत दुनिया का पहला देश बना जिसने चांद के साउथ पोल को फतह किया—सबित करते हुए कि असली साइंस हॉलीवुड के बजट से नहीं, फौलादी हौसले से जीती जाती है!",
        "rate": "+2%",
    },
]


async def generate_beat(beat_info: dict) -> None:
    bid = beat_info["id"]
    text = beat_info["text"]
    rate = beat_info["rate"]
    dest_mp3 = out_dir / f"{bid}.mp3"
    print(f"Synthesizing {bid}: {text[:45]}...")
    comm = edge_tts.Communicate(text=text, voice="hi-IN-MadhurNeural", rate=rate)
    await comm.save(str(dest_mp3))
    print(f"  ✓ Saved {dest_mp3.name} ({dest_mp3.stat().st_size:,} bytes)")


async def main():
    print("=" * 65)
    print("🎙️ GENERATING HIGH-RETENTION AUDIO FOR CHANDRAYAAN-3 (9 BEATS)")
    print("=" * 65)
    for b in BEATS:
        await generate_beat(b)
    print("\n✅ All 9 audio beats generated successfully!")


if __name__ == "__main__":
    asyncio.run(main())
