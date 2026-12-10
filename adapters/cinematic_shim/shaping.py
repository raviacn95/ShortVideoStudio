"""Fixes applied to the vendored cinematic-film engine at import time, without editing it.

The engine draws text one character at a time and times words by counting A-Z, so Hindi comes out
with its vowel signs in the wrong places and every word hit lands on the start of the line. This
module is loaded by sitecustomize.py inside the engine's own interpreter (render workers too).
It must not import anything from the studio: that interpreter does not have it.
"""
from __future__ import annotations

import unicodedata

# Hebrew through Myanmar: every script here needs a shaping engine (Devanagari is U+0900-097F).
_COMPLEX = (0x0590, 0x109F)
_VIRAMAS = {"्", "্", "੍", "્", "୍", "்", "్", "್", "്"}
_JOINERS = {"‌", "‍"}
_FAMILIES = ["Nirmala UI", "Mangal", "Noto Sans Devanagari"]
_BOLD_ROLES = {"cond", "label", "mono"}
# Captions on a vertical video: fewer words a line, bigger type, lifted clear of the app's buttons.
VERTICAL_WORDS = {"highlighter": 3, "clean": 6, "paper": 4, "redbar": 3}
_fonts: dict = {}


def needs_shaping(text: str) -> bool:
    return any(_COMPLEX[0] <= ord(ch) <= _COMPLEX[1] for ch in text)


def speech_weight(text: str) -> int:
    """How long a piece of text takes to say, as letters and vowel signs in any script."""
    return sum(1 for ch in text if unicodedata.category(ch)[0] in "LM")


def clusters(text: str) -> list[str]:
    """Split into what a reader sees as one letter, so a typewriter effect never cuts one in half."""
    out: list[str] = []
    for ch in text:
        joins = out and (unicodedata.category(ch)[0] == "M" or ch in _JOINERS
                         or out[-1][-1] in _VIRAMAS or out[-1][-1] in _JOINERS)
        if joins:
            out[-1] += ch
        else:
            out.append(ch)
    return out


def word_fraction(line: str, word: str, nth: int = 0) -> float:
    """How far through a spoken line the nth occurrence of word begins, 0..1."""
    lowered = line.lower()
    index, start = -1, 0
    for _ in range(nth + 1):
        index = lowered.find(word.lower(), start)
        start = index + 1
        if index < 0:
            raise ValueError(f"{word!r} (occurrence {nth}) is not in the spoken text: {line!r}")
    return speech_weight(line[:index]) / max(1, speech_weight(line))


def _paragraph(engine, res, text: str, size: float, font: str, rgb, alpha: float):
    import skia
    from skia import textlayout as tl

    if not _fonts:
        collection = tl.FontCollection()
        collection.setDefaultFontManager(skia.FontMgr.RefDefault())
        _fonts.update(collection=collection, unicode=skia.Unicodes.ICU.Make())
    style = tl.TextStyle()
    style.setFontSize(size)
    style.setColor(engine.color(rgb, alpha))
    style.setFontFamilies(_FAMILIES)
    style.setFontStyle(skia.FontStyle.Bold() if font in _BOLD_ROLES else skia.FontStyle.Normal())
    builder = tl.ParagraphBuilder.make(tl.ParagraphStyle(), _fonts["collection"], _fonts["unicode"])
    builder.pushStyle(style)
    builder.addText(text)
    paragraph = builder.Build()
    paragraph.layout(1_000_000)
    return paragraph


def patch_engine(engine) -> None:
    plain_draw, plain_width = engine.draw_text, engine.text_width

    def text_width(res, text, size, font="serif", track=0.0):
        if not needs_shaping(text):
            return plain_width(res, text, size, font, track)
        return _paragraph(engine, res, text, size, font, (0, 0, 0), 1.0).LongestLine

    def draw_text(c, res, text, x, y, size, font="serif", rgb=engine.CREAM, a=1.0, track=0.0, align="left", reveal=None):
        if not needs_shaping(text):
            return plain_draw(c, res, text, x, y, size, font, rgb, a, track, align, reveal)
        # Letter spacing is ignored: spreading a Devanagari word apart breaks its headline stroke.
        total = text_width(res, text, size, font)
        x0 = x - total / 2 if align == "center" else x - total if align == "right" else x
        shown = text
        if reveal is not None:
            kept, used = [], 0
            for cluster in clusters(text):
                if used >= int(reveal):
                    break
                kept.append(cluster)
                used += len(cluster)
            shown = "".join(kept)
        if shown:
            paragraph = _paragraph(engine, res, shown, size, font, rgb, a)
            paragraph.paint(c, x0, y - paragraph.AlphabeticBaseline)
        return total

    def word_time(self, i, word, nth=0):
        share = word_fraction(self.seg[i]["vo"], word, nth)
        return self.L(i) + (self.E(i) - self.L(i)) * share + 0.04

    engine.text_width, engine.draw_text, engine.Doc.W = text_width, draw_text, word_time


def patch_captions(captions) -> None:
    def words_with_times(seg):
        words = seg["caption"].replace('"', "").split()
        weights = []
        for word in words:
            digits = sum(ch.isdigit() for ch in word)  # "1653" is long when spoken
            weights.append(max(1, speech_weight(word), 3 * digits + 4 if digits else 0))
        total, spent, out = sum(weights), 0, []
        for word, weight in zip(words, weights):
            out.append((word, seg["start"] + (seg["end"] - seg["start"]) * spent / total))
            spent += weight
        return out

    captions.words_with_times = words_with_times
    plain_init, plain_clean = captions.Captions.__init__, captions.Captions._clean

    def init(self, style, width, height, timing, fonts_dir=None):
        landscape_words = dict(captions.MAX_WORDS)
        if height > width:
            captions.MAX_WORDS.update(VERTICAL_WORDS)
        try:
            plain_init(self, style, width, height, timing, fonts_dir)
        finally:
            captions.MAX_WORDS.update(landscape_words)
        if height > width:
            self.k = width / 940.0

    def clean(self, cv, chunk, t):
        # The stock style draws its shadow with Skia's unshaped drawString.
        text = self._text(chunk)
        if not needs_shaping(text):
            return plain_clean(self, cv, chunk, t)
        size, y = 52 * self.k, self.H * 0.885
        alpha = captions.ramp(t, chunk["t0"] - 0.05, 0.15)
        for dy, rgb, a in ((3 * self.k, (0, 0, 0), 0.85), (0, (252, 250, 245), 1.0)):
            captions.draw_text(cv, self.res, text, self.W / 2, y + dy, size, "labelm", rgb, a * alpha, 0.0, "center")

    captions.Captions.__init__, captions.Captions._clean = init, clean
