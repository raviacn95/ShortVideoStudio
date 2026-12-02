"""
anti_slop_critic.py — Design Critique, Caption Linter, Humanizer & 26 Hook Formulas
===================================================================================
Extracts top capabilities from:
- Jakeschincariol/instagram-agent-skill (26 hook formulas, caption linter, humanizer)
- Nutlope/hallmark & pbakaus/impeccable (Anti-AI-slop detector & critique gate)
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List


AI_SLOP_PHRASES = (
    "meanwhile,",
    "in today's fast-paced world",
    "delve deep",
    "dive deep",
    "game-changer",
    "game changer",
    "unlock the secret",
    "tapestry",
    "testament to",
    "let's explore",
    "ever wondered",
)

HOOK_FORMULAS_26 = [
    ("Immediate Crisis Clock", "At {time}, {subject} had zero seconds left."),
    ("Single Point of Failure", "One {tiny_thing} saved {huge_thing} from disaster."),
    ("Hidden Distance Shock", "{distance} away, nobody could hear them scream."),
    ("Absurd Contrast", "How {absurd_thing} nearly triggered {catastrophe}."),
    ("Impossible Blueprint", "They built {impossible_thing} out of {unexpected_material}."),
    ("Time-Capsule Trigger", "Every kid in {year} did this exact thing before {event}."),
    ("Forbidden Number", "Why it took {big_num} just to prove {tiny_truth}."),
    ("Silent Threat", "The warning light nobody on Earth recognized."),
    ("First-Ever Worker", "The first employee at {place} wasn't human."),
    ("Countdown Survival", "{hours} hours left, zero oxygen, one crazy plan."),
    ("Forgotten Genius", "A {age}-year-old remembered what 100 experts forgot."),
    ("Zero-Backup Bet", "No rescue mission exists past {distance}."),
    ("Invisible Ring", "Why America launched {count} pieces of metal into space."),
    ("False Alarm Panic", "A single miswired bell put nuclear jets on the runway."),
    ("Rule-Breaker Proof", "They banned assumptions and started from zero."),
    ("Before-the-Screen Nostalgia", "Before algorithms, we only had paper and red ink."),
    ("Last-Second Recall", "Engines roaring on the runway — stopped by one truck."),
    ("Extreme Thermal Cliff", "How {machine} survives {temp} with zero cooling."),
    ("Permanent Frontier", "Stop visiting. They are building to stay forever."),
    ("Mystery Object Reveal", "Look closely at this tiny switch — it saved 3 lives."),
    ("Public Backlash", "Astronomers called it the worst mistake in orbit."),
    ("Logic Paradox", "Why proving the simplest equation nearly broke math."),
    ("Human Scale", "Compare one astronaut to a 40-meter rocket."),
    ("Signal Lag Trap", "By the time Earth sees the crash, it's already over."),
    ("Holiday Shelf-Life", "Post or share this before December 25 vanishes."),
    ("Question Loops", "And that leaves one question — would you have quit?"),
]


@dataclass
class CritiqueReport:
    passed: bool
    slop_hits: List[str]
    warnings: List[str]


class AntiSlopCritic:
    @staticmethod
    def humanize(text: str) -> str:
        out = text
        replacements = [
            (r"\bMeanwhile,\s*", ""),
            (r"\bIn today's fast-paced world,?\s*", ""),
            (r"\b[Dd]elve deep into\b", "look inside"),
            (r"\b[Dd]ive deep into\b", "look at"),
            (r"\bgame-changer\b", "turning point"),
            (r"\bEver wondered\b", "Think about"),
        ]
        for pat, rep in replacements:
            out = re.sub(pat, rep, out).strip()
        if out:
            out = out[0].upper() + out[1:]
        return re.sub(r"[ \t]{2,}", " ", out)

    @classmethod
    def lint_caption(cls, caption: str, hashtags: List[str]) -> CritiqueReport:
        low = caption.lower()
        slop = [p for p in AI_SLOP_PHRASES if p in low]
        warnings = []
        if len(caption) > 1400:
            warnings.append("Caption exceeds 1400 chars; trim for mobile.")
        if len(hashtags) > 10:
            warnings.append(f"Too many hashtags ({len(hashtags)} > 10); cap at 6-8 focused tags.")
        if "?" not in caption:
            warnings.append("Missing engaging question CTA.")
        return CritiqueReport(passed=(len(slop) == 0 and len(warnings) == 0), slop_hits=slop, warnings=warnings)


anti_slop_critic = AntiSlopCritic()
