"""story_agent.py — Storyline Architect & Pacing Agent."""
from __future__ import annotations
from typing import Dict
from short_video_pipeline.audience_intelligence.audience_genome import audience_genome
from short_video_pipeline.storyline_studio.retention_qa import retention_qa
from short_video_pipeline.storyline_studio.storyline_architect import storyline_architect
from short_video_pipeline.storyline_studio.style_skill_library import style_skill_library


class StoryAgent:
    role = "Narrative Arc & Retention Architect"

    @staticmethod
    def design_story(topic: str, angle, style_id: str = "cosmic_documentary", niche: str = "space") -> Dict:
        genome_niche = audience_genome.recall_niche(niche)
        style = style_skill_library.get_preset(style_id)
        bp = storyline_architect.build_storyline(topic, angle, style)
        qa = retention_qa.validate(bp)
        return {
            "blueprint": bp,
            "retention_qa": qa,
            "target_length": genome_niche.get("best_length", 74),
            "why": f"Structured 5-beat arc with target ~{genome_niche.get('best_length', 74)}s from Audience Genome; Retention QA={qa.score}/10.",
        }


story_agent = StoryAgent()
