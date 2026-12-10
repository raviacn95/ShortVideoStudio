"""
synthesize_opera_house_voice.py — Strict Rv Audio (1987 Mumbai Opera House Fake CBI Heist)
==========================================================================================
Uses `indian_voice_engine` strictly locked to `Rv Audio` (`strict_rv_only=True`)
via sub-minute parallel ProcessPool OpenVoice v2 + `hrithik_baritone` mastering.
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

OPERA_BEATS = [
    ("beat_01", "उन्नीस मार्च उन्नीस सौ सतासी — मुंबई के सबसे बड़े ज्वेलरी शोरूम में छब्बीस सी-बी-आई अफ़सरों ने रेड डाली। लेकिन तीन घंटे बाद जो पता चला उसने पुलिस के होश उड़ा दिए — उनमें से एक भी अफ़सर असली नहीं था!"),
    ("beat_02", "दो दिन पहले सत्रह मार्च को टाइम्स ऑफ़ इंडिया अख़बार में एक सरकारी विज्ञापन छपा — इंटेलिजेंस और सिक्योरिटी अफ़सरों की अर्जेंट भर्ती, सीधे इंटरव्यू ताज होटल में।"),
    ("beat_03", "सैकड़ों बेरोज़गार ग्रेजुएट्स पहुंचे। नरीमन पॉइंट के मित्तल टावर्स में खुद को सी-बी-आई बॉस मोहन सिंह बताने वाले एक शातिर ने उनमें से छब्बीस लड़के चुन लिए।"),
    ("beat_04", "अठारह मार्च की रात उन सभी को पासपोर्ट फ़ोटो लगे नकली सी-बी-आई आईडी कार्ड मिले — और कहा गया कि अगली सुबह उनका प्रैक्टिकल मॉक रेड टेस्ट होगा।"),
    ("beat_05", "दोपहर सवा दो बजे एक लग्ज़री बस ओपेरा हाउस के टी-बी-ज़ेड शोरूम के बाहर रुकी। सरकारी वर्दी और आईडी देखकर किसी को ज़रा भी शक नहीं हुआ।"),
    ("beat_06", "अंदर घुसते ही मोहन सिंह ने मालिक को नकली सर्च वारंट दिखाया — फ़ोन लाइनें कटवाईं, गार्ड की बंदूक जमा करवाई और गेट पर रेड का बोर्ड लगवा दिया।"),
    ("beat_07", "नए भर्ती छब्बीस लड़के ईमानदारी से पहरा दे रहे थे — जबकि मास्टरमाइंड की टीम चुपचाप असली सोना, हीरे और नकद ब्रीफ़केस में सील कर रही थी।"),
    ("beat_08", "पैंतालीस मिनट में पैंतीस लाख रुपये का सोना और कैश पैक हो गया। फिर उसने कहा — तुम लोग यहीं रुको, मैं पास में दूसरी रेड देखकर आता हूं।"),
    ("beat_09", "बस वापस ताज होटल पहुंची — और वहां से वह अजनबी काली-पीली टैक्सी में बैठा। विले पार्ले की भीड़ में उतरते ही वह हमेशा के लिए गायब हो गया।"),
    ("beat_10", "एक घंटे बाद जब लड़कों ने बाहर जाकर पूछा तब पूरा फ़र्ज़ीवाड़ा खुला। ना उंगलियों के निशान मिले, ना असली नाम — होटल का केरल पता भी जाली निकला।"),
    ("beat_11", "आज भी मुंबई पुलिस की फ़ाइल में यह केस अनसुलझा है — और यही वजह है कि छब्बीस अनजान लड़कों ने अनजाने में भारत की सबसे बड़ी नकली सी-बी-आई रेड डाल दी!"),
]


def main() -> None:
    audio_dir = Path("assets/crime_opera_house_1987/audio")
    work_dir = audio_dir / "rv_audio_work"
    audio_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*78}\n🎙️ Synthesizing 1987 Opera House Heist Narration (Strict Rv Audio)\n{'='*78}")
    texts = [t for _, t in OPERA_BEATS]
    summary = build_indian_voice_track(
        texts,
        work_dir,
        voice_key="rv_audio",
        style="hrithik_baritone",
        engine="auto",
        strict_rv_only=True,
        target_min_duration_s=82.0,
        target_max_duration_s=101.0,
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

    items = [(i, b_id) for i, (b_id, _) in enumerate(OPERA_BEATS)]
    with ThreadPoolExecutor(max_workers=len(OPERA_BEATS)) as pool:
        for idx, b_id, dur in sorted(pool.map(_encode_beat, items), key=lambda x: x[0]):
            print(f"  ✓ {b_id}.mp3 (Rv Audio): {dur:.2f}s")

    shutil.copy2(summary["captions_ass"], audio_dir / "opera_house_indian_captions.ass")
    print(f"\n🎙️ Done: {summary['total_duration_s']:.2f}s | words={len(summary['word_timings'])} | elapsed={summary['elapsed_s']:.1f}s | strict_rv_only=True")


if __name__ == "__main__":
    main()
