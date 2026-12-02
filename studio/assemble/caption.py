from __future__ import annotations

import json
from pathlib import Path


def ai_caption_line(job_dir: Path) -> str:
    path = job_dir / "clips" / "avatar_meta.json"
    if not path.is_file():
        return ""
    meta = json.loads(path.read_text(encoding="utf-8"))
    if not meta.get("ai_generated"):
        return ""
    return str(meta.get("disclosure") or "AI-generated")
