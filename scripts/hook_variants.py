"""Rank several candidate hook lines for one story, with the reason for every point.

    python scripts/hook_variants.py hooks.txt [--top 3]

hooks.txt: one candidate opening line per row (spoken or on-screen text; digits allowed here).
The rules come from what did best on @explainit60 (Dec 2026): a concrete number or measurable detail (Apollo
"321,860 km"), a list of odd objects (duct tape, a sock; a burnt car, a bracelet), a clock or hard limit, and a
short first line. The score is a checklist, NOT a prediction: the account has only a few dozen reels, and the same
story swung from 31 to 459 views with different wording and timing. Use it to drop weak lines and then pick by taste.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

NUMBER_WORDS = ("एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस", "सौ", "हज़ार", "लाख", "करोड़",
                "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "hundred", "thousand",
                "million", "billion")
LIMIT_WORDS = ("seconds", "minutes", "hours", "days", "left", "only", "last", "before", "until", "सेकंड", "मिनट", "घंटे",
               "बचे", "सिर्फ़", "केवल", "आख़िरी", "पहले")
LOSS_WORDS = ("never", "without", "no one", "nobody", "failed", "stopped", "gone", "lost", "dead", "बिना", "नहीं", "बंद",
              "खत्म", "ख़त्म", "गायब", "ग़ायब", "खो")
FILLER = ("in today", "let's dive", "did you know", "क्या आप जानते हैं", "आज हम", "चौंकाने वाला", "आपको यकीन नहीं")
HEAD = re.compile(r"[\wऀ-ॿ]+")


def score(hook: str) -> tuple[float, list[str]]:
    low, words = hook.lower(), HEAD.findall(hook)
    points, why = 0.0, []

    def add(value: float, reason: str) -> None:
        nonlocal points
        points += value
        why.append(f"{value:+g} {reason}")

    if re.search(r"\d", hook) or any(w in low for w in NUMBER_WORDS):
        add(2, "has a number")
        if re.search(r"\d[\d,.]*\s*(km|kg|ft|feet|मीटर|फ़ीट|किलो|%|\$|₹|rs|crore|करोड़)", low) or re.search(r"\d{3,}", hook):
            add(1, "number carries a unit or is large and specific")
    if len(re.findall(r"[,،]", hook)) >= 2 or re.search(r"\b(and|और)\b.*[,،]", hook):
        add(1.5, "lists three or more concrete items")
    if any(w in low for w in LIMIT_WORDS):
        add(1, "has a clock or hard limit")
    if any(w in low for w in LOSS_WORDS):
        add(1, "names a loss or failure")
    n = len(words)
    if 4 <= n <= 12:
        add(2, f"short and quick to read ({n} words)")
    elif n <= 16:
        add(0.5, f"acceptable length ({n} words)")
    else:
        add(-1.5, f"too long ({n} words) to land in about six seconds")
    if hook.rstrip().endswith("?"):
        add(0.5, "a question invites a guess")
    if any(f in low for f in FILLER):
        add(-3, "stock opener")
    return points, why


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hooks", type=Path)
    ap.add_argument("--top", type=int, default=3)
    a = ap.parse_args(argv)
    hooks = [ln.strip() for ln in a.hooks.read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.startswith("#")]
    if not hooks:
        print("ERROR: no hooks in file")
        return 1
    ranked = sorted(((score(h), h) for h in hooks), key=lambda x: -x[0][0])
    for rank, ((points, why), hook) in enumerate(ranked, 1):
        marker = "*" if rank <= a.top else " "
        print(f"{marker}{rank}. {points:+.1f}  {hook}")
        print("      " + "; ".join(why) if why else "      (no rule matched)")
    print("Checklist score only: pick the final line yourself and post at a time your audience is awake.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
