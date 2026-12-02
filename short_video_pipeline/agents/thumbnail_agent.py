"""thumbnail_agent.py — MFDE v6 Story-First Thumbnail Agent."""
from __future__ import annotations
from typing import Dict
from short_video_pipeline.mfde_v6 import StoryCoverSpec, story_scene_composer


class ThumbnailAgent:
    role = "Visual Story Cover Director"

    @staticmethod
    def produce_cover(spec: StoryCoverSpec) -> Dict:
        out = story_scene_composer.compose_story_cover(spec)
        return {
            "cover_path": out,
            "why": (
                f"Used Story-First 3-object composition ({', '.join(spec.hero_elements)}) "
                f"with consequence headline '{spec.headline_top} {spec.headline_accent}' and Human Scale (+1.5)."
            ),
        }


thumbnail_agent = ThumbnailAgent()
