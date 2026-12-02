"""
audience_genome.py — LangChain-Pattern Audience Genome & Self-Learning Engine
==============================================================================
Maintains 4 persistent learning stores under assets/genome/:
- audience_genome.json
- hook_patterns.json
- thumbnail_patterns.json
- retention_patterns.json
plus self_learning_log.jsonl capturing WHAT was chosen, WHY, and HOW weights evolved.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List


ROOT = Path(__file__).resolve().parents[2]
GENOME_DIR = ROOT / "assets" / "genome"


DEFAULT_GENOME = {
    "space": {
        "best_hooks": {
            "distance_crisis": 9.4,
            "impossible_mission": 9.2,
            "consequence_question": 9.5,
            "human_survival": 9.3,
        },
        "best_thumbnail": {
            "astronaut_earth": 9.6,
            "rover_lidar": 9.5,
            "lander_horizon": 9.4,
        },
        "best_length": 74,
        "best_retention": 9.4,
        "runs_completed": 0,
    }
}

DEFAULT_HOOK_PATTERNS = {
    "top_patterns": [
        {"hook": "EARTH CAN'T HELP", "curiosity": 9.8, "human_stakes": 9.5, "shareability": 9.4, "comments": 9.2},
        {"hook": "AI WORKS ALONE", "curiosity": 9.7, "human_stakes": 9.3, "shareability": 9.5, "comments": 9.4},
        {"hook": "LIVE HERE? 2028", "curiosity": 9.8, "human_stakes": 9.6, "shareability": 9.5, "comments": 9.6},
    ]
}

DEFAULT_THUMB_PATTERNS = {
    "elements": {
        "astronaut_earth": 9.6,
        "rover": 9.2,
        "spacecraft": 8.6,
        "big_number": 9.1,
    }
}

DEFAULT_RETENTION_PATTERNS = {
    "target_duration_sec": 74.0,
    "max_subshot_sec": 4.5,
    "hook_window_sec": 2.0,
    "history": [],
}


class AudienceGenomeEngine:
    def __init__(self, genome_dir: Path = GENOME_DIR):
        self.dir = genome_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self.genome_path = self.dir / "audience_genome.json"
        self.hook_path = self.dir / "hook_patterns.json"
        self.thumb_path = self.dir / "thumbnail_patterns.json"
        self.ret_path = self.dir / "retention_patterns.json"
        self.log_path = self.dir / "self_learning_log.jsonl"

        self.genome = self._load_or_init(self.genome_path, DEFAULT_GENOME)
        self.hook_patterns = self._load_or_init(self.hook_path, DEFAULT_HOOK_PATTERNS)
        self.thumb_patterns = self._load_or_init(self.thumb_path, DEFAULT_THUMB_PATTERNS)
        self.retention_patterns = self._load_or_init(self.ret_path, DEFAULT_RETENTION_PATTERNS)

    @staticmethod
    def _load_or_init(path: Path, default_data: Dict) -> Dict:
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                pass
        path.write_text(json.dumps(default_data, indent=2), encoding="utf-8")
        return json.loads(json.dumps(default_data))

    def recall_niche(self, niche: str = "space") -> Dict:
        return self.genome.get(niche, self.genome["space"])

    def record_self_learning(
        self,
        niche: str,
        topic: str,
        winning_hook: str,
        hook_formula: str,
        hook_score: float,
        cover_elements: List[str],
        cover_score: float,
        duration_sec: float,
        why_choices: List[str],
    ) -> Dict:
        """
        Updates all 4 genome stores using exponential moving average self-learning
        and appends an auditable 'why' trace to self_learning_log.jsonl.
        """
        n_data = self.genome.setdefault(niche, json.loads(json.dumps(DEFAULT_GENOME["space"])))
        old_hook_w = n_data["best_hooks"].get(hook_formula, 9.0)
        new_hook_w = round(old_hook_w * 0.75 + hook_score * 0.25, 2)
        n_data["best_hooks"][hook_formula] = new_hook_w

        # Update best length toward observed tight pacing
        old_len = float(n_data.get("best_length", 74))
        n_data["best_length"] = round(old_len * 0.7 + duration_sec * 0.3, 1)
        n_data["runs_completed"] = int(n_data.get("runs_completed", 0)) + 1

        # Update thumbnail element patterns
        for el in cover_elements:
            cur = self.thumb_patterns["elements"].get(el, 8.5)
            self.thumb_patterns["elements"][el] = round(cur * 0.75 + cover_score * 0.25, 2)

        # Update hook patterns
        self.hook_patterns["top_patterns"].append({
            "hook": winning_hook,
            "formula": hook_formula,
            "score": hook_score,
            "topic": topic,
        })
        self.hook_patterns["top_patterns"] = self.hook_patterns["top_patterns"][-20:]

        # Update retention patterns
        self.retention_patterns["history"].append({
            "topic": topic,
            "duration_sec": round(duration_sec, 2),
            "target_sec": self.retention_patterns["target_duration_sec"],
        })
        self.retention_patterns["history"] = self.retention_patterns["history"][-20:]

        # Persist all 4 files
        self.genome_path.write_text(json.dumps(self.genome, indent=2), encoding="utf-8")
        self.hook_path.write_text(json.dumps(self.hook_patterns, indent=2), encoding="utf-8")
        self.thumb_path.write_text(json.dumps(self.thumb_patterns, indent=2), encoding="utf-8")
        self.ret_path.write_text(json.dumps(self.retention_patterns, indent=2), encoding="utf-8")

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "niche": niche,
            "topic": topic,
            "winning_hook": winning_hook,
            "hook_formula": hook_formula,
            "hook_weight_delta": f"{old_hook_w} -> {new_hook_w}",
            "best_length_updated": n_data["best_length"],
            "cover_score": cover_score,
            "runs_completed": n_data["runs_completed"],
            "why_decisions": why_choices,
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")

        return event


audience_genome = AudienceGenomeEngine()
