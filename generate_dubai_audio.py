"""
generate_dubai_audio.py
Synthesizes 9 high-retention Hindi narration beats using Edge-TTS (hi-IN-MadhurNeural)
for "How Dubai Went From Desert to Global City".
"""
from __future__ import annotations

import asyncio
from pathlib import Path
import edge_tts

out_dir = Path("assets/dubai/audio")
out_dir.mkdir(parents=True, exist_ok=True)

BEATS = [
    {
        "id": "beat_01",
        "text": "पचास साल पहले यहां सिर्फ बंजर रेगिस्तान और कुछ मछुआरों की झोपड़ियां थीं, लेकिन आज दुनिया की सबसे ऊंची और आलीशान इमारतें यहीं खड़ी हैं!",
        "rate": "+2%",
    },
    {
        "id": "beat_02",
        "text": "पूरी दुनिया मानती है कि दुबई को तेल के पैसों ने बनाया है, लेकिन सच यह है कि आज दुबई की कुल अर्थव्यवस्था में तेल का हिस्सा एक परसेंट से भी कम है!",
        "rate": "+2%",
    },
    {
        "id": "beat_03",
        "text": "उन्नीस सौ साठ के दशक में जब लोग इसे बंजर समझते थे, शेख राशिद ने भारी कर्ज लेकर दुबई क्रीक को गहरा करवाया और पहला व्यापारिक बंदरगाह बनाया।",
        "rate": "+2%",
    },
    {
        "id": "beat_04",
        "text": "उन्नीस सौ उन्यासी में रेगिस्तान के बीचों-बीच बना जेबेल अली पोर्ट—जो आज इंसान के इतिहास का सबसे बड़ा मानव-निर्मित बंदरगाह है!",
        "rate": "+2%",
    },
    {
        "id": "beat_05",
        "text": "शेख राशिद का मशहूर कथन था: मेरे दादा ने ऊंट की सवारी की, मैं मर्सिडीज चलाता हूं, लेकिन दूरदर्शिता नहीं रही तो मेरा परपोता फिर ऊंट चलाएगा!",
        "rate": "+2%",
    },
    {
        "id": "beat_06",
        "text": "उन्नीस सौ पचासी में सिर्फ दो किराए के जहाजों से एमिरेट्स एयरलाइन शुरू की गई, जिसने दुबई को पूरी दुनिया का ग्लोबल एविएशन हब बना दिया!",
        "rate": "+2%",
    },
    {
        "id": "beat_07",
        "text": "समुद्र के सीने पर बुर्ज अल अरब का सात-सितारा पाल और अंतरिक्ष से दिखने वाला मानव-निर्मित पाम जुमेराह द्वीप खड़ा कर दिया गया!",
        "rate": "+2%",
    },
    {
        "id": "beat_08",
        "text": "और 828 मीटर ऊंचा बुर्ज खलीफा—जो रेगिस्तान की नरम रेत पर विशालकाय कंक्रीट फ्रिक्शन पाइल्स के दम पर बादलों को छूता है!",
        "rate": "+2%",
    },
    {
        "id": "beat_09",
        "text": "दुबई साबित करता है कि किसी देश की किस्मत जमीन के नीचे छिपे काले सोने से नहीं, बल्कि नेताओं की फौलादी दूरदर्शिता से लिखी जाती है!",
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
    print("🎙️ GENERATING HIGH-RETENTION AUDIO FOR DUBAI (9 BEATS)")
    print("=" * 65)
    for b in BEATS:
        await generate_beat(b)
    print("\n✅ All 9 Dubai audio beats generated successfully!")


if __name__ == "__main__":
    asyncio.run(main())
