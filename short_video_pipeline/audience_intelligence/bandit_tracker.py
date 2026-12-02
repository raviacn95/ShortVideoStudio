"""
bandit_tracker.py — Real-World Post ID + 24h/72h Retention Bandit Updater
===========================================================================
Joins published Instagram/YouTube Post IDs, hook variants, and posting times
to 24h & 72h real watch-time/retention metrics, updating audience_genome.json
using UCB1 multi-armed bandit scoring.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from short_video_pipeline.audience_intelligence.audience_genome import audience_genome


ROOT = Path(__file__).resolve().parents[2]
POSTS_LEDGER = ROOT / "assets" / "genome" / "published_posts.json"


class BanditTracker:
    def __init__(self, ledger_path: Path = POSTS_LEDGER):
        self.path = ledger_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.posts: List[Dict] = self._load()

    def _load(self) -> List[Dict]:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return []

    def _save(self) -> None:
        self.path.write_text(json.dumps(self.posts, indent=2), encoding="utf-8")

    def register_ready_post(
        self,
        post_id: str,
        topic: str,
        niche: str,
        hook_variant: str,
        hook_formula: str,
        recommended_day: int,
        video_file: str,
    ) -> Dict:
        entry = next((p for p in self.posts if p["post_id"] == post_id), None)
        record = {
            "post_id": post_id,
            "topic": topic,
            "niche": niche,
            "hook_variant": hook_variant,
            "hook_formula": hook_formula,
            "recommended_day": recommended_day,
            "video_file": video_file,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "metrics_24h": None,
            "metrics_72h": None,
        }
        if entry:
            entry.update(record)
        else:
            self.posts.append(record)
        self._save()
        return record

    def record_real_metrics(
        self,
        post_id: str,
        window: str,  # "24h" or "72h"
        avg_watch_pct: float,
        ctr_pct: float,
        shares_per_1k: float,
    ) -> Dict:
        """
        Ingests real 24h or 72h performance and updates audience_genome.json
        with UCB1 bandit exploration/exploitation bonus.
        """
        entry = next((p for p in self.posts if p["post_id"] == post_id), None)
        if not entry:
            raise KeyError(f"Post ID '{post_id}' not found in {self.path}")

        real_score = round(
            min(10.0, (avg_watch_pct / 10.0) * 0.55 + (ctr_pct / 4.0) * 0.25 + (shares_per_1k / 5.0) * 0.20),
            2,
        )
        metric_obj = {
            "avg_watch_pct": avg_watch_pct,
            "ctr_pct": ctr_pct,
            "shares_per_1k": shares_per_1k,
            "real_score": real_score,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }
        entry[f"metrics_{window}"] = metric_obj
        self._save()

        # Update Audience Genome with real observed score + UCB1 confidence
        niche = entry["niche"]
        formula = entry["hook_formula"]
        n_data = audience_genome.recall_niche(niche)
        total_runs = max(1, int(n_data.get("runs_completed", 1)))
        cur_w = float(n_data["best_hooks"].get(formula, 9.0))
        ucb_bonus = math.sqrt(2.0 * math.log(total_runs + 1) / max(1, len(self.posts)))
        n_data["best_hooks"][formula] = round(cur_w * 0.6 + real_score * 0.4 + min(0.3, ucb_bonus * 0.1), 2)
        audience_genome.genome_path.write_text(json.dumps(audience_genome.genome, indent=2), encoding="utf-8")
        return {"post_id": post_id, "window": window, "real_score": real_score, "updated_formula_weight": n_data["best_hooks"][formula]}


bandit_tracker = BanditTracker()
