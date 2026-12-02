"""trend_agent.py — Qwen-Agent Planning + Trend Radar Agent."""
from __future__ import annotations
from typing import Dict
from short_video_pipeline.audience_intelligence.competitor_miner import competitor_miner
from short_video_pipeline.storyline_studio.angle_miner import angle_miner


class TrendAgent:
    role = "Trend & Competitor Research Specialist"

    @staticmethod
    def analyze_topic(topic: str, stakes: list[str]) -> Dict:
        bench = competitor_miner.get_benchmarks(topic)
        angles = angle_miner.mine_angles(topic, stakes)
        return {
            "benchmark": bench,
            "top_angle": angles[0],
            "all_angles": angles,
            "why": f"Selected '{angles[0].angle_type}' angle to match '{bench.niche}' top-performing pattern ({bench.winning_patterns[0]}).",
        }


trend_agent = TrendAgent()
