from __future__ import annotations

import os
from pathlib import Path
import subprocess
import time

from human_voice_client import synthesize_documentary_beat, mix_clean_master
from vibrant_cartoon_pipeline import run_vibrant_cartoon_pipeline, generate_proof_sheet

BEATS = [
    ("hook", "00_hook_pro.wav", "एक वक्त था जब बेंगलुरु को सिर्फ गार्डन सिटी कहा जाता था, फिर यह भारत का टेक कैपिटल कैसे बन गया?"),
    ("roots", "01_roots_pro.wav", "1909 में IISc और बाद में ISRO व HAL ने इस शहर को देश के सबसे कुशल वैज्ञानिक और इंजीनियर दिए।"),
    ("struggle", "02_struggle_pro.wav", "भयानक ट्रैफिक जाम और ग्लोबल कॉम्पिटिशन हर साल इस शहर के इन्फ्रास्ट्रक्चर की कड़ी परीक्षा लेते हैं।"),
    ("it_boom", "03_it_boom_pro.wav", "इसके बावजूद 1985 में टेक्सास इंस्ट्रूमेंट्स और इंफोसिस ने इलेक्ट्रॉनिक सिटी में सॉफ्टवेयर क्रांति की नींव रखी।"),
    ("startups", "04_startups_pro.wav", "2010 के बाद फ्लिपकार्ट, स्विगी और ज़ोमैटो जैसी कंपनियों ने लोकल कोड लिखकर बड़े यूनिकॉर्न खड़े किए।"),
    ("unicorns", "05_unicorns_pro.wav", "आज भारत के 100 से ज्यादा यूनिकॉर्न्स में से 40 से अधिक इसी शहर की गलियों और कैफे से शुरू हुए हैं।"),
    ("global_hub", "06_global_hub_pro.wav", "UPI और डिजिटल इन्फ्रास्ट्रक्चर की बदौलत आज बेंगलुरु सिलिकॉन वैली को सीधी टक्कर देने वाला ग्लोबल हब है।"),
    ("outro", "07_outro_pro.wav", "सड़कों पर ट्रैफिक भले ही रुका हो, लेकिन यहां हर मिनट नया कोड लिखा जा रहा है। क्या कोई शहर यह ताज छीन पाएगा?"),
]


def run_full_chatterbox_production():
    t_start = time.monotonic()
    out_dir = Path("out_vibrant_cartoon_human_voice")
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "="*75)
    print(" BENGALURU TECH STORY — CHATTERBOX HUMAN-VOICE PRODUCTION")
    print(" Free Open-Source 500M Model | -14 LUFS Clean Mastering | Studio Ghibli Video")
    print("="*75)

    # 1. Synthesize all 8 beats using Chatterbox-Multilingual
    print("\n[Step 1/3] Synthesizing 8 Hindi documentary beats with Chatterbox backend...")
    beat_wavs: list[Path] = []
    for b_id, stem_name, text in BEATS:
        target_wav = audio_dir / stem_name
        if target_wav.exists() and target_wav.stat().st_size > 100000:
            print(f"\n>> Beat already exists and valid: {stem_name} ({target_wav.stat().st_size / 1024:.1f} KB)")
            beat_wavs.append(target_wav)
            continue

        print(f"\n>> Synthesizing Beat: {stem_name}...")
        synthesize_documentary_beat(
            text_hi=text,
            out_wav=target_wav,
            exaggeration=0.68,
            cfg_weight=0.35,
            max_retries=3,
        )
        beat_wavs.append(target_wav)
        print(f"   ✓ Generated: {target_wav.name} ({target_wav.stat().st_size / 1024:.1f} KB)")

    # 2. Mix with music bed and 120Hz high-pass filter
    print("\n[Step 2/3] Mixing narration with ducked music bed (-14 LUFS)...")
    music_bed = Path("v7/music/Inspired.mp3")
    final_master_wav = audio_dir / "final_master.wav"
    mix_clean_master(beat_wavs, final_master_wav, music_bed=music_bed)
    print(f"   ✓ Final Master Audio: {final_master_wav.name} ({final_master_wav.stat().st_size / 1024:.1f} KB)")

    # 3. Render 16 Studio Cartoon Sub-Shots with Intel QSV & Mux
    print("\n[Step 3/3] Rendering 16 Vibrant Studio Cartoon Sub-Shots with Intel QSV...")
    artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
    workspace_dir = Path(r"c:\Users\ravir\OneDrive\Music\ShortVideoStudio")

    master_mp4, proof_jpg = run_vibrant_cartoon_pipeline(
        out_dir=out_dir,
        image_search_dirs=[artifact_dir, workspace_dir],
        master_audio_dir=audio_dir,
    )

    # Copy deliverables to root and brain artifact directory
    final_mp4_root = Path("Bengaluru_Tech_Story_Hindi_VibrantCartoon_HumanVoice_Master.mp4")
    final_proof_root = Path("Bengaluru_Tech_Story_Hindi_VibrantCartoon_HumanVoice_Proof.jpg")
    final_mp4_brain = artifact_dir / final_mp4_root.name
    final_proof_brain = artifact_dir / final_proof_root.name

    for src, dst in [(master_mp4, final_mp4_root), (master_mp4, final_mp4_brain),
                     (proof_jpg, final_proof_root), (proof_jpg, final_proof_brain)]:
        dst.write_bytes(src.read_bytes())

    total_time = time.monotonic() - t_start
    print("\n" + "="*75)
    print(f" ALL DONE! Produced in {total_time:.1f} seconds")
    print(f" Video (Workspace): {final_mp4_root.resolve()}")
    print(f" Video (Artifact):  {final_mp4_brain.resolve()}")
    print(f" Proof Sheet:       {final_proof_root.resolve()}")
    print("="*75)


if __name__ == "__main__":
    run_full_chatterbox_production()
