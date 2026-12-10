"""LLM-free file selection from Alibaba open-code-review.

Pin: alibaba/open-code-review @ 03058127e595517ee064db128c3e9711a8714645
`ocr delegate preview` lists what to review. The host model does the reading.
OCR's own Anthropic/OpenAI provider is not called.
"""
from __future__ import annotations

import shutil
import subprocess
from typing import Any

PIN = "03058127e595517ee064db128c3e9711a8714645"


def preview_command() -> list[str]:
    return ["ocr", "delegate", "preview", "--format", "json"]


def preview_files(timeout_s: float = 30) -> dict[str, Any]:
    if shutil.which("ocr") is None:
        return {"skipped": True, "reason": "ocr is not installed", "pin": PIN}
    try:
        out = subprocess.run(preview_command(), check=True, capture_output=True, text=True, timeout=timeout_s)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"skipped": True, "reason": type(exc).__name__, "pin": PIN}
    return {"skipped": False, "pin": PIN, "preview": out.stdout}


class OpenCodeReview:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        if ctx.dry_run:
            return {"open_code_review": PIN}
        found = preview_files()
        return {"open_code_review": "skipped" if found.get("skipped") else "preview"}
