"""
generate_ai_moon_supercomputer_audio.py
Synthesizes 9 high-retention Hindi narration beats using Edge-TTS (hi-IN-MadhurNeural)
for "The First AI Supercomputer on the Moon" (Astrolab FLIP + HPE Spaceborne Computer-4).
"""
import asyncio
from pathlib import Path
import edge_tts

out_dir = Path("assets/ai_moon_supercomputer/audio")
out_dir.mkdir(parents=True, exist_ok=True)

BEATS = [
    {
        "id": "beat_01",
        "text": "चांद पर पहला एआई सुपरकंप्यूटर उतरने जा रहा है! तीन लाख चौरासी हज़ार किलोमीटर दूर—क्या होगा जब एआई बिना इंसान के फैसले लेगा?",
        "rate": "+2%",
    },
    {
        "id": "beat_02",
        "text": "धरती और चांद के बीच रेडियो सिग्नल को आने-जाने में लगभग तीन सेकंड लगते हैं, लेकिन जब अंतरिक्ष यान छाया में फंसता है, तो संपर्क घंटों कट जाता है!",
        "rate": "+2%",
    },
    {
        "id": "beat_03",
        "text": "इसीलिए एस्ट्रोलैब के फ्लिप रोवर पर एचपीई का स्पेस-बोर्न कंप्यूटर लगाया गया है—चांद की ज़मीन पर अब तक का सबसे शक्तिशाली दिमाग!",
        "rate": "+2%",
    },
    {
        "id": "beat_04",
        "text": "माइनस एक सौ तीस डिग्री की बर्फीली रात और घातक सोलर रेडिएशन के बीच, यह रोवर खुद अपना रास्ता और जोखिम तय करेगा!",
        "rate": "+2%",
    },
    {
        "id": "beat_05",
        "text": "थ्री-डी लाइडार और ऑन-बोर्ड लार्ज लैंग्वेज मॉडल की मदद से, यह सुपरकंप्यूटर मिलीसेकंड्स में गड्ढों और पत्थरों को पहचानकर खुद मुड़ जाएगा!",
        "rate": "+2%",
    },
    {
        "id": "beat_06",
        "text": "चांद के साउथ पोल पर शेकलटन क्रेटर के गहरे अंधेरे में, यह एआई रोवर पानी की बर्फ तलाशने के लिए खुद ड्रिलिंग कमांड देगा!",
        "rate": "+2%",
    },
    {
        "id": "beat_07",
        "text": "नासा के कमर्शियल लूनर पेलोड मिशन के तहत बीस अलग-अलग वैज्ञानिक प्रयोग इसी एक एआई सुपरकंप्यूटर के भरोसे चलेंगे!",
        "rate": "+2%",
    },
    {
        "id": "beat_08",
        "text": "यह सिर्फ एक रोवर नहीं—चांद पर बनने वाली भावी इंसानी बस्तियों और मार्स मिशन्स के लिए पहला स्वायत्त डिजिटल ऑपरेटर है!",
        "rate": "+2%",
    },
    {
        "id": "beat_09",
        "text": "इतिहास में पहली बार, दुनिया का सबसे तेज़ दिमाग धरती पर नहीं—चांद के सन्नाटे में काम कर रहा होगा! क्या एआई ब्रह्मांड संभालेगा?",
        "rate": "+2%",
    },
]

async def main():
    voice = "hi-IN-MadhurNeural"
    for b in BEATS:
        target = out_dir / f"{b['id']}.mp3"
        print(f"Synthesizing {b['id']}...")
        communicate = edge_tts.Communicate(b['text'], voice, rate=b['rate'])
        await communicate.save(str(target))
        print(f"✓ Saved {target} ({target.stat().st_size:,} bytes)")

if __name__ == "__main__":
    asyncio.run(main())
