"""
generate_nasa_moon_base_audio.py
Synthesizes 9 high-retention Hindi narration beats using Edge-TTS (hi-IN-MadhurNeural)
for "NASA's Moon Base Plan" (Artemis Base Camp, Shackleton Crater, Nuclear Reactor, Starship HLS).
"""
import asyncio
from pathlib import Path
import edge_tts

out_dir = Path("assets/nasa_moon_base/audio")
out_dir.mkdir(parents=True, exist_ok=True)

BEATS = [
    {
        "id": "beat_01",
        "text": "नासा अब चांद पर सिर्फ झंडा फहराने नहीं—बल्कि वहां हमेशा के लिए बसने जा रहा है! कैसे बनेगी दूसरे ग्रह पर इंसान की पहली स्थायी बस्ती?",
        "rate": "+2%",
    },
    {
        "id": "beat_02",
        "text": "चांद के साउथ पोल पर शेकलटन क्रेटर की चोटियों पर कभी सूरज नहीं डूबता, जबकि क्रेटर की गहराइयों में अरबों टन पानी की बर्फीली खदानें मौजूद हैं!",
        "rate": "+2%",
    },
    {
        "id": "beat_03",
        "text": "लेकिन चांद की चौदह दिन लंबी अंधेरी रातों में सोलर पैनल काम नहीं करेंगे—इसलिए नासा वहां चालीस किलोवॉट का न्यूक्लियर रिएक्टर स्थापित कर रहा है!",
        "rate": "+2%",
    },
    {
        "id": "beat_04",
        "text": "चालीस मीटर लंबा स्पेस-एक्स स्टारशिप और ब्लू ओरिजिन का ब्लू मून लैंडर हर मिशन में सौ टन से ज़्यादा भारी मशीनरी चांद पर उतारेंगे!",
        "rate": "+2%",
    },
    {
        "id": "beat_05",
        "text": "धरती से कंक्रीट ले जाना असंभव है, इसलिए विशाल रोबोटिक थ्री-डी प्रिंटर चांद की रेगोलिथ धूल को पिघलाकर रेडिएशन-प्रूफ बंकर तैयार करेंगे!",
        "rate": "+2%",
    },
    {
        "id": "beat_06",
        "text": "एस्ट्रोनॉट्स के आने-जाने के लिए जापानी अंतरिक्ष एजेंसी और टोयोटा प्रेशराइज़्ड रोवर बना रहे हैं—जिसमें बिना स्पेस-सूट के हफ्तों रहा जा सकेगा!",
        "rate": "+2%",
    },
    {
        "id": "beat_07",
        "text": "वाइपर रोवर पानी की बर्फ को खोदकर निकालेगा, जिससे वहां हाइड्रोजन रॉकेट ईंधन और पीने लायक ऑक्सीजन का उत्पादन होगा!",
        "rate": "+2%",
    },
    {
        "id": "beat_08",
        "text": "चांद का यह बेस कैंप भविष्य में मंगल ग्रह की तीन साल लंबी यात्राओं के लिए पहला विशाल इंटर-प्लेनेटरी पेट्रोल पंप साबित होगा!",
        "rate": "+2%",
    },
    {
        "id": "beat_09",
        "text": "यह मानव इतिहास का सबसे बड़ा निर्माण प्रोजेक्ट है! क्या दो हज़ार तीस तक आप और हम चांद से धरती का लाइव नज़ारा देख पाएंगे?",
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
