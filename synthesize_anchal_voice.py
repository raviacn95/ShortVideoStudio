"""
synthesize_anchal_voice.py — Tight Crime-Reporting Hindi Narration (11 Beats, ~95-101s)
========================================================================================
Sized strictly <= 103s so 100% of the ending & seamless loop finish cleanly within 1:45 (105s).
"""
import asyncio
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from short_video_pipeline.voice.indic_dramatic_prosody_engine import indic_voice_engine

ANCHAL_BEATS = [
    ("beat_01", "उन्नीस साल तक दो कातिल नकली नामों से छिपे रहे। फिर केरल पुलिस ने दो हज़ार छह की एक धुंधली फोटो ए-आई में डाली, और पूरा केस खुल गया।", "fast_hook"),
    ("beat_02", "दस फरवरी दो हज़ार छह को केरल के अंचल में चौबीस साल की रंजिनी और उनकी सत्रह दिन की जुड़वा बच्चियों की घर में हत्या हो गई।", "deep_tension"),
    ("beat_03", "शक पठानकोट में तैनात सैनिक दिविल कुमार पर गया, जिसने जिम्मेदारी से इनकार किया था — और महिला आयोग ने डीएनए टेस्ट का आदेश दिया था।", "authoritative_punchy"),
    ("beat_04", "पुलिस और सीबीआई के मुताबिक, डीएनए टेस्ट से बचने को दिविल और उसके साथी राजेश ने कथित तौर पर ये तिहरा कत्ल किया।", "deep_tension"),
    ("beat_05", "वारदात के बाद दोनों फरार हो गए। मार्च दो हज़ार छह में सेना ने उन्हें भगोड़ा घोषित किया, और अंचल से दोनों गायब हो गए।", "authoritative_punchy"),
    ("beat_06", "मामला सीबीआई को मिला, पर अठारह साल सुराग नहीं लगा। उधर पुडुचेरी में दोनों ने विष्णु और प्रवीण बनकर नई शादी और नई पहचान बना ली।", "deep_tension"),
    ("beat_07", "दो हज़ार चौबीस के अंत में केरल पुलिस की टेक्निकल इंटेलिजेंस ने पुरानी तस्वीरों को ए-आई एज-प्रोग्रेशन सॉफ्टवेयर में डाला।", "fast_hook"),
    ("beat_08", "ए-आई ने उभरते चेहरे का अंदाज़ा लगाया, और रिवर्स इमेज सर्च में तस्वीर फेसबुक की एक शादी की फोटो से पुडुचेरी में मैच हो गई।", "authoritative_punchy"),
    ("beat_09", "केरल पुलिस की इस सूचना पर सीबीआई ने तीन से चार जनवरी दो हज़ार पच्चीस को पुडुचेरी से दिविल कुमार और राजेश को गिरफ्तार कर लिया।", "fast_hook"),
    ("beat_10", "दोनों को एर्नाकुलम की सीजेएम अदालत में पेश कर न्यायिक हिरासत में भेजा गया, जहां अब इस केस का कानूनी ट्रायल चलेगा।", "authoritative_punchy"),
    ("beat_11", "नकली नाम और करीब दो दशक का वक्त भी ए-आई से हार गया — जब एक पुरानी फोटो ने उन्नीस साल बाद भी सच उगल दिया।", "deep_tension"),
]


async def main():
    out_dir = Path("assets/crime_anchal/audio")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n{'='*72}\n🎙️ Synthesizing Timed <=102s Narration: Anchal 19-Year Cold Case\n{'='*72}")
    total_dur = 0.0
    for b_id, text, mode in ANCHAL_BEATS:
        mp3_out = out_dir / f"{b_id}.mp3"
        wav_tmp = out_dir / f"{b_id}_cine.wav"
        await indic_voice_engine.synthesize_cinematic_voice(
            text=text,
            output_path=wav_tmp,
            voice_mode=mode,
            preferred_provider="indic_free",
            voice_name="hi-IN-MadhurNeural",
        )
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(wav_tmp), "-c:a", "libmp3lame", "-b:a", "192k", str(mp3_out)
        ], check=True)
        if wav_tmp.exists():
            wav_tmp.unlink()
        dur = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(mp3_out)
        ], text=True).strip())
        total_dur += dur
        print(f"  ✓ {b_id}.mp3 [{mode}] -> {dur:.2f}s (cum={total_dur:.2f}s)")
        await asyncio.sleep(0.2)

    print(f"\n🎉 TOTAL AUDIO DURATION: {total_dur:.2f}s (Target <= 103.0s)")


if __name__ == "__main__":
    asyncio.run(main())
