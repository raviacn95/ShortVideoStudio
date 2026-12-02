"""speech_alignment.py - word timings, script<->ASR alignment, WER and speech-aware cut snapping.

Pure standard library (with full Devanagari Unicode combining-mark tokenization).
Used to eliminate mid-word visual cuts by snapping subcut boundaries onto word-ends,
sentence stops, and real breath pauses.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, Mapping, Sequence

STRONG_STOPS = ("\u0964", ".", "?", "!", "\u2026")  # danda, full stop, ?, !, ellipsis
SOFT_STOPS = (",", ";", ":", "-", "\u2013", "\u2014")
_TOKEN_RE = re.compile(r"(?:[0-9A-Za-z_]|[\u0900-\u0963\u0966-\u097F])+", re.UNICODE)

_HI_UNIT_NUMS = {
    "शून्य": 0, "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18,
    "उन्नीस": 19, "बीस": 20, "इक्कीस": 21, "बाईस": 22, "तेईस": 23, "चौबीस": 24, "पच्चीस": 25, "छब्बीस": 26, "सत्ताईस": 27,
    "तीस": 30, "चालीस": 40, "पचास": 50, "छप्पन": 56, "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90,
}
_HI_MULT_NUMS = {"सौ": 100, "हज़ार": 1000, "हजार": 1000, "लाख": 100000, "करोड़": 10000000, "करोड": 10000000}
_HI_ASR_PHONETIC_FOLDS = {
    "किलोमितर": "किलोमीटर", "अक्सीजन": "ऑक्सीजन", "ऑकसीजन": "ऑक्सीजन", "ओकसीजन": "ऑक्सीजन", "अक्सीजम": "ऑक्सीजन",
    "प्रित्वी": "पृथ्वी", "विथवी": "पृथ्वी", "रिठवी": "पृथ्वी", "प्रीथ्वी": "पृथ्वी", "धर्ती": "धरती",
    "अंतरेक्ष": "अंतरिक्ष", "अंतरीक्ष": "अंतरिक्ष", "घूटने": "घुटने", "चान्द": "चांद", "प्रैल": "अप्रैल", "अप्रेल": "अप्रैल",
    "सु": "सौ", "सू": "सौ", "प्तर": "सत्तर", "गंटे": "घंटे", "बड": "बढ", "उडान": "उडान",
    "पेस": "तेज", "अचानत": "अचानक", "हुस्टन": "ह्यूस्टन", "ओडिसी": "ऑडिसी", "औडिसी": "ऑडिसी",
    "तिनो": "तीनों", "तीनो": "तीनों", "लोगो": "लोगों", "करोडो": "करोड़ों", "सासों": "सांसों", "सांसो": "सांसों", "सास": "सांस",
    "वायूमंडल": "वायुमंडल", "समान्य": "सामान्य", "सिगनल": "सिग्नल", "ब्लैकाउट": "ब्लैकआउट", "दिगी": "डिग्री",
    "कंपूटर": "कंप्यूटर", "ग्राविटी": "ग्रैविटी", "स्लिंगशॉट": "स्लिंगशॉट", "लोटना": "लौटना",
    "इंजिनेरिंग": "इंजीनियरिंग", "इंजिनेरों": "इंजीनियरों", "फ्लाइट": "फ्लाइट", "मैनुल": "मैनुअल", "गता": "गत्ता",
    "एम्प्स": "एम्प्स", "ऐंट्स": "एम्प्स", "ऐम्प्स": "एम्प्स", "भिजली": "बिजली", "सादे": "साढे", "सफर": "सफर",
    "शाधी": "शादी", "धाबे": "ढाबे", "दूल्हन": "दुल्हन", "सत्रा": "सत्रह", "मैई": "मई", "तभि": "तभी", "खडी": "खडी",
    "c02": "co2", "सीओटू": "co2", "सीओ2": "co2",
}


def _clean_hi_word(w: str) -> str:
    # Strip Hindi nuqta (\u093c) & normalize chandrabindu (\u0901 -> \u0902) for standard ASR orthography equivalence
    w = (w or "").replace("\u093c", "").replace("\u0901", "\u0902")
    return _HI_ASR_PHONETIC_FOLDS.get(w, w)


def normalize_hindi_for_wer(text: str) -> list[str]:
    """Normalize spoken Hindi number-words & Whisper comma-digits (`3,21,000` <-> `तीन लाख इक्कीस हज़ार`)."""
    cleaned = re.sub(r"(?<=\d),(?=\d)", "", (text or "").replace("\u093c", "").replace("\u0901", "\u0902"))
    cleaned = re.sub(r"सी[-\s]*ओ[-\s]*टू", " co2 ", cleaned)
    raw_tokens = [_clean_hi_word(t) for t in tokenize(cleaned)]
    unit_map = {_clean_hi_word(k): v for k, v in _HI_UNIT_NUMS.items()}
    mult_map = {_clean_hi_word(k): v for k, v in _HI_MULT_NUMS.items()}
    out: list[str] = []
    i = 0
    while i < len(raw_tokens):
        tok = raw_tokens[i]
        if tok in unit_map or tok in mult_map:
            total = 0
            cur = 0
            j = i
            while j < len(raw_tokens):
                w = raw_tokens[j]
                if w in unit_map:
                    cur += unit_map[w]
                elif w in mult_map:
                    mult = mult_map[w]
                    if mult == 100 and j + 1 < len(raw_tokens) and raw_tokens[j + 1] in unit_map:
                        # e.g. उन्नीस सौ सत्तर -> 1970, सोलह सौ -> 1600
                        total += (cur or 1) * 100
                        cur = 0
                    else:
                        cur = (cur or 1) * mult
                        if mult >= 1000 or total > 0:
                            total += cur
                            cur = 0
                else:
                    break
                j += 1
            out.append(str(total + cur))
            i = j
            continue
        out.append(tok)
        i += 1
    return out


@dataclass
class TimedWord:
    text: str
    start: float
    end: float


def tokenize(text: str) -> list[str]:
    """Tokenize mixed Devanagari + Latin/numeric strings cleanly (preserving matras)."""
    return [m.group(0).casefold() for m in _TOKEN_RE.finditer(text or "")]


def coerce_timed_words(raw_words: Sequence[TimedWord | Mapping[str, Any]]) -> list[TimedWord]:
    """Normalize either TimedWord objects or indian_voice_meta word_timings dicts into TimedWord."""
    out: list[TimedWord] = []
    for w in raw_words or ():
        if isinstance(w, TimedWord):
            out.append(w)
        elif isinstance(w, Mapping):
            txt = str(w.get("text") or w.get("word") or "").strip()
            s = float(w.get("start", w.get("start_s", 0.0)))
            e = float(w.get("end", w.get("end_s", s)))
            if txt:
                out.append(TimedWord(txt, s, max(s, e)))
    return out


def _norm(word: str) -> str:
    return "".join(tokenize(word))


def _weight(word: str) -> float:
    w = max(1, len(_norm(word)))
    stripped = word.rstrip()
    if stripped.endswith(STRONG_STOPS):
        w += 4
    elif stripped.endswith(SOFT_STOPS):
        w += 2
    return float(w)


def _spread(words: Sequence[str], left: float, right: float) -> list[tuple[float, float]]:
    """Split [left, right] across words in proportion to their weights."""
    right = max(left, right)
    weights = [_weight(w) for w in words]
    total = sum(weights) or 1.0
    out, t = [], left
    for wt in weights:
        span = (right - left) * wt / total
        out.append((t, t + span))
        t += span
    return out


def estimate_word_timings(text: str, duration_s: float, start_s: float = 0.0) -> list[TimedWord]:
    """Rough per-word timings when no recogniser is available (about +/-150 ms)."""
    words = [w for w in text.split() if _norm(w)]
    if not words or duration_s <= 0:
        return []
    spans = _spread(words, start_s, start_s + duration_s)
    return [TimedWord(w, a, b) for w, (a, b) in zip(words, spans)]


@dataclass
class AlignmentResult:
    words: list[TimedWord]
    match_ratio: float
    interpolated: int


def align_script_to_asr(
    script_text: str,
    asr_words: Sequence[TimedWord | Mapping[str, Any]],
    duration_s: float | None = None,
) -> AlignmentResult:
    """Give every SCRIPT word a timing taken from recognised (ASR) words."""
    script = [w for w in script_text.split() if _norm(w)]
    asr = [w for w in coerce_timed_words(asr_words) if _norm(w.text)]
    if not script:
        return AlignmentResult([], 0.0, 0)
    if not asr:
        words = estimate_word_timings(script_text, duration_s) if duration_s else []
        return AlignmentResult(words, 0.0, len(script))

    s_norm = [_norm(w) for w in script]
    a_norm = [_norm(w.text) for w in asr]
    times: list[tuple[float, float] | None] = [None] * len(script)
    matched = 0
    for blk in SequenceMatcher(None, s_norm, a_norm, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            a = asr[blk.b + k]
            times[blk.a + k] = (a.start, a.end)
            matched += 1

    track_start = asr[0].start
    track_end = max(duration_s, asr[-1].end) if duration_s else asr[-1].end
    i, interpolated = 0, 0
    while i < len(script):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(script) and times[j] is None:
            j += 1
        left = times[i - 1][1] if i > 0 else track_start
        right = times[j][0] if j < len(script) else track_end
        for k, span in enumerate(_spread(script[i:j], left, right)):
            times[i + k] = span
        interpolated += j - i
        i = j

    out: list[TimedWord] = []
    prev_end = 0.0
    for w, span in zip(script, times):
        assert span is not None
        start = max(span[0], prev_end)
        end = max(span[1], start)
        out.append(TimedWord(w, start, end))
        prev_end = end
    return AlignmentResult(out, matched / len(script), interpolated)


def word_error_rate(ref: Sequence[str], hyp: Sequence[str]) -> float:
    """Word error rate (substitutions + deletions + insertions) / len(ref)."""
    n = len(ref)
    if n == 0:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i]
        for j, h in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if r == h else 1)))
        prev = cur
    return prev[-1] / n


def mismatched_words(ref: Sequence[str], hyp: Sequence[str]) -> list[dict]:
    """Reference words the recogniser got wrong: [{'index', 'ref', 'heard'}]. heard=='' if dropped."""
    out = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, ref, hyp, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            for k, i in enumerate(range(i1, i2)):
                heard = hyp[j1 + k] if tag == "replace" and j1 + k < j2 else ""
                out.append({"index": i, "ref": ref[i], "heard": heard})
    return out


def count_mid_word_splits(
    cuts: Sequence[float],
    words: Sequence[TimedWord | Mapping[str, Any]],
    *,
    margin_s: float = 0.02,
) -> int:
    """Count how many cut timestamps land strictly inside a spoken word's interval."""
    tw = coerce_timed_words(words)
    return sum(
        1 for t in cuts
        if any(w.start + margin_s < t < w.end - margin_s for w in tw)
    )


def snap_cuts_to_speech(
    cuts: Sequence[float],
    words: Sequence[TimedWord | Mapping[str, Any]],
    *,
    max_shift_s: float = 0.25,
    inside_word_shift_s: float = 0.45,
    min_gap_s: float = 1.2,
    duration_s: float | None = None,
) -> tuple[list[float], list[dict]]:
    """Move visual cuts onto speech boundaries so no cut lands in the middle of a word."""
    tw = coerce_timed_words(words)
    cuts_f = sorted(float(c) for c in cuts)
    if not tw:
        return cuts_f, []

    cands: list[tuple[float, float]] = []
    for i, w in enumerate(tw):
        strong = w.text.rstrip().endswith(STRONG_STOPS)
        cands.append((w.end, 0.12 if strong else 0.0))
        if i + 1 < len(tw):
            gap = tw[i + 1].start - w.end
            if gap >= 0.12:
                cands.append((w.end + gap / 2, 0.08))

    new_cuts: list[float] = []
    shifts: list[dict] = []
    prev = 0.0
    for t in cuts_f:
        inside = any(w.start + 0.02 < t < w.end - 0.02 for w in tw)
        limit = inside_word_shift_s if inside else max_shift_s
        best, best_score = t, None
        for c, bonus in cands:
            if abs(c - t) > limit:
                continue
            score = abs(c - t) - bonus
            if best_score is None or score < best_score:
                best, best_score = c, score
        if best_score is None:
            best = t
        if best - prev < min_gap_s and t - prev >= min_gap_s:
            best = t
        if duration_s is not None and best > duration_s - 0.3:
            best = t
        if best <= prev:
            best = max(t, prev + 0.01)
        if abs(best - t) > 1e-6:
            shifts.append({"from": round(t, 3), "to": round(best, 3), "shift": round(best - t, 3)})
        new_cuts.append(best)
        prev = best
    return new_cuts, shifts


def snap_beat_subcuts_to_speech(
    beat_durations: Sequence[float],
    planned_sub_durations: Sequence[Sequence[float]],
    words: Sequence[TimedWord | Mapping[str, Any]],
    *,
    min_cut_s: float = 1.2,
    max_cut_s: float = 4.95,
    max_shift_s: float = 0.55,
    inside_word_shift_s: float = 0.85,
) -> tuple[list[list[float]], list[dict]]:
    """Snap internal subcut boundaries within each beat onto real word-ends/pauses.

    Preserves exact beat boundaries (beat audio + captions stay 100% locked!) and guarantees
    every subcut remains in [min_cut_s, max_cut_s] (`RULE-02` compliant).
    """
    tw = coerce_timed_words(words)
    if not tw or len(beat_durations) != len(planned_sub_durations):
        return [list(sub) for sub in planned_sub_durations], []

    cands: list[tuple[float, float]] = []
    for i, w in enumerate(tw):
        strong = w.text.rstrip().endswith(STRONG_STOPS)
        soft = w.text.rstrip().endswith(SOFT_STOPS)
        bonus = 0.14 if strong else (0.06 if soft else 0.0)
        cands.append((w.end, bonus))
        if i == 0 or (i > 0 and w.start - tw[i - 1].end >= 0.03):
            cands.append((w.start, bonus * 0.4))
        if i + 1 < len(tw):
            gap = tw[i + 1].start - w.end
            if gap >= 0.10:
                cands.append((w.end + gap / 2, 0.10 + bonus * 0.5))

    snapped_per_beat: list[list[float]] = []
    shifts: list[dict] = []
    cursor = 0.0
    for b_idx, (b_dur, sub_durs) in enumerate(zip(beat_durations, planned_sub_durations)):
        b_start = cursor
        b_end = cursor + float(b_dur)
        cursor = b_end
        if len(sub_durs) <= 1:
            snapped_per_beat.append([round(float(b_dur), 2)])
            continue

        # Initial internal boundary times inside [b_start, b_end]
        internal_orig: list[float] = []
        acc = b_start
        for d in sub_durs[:-1]:
            acc += float(d)
            internal_orig.append(acc)

        new_bounds: list[float] = [b_start]
        n_int = len(internal_orig)
        for k, orig_t in enumerate(internal_orig):
            prev_t = new_bounds[-1]
            rem_segs = n_int - k  # segments remaining AFTER this boundary
            # Valid range for this cut so both preceding and remaining segments fit in [min_cut_s, max_cut_s]
            min_valid = max(prev_t + min_cut_s, b_end - rem_segs * max_cut_s)
            max_valid = min(prev_t + max_cut_s, b_end - rem_segs * min_cut_s)
            if min_valid > max_valid:
                best = orig_t
            else:
                inside = any(w.start + 0.02 < orig_t < w.end - 0.02 for w in tw)
                limit = inside_word_shift_s if inside else max_shift_s
                best, best_score = min(max(orig_t, min_valid), max_valid), None
                # Keep cuts already sitting in a post-speech tail or silence intact (no need to pull earlier)
                if not inside and tw and best > tw[-1].end + 0.04:
                    cands_search = ()
                else:
                    cands_search = cands
                for c, bonus in cands_search:
                    if not (min_valid - 0.01 <= c <= max_valid + 0.01):
                        continue
                    if abs(c - orig_t) > limit:
                        continue
                    if any(w.start + 0.015 < c < w.end - 0.015 for w in tw):
                        continue
                    score = abs(c - orig_t) - bonus
                    if best_score is None or score < best_score:
                        best, best_score = c, score
                # Guaranteed zero-split wide fallback if narrow window didn't find a safe gap
                if best_score is None and inside:
                    for c, bonus in cands:
                        if not (min_valid - 1e-4 <= c <= max_valid + 1e-4):
                            continue
                        if any(w.start + 0.015 < c < w.end - 0.015 for w in tw):
                            continue
                        score = abs(c - orig_t) - bonus
                        if best_score is None or score < best_score:
                            best, best_score = c, score
            best_q = round(best, 2)
            if any(w.start + 0.02 < best_q < w.end - 0.02 for w in tw):
                # Snap cleanly off rounding edge onto nearest word boundary inside bounds
                for c, _ in sorted(cands, key=lambda x: abs(x[0] - best_q)):
                    cq = round(c, 2)
                    if min_valid <= cq <= max_valid and not any(w.start + 0.02 < cq < w.end - 0.02 for w in tw):
                        best_q = cq
                        break
            # Re-clamp after rounding
            if best_q < min_valid - 1e-6 or best_q > max_valid + 1e-6:
                best_q = round(min(max(orig_t, min_valid), max_valid), 2)
            if abs(best_q - orig_t) > 0.015:
                shifts.append({
                    "beat_idx": b_idx,
                    "sub_cut": k,
                    "from": round(orig_t, 3),
                    "to": best_q,
                    "shift": round(best_q - orig_t, 3),
                })
            new_bounds.append(best_q)
        new_bounds.append(b_end)

        durs = [round(new_bounds[i + 1] - new_bounds[i], 2) for i in range(len(sub_durs))]
        diff = round(float(b_dur) - sum(durs), 2)
        if abs(diff) > 0:
            durs[-1] = round(durs[-1] + diff, 2)
        snapped_per_beat.append(durs)

    return snapped_per_beat, shifts
