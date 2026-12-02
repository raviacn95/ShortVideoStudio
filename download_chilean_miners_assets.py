"""
download_chilean_miners_assets.py
Procures 10 verified real photographs and 2 real video clips for:
"The Rescue of the 33 Chilean Miners"
Using the Visual Evidence Engine & Curated Ground-Truth Database.
"""
from __future__ import annotations

import os
from pathlib import Path
from short_video_pipeline.visual_evidence_engine import evidence_engine

out_dir = Path("assets/chilean_miners")
out_dir.mkdir(parents=True, exist_ok=True)


def main():
    print("=" * 70)
    print("🇨🇱 PROCURING VERIFIED MEDIA: THE RESCUE OF THE 33 CHILEAN MINERS")
    print("=" * 70)

    # 1. Procure through Visual Evidence Engine
    results = evidence_engine.procure_topic_assets("chilean_miners_rescue", out_dir)

    print("\n" + "=" * 70)
    print("Verifying downloaded media assets in assets/chilean_miners:")
    for f in sorted(out_dir.glob("*")):
        if f.is_file():
            print(f"  - {f.name}: {f.stat().st_size:,} bytes")
    print("=" * 70)


if __name__ == "__main__":
    main()
