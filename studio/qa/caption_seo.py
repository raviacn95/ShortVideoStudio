"""Flag a publish caption that only restates its title and ends on a stock CTA.

The four string checks are from AgriciDaniel/claude-seo metadata_template.py
(MIT, pin b209a0976b2bf5b1363c537c2505a53c2680316f). A short that opens on its
hook is not a failure. A hook restated and then closed with "try it free now"
is.
"""
from __future__ import annotations

import re

_CTA_TAIL_RE = re.compile(
    r"("
    r"try (?:it )?(?:free|now)(?: now)?"
    r"|try (?:it )?today"
    r"|start (?:your |the )?(?:\w+ ){0,3}(?:free|now)"
    r"|(?:learn|read|find out|see) (?:more )?now"
    r"|get started(?: (?:now|free|today))?"
    r"|check (?:it out|your \w+) now"
    r"|(?:boost|improve|upgrade) (?:your )?(?:\w+ ){0,3}now"
    r"|sign up (?:free|now|today)"
    r")[.!]*\s*$",
    re.IGNORECASE,
)
_BRAND_RE = re.compile(r"\s[|–—-]\s")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9 ]+")
_MIN_TITLE_CHARS = 25
PIN = "b209a0976b2bf5b1363c537c2505a53c2680316f"


def _norm(text: str) -> str:
    return " ".join(_NON_ALNUM_RE.sub(" ", text.lower()).split())


def caption_templated(title: str, description: str) -> dict[str, str | bool]:
    title = (title or "").strip()
    description = (description or "").strip()
    core = _BRAND_RE.split(title)[0].strip()
    core_n = _norm(core)
    description_n = _norm(description)
    echoes = len(core_n) >= _MIN_TITLE_CHARS and description_n.startswith(core_n[:60])
    cta = _CTA_TAIL_RE.search(description) if echoes else None
    duplicate = len(_norm(title)) >= _MIN_TITLE_CHARS and description_n == _norm(title)
    return {
        "templated": bool(cta),
        "duplicate": duplicate,
        "cta": _norm(cta.group(1)) if cta else "",
        "pin": PIN,
    }
