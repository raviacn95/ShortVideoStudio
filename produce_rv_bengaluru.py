"""
produce_rv_bengaluru.py — End-to-end production of 'Bengaluru Tech Story'
in English & Hindi using authentic zero-shot cloned voice of Rv.

Parallel Multi-Core Engine + Dogreel Film Finishing.
"""
from __future__ import annotations
import os
import sys
import time
import shutil
from pathlib import Path

# Add project roots
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
V7_DIR = ROOT / "v7"
if str(V7_DIR) not in sys.path:
    sys.path.insert(0, str(V7_DIR))

from v7.studio_plus import pipeline_plus, script_free, tts_free
from v7.studio_plus.visual_sources import VisualWaterfall
from v7.dogreel_bridge import apply_cinematic_film_finish
from v7.visual_proof_compiler import verify_rendered_mp4
from voice.prewarm_hindi_parallel import prewarm_hindi

ARTIFACTS_DIR = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")


def produce_video(script_path: str, lang: str, label: str):
    print(f"\n{'='*70}")
    print(f"[RV BENGALURU PRODUCER] Producing {label.upper()} ({lang.upper()})...")
    print(f"{'='*70}\n")
    
    script = script_free.parse_script_file(script_path)
    best_h, meta = script.ranked_hooks()[0]
    blueprint = script.blueprint(best_h)
    
    tts_fn = tts_free.get("omnivoice", lang)
    deps = pipeline_plus.Deps(
        waterfall=VisualWaterfall.default(),
        tts_engine="omnivoice",
        tts=tts_fn,
    )
    
    res = pipeline_plus.produce(
        blueprint=blueprint,
        deps=deps,
        lang=lang,
        preset="rv",
        extra={"hook_score": meta.get("score", 90.0)},
    )
    
    raw_mp4 = Path(res["output"])
    print(f"[Producer] Rendered raw MP4: {raw_mp4}")
    
    # Apply signature Dogreel film finish
    final_master = V7_DIR / "output" / f"Bengaluru_Tech_Story_{label}_RvVoice_Master.mp4"
    print(f"[Dogreel] Applying 35mm grain, S-curve contrast & vignette -> {final_master.name}...")
    apply_cinematic_film_finish(
        input_video_path=str(raw_mp4),
        output_video_path=str(final_master),
        grain=1.8,
        vignette=0.20,
        sat=1.08,
        contrast=0.08,
    )
    
    # Generate Visual Proof Contact Sheet
    proof_jpg = V7_DIR / "output" / f"Bengaluru_Tech_Story_{label}_RvVoice_Proof.jpg"
    verify_rendered_mp4(final_master, proof_jpg)
    print(f"[QA Gate] Visual Proof Contact Sheet created: {proof_jpg}")
    
    # Stage copies in Artifacts Directory for instant click & play
    if ARTIFACTS_DIR.exists():
        art_mp4 = ARTIFACTS_DIR / final_master.name
        art_jpg = ARTIFACTS_DIR / proof_jpg.name
        shutil.copy2(final_master, art_mp4)
        shutil.copy2(proof_jpg, art_jpg)
        print(f"[Artifacts] Staged master to {art_mp4.name}")
    
    return final_master, proof_jpg


if __name__ == "__main__":
    t0 = time.time()
    
    # 1. Prewarm Hindi in parallel across 3 CPU workers
    print("\n--- PHASE 1: Parallel Prewarming for Hindi Beats ---")
    prewarm_hindi()
    
    # 2. English Master Render (all beats cached!)
    print("\n--- PHASE 2: Rendering English Master Video ---")
    en_script = str(V7_DIR / "batch_scripts" / "script_01_bengaluru_tech_en.json")
    en_master, en_proof = produce_video(en_script, lang="en", label="English")
    
    # 3. Hindi Master Render (all beats cached!)
    print("\n--- PHASE 3: Rendering Hindi Master Video ---")
    hi_script = str(V7_DIR / "batch_scripts" / "script_01_bengaluru_tech.json")
    hi_master, hi_proof = produce_video(hi_script, lang="hi", label="Hindi")
    
    total_elapsed = round(time.time() - t0, 1)
    print(f"\n{'='*70}")
    print(f"[ALL COMPLETED] Produced both English & Hindi Masters in {total_elapsed}s!")
    print(f"English Master: {en_master}")
    print(f"Hindi Master:   {hi_master}")
    print(f"{'='*70}\n")
