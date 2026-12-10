"""Script rules from references/VIRAL_SHORTS_BIBLE.md, checked on every script.

Hard (QA fails, fix at story): a branded or "did you know" opener, textbook jargon spoken aloud.
Soft (reported, not failing): no "but / so" pivot for too long, "and then" lists, no "you" early on.
Also the failure / payoff word lists that colour captions red and green.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

BANNED_OPENERS = (
    "welcome back", "today we", "today i", "did you know", "in this video", "hey guys", "hi guys",
    "स्वागत", "आज हम", "क्या आप जानते", "दोस्तों",
)
# Spoken jargon -> the plain words the bible asks for (the term itself goes in the description).
JARGON = {
    "hydrostatic pressure": "deep water pushes harder",
    "penstock": "pipe with a gate",
    "kinetic energy": "energy of moving things",
    "potential energy": "stored-up energy",
    "thermodynamics": "how heat moves",
    "photosynthesis": "how plants eat light",
    "cognitive dissonance": "two thoughts that fight",
    "confirmation bias": "only seeing what you already believe",
    "torque": "turning force",
    "friction coefficient": "how grippy it is",
}
PIVOTS = frozenset({"but", "so", "therefore", "until", "except", "लेकिन", "पर", "इसलिए", "तो", "मगर"})
LIST_JOINS = ("and then", "और फिर")
YOU = frozenset({"you", "your", "you're", "yourself", "तुम", "आप", "तुम्हारा", "आपका"})
PIVOT_GAP = 3  # lines without a pivot before it reads as a list (bible: a pivot every 6-10 s)
REPEAT_OVERLAP = 0.6  # share of content words a line shares with the previous one before it counts as a repeat
_STOP = frozenset({
    "a", "an", "the", "and", "or", "but", "so", "to", "of", "in", "on", "at", "it", "is", "are", "was", "be", "you",
    "your", "that", "this", "with", "for", "your", "my", "his", "her", "its", "then", "just", "all", "one",
    "का", "की", "के", "है", "में", "से", "और", "ने", "को", "भी", "तो", "पर", "एक",
})

# Caption colour cues (bible: failure red, fix / payoff green or yellow).
FAIL_WORDS = frozenset({
    "fail", "fails", "failed", "broke", "breaks", "break", "crack", "cracks", "cracked", "collapse", "collapses",
    "leak", "leaks", "flood", "floods", "crash", "crashes", "wrong", "lost", "lose", "dies", "died", "burn", "burns",
    "danger", "stuck", "sinks", "falls",
    "टूटा", "टूट", "गिरा", "गिर", "डूब", "हार", "गलत", "खतरा", "खतरनाक", "भागा", "गायब",
})
FIX_WORDS = frozenset({
    "fix", "fixed", "works", "worked", "built", "build", "win", "won", "saved", "solved", "lights", "finally",
    "secret", "truth",
    "जीत", "बचा", "सच", "राज़", "ठीक", "बना",
})
_WORD = re.compile(r"[\wऀ-ॿ']+")


@dataclass(frozen=True)
class Issue:
    rule: str
    line: int
    message: str
    hard: bool


def _words(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text)]


def word_tone(word: str) -> str | None:
    """"fail", "fix" or None for one caption word (punctuation and case ignored)."""
    bare = "".join(_WORD.findall(word.lower()))
    if bare in FAIL_WORDS:
        return "fail"
    if bare in FIX_WORDS:
        return "fix"
    return None


def lint(lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    if lines:
        first = lines[0].lower()
        for phrase in BANNED_OPENERS:
            if phrase in first:
                issues.append(Issue("zero_intro", 0, f"opens with '{phrase}': start mid-action instead", True))
    for i, line in enumerate(lines):
        low = line.lower()
        for term, plain in JARGON.items():
            if term in low:
                issues.append(Issue("jargon", i, f"says '{term}': say '{plain}' and put the term in the description", True))
        for join in LIST_JOINS:
            if join in low:
                issues.append(Issue("and_then", i, f"'{join}' reads as a list: pivot with but / so", False))
    for i in range(1, len(lines)):
        prev = {w for w in _words(lines[i - 1]) if w not in _STOP}
        cur = {w for w in _words(lines[i]) if w not in _STOP}
        if cur and len(prev & cur) / len(cur) >= REPEAT_OVERLAP:
            issues.append(Issue("repeat", i, "repeats the previous line: escalate or bring the clue, else cut it", True))
    gap = 0
    for i, line in enumerate(lines[1:-1], start=1):  # hook and CTA are exempt
        gap = 0 if PIVOTS & set(_words(line)) else gap + 1
        if gap > PIVOT_GAP:
            issues.append(Issue("pivot", i, f"{gap} lines without a but / so pivot", False))
            gap = 0
    if lines and not any(YOU & set(_words(line)) for line in lines[:3]):
        issues.append(Issue("second_person", 0, "no 'you' in the first three lines: put the viewer in the scene", False))
    return issues
