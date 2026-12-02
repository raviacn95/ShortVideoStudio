"""
synthesize_enhanced_moon_voices.py — Breakthrough Voice Synthesis Pipeline
==========================================================================
Generates multi-candidate takes for each beat using the new Voice Director & Ranker:
1. Dynamic dramatic contours with micro-pauses
2. Acoustic Quality Ranking (Emotion, Clarity, Pacing, Energy)
3. 120Hz High-Pass Filter + Warmth EQ + Broadcast Mastering to -14.0 LUFS
Zero external cost ($0.00).
"""
import asyncio
from pathlib import Path
from short_video_pipeline.voice.narration_director import narration_director

# Topic 1: The First AI Supercomputer on the Moon
BEATS_AI_MOON = [
    ("beat_01", "चांद पर पहला एआई सुपरकंप्यूटर उतरने जा रहा है! तीन लाख चौरासी हज़ार किलोमीटर दूर—क्या होगा जब एआई बिना इंसान के फैसले लेगा?"),
    ("beat_02", "धरती और चांद के बीच रेडियो सिग्नल को आने-जाने में लगभग तीन सेकंड लगते हैं, लेकिन जब अंतरिक्ष यान छाया में फंसता है, तो संपर्क घंटों कट जाता है!"),
    ("beat_03", "इसीलिए एस्ट्रोलैब के फ्लिप रोवर पर एचपीई का स्पेस-बोर्न कंप्यूटर लगाया गया है—चांद की ज़मीन पर अब तक का सबसे शक्तिशाली दिमाग!"),
    ("beat_04", "माइनस एक सौ तीस डिग्री की बर्फीली रात और घातक सोलर रेडिएशन के बीच, यह रोवर खुद अपना रास्ता और जोखिम तय करेगा!"),
    ("beat_05", "थ्री-डी लाइडार और ऑन-बोर्ड लार्ज लैंग्वेज मॉडल की मदद से, यह सुपरकंप्यूटर मिलीसेकंड्स में गड्ढों और पत्थरों को पहचानकर खुद मुड़ जाएगा!"),
    ("beat_06", "चांद के साउथ पोल पर शेकलटन क्रेटर के गहरे अंधेरे में, यह एआई रोवर पानी की बर्फ तलाशने के लिए खुद ड्रिलिंग कमांड देगा!"),
    ("beat_07", "नासा के कमर्शियल लूनर पेलोड मिशन के तहत बीस अलग-अलग वैज्ञानिक प्रयोग इसी एक एआई सुपरकंप्यूटर के भरोसे चलेंगे!"),
    ("beat_08", "यह सिर्फ एक रोवर नहीं—चांद पर बनने वाली भावी इंसानी बस्तियों और मार्स मिशन्स के लिए पहला स्वायत्त डिजिटल ऑपरेटर है!"),
    ("beat_09", "इतिहास में पहली बार, दुनिया का सबसे तेज़ दिमाग धरती पर नहीं—चांद के सन्नाटे में काम कर रहा होगा! क्या एआई ब्रह्मांड संभालेगा?"),
]

# Topic 2: NASA's Moon Base Plan
BEATS_NASA_MOON = [
    ("beat_01", "नासा अब चांद पर सिर्फ झंडा फहराने नहीं—बल्कि वहां हमेशा के लिए बसने जा रहा है! कैसे बनेगी दूसरे ग्रह पर इंसान की पहली स्थायी बस्ती?"),
    ("beat_02", "चांद के साउथ पोल पर शेकलटन क्रेटर की चोटियों पर कभी सूरज नहीं डूबता, जबकि क्रेटर की गहराइयों में अरबों टन पानी की बर्फीली खदानें मौजूद हैं!"),
    ("beat_03", "लेकिन चांद की चौदह दिन लंबी अंधेरी रातों में सोलर पैनल काम नहीं करेंगे—इसलिए नासा वहां चालीस किलोवॉट का न्यूक्लियर रिएक्टर स्थापित कर रहा है!"),
    ("beat_04", "चालीस मीटर लंबा स्पेस-एक्स स्टारशिप और ब्लू ओरिजिन का ब्लू मून लैंडर हर मिशन में सौ टन से ज़्यादा भारी मशीनरी चांद पर उतारेंगे!"),
    ("beat_05", "धरती से कंक्रीट ले जाना असंभव है, इसलिए विशाल रोबोटिक थ्री-डी प्रिंटर चांद की रेगोलिथ धूल को पिघलाकर रेडिएशन-प्रूफ बंकर तैयार करेंगे!"),
    ("beat_06", "एस्ट्रोनॉट्स के आने-जाने के लिए जापानी अंतरिक्ष एजेंसी और टोयोटा प्रेशराइज़्ड रोवर बना रहे हैं—जिसमें बिना स्पेस-सूट के हफ्तों रहा जा सकेगा!"),
    ("beat_07", "वाइपर रोवर पानी की बर्फ को खोदकर निकालेगा, जिससे वहां हाइड्रोजन रॉकेट ईंधन और पीने लायक ऑक्सीजन का उत्पादन होगा!"),
    ("beat_08", "चांद का यह बेस कैंप भविष्य में मंगल ग्रह की तीन साल लंबी यात्राओं के लिए पहला विशाल इंटर-प्लेनेटरी पेट्रोल पंप साबित होगा!"),
    ("beat_09", "यह मानव इतिहास का सबसे बड़ा निर्माण प्रोजेक्ट है! क्या दो हज़ार तीस तक आप और हम चांद से धरती का लाइव नज़ारा देख पाएंगे?"),
]

async def process_topic(topic_name: str, beats: list, out_dir: Path):
    print(f"\n{'='*70}\n🎙️ Synthesizing & Ranking Audio Takes for: {topic_name}\n{'='*70}")
    for b_id, text in beats:
        res = await narration_director.direct_beat_narration(b_id, text, out_dir)
        # Copy winning master to the beat mp3 path used by production pipeline
        target_mp3 = out_dir / f"{b_id}.mp3"
        # Convert winning wav to target mp3
        import subprocess
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(res.master_audio_path),
            "-c:a", "libmp3lame", "-b:a", "192k",
            str(target_mp3)
        ], check=True)
        print(f"  ✓ {b_id}: Winner '{res.selected_provider}' (Composite Score: {res.winning_score.composite_rank_score:.1f}/100) -> {target_mp3.name}")

async def main():
    await process_topic("The First AI Supercomputer on the Moon", BEATS_AI_MOON, Path("assets/ai_moon_supercomputer/audio"))
    await process_topic("NASA's Moon Base Plan", BEATS_NASA_MOON, Path("assets/nasa_moon_base/audio"))
    print("\n🎉 All voiceover beats upgraded and mastered with Voice Director & Ranker!")

if __name__ == "__main__":
    asyncio.run(main())
