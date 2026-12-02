"""
hook_lab.py — DSPy-Style Hook Lab V2 (100 Hooks -> 5-Axis Evaluation -> Top 10)
===============================================================================
Scores every hook across:
1. Curiosity
2. Novelty
3. Human Stakes
4. Comment Potential
5. Visual Strength
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class HookCandidate:
    text: str
    formula: str
    curiosity: float
    novelty: float
    human_stakes: float
    comment_potential: float
    visual_strength: float
    score: float


CONSEQUENCE_FRAMES = [
    "What happens when {subj} works 384,000 km away with zero human help?",
    "384,000 km from Earth, {subj} has no second chance.",
    "When {subj} fails out there, nobody can save it.",
    "Earth can't help {subj} in time — here's why.",
    "For the first time, {subj} makes life-or-death decisions alone.",
]

IMPOSSIBLE_FRAMES = [
    "Why {subj} is the boldest engineering bet of 2028.",
    "Nobody thought {subj} was possible until now.",
    "Inside the impossible physics behind {subj}.",
    "{subj} is rewriting the rules of space survival.",
    "How {subj} survives conditions that destroy normal machines.",
]

DISTANCE_CRISIS_FRAMES = [
    "A 3-second signal delay could destroy {subj}.",
    "384,000 km away, every millisecond decides survival for {subj}.",
    "14 days of freezing darkness — how {subj} stays alive.",
    "At -130°C, {subj} has one job: don't shut down.",
    "Zero oxygen. Zero rescue. Only {subj}.",
]

CONTRARIAN_FRAMES = [
    "{subj} isn't about rockets — it's about who controls the future.",
    "Everyone missed the real reason behind {subj}.",
    "Forget visiting — {subj} is built to never come back.",
    "The real secret of {subj} isn't hardware, it's autonomy.",
    "Why {subj} changes everything for Earth, not just space.",
]

HUMAN_SURVIVAL_FRAMES = [
    "Would you trust {subj} with the first human colony?",
    "The first worker off Earth isn't human — it's {subj}.",
    "Could humans actually live inside {subj} by 2028?",
    "How {subj} keeps astronauts alive on another world.",
    "The biggest construction project in history starts with {subj}.",
]

MODIFIERS = ["", "Wait — ", "Look closer: ", "Think about it: "]


class HookLab:
    @staticmethod
    def generate_and_optimize_100(
        topic: str,
        subject_short: str,
        formula_weights: Dict[str, float] | None = None,
    ) -> List[HookCandidate]:
        weights = formula_weights or {}
        pools = [
            ("consequence_question", CONSEQUENCE_FRAMES),
            ("impossible_mission", IMPOSSIBLE_FRAMES),
            ("distance_crisis", DISTANCE_CRISIS_FRAMES),
            ("contrarian_reveal", CONTRARIAN_FRAMES),
            ("human_survival", HUMAN_SURVIVAL_FRAMES),
        ]

        candidates: List[HookCandidate] = []
        for formula, templates in pools:
            f_prior = weights.get(formula, 9.0) / 10.0
            for tpl in templates:
                for mod in MODIFIERS:
                    raw = f"{mod}{tpl.format(subj=subject_short)}".strip()
                    low = raw.lower()
                    words = len(raw.split())

                    curiosity = 9.7 if ("?" in raw or "here's why" in low or "alone" in low or "secret" in low) else 8.4
                    novelty = 9.5 if ("first" in low or "2028" in low or "384,000" in low or "-130" in low) else 8.2
                    human_stakes = 9.6 if any(k in low for k in ("human", "alive", "survive", "trust", "colony", "zero rescue")) else 8.3
                    comment_potential = 9.5 if ("?" in raw or "trust" in low or "control" in low) else 8.1
                    visual_strength = 9.4 if any(k in low for k in ("384,000", "darkness", "moon", "rover", "colony", "rockets")) else 8.5

                    len_bonus = 0.3 if words <= 14 else -0.4
                    total = round(
                        min(
                            9.95,
                            (curiosity * 0.25 + novelty * 0.15 + human_stakes * 0.25 + comment_potential * 0.15 + visual_strength * 0.20)
                            * (0.85 + 0.15 * f_prior)
                            + len_bonus,
                        ),
                        2,
                    )
                    candidates.append(
                        HookCandidate(
                            text=raw,
                            formula=formula,
                            curiosity=curiosity,
                            novelty=novelty,
                            human_stakes=human_stakes,
                            comment_potential=comment_potential,
                            visual_strength=visual_strength,
                            score=total,
                        )
                    )

        candidates.sort(key=lambda c: c.score, reverse=True)
        return candidates[:100]


hook_lab = HookLab()
