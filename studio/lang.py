"""Script language detection: Devanagari text is spoken, aligned and captioned as Hindi."""
from __future__ import annotations

import re

_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
HINDI_CAPTION_FONT = "Nirmala UI"  # ships with Windows 10/11 and covers Devanagari


def is_hindi(text: str) -> bool:
    return bool(_DEVANAGARI.search(text or ""))


def whisper_lang(text: str) -> str:
    return "hi" if is_hindi(text) else "en"


def espeak_lang(text: str) -> str:
    return "hi" if is_hindi(text) else "en-us"


def _hindi_letters(text: str) -> str:
    """Devanagari letters only, with spelling variants Whisper mixes up folded together."""
    import unicodedata

    folded = unicodedata.normalize("NFD", text).replace("\u093c", "").replace("\u0901", "\u0902")  # nukta; chandrabindu -> anusvara
    return "".join(ch for ch in folded if "\u0900" <= ch <= "\u097f" and ch not in "\u0964\u0965")


def hindi_cer(reference: str, hypothesis: str) -> float:
    """Character error rate on Devanagari letters: Hindi word splits and spellings vary too much for WER."""
    ref, hyp = _hindi_letters(reference), _hindi_letters(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, rc in enumerate(ref, 1):
        cur = [i]
        for j, hc in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (rc != hc)))
        prev = cur
    return prev[-1] / len(ref)
