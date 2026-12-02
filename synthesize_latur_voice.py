"""
synthesize_latur_voice.py — VoiceStudio Indian Voice Narration (Latur 1Cr Case)
=============================================================================
Uses local VoiceStudio (`voicestudio.exe` -> OmniVoice `hi`, `male, middle-aged,
low pitch, indian accent`, seed 1902033251) via `indian_voice_engine`:
- Normalizes Hindi numerals & pauses for crisp Devanagari articulation
- Applies `hrithik_baritone` chest warmth (125 Hz) + 3.1 kHz consonant presence
- Exports duration-aligned karaoke ASS captions (`latur_indian_captions.ass`)
- Masters each beat cleanly to -14.0 LUFS (`beat_01.mp3` .. `beat_11.mp3`)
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

# Tight baritone-paced beats (~210 Hindi words across 11 beats) preserving every fact & suspense break
LATUR_BEATS = [
    ("beat_01", "दिसंबर 2025, लातूर की सुनसान सड़क पर एक कार जली मिली। अंदर लाश और कड़ा — तभी मुर्दे ने एक मैसेज भेजा।"),
    ("beat_02", "औसा रोड पर कार के नंबर से पहचान हुई — फाइनेंस कर्मी गणेश चव्हाण की। सबने इसे दर्दनाक हादसा माना।"),
    ("beat_03", "लेकिन पुलिस जांच में कहानी पलट गई — गणेश पर सत्तावन लाख रुपये का भारी कर्ज़ था।"),
    ("beat_04", "पुलिस के मुताबिक, उसने मौत का नाटक रचा — ताकि परिवार को एक करोड़ रुपये टर्म इंश्योरेंस मिल सके।"),
    ("beat_05", "आरोप है कि उसने राहगीर गोविंद यादव को लिफ्ट दी — कथित हत्या की, और कार में अपना कड़ा रख दिया।"),
    ("beat_06", "फिर कार को आग लगा दी — ताकि जली लाश को पुलिस और परिवार उसी का शरीर समझ लें।"),
    ("beat_07", "मगर लातूर पुलिस को सबूतों पर शक हुआ — साइबर सेल जांच में एक चौंकाने वाला सुराग मिला।"),
    ("beat_08", "अपनी मौत के बाद गणेश जिंदा था — और नए गुप्त नंबर से महिला मित्र को मैसेज भेज रहा था।"),
    ("beat_09", "यही गलती भारी पड़ी — पुलिस ने लाइव लोकेशन कोल्हापुर से विजयदुर्ग तक ट्रेस की।"),
    ("beat_10", "चौबीस घंटे में पुलिस ने गणेश को जिंदा गिरफ्तार किया — और उसने पूरी साज़िश कबूल की।"),
    ("beat_11", "आग ने सबूत मिटाने की कोशिश की — लेकिन एक गुप्त मैसेज ने एक करोड़ रुपये का खेल खोल दिया — और मुर्दा जिंदा पकड़ा गया।"),
]


def main() -> None:
    audio_dir = Path("assets/crime_latur_fake_death/audio")
    work_dir = audio_dir / "rv_audio_work"
    audio_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*78}\n🎙️ Synthesizing Latur Narration (Sub-Minute Parallel Rv Audio Engine)\n{'='*78}")
    texts = [t for _, t in LATUR_BEATS]
    summary = build_indian_voice_track(
        texts,
        work_dir,
        voice_key="rv_audio",
        style="hrithik_baritone",
        engine="auto",
        vs_voice="366cef60",
        vs_instruct="male, middle-aged, low pitch, indian accent",
        vs_speed=1.06,
        vs_seed=1902033251,
        vs_tempo=0.85,
        beat_pause_s=0.35,
        vs_num_step=16,
        target_min_duration_s=75.5,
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

    with ThreadPoolExecutor(max_workers=len(LATUR_BEATS)) as pool:
        encoded = sorted(
            pool.map(_encode_beat, [(i, b_id) for i, (b_id, _) in enumerate(LATUR_BEATS)]),
            key=lambda x: x[0],
        )

    total_dur = 0.0
    for _, b_id, dur in encoded:
        total_dur += dur
        print(f"  ✓ {b_id}.mp3 -> {dur:.2f}s (cum={total_dur:.2f}s)")

    shutil.copy2(summary["captions_ass"], audio_dir / "latur_indian_captions.ass")
    print(f"  ✓ VoiceStudio captions: {(audio_dir / 'latur_indian_captions.ass').name} ({len(summary['word_timings'])} words)")
    print(f"\n🎉 TOTAL LATUR VOICESTUDIO AUDIO: {total_dur:.2f}s (Target <= 103.5s)")


if __name__ == "__main__":
    main()
