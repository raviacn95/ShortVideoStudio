"""
angle_miner.py — Viral Angle Extraction from Best Takes & Comments
==================================================================
Turns a topic + Best Takes into 4 distinct viral angles:
Contrarian, Consequence/Stakes, Mystery Explainer, Human Scale.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class ViralAngle:
    angle_type: str
    hook_premise: str
    core_tension: str
    target_emotion: str


class AngleMiner:
    @staticmethod
    def mine_angles(topic: str, best_takes: List[str] | None = None) -> List[ViralAngle]:
        take_hint = best_takes[0] if best_takes else topic
        return [
            ViralAngle(
                angle_type="consequence_stakes",
                hook_premise=f"What happens when {topic} operates with zero human backup?",
                core_tension=take_hint,
                target_emotion="awe_and_urgency",
            ),
            ViralAngle(
                angle_type="contrarian",
                hook_premise=f"Everyone thinks {topic} is about hardware — it's actually about survival.",
                core_tension="Hidden bottleneck nobody talks about",
                target_emotion="curiosity_gap",
            ),
            ViralAngle(
                angle_type="mystery_explainer",
                hook_premise=f"Why scientists are racing to solve {topic} before 2028.",
                core_tension="Countdown against physics and extreme environment",
                target_emotion="intrigue",
            ),
            ViralAngle(
                angle_type="human_story",
                hook_premise=f"How {topic} changes life for the first humans on the frontier.",
                core_tension="Human vulnerability vs impossible scale",
                target_emotion="empathy_and_wonder",
            ),
        ]


angle_miner = AngleMiner()
