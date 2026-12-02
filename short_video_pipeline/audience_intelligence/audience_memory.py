"""
audience_memory.py — Persistent Creator & Audience Memory (LangChain/LlamaIndex Pattern)
========================================================================================
Stores topic performance, winning hook formulas, and visual element priors
in assets/audience_memory.json so every new video learns from past runs.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List


ROOT = Path(__file__).resolve().parents[2]
MEMORY_FILE = ROOT / "assets" / "audience_memory.json"

DEFAULT_MEMORY = {
    "winning_hook_formulas": {
        "consequence_question": 9.4,
        "distance_or_time_crisis": 9.2,
        "impossible_milestone": 9.0,
        "contrarian_reveal": 8.6,
        "human_survival": 9.3,
    },
    "topic_history": [],
    "best_visual_elements": ["rover", "astronaut", "earth_view", "big_number"],
}


class AudienceMemoryEngine:
    def __init__(self, path: Path = MEMORY_FILE):
        self.path = path
        self.data = self._load()

    def _load(self) -> Dict:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                pass
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(DEFAULT_MEMORY, indent=2), encoding="utf-8")
        return dict(DEFAULT_MEMORY)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")

    def recall_best_strategy(self, topic: str) -> Dict:
        formulas = self.data.get("winning_hook_formulas", DEFAULT_MEMORY["winning_hook_formulas"])
        top_formula = max(formulas.items(), key=lambda kv: kv[1])[0]
        return {
            "top_formula": top_formula,
            "formula_scores": formulas,
            "recommended_visuals": self.data.get("best_visual_elements", DEFAULT_MEMORY["best_visual_elements"]),
            "past_runs_count": len(self.data.get("topic_history", [])),
        }

    def record_video_outcome(
        self,
        topic: str,
        winning_hook: str,
        formula: str,
        cover_score: float,
        ctr_pred: float,
        duration_sec: float,
    ) -> None:
        formulas = self.data.setdefault("winning_hook_formulas", dict(DEFAULT_MEMORY["winning_hook_formulas"]))
        cur = formulas.get(formula, 8.5)
        formulas[formula] = round(cur * 0.8 + cover_score * 0.2, 2)
        self.data.setdefault("topic_history", []).append({
            "topic": topic,
            "winning_hook": winning_hook,
            "formula": formula,
            "cover_score": cover_score,
            "predicted_ctr_pct": ctr_pred,
            "duration_sec": round(duration_sec, 2),
        })
        self.save()


audience_memory = AudienceMemoryEngine()
