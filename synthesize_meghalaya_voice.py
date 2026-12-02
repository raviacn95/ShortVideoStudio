"""
synthesize_meghalaya_voice.py — Strict Rv Audio Narration (Meghalaya Honeymoon Case)
===================================================================================
Uses `indian_voice_engine` strictly locked to `Rv Audio` (`strict_rv_only=True`)
via sub-minute parallel ProcessPool OpenVoice v2 + `hrithik_baritone` mastering:
- 11 investigative beats (~210 Hindi words, ~75-85s)
- Duration-aligned Devanagari ASS karaoke captions (`meghalaya_indian_captions.ass`)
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

MEGHALAYA_BEATS = [
    ("beat_01", "मई 2025 — मेघालय के घने जंगल की गहरी खाई में एक लाश मिली। दुल्हन सत्रह दिन तक गायब थी — पर एक ढाबे ने सारा खेल खोल दिया।"),
    ("beat_02", "ग्यारह मई को इंदौर के राजा रघुवंशी और सोनम की शादी हुई। बीस मई को दोनों हनीमून मनाने शिलांग और सोहरा पहुंचे।"),
    ("beat_03", "नौंगरियाट की वादियों में तेईस मई को दोनों आखिरी बार साथ दिखे। अगली सुबह सोहरा रोड के किनारे उनकी किराए की स्कूटी लावारिस मिली।"),
    ("beat_04", "पूरे देश ने इसे पहाड़ों का दर्दनाक हादसा समझा। मगर दो जून को वेई सावडोंग झरने के नीचे से राजा की लाश बरामद हुई।"),
    ("beat_05", "धारदार हथियार के घाव देखकर मेघालय पुलिस चौंक गई। एस आई टी जांच में खुलासा हुआ — यह हादसा नहीं, चार बार रची गई हत्या की साज़िश थी।"),
    ("beat_06", "पुलिस के मुताबिक गुवाहाटी से सोहरा तक तीन कोशिशें नाकाम रहीं। चौथी बार झरने के पास हमला कर राजा को गहरी खाई में फेंक दिया गया।"),
    ("beat_07", "सबसे बड़ा सवाल था — सत्रह दिन से गायब दुल्हन सोनम कहां है? साइबर सेल ने कॉल रिकॉर्ड और फर्जी नाम से सेव नंबर खंगाले।"),
    ("beat_08", "सी डी आर डेटा ने राज़ खोल दिया — सोनम और परिवार के अकाउंटेंट राज कुशवाहा के बीच सैकड़ों सीक्रेट कॉल और चैट्स पकड़े गए।"),
    ("beat_09", "आरोप है कि शादी से पहले ही तीन भाड़े के हमलावर तय कर लिए गए थे। इस पूरी साज़िश की मास्टरमाइंड सोनम को आरोपी नंबर एक बनाया गया।"),
    ("beat_10", "नौ जून को उत्तर प्रदेश के गाज़ीपुर हाईवे के एक ढाबे से सोनम पकड़ी गई। वहीं इंदौर और यूपी से राज कुशवाहा समेत पांचों आरोपी गिरफ्तार हुए।"),
    ("beat_11", "सात सौ नब्बे पन्नों की चार्जशीट ने साबित कर दिया — हनीमून सिर्फ़ एक जाल था, और सत्रह दिन बाद एक ढाबे ने सारी साज़िश खोल दी।"),
]


def main() -> None:
    audio_dir = Path("assets/crime_meghalaya_honeymoon/audio")
    work_dir = audio_dir / "rv_audio_work"
    audio_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*78}\n🎙️ Synthesizing Meghalaya Narration (Strict Rv Audio Fast Engine)\n{'='*78}")
    texts = [t for _, t in MEGHALAYA_BEATS]
    summary = build_indian_voice_track(
        texts,
        work_dir,
        voice_key="rv_audio",
        style="hrithik_baritone",
        engine="auto",
        strict_rv_only=True,
        target_min_duration_s=76.0,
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
                "-i", str(in_wav), "-af", baritone_eq,
                "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3),
            ],
            check=True,
        )
        dur = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(out_mp3)
        ], text=True).strip())
        return idx, b_id, dur

    with ThreadPoolExecutor(max_workers=len(MEGHALAYA_BEATS)) as pool:
        encoded = sorted(
            pool.map(_encode_beat, [(i, b_id) for i, (b_id, _) in enumerate(MEGHALAYA_BEATS)]),
            key=lambda x: x[0],
        )

    total_dur = 0.0
    for _, b_id, dur in encoded:
        total_dur += dur
        print(f"  ✓ {b_id}.mp3 -> {dur:.2f}s (cum={total_dur:.2f}s)")

    shutil.copy2(summary["captions_ass"], audio_dir / "meghalaya_indian_captions.ass")
    print(f"  ✓ Rv Audio captions: meghalaya_indian_captions.ass ({len(summary['word_timings'])} words)")
    print(f"\n🎉 TOTAL MEGHALAYA RV AUDIO: {total_dur:.2f}s (Target 75-103s)")


if __name__ == "__main__":
    main()
