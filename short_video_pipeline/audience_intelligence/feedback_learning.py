"""
feedback_learning.py — Multi-Agent Ultimate Stack & Feedback Loop
=================================================================
Coordinates:
  Audience Memory -> Competitor Mining -> Hook Lab (100 hooks) -> Video/Cover -> Feedback Learning
(CrewAI / Qwen-Agent / AutoGen multi-agent coordination pattern).
"""
from __future__ import annotations

from typing import Dict

from short_video_pipeline.audience_intelligence.audience_memory import audience_memory
from short_video_pipeline.audience_intelligence.competitor_miner import competitor_miner
from short_video_pipeline.audience_intelligence.hook_lab import hook_lab


class UltimateAudienceStack:
    @staticmethod
    def run_pre_production(topic: str, subject_short: str) -> Dict:
        mem = audience_memory.recall_best_strategy(topic)
        bench = competitor_miner.get_benchmarks(topic)
        hooks_100 = hook_lab.generate_and_optimize_100(
            topic=topic,
            subject_short=subject_short,
            formula_weights=mem["formula_scores"],
        )
        winner = hooks_100[0]
        print("\n[AUDIENCE INTELLIGENCE STACK]")
        print(f"  • Audience Memory Recall: Top Formula = '{mem['top_formula']}' (Past Runs = {mem['past_runs_count']})")
        print(f"  • Competitor Benchmark: Niche = {bench.niche}, Target Hook <= {bench.target_hook_words} words")
        print(f"  • Hook Lab (DSPy): Evaluated {len(hooks_100)} hooks -> Winner ({winner.score}/10): \"{winner.text}\"")
        return {
            "memory": mem,
            "benchmark": bench,
            "winning_hook": winner,
            "top_3_hooks": hooks_100[:3],
        }

    @staticmethod
    def record_post_production(
        topic: str,
        winning_hook: str,
        formula: str,
        cover_score: float,
        ctr_pred: float,
        duration_sec: float,
    ) -> None:
        audience_memory.record_video_outcome(
            topic=topic,
            winning_hook=winning_hook,
            formula=formula,
            cover_score=cover_score,
            ctr_pred=ctr_pred,
            duration_sec=duration_sec,
        )
        print(f"  ✓ Feedback Learning Loop updated Audience Memory ({audience_memory.path.name})")


ultimate_audience_stack = UltimateAudienceStack()
