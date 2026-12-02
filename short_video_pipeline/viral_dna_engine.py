"""
viral_dna_engine.py — Viral DNA & Pre-Render Retention Scoring Engine
Evaluates 6 core viral pillars before rendering:
1. Hook Strength
2. Curiosity Gap
3. Shareability
4. Comment Trigger
5. Retention Prediction
6. Emotional Intensity
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BANNED_INTRO_PATTERNS = [
    r"did you know",
    r"in this video",
    r"hello friends",
    r"welcome back",
    r"let'?s dive",
    r"stay tuned",
    r"like and subscribe",
    r"don'?t forget to",
    r"link in bio",
    r"aaj hum baat karenge",
    r"namaskar dosto",
]

EMOTION_KEYWORDS = {
    "shock": ["impossible", "shocking", "shattered", "disaster", "fatal", "unbelievable", "खतरनाक", "हैरान", "तबाह"],
    "mystery": ["secret", "hidden", "nobody knows", "conspiracy", "unsolved", "रहस्य", "गायब", "अनसुलझा"],
    "triumph": ["miracle", "history", "legend", "record", "champion", "prodigy", "इतिहास", "चमत्कार", "रिकॉर्ड"],
    "struggle": ["poverty", "sold everything", "tears", "blood and sweat", "struggle", "भूख", "संघर्ष", "कुर्बानी"],
}

NUMERIC_PATTERNS = [
    r"\d+\s*(?:crore|cr|lakh|million|billion|tonne|ton|psi|volt|v|km|mph|ball|balls|year|years|साल|करोड़|गेंदों|गेदों)",
    r"(?:तेरह|चौदह|पंद्रह|सोलह|सत्रह|अट्ठारह|अट्ठावन|सौ|हज़ार|लाख|करोड़)\s*(?:साल|वर्ष|गेंदों|लाख|करोड़|रुपये)?",
    r"₹\s*[\d\.]+",
    r"\$[\d\.]+",
    r"-?\d+°[CcFf]",
    r"\d+/\d+",
]

LOOP_ENDING_PATTERNS = [
    r"is the reason why",
    r"is why",
    r"that is how",
    r"and that is exactly",
    r"यही वजह है",
    r"यही कारण है",
    r"इस नियम की वजह से",
    r"और ऐसे ही शुरू हुआ",
]


@dataclass
class ViralPillarScore:
    name: str
    score: float
    weight: float
    feedback: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class ViralScoreCard:
    overall_score: float
    grade: str  # A+, A, B, C
    status: str  # VIRAL_CERTIFIED_EXCEPTIONAL, PRODUCTION_READY, NEEDS_OPTIMIZATION, REJECTED
    cleared_for_render: bool
    pillars: dict[str, ViralPillarScore]
    actionable_suggestions: list[str]
    topic: str = ""

    def summary_markdown(self) -> str:
        lines = [
            f"### Viral DNA ScoreCard: {self.topic or 'Untitled Short'}",
            f"**Overall Viral Score:** `{self.overall_score:.1f}/100` | **Grade:** `{self.grade}` ({self.status})",
            f"**Render Clearance:** {'✅ APPROVED' if self.cleared_for_render else '🛑 REJECTED / NEEDS OPTIMIZATION'}",
            "",
            "| Pillar | Score | Weight | Verdict |",
            "|---|---|---|---|",
        ]
        for name, p in self.pillars.items():
            lines.append(f"| {p.name} | `{p.score:.1f}` | `{int(p.weight*100)}%` | {p.feedback} |")
        lines.append("")
        if self.actionable_suggestions:
            lines.append("**Optimization Suggestions Before Rendering:**")
            for s in self.actionable_suggestions:
                lines.append(f"- 💡 {s}")
        return "\n".join(lines)


class ViralDNAEngine:
    def __init__(self):
        pass

    def evaluate_script(self, script_beats: list[dict[str, Any]], topic: str = "") -> ViralScoreCard:
        """Evaluates script beats across all 6 viral pillars."""
        full_text = " ".join(b.get("text", "") or b.get("narration", "") for b in script_beats)
        beat_texts = [(b.get("text", "") or b.get("narration", "")).strip() for b in script_beats]
        first_beat = beat_texts[0] if beat_texts else ""
        last_beat = beat_texts[-1] if beat_texts else ""

        suggestions: list[str] = []

        # 1. Hook Strength (25%)
        hook_score, hook_fb, hook_details = self._score_hook_strength(first_beat)
        if hook_score < 80.0:
            suggestions.append("Hook: Strengthen first 1.5s with a paradox, shocking number, or immediate question.")

        # 2. Curiosity Gap (20%)
        curiosity_score, curiosity_fb, cur_details = self._score_curiosity_gap(beat_texts)
        if curiosity_score < 80.0:
            suggestions.append("Curiosity Gap: Withhold the main punchline until the reveal beat; deepen the open loop.")

        # 3. Shareability (15%)
        share_score, share_fb, share_details = self._score_shareability(full_text)
        if share_score < 75.0:
            suggestions.append("Shareability: Add an extreme counter-intuitive fact or awe-inspiring human achievement.")

        # 4. Comment Trigger (15%)
        comment_score, comment_fb, com_details = self._score_comment_trigger(full_text)
        if comment_score < 75.0:
            suggestions.append("Comment Velocity: Introduce a subtle debate point or ask audience for their verdict.")

        # 5. Retention Prediction (15%)
        retention_score, ret_fb, ret_details = self._score_retention_prediction(script_beats, last_beat)
        if retention_score < 80.0:
            suggestions.append("Retention: Add a seamless infinite loop ending and ensure cuts are under 4.5s.")

        # 6. Emotional Intensity (10%)
        emotion_score, emo_fb, emo_details = self._score_emotional_intensity(full_text)
        if emotion_score < 75.0:
            suggestions.append("Emotion: Inject higher contrast words (e.g. disaster -> miracle, sacrifice -> glory).")

        pillars = {
            "hook_strength": ViralPillarScore("1. Hook Strength", hook_score, 0.25, hook_fb, hook_details),
            "curiosity_gap": ViralPillarScore("2. Curiosity Gap", curiosity_score, 0.20, curiosity_fb, cur_details),
            "shareability": ViralPillarScore("3. Shareability", share_score, 0.15, share_fb, share_details),
            "comment_trigger": ViralPillarScore("4. Comment Trigger", comment_score, 0.15, comment_fb, com_details),
            "retention_prediction": ViralPillarScore("5. Retention Prediction", retention_score, 0.15, ret_fb, ret_details),
            "emotional_intensity": ViralPillarScore("6. Emotional Intensity", emotion_score, 0.10, emo_fb, emo_details),
        }

        overall = sum(p.score * p.weight for p in pillars.values())

        if overall >= 90.0:
            grade = "A+"
            status = "VIRAL_CERTIFIED_EXCEPTIONAL"
            cleared = True
        elif overall >= 80.0:
            grade = "A"
            status = "PRODUCTION_READY"
            cleared = True
        elif overall >= 70.0:
            grade = "B"
            status = "NEEDS_OPTIMIZATION"
            cleared = False
        else:
            grade = "C"
            status = "REJECTED"
            cleared = False

        return ViralScoreCard(
            overall_score=round(overall, 1),
            grade=grade,
            status=status,
            cleared_for_render=cleared,
            pillars=pillars,
            actionable_suggestions=suggestions,
            topic=topic,
        )

    def _score_hook_strength(self, first_beat: str) -> tuple[float, str, dict[str, Any]]:
        score = 80.0
        details = {}

        # Check banned greetings
        lower = first_beat.lower()
        for pat in BANNED_INTRO_PATTERNS:
            if re.search(pat, lower):
                score -= 35.0
                details["banned_greeting"] = pat
                return max(0.0, score), "Fails hook: contains slow introductory greeting", details

        # Check numerical punch
        has_num = any(re.search(pat, first_beat, re.IGNORECASE) for pat in NUMERIC_PATTERNS)
        if has_num:
            score += 10.0
            details["numeric_hook"] = True

        # Check question or paradox
        if "?" in first_beat or any(q in lower for q in ["क्यों", "कैसे", "why", "how", "what if", "but why"]):
            score += 10.0
            details["question_hook"] = True

        # Length check (must be concise, under 18 words)
        words = len(first_beat.split())
        if words > 20:
            score -= 15.0
            details["too_verbose"] = words
        elif words <= 14:
            score += 5.0
            details["punchy_length"] = words

        score = min(100.0, max(0.0, score))
        verdict = "Strong, high-dopamine opening" if score >= 85 else ("Acceptable hook" if score >= 75 else "Weak hook")
        return score, verdict, details

    def _score_curiosity_gap(self, beat_texts: list[str]) -> tuple[float, str, dict[str, Any]]:
        score = 75.0
        details = {}
        if len(beat_texts) < 5:
            score -= 20.0
            details["insufficient_stages"] = len(beat_texts)

        # Check if early beats withhold the secret mechanism
        early_text = " ".join(beat_texts[:2]).lower()
        later_text = " ".join(beat_texts[3:]).lower()

        mystery_markers = ["लेकिन", "but", "however", "hidden", "secret", "रहस्य", "सच"]
        if any(m in early_text for m in mystery_markers):
            score += 12.0
            details["early_mystery_plant"] = True

        # Reveal in later beats
        reveal_markers = ["कारण", "reason", "answer", "truth", "असली वजह", "physics", "rule"]
        if any(r in later_text for r in reveal_markers):
            score += 13.0
            details["late_reveal_satisfaction"] = True

        score = min(100.0, max(0.0, score))
        verdict = "Excellent unresolved loop" if score >= 85 else "Average curiosity progression"
        return score, verdict, details

    def _score_shareability(self, full_text: str) -> tuple[float, str, dict[str, Any]]:
        score = 70.0
        details = {}
        # Social currency markers (unbelievable facts, world firsts, national pride, life-saving knowledge)
        social_tokens = [
            "world record", "first time", "history", "never before", "saving lives",
            "भारत", "दुनिया का पहला", "इतिहास", "रिकॉर्ड", "सेंचुरी", "शतक", "दशक",
            "आईपीएल", "ipl", "ऑक्शन", "करोड़", "लाख", "दौड़", "चैंपियन"
        ]
        matches = [tok for tok in social_tokens if tok in full_text.lower()]
        score += min(25.0, len(matches) * 8.0)
        details["social_tokens"] = matches

        score = min(100.0, max(0.0, score))
        verdict = "High social currency / shareable" if score >= 80 else "Moderate share incentive"
        return score, verdict, details

    def _score_comment_trigger(self, full_text: str) -> tuple[float, str, dict[str, Any]]:
        score = 70.0
        details = {}
        lower = full_text.lower()
        # Cognitive dissonance or debate markers
        debate_tokens = ["आपकी राय", "क्या आप जानते थे", "would you", "do you agree", "guess", "कमेंट", "बताइए", "सच या झूठ"]
        matches = [d for d in debate_tokens if d in lower]
        if matches:
            score += 20.0
            details["explicit_comment_triggers"] = matches
        elif "?" in full_text:
            score += 10.0
            details["implicit_question_triggers"] = True

        score = min(100.0, max(0.0, score))
        verdict = "Strong discussion/debate potential" if score >= 80 else "Standard engagement"
        return score, verdict, details

    def _score_retention_prediction(self, beats: list[dict[str, Any]], last_beat: str) -> tuple[float, str, dict[str, Any]]:
        score = 75.0
        details = {}
        # Check recursive loop ending
        has_loop = any(re.search(pat, last_beat, re.IGNORECASE) for pat in LOOP_ENDING_PATTERNS)
        if has_loop:
            score += 15.0
            details["infinite_loop_ending"] = True
        else:
            score -= 10.0
            details["missing_infinite_loop"] = True

        # Check beat count and sub-shot potential
        if len(beats) >= 5:
            score += 10.0
            details["structured_beats"] = len(beats)

        score = min(100.0, max(0.0, score))
        verdict = "Infinite loop + crisp retention arc" if score >= 85 else "Pacing needs tighten"
        return score, verdict, details

    def _score_emotional_intensity(self, full_text: str) -> tuple[float, str, dict[str, Any]]:
        score = 65.0
        details = {}
        lower = full_text.lower()
        found_categories = 0
        for cat, words in EMOTION_KEYWORDS.items():
            hits = [w for w in words if w in lower]
            if hits:
                found_categories += 1
                details[f"emotion_{cat}"] = hits

        score += min(30.0, found_categories * 8.0)
        score = min(100.0, max(0.0, score))
        verdict = "Deep emotional polarity" if score >= 80 else "Moderate emotional resonance"
        return score, verdict, details

    def auto_enhance_script(self, script_beats: list[dict[str, Any]], topic: str = "") -> list[dict[str, Any]]:
        """Automatically upgrades a script to achieve an A/A+ Viral DNA grade."""
        enhanced = [dict(b) for b in script_beats]
        if not enhanced:
            return enhanced

        # 1. Clean first beat of any slow greetings
        first_text = enhanced[0].get("text", "") or enhanced[0].get("narration", "")
        for pat in BANNED_INTRO_PATTERNS:
            first_text = re.sub(pat, "", first_text, flags=re.IGNORECASE).strip()
        enhanced[0]["text"] = first_text

        # 2. Ensure recursive loop ending in final beat
        last_text = enhanced[-1].get("text", "") or enhanced[-1].get("narration", "")
        has_loop = any(re.search(pat, last_text, re.IGNORECASE) for pat in LOOP_ENDING_PATTERNS)
        if not has_loop:
            if any("\u0900" <= c <= "\u097f" for c in last_text):
                enhanced[-1]["text"] = last_text.rstrip("। .") + "— और यही सबसे बड़ा कारण है कि..."
            else:
                enhanced[-1]["text"] = last_text.rstrip(". ") + "— and that is exactly why..."

        return enhanced


# Global singleton
viral_dna = ViralDNAEngine()
