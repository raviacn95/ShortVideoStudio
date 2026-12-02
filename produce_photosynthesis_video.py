import os
from pathlib import Path
import subprocess
import time

from photosynthesis_cartoon_pipeline import run_photosynthesis_pipeline

def main():
    t_start = time.monotonic()
    out_dir = Path("out_photosynthesis")
    audio_dir = out_dir / "audio"
    artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
    workspace_dir = Path(r"c:\Users\ravir\OneDrive\Music\ShortVideoStudio")

    master_mp4, proof_jpg = run_photosynthesis_pipeline(
        out_dir=out_dir,
        image_search_dirs=[artifact_dir, workspace_dir],
        master_audio_dir=audio_dir,
    )

    # Copy deliverables to root and brain artifact directory
    final_mp4_root = workspace_dir / "Photosynthesis_Class12_NEET_VibrantCartoon_Master.mp4"
    final_proof_root = workspace_dir / "Photosynthesis_Class12_NEET_VibrantCartoon_Proof.jpg"
    final_mp4_brain = artifact_dir / final_mp4_root.name
    final_proof_brain = artifact_dir / final_proof_root.name

    for src, dst in [
        (master_mp4, final_mp4_root), (master_mp4, final_mp4_brain),
        (proof_jpg, final_proof_root), (proof_jpg, final_proof_brain)
    ]:
        dst.write_bytes(src.read_bytes())

    total_time = time.monotonic() - t_start
    print("\n" + "="*75)
    print(f" ALL DONE! Produced in {total_time:.1f} seconds")
    print(f" Video (Workspace): {final_mp4_root.resolve()}")
    print(f" Video (Artifact):  {final_mp4_brain.resolve()}")
    print(f" Proof Sheet:       {final_proof_root.resolve()}")
    print("="*75)

if __name__ == "__main__":
    main()
