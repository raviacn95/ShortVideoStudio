"""
synthesize_apollo13_voice.py — Strict Rv Audio Narration (Apollo 13 Survival Thriller)
======================================================================================
Uses `indian_voice_engine` strictly locked to `Rv Audio` (`strict_rv_only=True`)
via sub-minute parallel ProcessPool OpenVoice v2 + `hrithik_baritone` mastering:
- 11 survival thriller beats (~245 Hindi words, ~85-100s)
- Duration-aligned Devanagari ASS karaoke captions + word_timings JSON
- -14.0 LUFS broadcast mastering (`beat_01.mp3` .. `beat_11.mp3`)
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from short_video_pipeline.voice.indian_voice_engine import (
    build_indian_voice_track,
    get_vocal_eq_chain,
)

APOLLO13_BEATS = [
    ("beat_01", "पृथ्वी से तीन लाख इक्कीस हज़ार किलोमीटर दूर। ऑक्सीजन टैंक फट चुका था और तीनों अंतरिक्ष यात्री घुटने वाले थे — पर नासा ने उनकी जान सिर्फ़ एक गत्ते, डक्ट टेप और जुराब से बचाई।"),
    ("beat_02", "अप्रैल उन्नीस सौ सत्तर में अपोलो तेरह मिशन चांद की तरफ़ बढ़ रहा था। छप्पन घंटे की उड़ान के बाद कंट्रोल रूम ने बस एक स्विच ऑन करके क्रायोजेनिक टैंक हिलाने को कहा।"),
    ("beat_03", "अचानक तेज़ धमाका हुआ और पूरा यान कांप उठा। जैक स्विगर्ट ने ह्यूस्टन को मैसेज भेजा — ह्यूस्टन, वी हैव हैड अ प्रॉब्लम — क्योंकि ऑक्सीजन टैंक नंबर दो फट चुका था।"),
    ("beat_04", "मेन यान ओडिसी तेज़ी से बिजली और ऑक्सीजन खो रहा था। मजबूरी में तीनों यात्रियों को छोटे लूनर मॉड्यूल एक्वेरियस में शिफ्ट होना पड़ा — जो सिर्फ़ दो दिन की लाइफबोट थी।"),
    ("beat_05", "अब साढ़े तीन दिन का सफ़र बाकी था और बिजली को साठ एम्प्स से घटाकर सिर्फ़ बारह एम्प्स पर लाना पड़ा — एक हेयर ड्रायर से भी कम। अंदर तापमान तीन डिग्री सेल्सियस तक गिर गया।"),
    ("beat_06", "तभी एक और मौत सामने खड़ी हो गई — तीन लोगों की सांसों से कार्बन डाइऑक्साइड ज़हरीले स्तर पर पहुंचने लगी। हवा साफ़ करने वाले फ़िल्टर तेज़ी से खत्म हो रहे थे।"),
    ("beat_07", "यहीं इंजीनियरिंग का सबसे बड़ा पेंच फंस गया — मेन यान ओडिसी के फ़िल्टर चौकोर थे, जबकि लूनर मॉड्यूल के फ़िल्टर गोल। चौकोर डिब्बा गोल छेद में फ़िट ही नहीं हो सकता था।"),
    ("beat_08", "ह्यूस्टन में इंजीनियरों ने टेबल पर वही चीज़ें रखीं जो यान में थीं। उन्होंने फ़्लाइट मैनुअल का गत्ता, एक प्लास्टिक बैग, एक जुराब और डक्ट टेप जोड़कर मेलबॉक्स जुगाड़ बनाया और रेडियो पर असेंबल करवाया।"),
    ("beat_09", "सी-ओ-टू गिरते ही अगली चुनौती थी बिना कंप्यूटर के धरती पर लौटना। उन्होंने चांद की ग्रैविटी से स्लिंगशॉट किया और खिड़की से पृथ्वी देखकर मैनुअल इंजन फ़ायर किया।"),
    ("beat_10", "सत्रह अप्रैल को वायुमंडल में सोलह सौ डिग्री की आग ने रेडियो सिग्नल काट दिए। सामान्य ब्लैकआउट तीन मिनट का होता है — पर इस बार चार मिनट सत्ताईस सेकंड तक सन्नाटा रहा।"),
    ("beat_11", "आख़िरकार प्रशांत महासागर में तीनों पैराशूट खुले और करोड़ों लोगों की सांस में सांस आई। यही वजह है कि तीन लाख इक्कीस हज़ार किलोमीटर दूर उनकी जान एक गत्ते और डक्ट टेप ने बचाई।"),
]


def main() -> None:
    audio_dir = Path("assets/apollo13_survival/audio")
    work_dir = audio_dir / "rv_audio_work"
    audio_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*78}\n🎙️ Synthesizing Apollo 13 Narration (Strict Rv Audio Fast Engine)\n{'='*78}")
    texts = [t for _, t in APOLLO13_BEATS]
    summary = build_indian_voice_track(
        texts,
        work_dir,
        voice_key="rv_audio",
        style="hrithik_baritone",
        engine="auto",
        strict_rv_only=True,
        target_min_duration_s=80.0,
        target_max_duration_s=102.0,
    )

    baritone_eq = f"{get_vocal_eq_chain('hrithik_baritone')},loudnorm=I=-14.0:TP=-1.5:LRA=8"

    def _encode_beat(item: tuple[int, str]) -> tuple[int, str, float]:
        idx, b_id = item
        in_wav = work_dir / f"beat_{idx:02d}_master.wav"
        out_mp3 = audio_dir / f"{b_id}.mp3"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(in_wav),
                "-af", baritone_eq,
                "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k",
                str(out_mp3),
            ],
            check=True,
        )
        dur = float(summary["beat_durations_s"][idx])
        return idx, b_id, dur

    items = [(i, b_id) for i, (b_id, _) in enumerate(APOLLO13_BEATS)]
    with ThreadPoolExecutor(max_workers=len(APOLLO13_BEATS)) as pool:
        for idx, b_id, dur in sorted(pool.map(_encode_beat, items), key=lambda x: x[0]):
            print(f"  ✓ {b_id}.mp3 (Rv Audio): {dur:.2f}s")

    shutil.copy2(summary["captions_ass"], audio_dir / "apollo13_indian_captions.ass")
    print(f"\n🎙️ Done: {summary['total_duration_s']:.2f}s | words={len(summary['word_timings'])} | elapsed={summary['elapsed_s']:.1f}s | strict_rv_only=True")


if __name__ == "__main__":
    main()
