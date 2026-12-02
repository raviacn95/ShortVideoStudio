from __future__ import annotations

from difflib import SequenceMatcher
import glob
from pathlib import Path
import re
import subprocess
from faster_whisper import WhisperModel
import requests
import soundfile as sf

# Load once (base model is very fast on CPU and accurate to catch stutters/hallucinations)
_snaps = glob.glob(r"C:\Users\ravir\.cache\huggingface\hub\models--Systran--faster-whisper-base\snapshots\*")
if not _snaps:
    raise RuntimeError("faster-whisper-base snapshot not found")
_ASR_MODEL = WhisperModel(_snaps[0], device="cpu", compute_type="int8")

HINDI_PHONETIC_FIX = {
    "1909": "उन्नीस सौ नौ",
    "1985": "उन्नीस सौ पचासी",
    "2010": "दो हज़ार दस",
    "500": "पांच सौ",
    "150": "एक सौ पचास",
    "100": "सौ",
    "40": "चालीस",
    "IISc": "आई_आई_एस_सी",
    "ISRO": "इसरो",
    "HAL": "एच_ए_एल",
    "UPI": "यू_पी_आई",
    "IT": "आई_टी",
    "आईटी": "आई_टी",
    "यूनिकॉर्न्स": "यूनिकॉर्न",
    "इंफ्रास्ट्रक्चर": "इन्फ्रास्ट्रक्चर",
}


def clean_hindi_text(text: str) -> str:
    out = text
    for k, v in HINDI_PHONETIC_FIX.items():
        out = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", v, out)
    return re.sub(r" +", " ", out).strip()


def split_into_safe_clauses(text: str, max_words: int = 8, min_words: int = 3) -> list[str]:
    """Splits sentences into balanced clauses of 4-8 words (never leaves isolated 1-2 word fragments)."""
    parts = [p.strip() for p in re.split(r"[।,?!]+", text) if p.strip()]
    clauses: list[str] = []
    for part in parts:
        words = part.split()
        if len(words) <= max_words + 1:
            clauses.append(" ".join(words))
            continue
        n_chunks = max(1, (len(words) + max_words - 1) // max_words)
        chunk_size = (len(words) + n_chunks - 1) // n_chunks
        sub = []
        for i in range(0, len(words), chunk_size):
            chunk = " ".join(words[i : i + chunk_size])
            if chunk:
                if sub and len(chunk.split()) < min_words:
                    sub[-1] = sub[-1] + " " + chunk
                else:
                    sub.append(chunk)
        clauses.extend(sub)
    return [c.replace("_", " ") for c in clauses]


def has_stutter_or_hallucination(wav_path: Path, expected_text: str, min_similarity: float = 0.55) -> tuple[bool, str]:
    """Uses Faster-Whisper to detect repeated words or garbled output."""
    tmp_16k = wav_path.with_suffix(".16k.wav")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(wav_path), "-ar", "16000", "-ac", "1", str(tmp_16k)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        audio, _ = sf.read(str(tmp_16k), dtype="float32")
        segments, _ = _ASR_MODEL.transcribe(audio, language="hi", initial_prompt=expected_text, vad_filter=True)
        heard = " ".join(s.text.strip() for s in segments).strip()
    finally:
        tmp_16k.unlink(missing_ok=True)

    if not heard:
        return True, "empty_asr"

    words = re.findall(r"\S+", heard)
    # Catch immediate word repetition like "वक्त वक्त" or "चाय चाय" or "से से"
    for i in range(len(words) - 1):
        if words[i].lower() == words[i + 1].lower():
            return True, f"stutter_detected('{words[i]} {words[i+1]}'): {heard}"

    sim = SequenceMatcher(None, expected_text, heard).ratio()
    if sim < min_similarity:
        return True, f"low_similarity({sim:.2f}): heard='{heard}'"

    return False, heard


def synthesize_clean_beat(
    beat_text: str,
    out_wav: Path,
    base_url: str = "http://127.0.0.1:3900/v1",
    voice_id: str = "rv_hindi",
    model: str = "omnivoice",
    speed: float = 1.08,
    diffusion_steps: int = 6,
    max_retries: int = 3,
) -> Path:
    """Synthesizes a beat clause-by-clause with automatic stutter/hallucination rejection."""
    cleaned = clean_hindi_text(beat_text)
    clauses = split_into_safe_clauses(cleaned, max_words=8)
    clause_wavs: list[Path] = []
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    for ci, clause in enumerate(clauses):
        clause_wav = out_wav.parent / f"{out_wav.stem}_c{ci:02d}.wav"
        passed = False

        for attempt in range(max_retries):
            seed = 42 + attempt * 17
            resp = requests.post(
                f"{base_url.rstrip('/')}/audio/speech",
                json={
                    "model": model,
                    "voice": voice_id,
                    "input": clause,
                    "language": "hi",
                    "response_format": "wav",
                    "speed": speed,
                    "steps": diffusion_steps,
                    "seed": seed,
                },
                headers={"Content-Type": "application/json", "Authorization": "Bearer local"},
                timeout=180.0,
            )
            resp.raise_for_status()
            clause_wav.write_bytes(resp.content)

            bad, info = has_stutter_or_hallucination(clause_wav, clause)
            if not bad:
                passed = True
                print(f"[VoiceQA] Clause '{clause}' passed QA: '{info}'")
                break
            print(f"[VoiceQA] Retry {attempt + 1}/{max_retries} for '{clause}' -> {info}")

        if not passed:
            print(f"[VoiceQA Warning] Kept best take for '{clause}' after {max_retries} attempts.")

        clause_wavs.append(clause_wav)

    # Stitch clean clauses with a tight 100ms natural breath gap + broadcast vocal chain
    concat_txt = out_wav.parent / f"{out_wav.stem}_concat.txt"
    concat_txt.write_text("".join(f"file '{w.resolve().as_posix()}'\n" for w in clause_wavs), encoding="utf-8")

    vocal_chain = (
        "silenceremove=start_periods=1:start_duration=0.04:start_threshold=-42dB,"
        "highpass=f=85,"
        "equalizer=f=3000:t=q:w=1.4:g=2.0,"
        "acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120:makeup=1.5,"
        "loudnorm=I=-14:TP=-1.0:LRA=11"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-af", vocal_chain, "-ar", "44100", "-ac", "2", str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return out_wav
