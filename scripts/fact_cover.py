"""Check that every spoken line of a script is backed by a row in facts.tsv, and that every fact is used.

    python scripts/fact_cover.py script.txt facts.tsv

Tag a spoken line with the fact rows it relies on: `... [f:1,4]` (row numbers of facts.tsv, counting data rows from 1).
Lines that carry no checkable claim are tagged `[opinion]` (a feeling or a question) or `[cta]` (the closing prompt).
Reports: uncited lines, tags pointing at missing rows, facts never used, and cited facts that are not yet checked=yes
(single source). Exit code 1 on an uncited line or a bad tag. This is the deterministic half of the fact-checker pass;
a reviewer agent (.claude/agents/story-fact-checker.md) then reads the lines against the sources for meaning.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REF = re.compile(r"\[f:([\d,\s]+)\]")
MARK = re.compile(r"\[(opinion|cta)\]")


def read_lines(path: Path) -> list[str]:
    return [ln.strip() for ln in path.read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.startswith("#")]


def read_facts(path: Path) -> list[list[str]]:
    return [ln.split("\t") for ln in path.read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.startswith("#")]


def cover(lines: list[str], facts: list[list[str]]) -> tuple[list[tuple[str, str]], set[int]]:
    issues: list[tuple[str, str]] = []
    used: set[int] = set()
    for n, line in enumerate(lines, 1):
        refs = [int(x) for m in REF.findall(line) for x in re.split(r"[,\s]+", m.strip()) if x]
        marked = MARK.search(line)
        if not refs and not marked:
            issues.append(("ERROR", f"line {n} cites no fact and is not marked [opinion]/[cta]: {REF.sub('', line)[:60]}"))
        for r in refs:
            if not 1 <= r <= len(facts):
                issues.append(("ERROR", f"line {n} cites fact {r} but facts.tsv has {len(facts)} rows"))
                continue
            used.add(r)
            row = facts[r - 1] + [""] * 3
            if row[2].strip().lower() != "yes":
                issues.append(("WARN", f"line {n} rests on fact {r} not marked checked=yes (single source): {row[0][:50]}"))
    return issues, used


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", type=Path)
    ap.add_argument("facts", type=Path)
    a = ap.parse_args(argv)
    facts = read_facts(a.facts)
    issues, used = cover(read_lines(a.script), facts)
    for i, row in enumerate(facts, 1):
        if i not in used:
            issues.append(("WARN", f"fact {i} is never used in the script: {row[0][:60]}"))
    for level, message in issues:
        print(f"{level}: {message}")
    errors = sum(level == "ERROR" for level, _ in issues)
    print(f"{len(facts)} facts, {len(used)} used, {errors} errors, {len(issues) - errors} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
