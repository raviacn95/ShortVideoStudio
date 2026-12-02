"""
synthesize_cinevocal_breakthrough_voices.py
Synthesizes authoritative, deep-bass, fast-paced voiceovers for both Moon videos:
- Clean punchy phrasing (zero gap lag)
- Deep bass base (-4Hz to -5Hz pitch floor + 120Hz/240Hz chest punch)
- Brisk tempo (+10% to +14% speed)
- -14.0 LUFS broadcast mastering
"""
import asyncio
from pathlib import Path
from short_video_pipeline.voice.indic_dramatic_prosody_engine import indic_voice_engine

# Topic 1: The First AI Supercomputer on the Moon
AI_MOON_BEATS = [
    ("beat_01", "चांद पर पहला एआई सुपरकंप्यूटर उतरने जा रहा है! तीन लाख चौरासी हज़ार किलोमीटर दूर, क्या होगा जब एआई खुद अपने फैसले लेगा?", "fast_hook"),
    ("beat_02", "धरती और चांद के बीच रेडियो सिग्नल में तीन सेकंड का समय लगता है, लेकिन जब यान छाया में फंसता है, तो संपर्क घंटों कट जाता है!", "authoritative_punchy"),
    ("beat_03", "इसीलिए एस्ट्रोलैब के फ्लिप रोवर पर एचपीई का स्पेस-बोर्न कंप्यूटर लगाया गया है, चांद की ज़मीन पर अब तक का सबसे शक्तिशाली दिमाग!", "authoritative_punchy"),
    ("beat_04", "माइनस एक सौ तीस डिग्री की रात और घातक रेडिएशन के बीच, यह रोवर खुद अपना रास्ता और जोखिम तय करेगा!", "deep_tension"),
    ("beat_05", "थ्री-डी लाइडार और ऑन-बोर्ड लार्ज लैंग्वेज मॉडल की मदद से, यह सुपरकंप्यूटर मिलीसेकंड्स में गड्ढों को पहचानकर खुद मुड़ जाएगा!", "authoritative_punchy"),
    ("beat_06", "चांद के साउथ पोल पर शेकलटन क्रेटर के अंधेरे में, यह एआई रोवर पानी की बर्फ तलाशने के लिए खुद ड्रिलिंग कमांड देगा!", "deep_tension"),
    ("beat_07", "नासा के कमर्शियल लूनर पेलोड मिशन के तहत, बीस अलग-अलग वैज्ञानिक प्रयोग इसी एक एआई सुपरकंप्यूटर के भरोसे चलेंगे!", "authoritative_punchy"),
    ("beat_08", "यह सिर्फ एक रोवर नहीं, चांद पर बनने वाली भावी इंसानी बस्तियों और मार्स मिशन्स के लिए पहला स्वायत्त ऑपरेटर है!", "authoritative_punchy"),
    ("beat_09", "इतिहास में पहली बार, दुनिया का सबसे तेज़ दिमाग धरती पर नहीं, चांद के सन्नाटे में काम कर रहा होगा! क्या एआई ब्रह्मांड संभालेगा?", "deep_tension"),
]

# Topic 2: NASA's Moon Base Plan
NASA_MOON_BEATS = [
    ("beat_01", "नासा अब चांद पर सिर्फ झंडा फहराने नहीं, बल्कि वहां हमेशा के लिए बसने जा रहा है! कैसे बनेगी दूसरे ग्रह पर इंसान की पहली स्थायी बस्ती?", "fast_hook"),
    ("beat_02", "चांद के साउथ पोल पर शेकलटन क्रेटर की चोटियों पर कभी सूरज नहीं डूबता, जबकि क्रेटर की गहराइयों में अरबों टन पानी की बर्फ मौजूद है!", "authoritative_punchy"),
    ("beat_03", "लेकिन चांद की चौदह दिन लंबी अंधेरी रातों में सोलर पैनल काम नहीं करेंगे, इसलिए नासा वहां चालीस किलोवॉट का न्यूक्लियर रिएक्टर लगा रहा है!", "deep_tension"),
    ("beat_04", "चालीस मीटर लंबा स्पेस-एक्स स्टारशिप और ब्लू ओरिजिन लैंडर, हर मिशन में सौ टन से ज़्यादा भारी मशीनरी चांद पर उतारेंगे!", "authoritative_punchy"),
    ("beat_05", "धरती से कंक्रीट ले जाना असंभव है, इसलिए रोबोटिक थ्री-डी प्रिंटर चांद की रेगोलिथ धूल को पिघलाकर रेडिएशन-प्रूफ बंकर तैयार करेंगे!", "authoritative_punchy"),
    ("beat_06", "एस्ट्रोनॉट्स के आने-जाने के लिए जापानी एजेंसी और टोयोटा प्रेशराइज़्ड रोवर बना रहे हैं, जिसमें बिना स्पेस-सूट के हफ्तों रहा जा सकेगा!", "authoritative_punchy"),
    ("beat_07", "वाइपर रोवर पानी की बर्फ को खोदकर निकालेगा, जिससे वहां हाइड्रोजन रॉकेट ईंधन और सांस लेने लायक ऑक्सीजन बनेगी!", "authoritative_punchy"),
    ("beat_08", "चांद का यह बेस कैंप, भविष्य में मंगल ग्रह की तीन साल लंबी यात्राओं के लिए पहला विशाल इंटर-प्लेनेटरी पेट्रोल पंप बनेगा!", "authoritative_punchy"),
    ("beat_09", "यह मानव इतिहास का सबसे बड़ा निर्माण प्रोजेक्ट है! क्या दो हज़ार तीस तक आप और हम चांद से धरती का लाइव नज़ारा देख पाएंगे?", "deep_tension"),
]

async def build_beats(topic_name: str, beats: list, out_dir: Path, voice_name: str):
    print(f"\n{'='*70}\n⚡ Synthesizing Authoritative Deep-Bass Voice ({voice_name}): {topic_name}\n{'='*70}")
    out_dir.mkdir(parents=True, exist_ok=True)
    for b_id, text, mode in beats:
        target_mp3 = out_dir / f"{b_id}.mp3"
        target_wav = out_dir / f"{b_id}_cine.wav"
        await indic_voice_engine.synthesize_cinematic_voice(
            text=text,
            output_path=target_wav,
            voice_mode=mode,
            preferred_provider="indic_free",
            voice_name=voice_name,
        )
        import subprocess
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(target_wav),
            "-c:a", "libmp3lame", "-b:a", "192k",
            str(target_mp3)
        ], check=True)
        print(f"  ✓ {b_id} [{mode} | {voice_name}] -> {target_mp3.name} ({target_mp3.stat().st_size:,} bytes)")

async def main():
    await build_beats(
        "The First AI Supercomputer on the Moon",
        AI_MOON_BEATS,
        Path("assets/ai_moon_supercomputer/audio"),
        voice_name="en-US-AndrewMultilingualNeural",
    )
    await build_beats(
        "NASA's Moon Base Plan",
        NASA_MOON_BEATS,
        Path("assets/nasa_moon_base/audio"),
        voice_name="en-US-BrianMultilingualNeural",
    )
    print("\n🎉 All 18 voiceover beats successfully synthesized with New Baritone Male Voices & Zero-Gap Punch!")

if __name__ == "__main__":
    asyncio.run(main())
