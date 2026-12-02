"""
batch_scheduler.py — Automated Nightly Storyline Queue (Skills 1-6 Runner)
==========================================================================
Runs trend_radar -> virality_scorer -> angle_miner -> storyline_architect
-> style_skill_library -> retention_qa and writes ready-to-render JSON scripts
to output/nightly_queue/.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import List

from short_video_pipeline.storyline_studio.angle_miner import angle_miner
from short_video_pipeline.storyline_studio.retention_qa import retention_qa
from short_video_pipeline.storyline_studio.storyline_architect import storyline_architect
from short_video_pipeline.storyline_studio.style_skill_library import style_skill_library
from short_video_pipeline.storyline_studio.trend_radar import trend_radar
from short_video_pipeline.storyline_studio.virality_scorer import virality_scorer


ROOT = Path(__file__).resolve().parents[2]


class BatchScheduler:
    @staticmethod
    def run_nightly_batch(
        top_n: int = 5,
        style_id: str = "cosmic_documentary",
        queue_dir: Path | None = None,
    ) -> List[Path]:
        out_dir = queue_dir or (ROOT / "output" / "nightly_queue")
        out_dir.mkdir(parents=True, exist_ok=True)

        # 1. Trend Radar
        trends = trend_radar.discover_trending(limit=10)
        # 2. Virality Scorer
        shortlist = virality_scorer.score_topics(trends)[:top_n]
        style = style_skill_library.get_preset(style_id)

        written: List[Path] = []
        for idx, item in enumerate(shortlist, start=1):
            # 3. Angle Miner
            angles = angle_miner.mine_angles(item.topic, item.best_takes)
            chosen_angle = angles[0]
            # 4 & 5. Storyline Architect + Style Library
            bp = storyline_architect.build_storyline(item.topic, chosen_angle, style)
            # 6. Retention QA Gate
            qa = retention_qa.validate(bp)
            if not qa.passed:
                continue

            slug = re.sub(r"[^a-z0-9]+", "_", item.topic.lower()).strip("_")[:48]
            out_file = out_dir / f"{idx:02d}_{slug}.json"
            payload = {
                "virality_score": item.total_virality_score,
                "retention_qa_score": qa.score,
                "style_preset": asdict(style),
                "blueprint": asdict(bp),
            }
            out_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            written.append(out_file)

        return written


batch_scheduler = BatchScheduler()
