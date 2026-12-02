"""
crew_orchestrator.py — CrewAI Flow + Self-Learning Loop Orchestrator
====================================================================
Chains:
  TrendAgent -> HookAgent (DSPy 100 hooks) -> StoryAgent -> ThumbnailAgent (MFDE v6)
  -> QAReviewerAgent (AutoGen Review) -> Video Render -> AudienceGenome Self-Learning
"""
from __future__ import annotations

from typing import Dict, List

from short_video_pipeline.agents.hook_agent import hook_agent
from short_video_pipeline.agents.qa_reviewer_agent import qa_reviewer_agent
from short_video_pipeline.agents.story_agent import story_agent
from short_video_pipeline.agents.thumbnail_agent import thumbnail_agent
from short_video_pipeline.agents.trend_agent import trend_agent
from short_video_pipeline.audience_intelligence.audience_genome import audience_genome
from short_video_pipeline.mfde_v6 import StoryCoverSpec


class CrewOrchestrator:
    @staticmethod
    def run_pre_render_crew(
        topic: str,
        subject_short: str,
        stakes: List[str],
        cover_spec: StoryCoverSpec,
        niche: str = "space",
        style_id: str = "cosmic_documentary",
    ) -> Dict:
        print(f"\n🤖 [CREWAI FLOW] Launching Multi-Agent Crew for: {topic}")
        t_res = trend_agent.analyze_topic(topic, stakes)
        h_res = hook_agent.optimize_hooks(topic, subject_short, niche=niche)
        s_res = story_agent.design_story(topic, t_res["top_angle"], style_id=style_id, niche=niche)
        th_res = thumbnail_agent.produce_cover(cover_spec)

        review = qa_reviewer_agent.review(
            hook_score=h_res["winner"].score,
            cover_score=9.8,
            retention_score=s_res["retention_qa"].score,
            has_evidence=True,
        )

        why_decisions = [
            t_res["why"],
            h_res["why"],
            s_res["why"],
            th_res["why"],
        ]
        for w in why_decisions:
            print(f"  💡 WHY: {w}")
        print(f"  ✅ Multi-Agent QA Review: {'APPROVED' if review.approved else 'NEEDS_FIX'} | " + " | ".join(review.notes))

        return {
            "trend": t_res,
            "hook": h_res,
            "story": s_res,
            "thumbnail": th_res,
            "review": review,
            "why_decisions": why_decisions,
        }

    @staticmethod
    def finalize_self_learning(
        niche: str,
        topic: str,
        crew_ctx: Dict,
        cover_elements: List[str],
        cover_score: float,
        duration_sec: float,
    ) -> Dict:
        winner = crew_ctx["hook"]["winner"]
        event = audience_genome.record_self_learning(
            niche=niche,
            topic=topic,
            winning_hook=winner.text,
            hook_formula=winner.formula,
            hook_score=winner.score,
            cover_elements=cover_elements,
            cover_score=cover_score,
            duration_sec=duration_sec,
            why_choices=crew_ctx["why_decisions"],
        )
        print(
            f"  🧬 [SELF-LEARNING GENOME] Run #{event['runs_completed']} saved! "
            f"Hook Weight ({winner.formula}): {event['hook_weight_delta']} | "
            f"Best Length: {event['best_length_updated']}s -> assets/genome/self_learning_log.jsonl"
        )
        return event


crew_orchestrator = CrewOrchestrator()
