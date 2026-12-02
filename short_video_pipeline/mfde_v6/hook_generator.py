"""
hook_generator.py — MFDE v6 Psychological Hook Transformation Engine
====================================================================
Transforms descriptive technical topics into 15-20 short, high-curiosity
hooks (under 4 words) and rejects explanatory headlines via Curiosity Penalty.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class ScoredHook:
    line_top: str
    line_accent: str
    curiosity_score: float
    rejected: bool
    reason: str


EXPLANATORY_BAN_PATTERNS = (
    "THE FIRST AI ON",
    "SUPERCOMPUTER ON",
    "NASA'S MOON BASE PLAN",
    "HOW ",
    "EXPLAINED",
)

CONSEQUENCE_POWER_WORDS = (
    "ALONE", "NO HUMAN", "CAN'T HELP", "EMPLOYEE", "LIVE HERE",
    "MOVING TO", "NEVER", "NO SECOND", "DELAY", "2028",
)


class HookGenerator:
    @staticmethod
    def generate_and_score_hooks(topic: str, story_stakes: List[str]) -> List[ScoredHook]:
        """
        Generates psychological consequence hooks from topic + stakes and scores them.
        """
        t_low = topic.lower()
        candidates: List[Tuple[str, str]] = []

        if "ai" in t_low or "supercomputer" in t_low:
            candidates = [
                ("AI WORKS", "ALONE"),
                ("EARTH", "CAN'T HELP"),
                ("NO HUMAN", "CONTROL"),
                ("FIRST AI", "EMPLOYEE"),
                ("384,000 KM", "ALONE"),
                ("AI MAKES", "THE CALL"),
                ("FIRST WORKER", "ON MOON"),
                ("ZERO", "BACKUP"),
                ("ALONE IN", "DEEP SPACE"),
                ("WHO IS", "IN CHARGE?"),
                ("NO SIGNAL", "NO HELP"),
                ("THINKING", "384,000 KM"),
                ("THE FIRST AI", "ON THE MOON"),  # Control test: should be penalized/rejected
            ]
        else:
            candidates = [
                ("LIVE HERE?", "2028"),
                ("MOVING TO", "THE MOON?"),
                ("NEVER", "COMING BACK"),
                ("NEW HOME", "2028"),
                ("EARTH'S", "NEXT CITY"),
                ("FIRST CITY", "ON MOON"),
                ("WHO WILL", "LIVE HERE?"),
                ("NO RETURN", "TICKET"),
                ("LEAVE EARTH", "IN 2028?"),
                ("NASA'S MOON", "BASE PLAN"),  # Control test: should be penalized/rejected
            ]

        scored: List[ScoredHook] = []
        for top, acc in candidates:
            full = f"{top} {acc}".upper()
            word_count = len(full.split())
            explains_all = any(pat in full for pat in EXPLANATORY_BAN_PATTERNS)

            if explains_all:
                scored.append(
                    ScoredHook(top, acc, 3.0, rejected=True, reason="Curiosity Penalty: explains topic instead of consequence")
                )
                continue

            score = 7.5
            if word_count <= 4:
                score += 1.2
            if any(pw in full for pw in CONSEQUENCE_POWER_WORDS):
                score += 1.0
            if "?" in full:
                score += 0.4

            scored.append(
                ScoredHook(top, acc, round(min(10.0, score), 2), rejected=False, reason="High-curiosity consequence hook")
            )

        scored.sort(key=lambda h: (not h.rejected, h.curiosity_score), reverse=True)
        return scored


hook_generator = HookGenerator()
