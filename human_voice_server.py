from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
import threading
import time
import wave

import perth
if getattr(perth, "PerthImplicitWatermarker", None) is None:
    perth.PerthImplicitWatermarker = perth.DummyWatermarker

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
import numpy as np
from pydantic import BaseModel
import torch
import uvicorn

app = FastAPI(title="Human-Like Free Voice Clone Server")

# --- Config (Override via env vars) ---
ENGINE = os.getenv("VOICE_ENGINE", "chatterbox").lower()  # "chatterbox" or "indicf5"
VOICE_ID = os.getenv("RV_VOICE_ID", "rv_hindi_clone")
REF_AUDIO = Path(os.getenv("RV_REF_AUDIO", "voice/profiles/rv_hindi/reference_slice.wav"))
REF_TEXT = os.getenv(
    "RV_REF_TEXT",
    "नमस्ते, यह मेरी आवाज़ का सैंपल है।",  # Set to exact Hindi transcript of REF_AUDIO for IndicF5
)
CACHE_DIR = Path("out_vibrant_cartoon/.cache/human_tts")
CACHE_DIR.mkdir(parents=True, exist_ok=True)

_MODEL = None
_LOCK = threading.Lock()


class SpeechRequest(BaseModel):
    model: str = "chatterbox"
    voice: str = VOICE_ID
    input: str
    language: str = "hi"
    response_format: str = "wav"
    speed: float = 1.0
    seed: int | None = 42
    # Documentary confidence & pacing controls (Chatterbox)
    exaggeration: float = 0.65  # 0.5=neutral, 0.65-0.75=confident documentary energy
    cfg_weight: float = 0.35    # Lower (0.3-0.4) = deliberate, crisp documentary pacing


def _float_to_wav_bytes(audio_np: np.ndarray, sr: int) -> bytes:
    wav = np.asarray(audio_np, dtype=np.float32).squeeze()
    wav = np.clip(wav, -1.0, 1.0)
    pcm16 = (wav * 32767.0).astype(np.int16).tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16)
    return buf.getvalue()


@app.on_event("startup")
def load_model_once() -> None:
    global _MODEL
    t0 = time.monotonic()
    if not REF_AUDIO.exists():
        raise RuntimeError(f"Reference audio missing: {REF_AUDIO.resolve()}")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[HumanVoiceServer] Loading '{ENGINE}' on {device} (threads=6)...", flush=True)

    if ENGINE == "indicf5":
        from transformers import AutoModel
        _MODEL = AutoModel.from_pretrained("ai4bharat/IndicF5", trust_remote_code=True)
    else:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        _MODEL = ChatterboxMultilingualTTS.from_pretrained(device=device)
        print(f"[HumanVoiceServer] Pre-computing reference conditionals for {REF_AUDIO}...", flush=True)
        _MODEL.prepare_conditionals(str(REF_AUDIO), exaggeration=0.65)

    print(f"[HumanVoiceServer] Ready in {time.monotonic() - t0:.1f}s | voice_id='{VOICE_ID}'", flush=True)


@app.get("/v1/audio/voices")
def list_voices() -> dict:
    return {
        "voices": [
            {
                "voice_id": VOICE_ID,
                "name": f"RV Clone ({ENGINE})",
                "type": "profile",
                "language": "hi,en",
            }
        ]
    }


@app.post("/v1/audio/speech")
def synthesize(req: SpeechRequest) -> Response:
    if req.voice != VOICE_ID:
        raise HTTPException(status_code=400, detail=f"Unknown voice '{req.voice}'. Expected '{VOICE_ID}'.")

    ref_hash = hashlib.sha256(REF_AUDIO.read_bytes()).hexdigest()[:8]
    cache_key = hashlib.sha256(
        f"{ENGINE}|{ref_hash}|{req.language}|{req.seed}|{req.exaggeration}|{req.cfg_weight}|{req.input}".encode("utf-8")
    ).hexdigest()[:16]
    cache_wav = CACHE_DIR / f"{cache_key}.wav"

    if cache_wav.exists() and cache_wav.stat().st_size > 5000:
        c_bytes = cache_wav.read_bytes()
        pcm = np.frombuffer(c_bytes[44:], dtype=np.int16)
        if len(pcm) > 0 and float(np.max(np.abs(pcm))) / 32768.0 > 0.005:
            return Response(content=c_bytes, media_type="audio/wav")
        else:
            cache_wav.unlink(missing_ok=True)

    t0 = time.monotonic()
    with _LOCK, torch.inference_mode():
        if req.seed is not None and req.seed > 0:
            torch.manual_seed(req.seed)

        if ENGINE == "indicf5":
            audio = _MODEL(req.input, ref_audio_path=str(REF_AUDIO), ref_text=REF_TEXT)
            if audio.dtype == np.int16:
                audio = audio.astype(np.float32) / 32768.0
            wav_bytes = _float_to_wav_bytes(audio, sr=24000)
        else:
            wav_tensor = _MODEL.generate(
                req.input,
                language_id=req.language,
                audio_prompt_path=None,  # Precomputed at startup
                exaggeration=req.exaggeration,
                cfg_weight=req.cfg_weight,
            )
            wav_bytes = _float_to_wav_bytes(wav_tensor.detach().cpu().numpy(), sr=_MODEL.sr)

    pcm = np.frombuffer(wav_bytes[44:], dtype=np.int16)
    if len(pcm) > 0 and float(np.max(np.abs(pcm))) / 32768.0 > 0.005:
        cache_wav.write_bytes(wav_bytes)
    else:
        print(f"[HumanVoiceServer Warning] Generated audio for '{req.input[:30]}' is silent, not caching.", flush=True)

    print(f"[HumanVoiceServer] '{req.input[:34]}...' -> {time.monotonic() - t0:.2f}s ({ENGINE})", flush=True)
    return Response(content=wav_bytes, media_type="audio/wav")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=3900, log_level="warning")
