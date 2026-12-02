"""hook_agent.py — DSPy Hook Lab V2 Agent."""
from __future__ import annotations
from typing import Dict
from short_video_pipeline.audience_intelligence.audience_genome import audience_genome
from short_video_pipeline.audience_intelligence.hook_lab import hook_lab


class HookAgent:
    role = "DSPy Hook Optimization Specialist"

    @staticmethod
    def optimize_hooks(topic: str, subject_short: str, niche: str = "space") -> Dict:
        genome_niche = audience_genome.recall_niche(niche)
        hooks_100 = hook_lab.generate_and_optimize_100(
            topic=topic,
            subject_short=subject_short,
            formula_weights=genome_niche.get("best_hooks", {}),
        )
        top_10 = hooks_100[:10]
        winner = top_10[0]
        return {
            "winner": winner,
            "top_10": top_10,
            "why": (
                f"Evaluated 100 hooks on Curiosity/Novelty/HumanStakes/Comments/Visuals; "
                f"selected '{winner.formula}' ({winner.score}/10) guided by Audience Genome weights."
            ),
        }


hook_agent = HookAgent()
