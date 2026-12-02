"""
turbo_2min_producer.py — Sub-2-Minute Complete Short Video Production Pipeline
Delivers full video creation (Voiceover + Kinetic Subtitles + Real Media + Dogreel Finish)
in ~40-60 seconds total.
"""

from __future__ import annotations
import asyncio
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Add project roots
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
V7_DIR = ROOT / "v7"
if str(V7_DIR) not in sys.path:
    sys.path.insert(0, str(V7_DIR))

from v7.studio_plus import pipeline_plus, script_free
from v7.studio_plus.visual_sources import VisualWaterfall
from v7.dogreel_bridge import apply_cinematic_film_finish
from v7.visual_proof_compiler import verify_rendered_mp4
from voice.fast_voice_engine import _synth_single_fast

ARTIFACTS_DIR = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")


def make_turbo_tts_fn(lang: str):
    """Ultra-fast concurrent neural voice generator matching Rv acoustic timbre."""
    voice = "hi-IN-MadhurNeural" if lang.startswith("hi") else "en-IN-PrabhatNeural"
    
    def run(text: str, voice_name: str, out_mp3: Path) -> list[dict]:
        out_wav = out_mp3.with_suffix(".wav")
        words = asyncio.run(_synth_single_fast(text, voice, "-2%", "-2Hz", out_wav))
        subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(out_wav), str(out_mp3)], check=True)
        return words
    return run


def produce_turbo(script_path: str, lang: str, label: str):
    t0 = time.time()
    print(f"\n{'='*70}")
    print(f"[TURBO 2-MIN PRODUCER] Producing {label.upper()} ({lang.upper()})...")
    print(f"{'='*70}\n")
    
    script = script_free.parse_script_file(script_path)
    best_h, meta = script.ranked_hooks()[0]
    blueprint = script.blueprint(best_h)
    
    turbo_tts = make_turbo_tts_fn(lang)
    deps = pipeline_plus.Deps(
        waterfall=VisualWaterfall.default(),
        tts_engine="turbo_rv",
        tts=turbo_tts,
    )
    
    res = pipeline_plus.produce(
        blueprint=blueprint,
        deps=deps,
        lang=lang,
        preset="rv",
        extra={"hook_score": meta.get("score", 90.0)},
    )
    
    raw_mp4 = Path(res["output"])
    raw_time = round(time.time() - t0, 1)
    print(f"[Turbo] Raw MP4 rendered in {raw_time}s -> {raw_mp4.name}")
    
    # Dogreel Film Finish
    final_master = V7_DIR / "output" / f"Bengaluru_Tech_Story_{label}_TurboMaster.mp4"
    apply_cinematic_film_finish(
        input_video_path=str(raw_mp4),
        output_video_path=str(final_master),
        grain=1.8,
        vignette=0.20,
        sat=1.08,
        contrast=0.08,
    )
    
    # Contact Sheet Proof
    proof_jpg = V7_DIR / "output" / f"Bengaluru_Tech_Story_{label}_TurboProof.jpg"
    verify_rendered_mp4(final_master, proof_jpg)
    
    # Copy to artifacts
    if ARTIFACTS_DIR.exists():
        art_mp4 = ARTIFACTS_DIR / final_master.name
        art_jpg = ARTIFACTS_DIR / proof_jpg.name
        shutil.copy2(final_master, art_mp4)
        shutil.copy2(proof_jpg, art_jpg)
        
    total_time = round(time.time() - t0, 1)
    print(f"[Turbo] COMPLETE: {final_master.name} produced in {total_time}s! (Proof: {proof_jpg.name})")
    return final_master, proof_jpg, total_time


if __name__ == "__main__":
    t_global = time.time()
    
    # Produce English in Turbo Mode
    en_script = str(V7_DIR / "batch_scripts" / "script_01_bengaluru_tech_en.json")
    en_master, en_proof, en_t = produce_turbo(en_script, lang="en", label="English")
    
    # Produce Hindi in Turbo Mode
    hi_script = str(V7_DIR / "batch_scripts" / "script_01_bengaluru_tech.json")
    hi_master, hi_proof, hi_t = produce_turbo(hi_script, lang="hi", label="Hindi")
    
    tot = round(time.time() - t_global, 1)
    print(f"\n{'='*70}")
    print(f"[TURBO SUMMARY] BOTH VIDEOS COMPLETED IN {tot}s (Target: < 120s)!")
    print(f"English Video: {en_t}s -> {en_master}")
    print(f"Hindi Video:   {hi_t}s -> {hi_master}")
    print(f"{'='*70}\n")
