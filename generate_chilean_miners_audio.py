"""
generate_chilean_miners_audio.py
Synthesizes 9 high-retention Hindi narration beats using Edge-TTS (hi-IN-MadhurNeural)
for "The Rescue of the 33 Chilean Miners".
"""
from __future__ import annotations

import asyncio
from pathlib import Path
import edge_tts

out_dir = Path("assets/chilean_miners/audio")
out_dir.mkdir(parents=True, exist_ok=True)

BEATS = [
    {
        "id": "beat_01",
        "text": "जमीन से सात सौ मीटर नीचे, सात लाख टन वजनी चट्टान अचानक गिर गई—और 33 खनिक पाताल के घने अंधेरे में जिंदा दफन हो गए!",
        "rate": "+2%",
    },
    {
        "id": "beat_02",
        "text": "35 डिग्री की दमघोंटू गर्मी और नब्बे परसेंट नमी में, सत्रह दिनों तक उन तैंतीस लोगों ने हर 48 घंटे में सिर्फ दो चम्मच टूना खाकर मौत को मात दी!",
        "rate": "+2%",
    },
    {
        "id": "beat_03",
        "text": "सत्रहवें दिन जब ड्रिलिंग पाइप बाहर निकला, तो उस पर लाल स्याही का कागज चिपका था—हम 33 के 33 शेल्टर में बिल्कुल सुरक्षित हैं!",
        "rate": "+2%",
    },
    {
        "id": "beat_04",
        "text": "इंसान के इतिहास का सबसे जटिल रेस्क्यू ऑपरेशन शुरू हुआ—नासा और चिली के इंजीनियरों ने ठोस चट्टान चीरने के लिए तीन महा-ड्रिलिंग प्लान बनाए!",
        "rate": "+2%",
    },
    {
        "id": "beat_05",
        "text": "चिली की नौसेना ने सिर्फ 54 सेंटीमीटर चौड़ा स्टील का फीनिक्स कैप्सूल तैयार किया, जिसमें एक इंसान के लिए मुश्किल से सांस लेने की जगह थी!",
        "rate": "+2%",
    },
    {
        "id": "beat_06",
        "text": "तेरह अक्टूबर की आधी रात, पहले बचावकर्मी ने अपनी जान दांव पर लगाकर उस संकरे अंधेरे छेद में 700 मीटर नीचे छलांग लगाई!",
        "rate": "+2%",
    },
    {
        "id": "beat_07",
        "text": "और फिर शुरू हुआ चमत्कार—सुपर मारियो ने कैप्सूल से निकलते ही हवा में मुक्का लहराया और पाताल की जीती हुई चट्टानें सबको बांट दीं!",
        "rate": "+2%",
    },
    {
        "id": "beat_08",
        "text": "उनहत्तर दिनों के खौफनाक इंतजार के बाद, सभी 33 खनिकों को बिना किसी खरोंच के जिंदा बाहर निकाल लिया गया—पूरी दुनिया रो पड़ी!",
        "rate": "+2%",
    },
    {
        "id": "beat_09",
        "text": "चिली का यह चमत्कार साबित करता है कि चाहे अंधेरा 700 मीटर गहरा ही क्यों न हो, इंसानी हौसले के आगे पहाड़ भी रास्ता दे देते हैं!",
        "rate": "+2%",
    },
]


async def generate_beat(beat_info: dict) -> None:
    bid = beat_info["id"]
    text = beat_info["text"]
    rate = beat_info["rate"]
    dest_mp3 = out_dir / f"{bid}.mp3"
    print(f"Synthesizing {bid}: {text[:45]}...", flush=True)
    comm = edge_tts.Communicate(text=text, voice="hi-IN-MadhurNeural", rate=rate)
    await comm.save(str(dest_mp3))
    print(f"  ✓ Saved {dest_mp3.name} ({dest_mp3.stat().st_size:,} bytes)", flush=True)


async def main():
    print("=" * 65, flush=True)
    print("🎙️ GENERATING HIGH-RETENTION AUDIO FOR CHILEAN MINERS (9 BEATS)", flush=True)
    print("=" * 65, flush=True)
    for b in BEATS:
        await generate_beat(b)
    print("\n✅ All 9 Chilean miners audio beats generated successfully!", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
