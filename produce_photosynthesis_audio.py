import asyncio
from pathlib import Path
import subprocess
import edge_tts

BEATS = [
    (
        "photo_01_hook",
        "Stop thinking of photosynthesis as just plants making food. Inside every green leaf runs a microscopic two-stage power plant.",
    ),
    (
        "photo_02_equation",
        "Six molecules of carbon dioxide and twelve of water react in sunlight to build one glucose molecule and release six oxygen.",
    ),
    (
        "photo_03_light_rxn",
        "Stage one is the Light Reaction inside thylakoid membranes. Photosystem Two and Photosystem One absorb light and launch electrons along the Z-scheme.",
    ),
    (
        "photo_04_photolysis",
        "Sunlight splits water by photolysis to replace lost electrons, releasing the oxygen we breathe, while charging up A-T-P and N-A-D-P-H.",
    ),
    (
        "photo_05_calvin",
        "Stage two is the Calvin Cycle in the stroma. It needs no direct sunlight—just the A-T-P and N-A-D-P-H from stage one.",
    ),
    (
        "photo_06_rubisco",
        "Here, the enzyme RuBisCO fixes carbon dioxide with five-carbon R-u-B-P, runs carboxylation, reduction, and regeneration, and builds glucose.",
    ),
    (
        "photo_07_checkpoint",
        "Exam checkpoint: making just one glucose takes six full turns of the Calvin Cycle, costing eighteen A-T-P and twelve N-A-D-P-H.",
    ),
    (
        "photo_08_c4_kranz",
        "In hot climates, C-3 plants waste energy on photorespiration. C-4 plants like maize and sugarcane beat this using Kranz anatomy and PEP-case.",
    ),
    (
        "photo_09_outro",
        "Save this for your exam revision, and comment the next Bio chapter you want in sixty seconds!",
    ),
]

VOICE = "en-IN-PrabhatNeural"
RATE = "+7%"


async def generate_beat_audio(beat_id: str, text: str, out_wav: Path) -> Path:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_mp3 = out_wav.with_suffix(".tmp.mp3")
    comm = edge_tts.Communicate(text, VOICE, rate=RATE)
    await comm.save(str(tmp_mp3))

    # Convert to 44.1kHz 16-bit mono WAV with subtle 120Hz high-pass filter
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(tmp_mp3),
            "-af", "highpass=f=120,volume=1.2",
            "-ar", "44100", "-ac", "1",
            str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    tmp_mp3.unlink(missing_ok=True)
    return out_wav


def mix_master(beat_wavs: list[Path], music_bed: Path, out_master_wav: Path) -> Path:
    # 1. Concat all beats with 0.18s silence between them
    concat_list = out_master_wav.parent / "beats_concat.txt"
    silence_wav = out_master_wav.parent / "silence_018.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.18", str(silence_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    with open(concat_list, "w", encoding="utf-8") as f:
        for bw in beat_wavs:
            f.write(f"file '{bw.resolve().as_posix()}'\n")
            f.write(f"file '{silence_wav.resolve().as_posix()}'\n")

    clean_narration = out_master_wav.parent / "narration_full.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(clean_narration)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    # Probe duration
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(clean_narration)],
        capture_output=True, text=True, check=True,
    )
    dur = float(res.stdout.strip())
    print(f"[MasterAudio] Full clean narration duration: {dur:.2f}s")

    # Mix with ducked music bed
    filter_complex = (
        f"[1:a]volume=0.13,atrim=0:{dur + 0.5},afade=t=in:ss=0:d=0.5,afade=t=out:st={dur}:d=0.5[bg];"
        f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2,"
        f"loudnorm=I=-14:LRA=7:TP=-2.0[aout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(clean_narration),
            "-i", str(music_bed),
            "-filter_complex", filter_complex,
            "-map", "[aout]",
            "-ar", "44100",
            str(out_master_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return out_master_wav


async def main():
    audio_dir = Path("out_photosynthesis/audio")
    audio_dir.mkdir(parents=True, exist_ok=True)
    beat_wavs = []
    print("\n--- Generating 9 Photosynthesis Beats with Edge TTS (en-IN-PrabhatNeural) ---")
    for b_id, text in BEATS:
        target = audio_dir / f"{b_id}.wav"
        await generate_beat_audio(b_id, text, target)
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(target)],
            capture_output=True, text=True, check=True,
        )
        bdur = float(res.stdout.strip())
        print(f"  ✓ {b_id}: {bdur:.2f}s")
        beat_wavs.append(target)

    music_bed = Path("v7/music/Inspired.mp3")
    master_wav = audio_dir / "final_master.wav"
    mix_master(beat_wavs, music_bed, master_wav)
    print(f"  ✓ Master audio ready: {master_wav} ({master_wav.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    asyncio.run(main())
