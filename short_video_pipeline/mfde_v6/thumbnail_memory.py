"""
thumbnail_memory.py — MFDE v6 Empirical Visual Element Memory
=============================================================
Stores and updates visual element performance priors across thumbnail runs
so future generations favor proven high-CTR story elements.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict


ROOT = Path(__file__).resolve().parents[2]
MEMORY_PATH = ROOT / "assets" / "thumbnail_memory.json"

DEFAULT_PRIORS: Dict[str, float] = {
    "spacecraft": 7.2,
    "rover": 9.0,
    "astronaut": 9.1,
    "earth_view": 9.4,
    "human_face": 9.8,
    "big_number": 8.7,
    "metal_box_hardware": 5.8,
}


class ThumbnailMemory:
    def __init__(self, path: Path = MEMORY_PATH):
        self.path = path
        self.scores = self._load()

    def _load(self) -> Dict[str, float]:
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                return {**DEFAULT_PRIORS, **data}
            except Exception:
                pass
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(DEFAULT_PRIORS, indent=2), encoding="utf-8")
        return dict(DEFAULT_PRIORS)

    def get_element_bonus(self, elements: list[str]) -> float:
        vals = [self.scores.get(e, 7.0) for e in elements]
        return round(sum(vals) / max(1, len(vals)), 2)

    def record_outcome(self, elements: list[str], achieved_score: float, lr: float = 0.15) -> None:
        for el in elements:
            cur = self.scores.get(el, 7.5)
            self.scores[el] = round((1.0 - lr) * cur + lr * achieved_score, 2)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.scores, indent=2), encoding="utf-8")


thumbnail_memory = ThumbnailMemory()
