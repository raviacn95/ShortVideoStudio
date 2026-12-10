"""CPU talking still. MuseTalk needs NVIDIA; this PC has Intel UHD.

Pin kept for the license record: c7513c27150a86d8c11222a5058940269fd06196.
The clip is rendered by studio/avatar/cpu_talk.py (YuNet, Apache-2.0).
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from studio.avatar.bundle import write_meta
from studio.avatar.cpu_talk import render_talking_clip
from studio.avatar.gate import require_face
from studio.pipeline import FatalStageError
from studio.voice.consent import ConsentError

PIN = "c7513c27150a86d8c11222a5058940269fd06196"
_AUDIO = Path(__file__).resolve().parents[1] / "assets" / "crime_harshad_1992" / "audio" / "beat_01.mp3"


def weights_ready(path: Path | None) -> bool:
    return bool(path and path.is_dir() and any(path.glob("*.pth")))


def nvidia_present() -> bool:
    return shutil.which("nvidia-smi") is not None


class MuseTalk:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        profile = str(job.params.get("profile") or "")
        try:
            face, consent = require_face(ctx.cfg, profile)
        except ConsentError as exc:
            raise FatalStageError(str(exc)) from exc
        clips: list[str] = []
        if not ctx.dry_run:
            if not _AUDIO.is_file():
                raise FatalStageError("cpu talk refused: host voice audio is missing")
            out = job.dir / "clips" / "talk_01.mp4"
            render_talking_clip(face, _AUDIO, out)
            clips = [out.name]
        write_meta(job, {
            "adapter": "cpu_talk",
            "status": "dry_run" if ctx.dry_run else "cpu_talk",
            "ai_generated": True,
            "consent_hash": consent["signed_hash"],
            "profile": profile,
            "pin": PIN,
            "scenes": [{"file": name} for name in clips],
            "disclosure": "AI-generated",
        })
        return {"meta": "clips/avatar_meta.json"}
