from __future__ import annotations

from difflib import SequenceMatcher
import glob
from pathlib import Path
import re
import subprocess
from faster_whisper import WhisperModel
import requests

# Load Whisper model (prefer cached local snapshot)
_snaps = glob.glob(r"C:\Users\ravir\.cache\huggingface\hub\models--Systran--faster-whisper-base\snapshots\*")
if _snaps:
    _ASR = WhisperModel(_snaps[0], device="cpu", compute_type="int8")
else:
    _ASR = WhisperModel("base", device="cpu", compute_type="int8")

HINDI_SPOKEN_MAP = {
    "1909": "उन्नीस सौ नौ",
    "1985": "उन्नीस सौ पचासी",
    "2010": "दो हज़ार दस",
    "100": "सौ",
    "40": "चालीस",
    "IISc": "आई-आई-एस-सी",
    "ISRO": "इसरो",
    "HAL": "एच-ए-एल",
    "UPI": "यू-पी-आई",
    "यूनिकॉर्न्स": "यूनिकॉर्न",
}


def normalize_hindi(text: str) -> str:
    out = text
    for k, v in HINDI_SPOKEN_MAP.items():
        out = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", v, out)
    return re.sub(r"\s+", " ", out).strip()


import numpy as np
import soundfile as sf

def split_clauses(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"[।?!]+", text) if p.strip()]
    clauses: list[str] = []
    for p in parts:
        if "," in p:
            subs = [s.strip() for s in p.split(",") if s.strip()]
            if all(len(s.split()) >= 6 for s in subs):
                for s in subs:
                    if not s.endswith("?") and not s.endswith("।"):
                        s += "।"
                    clauses.append(s)
                continue
        if not p.endswith("?") and not p.endswith("।"):
            p += "।"
        clauses.append(p)
    return clauses


def check_stutter_or_drop(wav_path: Path, expected: str) -> tuple[bool, str]:
    if not wav_path.exists() or wav_path.stat().st_size < 4000:
        return True, "empty_file"

    data, sr = sf.read(str(wav_path), dtype="float32")
    max_amp = float(np.max(np.abs(data)))
    if max_amp < 0.005:
        return True, f"silent_audio({max_amp:.4f})"

    tmp_16k = wav_path.with_suffix(".16k.wav")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(wav_path), "-ar", "16000", "-ac", "1", str(tmp_16k)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        audio, _ = sf.read(str(tmp_16k), dtype="float32")
        segs, _ = _ASR.transcribe(audio, language="hi", initial_prompt="यह शुद्ध हिंदी में वाक्य है।", vad_filter=True)
        heard = " ".join(s.text.strip() for s in segs).strip()
    finally:
        tmp_16k.unlink(missing_ok=True)

    if not heard:
        if max_amp > 0.03:
            return False, "audio_ok_whisper_empty"
        return True, "whisper_empty"

    words = re.findall(r"\S+", heard)
    for i in range(len(words) - 2):
        w1, w2, w3 = words[i].lower(), words[i + 1].lower(), words[i + 2].lower()
        if w1 in {"आई", "ai", "आई-आई"}:
            continue
        if w1 == w2 == w3:
            return True, f"loop_stutter('{w1}')"

    return False, heard


def synthesize_documentary_beat(
    text_hi: str,
    out_wav: Path,
    *,
    base_url: str = "http://127.0.0.1:3900/v1",
    voice_id: str = "rv_hindi_clone",
    exaggeration: float = 0.65,
    cfg_weight: float = 0.35,
    max_retries: int = 3,
) -> Path:
    cleaned = normalize_hindi(text_hi)
    clauses = split_clauses(cleaned)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    clause_files: list[Path] = []

    for ci, clause in enumerate(clauses):
        c_wav = out_wav.parent / f"{out_wav.stem}_c{ci:02d}.wav"
        if c_wav.exists() and c_wav.stat().st_size > 10000:
            bad, reason = check_stutter_or_drop(c_wav, clause)
            if not bad:
                print(f"   [VoiceQA] Reusing cached valid clause {c_wav.name}")
                clause_files.append(c_wav)
                continue

        ok = False
        for attempt in range(max_retries):
            seed = None if attempt == 0 else (101 + attempt * 29)
            r = requests.post(
                f"{base_url.rstrip('/')}/audio/speech",
                json={
                    "voice": voice_id,
                    "input": clause,
                    "language": "hi",
                    "seed": seed,
                    "exaggeration": exaggeration,
                    "cfg_weight": cfg_weight,
                },
                timeout=240.0,
            )
            r.raise_for_status()
            c_wav.write_bytes(r.content)

            bad, reason = check_stutter_or_drop(c_wav, clause)
            if not bad:
                ok = True
                break
            print(f"[VoiceQA] Retry {attempt + 1}/{max_retries} on '{clause}' -> {reason}")

        if not ok:
            print(f"[VoiceQA Warning] Proceeding with last attempt for '{clause}'")
        clause_files.append(c_wav)

    concat_txt = out_wav.parent / f"{out_wav.stem}_concat.txt"
    concat_txt.write_text("".join(f"file '{f.resolve().as_posix()}'\n" for f in clause_files), encoding="utf-8")

    # Confident documentary vocal chain (tightened pauses + studio clarity)
    vocal_fx = (
        "silenceremove=start_periods=1:start_duration=0.04:start_threshold=-42dB:"
        "stop_periods=-1:stop_duration=0.16:stop_threshold=-42dB,"
        "highpass=f=85,"
        "equalizer=f=210:t=q:w=1.2:g=1.5,"
        "equalizer=f=3200:t=q:w=1.3:g=2.2,"
        "acompressor=threshold=-18dB:ratio=2.8:attack=8:release=110:makeup=2,"
        "loudnorm=I=-14:TP=-1.0:LRA=11"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-af", vocal_fx, "-ar", "44100", "-ac", "2", str(out_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return out_wav


def mix_clean_master(beat_wavs: list[Path], out_master: Path, music_bed: Path | None = None) -> Path:
    """Stitches beats and ducks music bed with 120Hz high-pass (kills low hum/drone)."""
    concat_txt = out_master.parent / "beats_concat.txt"
    concat_txt.write_text("".join(f"file '{w.resolve().as_posix()}'\n" for w in beat_wavs), encoding="utf-8")
    narration = out_master.parent / "narration_clean.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-ar", "44100", "-ac", "2", str(narration)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if music_bed and music_bed.exists():
        fc = (
            "[1:a]aloop=loop=-1:size=2e+09,highpass=f=120,volume=-18dB[bed];"
            "[bed][0:a]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=220:makeup=1[duck];"
            "[0:a][duck]amix=inputs=2:duration=first:weights=1.0 0.8[mix];"
            "[mix]loudnorm=I=-14:TP=-1.0:LRA=11[out]"
        )
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(narration), "-i", str(music_bed), "-filter_complex", fc, "-map", "[out]", "-ar", "44100", "-ac", "2", str(out_master)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    else:
        out_master.write_bytes(narration.read_bytes())
    return out_master
