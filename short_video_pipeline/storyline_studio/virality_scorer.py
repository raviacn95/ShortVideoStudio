"""
virality_scorer.py — 5-Dimension Viral Topic Ranker
===================================================
Scores topics on Velocity, Cross-Platform Convergence, Emotional Trigger,
Visualizability, and Saturation Penalty across documentary, true-crime,
science, tech, and sports niches.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

from short_video_pipeline.storyline_studio.trend_radar import TrendTopic


@dataclass
class ScoredTopic:
    topic: str
    velocity: float
    convergence: float
    emotional_trigger: float
    visualizability: float
    saturation_penalty: float
    total_virality_score: float
    best_takes: List[str]
    niche_hint: str = "cosmic_documentary"


HIGH_EMOTION_KEYWORDS = (
    "moon", "ai", "nuclear", "survive", "secret", "first", "impossible", "deep", "dead",
    "warn", "murder", "arrest", "scam", "fraud", "cracked", "crore", "trap", "police",
)
HIGH_VISUAL_KEYWORDS = (
    "moon", "rocket", "rover", "space", "ocean", "brain", "earth", "city", "reactor",
    "robot", "car", "cctv", "police", "court", "cyber", "sms", "flight", "dam",
)


class ViralityScorer:
    @staticmethod
    def score_topics(topics: List[TrendTopic]) -> List[ScoredTopic]:
        scored: List[ScoredTopic] = []
        for t in topics:
            low = t.topic.lower()
            vel = t.velocity_score
            conv = 9.8 if len(t.platforms) >= 3 else (9.2 if t.convergence_flag else 5.5)
            emo_hits = sum(1 for k in HIGH_EMOTION_KEYWORDS if k in low)
            vis_hits = sum(1 for k in HIGH_VISUAL_KEYWORDS if k in low)
            emo = min(9.8, 6.8 + emo_hits * 1.1)
            vis = min(9.8, 6.5 + vis_hits * 1.1)
            # Polymarket crowd volume validates real attention stakes
            if getattr(t, "polymarket_odds", None):
                emo = min(9.9, emo + 0.6)
            sat = 1.4 if len(t.platforms) > 3 else 0.7

            total = round(
                vel * 0.30 + conv * 0.25 + emo * 0.25 + vis * 0.20 - sat,
                2,
            )
            scored.append(
                ScoredTopic(
                    topic=t.topic,
                    velocity=vel,
                    convergence=conv,
                    emotional_trigger=round(emo, 2),
                    visualizability=round(vis, 2),
                    saturation_penalty=sat,
                    total_virality_score=total,
                    best_takes=t.best_takes,
                    niche_hint=getattr(t, "niche_hint", "cosmic_documentary"),
                )
            )
        scored.sort(key=lambda s: s.total_virality_score, reverse=True)
        return scored


virality_scorer = ViralityScorer()
