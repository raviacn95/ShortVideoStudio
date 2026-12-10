"""Rule-based script templates: the story stage's no-AI writer.

A series picks its set with ``template:`` in series.yaml (default ``coach``).
Each set turns a topic into hook variants, the core beat rows and filler lines
that pad the script to the spoken-word floor. Ollama, when allowed, rewrites
these lines; with ``--ai off`` they are the script.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

Row = tuple[str, str, str]  # (role, spoken line, visual action)
WH_WORDS = ("why", "how", "what", "when", "where", "who", "which")
_STOP = frozenset({
    "a", "an", "the", "is", "are", "was", "were", "be", "to", "of", "in", "on", "for", "and", "or",
    "with", "at", "by", "from", "do", "does", "did", "it", "its", "this", "that", "so", "your", "you",
    *WH_WORDS,
})
_TITLE_SHARE = 0.7


@dataclass(frozen=True)
class Topic:
    text: str            # the topic in sentence case
    wh: str | None       # leading question word, lowercased
    claim: str           # text after the question word ("skyscrapers are designed to sway")
    subject: str         # up to three content words, for visuals and short lines
    noun: str            # first four words, the coach template's handle


@dataclass(frozen=True)
class TemplateSet:
    name: str
    hooks: Callable[[Topic], list[str]]
    rows: Callable[[Topic, str], list[Row]]   # (topic, cta) -> rows, hook row first with an empty line
    filler: dict[str, tuple[str, ...]]        # role -> lines; {noun} and {subject} are filled in
    filler_action: dict[str, str]
    subject_led: bool                          # visual prompt starts with the subject, no character


def parse_topic(raw: str) -> Topic:
    words = re.sub(r"\s+", " ", raw).strip().rstrip(".?!").split()
    if not words:
        return Topic("this", None, "this", "this", "this")
    noun = " ".join(words[:4])  # original casing: the coach template has always used it
    titled = sum(w[:1].isupper() for w in words) / len(words) >= _TITLE_SHARE and len(words) > 1
    if titled:  # "Why Skyscrapers Are Designed To Sway" -> sentence case; keep acronyms like NASA
        words = [w if (w.isupper() and len(w) > 1) or any(c.isdigit() for c in w) else w.lower() for w in words]
    text = " ".join(words)
    text = text[:1].upper() + text[1:]
    wh = words[0].lower() if words[0].lower() in WH_WORDS and len(words) > 1 else None
    claim = " ".join(words[1:]) if wh else text
    keys = [w for w in claim.split() if w.lower() not in _STOP] or claim.split()
    return Topic(text=text, wh=wh, claim=claim, subject=" ".join(keys[:3]), noun=noun)


# --- coach: the original job-hunt voice -------------------------------------

def _coach_hooks(t: Topic) -> list[str]:
    return [f"Your {t.noun} is why they skip.", f"One change fixed {t.noun}.", f"{t.noun} only worked after this.".capitalize()]


def _coach_rows(t: Topic, cta: str) -> list[Row]:
    n = t.noun
    return [
        ("hook", "", f"mid-action with {n}"),
        ("tension", f"The same {n} snag showed up again.", f"stuck while handling {n}"),
        ("tension", f"Trying harder did not change {n}.", f"still stuck with {n}"),
        ("escalation", f"Change one piece of {n}.", f"changing one part of {n}"),
        ("escalation", "Make that piece easy to check.", f"one clear detail of {n}"),
        ("payoff", f"That is the whole fix for {n}.", f"showing {n} clearly"),
        ("cta", cta, f"holding still with {n}"),
    ]


COACH = TemplateSet(
    name="coach",
    hooks=_coach_hooks,
    rows=_coach_rows,
    filler={
        "tension": (
            "The {noun} snag was back.",
            "A second look found that {noun} snag.",
            "That {noun} snag was still sitting there.",
            "Nothing about that {noun} had changed yet.",
        ),
        "escalation": (
            "Change one piece of {noun}.",
            "Check that one piece of {noun}.",
            "Make that piece of {noun} obvious.",
            "Keep the {noun} check in one place.",
        ),
    },
    filler_action={"tension": "stuck while handling {noun}", "escalation": "one clear moment with {noun}"},
    subject_led=False,
)


# --- explainer: neutral narration for any "why / how / what" topic ----------
# Lines stay at 4-7 words (about 2.5 s each) so the retention gate always sees a
# pattern-interrupt shot within 10 s. Spoken lines never splice in the keyword
# subject ("skyscrapers designed sway"): only the claim, which reads naturally.

def _lead(t: Topic) -> str:
    return t.claim[:1].lower() + t.claim[1:] if not t.claim.split()[0].isupper() else t.claim


def _explainer_hooks(t: Topic) -> list[str]:
    if t.wh == "why":
        return [f"Here is why {t.claim}.", f"The real reason {t.claim}.", f"Few people know why {t.claim}."]
    if t.wh:
        return [f"This is {t.wh} {t.claim}.", f"Here is {t.wh} {t.claim}.", f"Few people know {t.wh} {t.claim}."]
    return [f"{t.text}, explained fast.", f"The truth about {_lead(t)}.", f"What nobody tells you about {_lead(t)}."]


def _explainer_middle(t: Topic) -> tuple[str, str, str, str, str]:
    if t.wh == "why":
        return ("It seems strange at first.", "Most people never ask why.",
                "The answer is one small detail.", "Once you see it, it clicks.",
                f"That is why {t.claim}.")
    if t.wh == "how":
        return ("It looks simple from outside.", "But most of it stays hidden.",
                "It starts with one small step.", "Each step sets up the next.",
                f"That is how {t.claim}.")
    payoff = f"Now you know {t.wh} {t.claim}." if t.wh else f"That is {_lead(t)}, in one minute."
    return ("Most people never stop to ask.", "There is more here than it seems.",
            "Start with one small detail.", "Then the pieces connect.", payoff)


def _explainer_rows(t: Topic, cta: str) -> list[Row]:
    s = t.subject
    t1, t2, e1, e2, payoff = _explainer_middle(t)
    return [
        ("hook", "", f"{s}, striking establishing shot"),
        ("tension", t1, f"{s}, everyday view"),
        ("tension", t2, f"{s}, unusual angle"),
        ("escalation", e1, f"{s}, close detail"),
        ("escalation", e2, f"{s}, how it works"),
        ("payoff", payoff, f"{s}, wide clear view"),
        ("cta", cta, f"{s}, calm closing shot"),
    ]


EXPLAINER = TemplateSet(
    name="explainer",
    hooks=_explainer_hooks,
    rows=_explainer_rows,
    filler={
        "tension": (
            "Most people walk right past this.",
            "It is easy to miss.",
            "The obvious answer is not enough.",
            "Nobody explains this part.",
            "It hides in plain sight.",
        ),
        "escalation": (
            "Here is the part that matters.",
            "Every detail has a job.",
            "Small choices add up.",
            "This is where it gets good.",
            "Now look a little closer.",
        ),
    },
    filler_action={"tension": "{subject}, everyday view", "escalation": "{subject}, close detail"},
    subject_led=True,
)

TEMPLATES = {t.name: t for t in (COACH, EXPLAINER)}


def template_for(series: dict[str, object]) -> TemplateSet:
    name = str(series.get("template") or "coach")
    if name not in TEMPLATES:
        raise ValueError(f"unknown story template {name!r}; choose one of {sorted(TEMPLATES)}")
    return TEMPLATES[name]
