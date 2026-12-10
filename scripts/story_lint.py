"""Check a reel/documentary script before it is voiced: hook, pacing, AI-sounding filler, TTS-safe numbers,
foreshadow pairs, risky comment keywords and a source ledger.

    python scripts/story_lint.py script.txt [--facts facts.tsv] [--target 45] [--cta-keywords-file kw.txt]

script.txt: one spoken line per row. Optional tags inside a line: [plant:name] and [pay:name] (a set-up and its payoff),
[f:1,4] (fact rows, used by fact_cover.py), [opinion], [cta] and [person] (the human thread: needs [f:N] too); tags are ignored for length and wording checks.
facts.tsv: claim<TAB>source<TAB>checked(yes/no)<TAB>note. Exit code 1 when any ERROR is found.
Ideas adapted (not code) from: oh-story-claudecode (foreshadow tracker, de-AI scan), Dramatron/STORM (structure,
source discipline), MoneyPrinterTurbo (script-to-speech pacing).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

WORDS_PER_SECOND = 2.5
# Meta "comment to message" keywords set on @explainit60 (a comment with one of these triggers the AI-roadmap DM).
META_KEYWORDS = {"roadmap", "prompt", "link", "pdf", "send", "video", "yes", "info", "want", "need"}
FILLER = [
    r"in today'?s video", r"let'?s dive", r"ultimate guide", r"game[- ]changer", r"delve", r"tapestry", r"unleash",
    r"don'?t forget to (like|subscribe)", r"आज हम जानेंगे", r"क्या आप जानते हैं", r"चौंकाने वाला सच",
    r"आपको यकीन नहीं होगा", r"वीडियो को लाइक", r"सब्सक्राइब करना न भूलें", r"इतिहास गवाह है",
]
NUMBER_WORDS = ("एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस", "सौ", "हज़ार", "लाख", "करोड़",
                "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "hundred", "thousand",
                "million", "billion")
TAG = re.compile(r"\[(plant|pay):([\w-]+)\]")
ANY_TAG = re.compile(r"\[(?:plant|pay):[\w-]+\]|\[f:[\d,\s]+\]|\[(?:opinion|cta|person)\]")
FACT_TAG = re.compile(r"\[f:[\d,\s]+\]")


def load_lines(path: Path) -> list[str]:
    return [ln.strip() for ln in path.read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.startswith("#")]


def words(text: str) -> list[str]:
    return re.findall(r"[\wऀ-ॿ]+", ANY_TAG.sub("", text))


def lint(lines: list[str], target: float | None, facts: list[list[str]] | None, extra_kw: set[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    clean = [ANY_TAG.sub("", ln).strip() for ln in lines]
    if not clean:
        return [("ERROR", "script is empty")]

    first = clean[0]
    if len(words(first)) > 16:
        out.append(("WARN", f"hook is {len(words(first))} words; aim for 16 or fewer so it lands in about 6 s"))
    if not (re.search(r"\d", first) or any(w in first.lower() for w in NUMBER_WORDS)):
        out.append(("WARN", "hook has no number or measurable detail (your best reels open on one)"))

    total = sum(len(words(c)) for c in clean) / WORDS_PER_SECOND
    if target and abs(total - target) > target * 0.15:
        out.append(("WARN", f"spoken length about {total:.0f} s vs target {target:.0f} s (at {WORDS_PER_SECOND} words/s)"))
    for i, c in enumerate(clean, 1):
        if len(words(c)) / WORDS_PER_SECOND > 8:
            out.append(("WARN", f"line {i} runs about {len(words(c)) / WORDS_PER_SECOND:.0f} s; split it so the picture can change"))
        if re.search(r"\d", c):
            out.append(("ERROR", f"line {i} has digits; write numbers as words so the voice reads them right: {c[:50]}"))
        for pat in FILLER:
            if re.search(pat, c, re.I):
                out.append(("ERROR", f"line {i} stock/AI-sounding phrase /{pat}/: {c[:50]}"))
    for i in range(2, len(clean)):
        a, b, c = (clean[j].split()[0] if clean[j].split() else "" for j in (i - 2, i - 1, i))
        if a and a == b == c:
            out.append(("WARN", f"lines {i - 1}-{i + 1} all start with '{a}'"))

    planted, paid = {}, set()
    for i, ln in enumerate(lines, 1):
        for kind, name in TAG.findall(ln):
            if kind == "plant":
                planted[name] = i
            else:
                paid.add(name)
                if name not in planted:
                    out.append(("ERROR", f"line {i} pays off '{name}' that was never planted"))
    for name, i in planted.items():
        if name not in paid:
            out.append(("ERROR", f"'{name}' planted on line {i} is never paid off"))

    # Human thread: a real, named person in a concrete moment. It must come from the facts, never from invention.
    people = [i for i, ln in enumerate(lines, 1) if "[person]" in ln]
    if not people:
        out.append(("WARN", "no line tagged [person]: add one real named person in one concrete moment (from facts.tsv)"))
    for i in people:
        if not FACT_TAG.search(lines[i - 1]):
            out.append(("ERROR", f"line {i} is tagged [person] but cites no fact row: add [f:N] so the person is sourced"))

    cta_words = {w.lower() for w in words(clean[-1])}
    hit = cta_words & (META_KEYWORDS | extra_kw)
    if hit:
        out.append(("WARN", f"last line contains comment-DM trigger word(s) {sorted(hit)}: viewers answering may fire the roadmap DM"))
    if "?" not in clean[-1] and "।" not in clean[-1] and not clean[-1].endswith("."):
        out.append(("WARN", "last line has no closing punctuation"))

    if facts is not None:
        if not facts:
            out.append(("ERROR", "facts file is empty: every claim needs a source"))
        for n, row in enumerate(facts, 1):
            row = row + [""] * (4 - len(row))
            if not row[1].strip():
                out.append(("ERROR", f"fact {n} has no source: {row[0][:50]}"))
            elif row[2].strip().lower() != "yes":
                out.append(("WARN", f"fact {n} not marked checked against a second source: {row[0][:50]}"))
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=Path)
    ap.add_argument("--facts", type=Path)
    ap.add_argument("--target", type=float)
    ap.add_argument("--cta-keywords-file", type=Path, help="extra words (one per line) that must not end the script")
    a = ap.parse_args(argv)
    lines = load_lines(a.script)
    facts = None
    if a.facts:
        facts = [r.split("\t") for r in a.facts.read_text(encoding="utf-8-sig").splitlines() if r.strip() and not r.startswith("#")]
    extra = {w.strip().lower() for w in a.cta_keywords_file.read_text("utf-8").splitlines() if w.strip()} if a.cta_keywords_file else set()
    issues = lint(lines, a.target, facts, extra)
    for level, msg in issues:
        print(f"{level}: {msg}")
    errors = sum(1 for lv, _ in issues if lv == "ERROR")
    print(f"{len(lines)} lines, {errors} errors, {len(issues) - errors} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
