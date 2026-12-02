"""
register_custom_voice.py — Ingests and registers user voice sample for cloned video generation.
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

AUDIO_EXT = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}

def register_voice(sample_path: str | None = None) -> Path:
    profile_dir = Path(__file__).resolve().parent / "voice" / "profiles" / "my_voice"
    profile_dir.mkdir(parents=True, exist_ok=True)
    
    if sample_path:
        src = Path(sample_path)
        if not src.exists():
            raise FileNotFoundError(f"Audio file not found: {src}")
        dest = profile_dir / f"reference{src.suffix.lower()}"
        dest.write_bytes(src.read_bytes())
        print(f"[Voice Registry] Copied sample from {src} -> {dest}")
    
    # Check for audio files in profile_dir
    clips = sorted(p for p in profile_dir.iterdir() if p.suffix.lower() in AUDIO_EXT and p.name != "clean.wav")
    if not clips:
        # Check custom_voice root folder as fallback
        fallback_root = Path(__file__).resolve().parent / "custom_voice"
        clips = sorted(p for p in fallback_root.iterdir() if p.suffix.lower() in AUDIO_EXT and p.name != "clean.wav")
        if clips:
            dest = profile_dir / f"reference{clips[0].suffix.lower()}"
            dest.write_bytes(clips[0].read_bytes())
            clips = [dest]

    if not clips:
        print(f"[Voice Registry] No audio clips found yet. Please place a 30-90s recording in:\n  {profile_dir}")
        return profile_dir

    # Clean and denoise with ffmpeg
    clean_wav = profile_dir / "clean.wav"
    inputs = []
    filter_parts = []
    for i, clip in enumerate(clips):
        inputs += ["-i", str(clip)]
        filter_parts.append(f"[{i}:a]")
    
    concat = "".join(filter_parts) + f"concat=n={len(clips)}:v=0:a=1[a];[a]highpass=f=80,afftdn=nf=-25[out]"
    subprocess.run(
        ["ffmpeg", "-y", *inputs, "-filter_complex", concat, "-map", "[out]", "-ar", "24000", "-ac", "1", str(clean_wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    
    # Probe duration
    dur_str = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(clean_wav)
    ], text=True).strip()
    dur = float(dur_str)

    # Save metadata
    meta = {
        "profile": "my_voice",
        "clean_path": str(clean_wav),
        "duration_s": round(dur, 2),
        "status": "ready"
    }
    (profile_dir / "voice_profile.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[Voice Registry] Successfully prepared profile 'my_voice' ({dur:.1f}s) -> {clean_wav}")
    return clean_wav

if __name__ == "__main__":
    path_arg = sys.argv[1] if len(sys.argv) > 1 else None
    register_voice(path_arg)
