"""Shot plan for a remote GPU. Does not run Comfy, AnimateDiff, or CogVideo."""
from __future__ import annotations

import json
from pathlib import Path

from adapters.ipadapter import COMMIT, LICENSE, REPO


def write_plan(dest: Path, reference: Path, shots: list[str], motions: list[str], seed: int) -> Path:
    assert len(shots) == len(motions) and shots
    plan = {
        "character_reference": str(reference),
        "face_reference": str(reference),
        "consistency": {"engine": "ipadapter", "repo": REPO, "commit": COMMIT, "license": LICENSE, "weight": 0.8},
        "motion": {"engine": "animatediff", "repo": "Kosinkadink/ComfyUI-AnimateDiff-Evolved", "license": "Apache-2.0"},
        "image_to_video": {"engine": "cogvideox", "repo": "zai-org/CogVideo", "license": "Apache-2.0"},
        "shots": [
            {"id": index, "prompt": prompt, "motion": motion, "seed": seed + index, "still": f"{index:02d}.jpg"}
            for index, (prompt, motion) in enumerate(zip(shots, motions))
        ],
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(plan), encoding="utf-8")
    return dest
