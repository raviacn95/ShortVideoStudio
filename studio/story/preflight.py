"""Fail-fast checks on writer files before any TTS, image generation or rendering.

    python -m studio.story.preflight --series paradox_stickman runs/writer/a.json [more.json]

Exit 1 with every error listed when a file would fail later; warnings never block.
Series with ``viral_rules: true`` (VIRAL_SHORTS_BIBLE formats) also need an image prompt per beat,
two visual metaphors and an action in every prompt.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from studio.lang import is_hindi
from studio.story.viral_rules import lint
from studio.story.writer_board import WRITER_LINES, load

WORDS_PER_S = 2.6       # Kokoro / Edge TTS pace measured on our reels
LINE_GAP_S = 0.25       # default silence between lines
CALLOUT_MAX = 28
HINDI_FONT = Path("C:/Windows/Fonts/Nirmala.ttc")
MIN_METAPHORS = 2
METAPHOR_HINTS = ("inside", "tiny", "giant", "huge", "operator", "control room", "dial", "x-ray", "cutaway", "as if", "like a", "shaped like", "miniature")
VAGUE = frozenset({"tiny", "huge", "big", "small", "some", "many", "lots", "very", "really", "thing"})
_ACTION = re.compile(r"\b\w+ing\b|\b(pokes?|grabs?|turns?|drops?|cracks?|falls?|runs?|jumps?|throws?|eats?|holds?|lifts?|breaks?|stamps?)\b", re.I)


def _prompts(data: dict[str, Any], n: int) -> list[str]:
    images = data.get("ai_images") or {}
    out = []
    for i in range(n):
        value = images.get(str(i), images.get(i)) if isinstance(images, dict) else None
        out.append(" ".join(value) if isinstance(value, list) else str(value or ""))
    return out


def check(data: dict[str, Any], series: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(errors, warnings) for one normalized writer file against its series."""
    errors: list[str] = []
    warnings: list[str] = []
    st = series.get("structure") or {}
    lines = [str(x) for x in data.get("lines") or []]
    n = len(lines)
    hooks = [str(h) for h in data.get("hooks") or [] if str(h).strip()]
    if len(hooks) != 3:
        errors.append(f"needs exactly 3 hooks, has {len(hooks)}")
    if not WRITER_LINES[0] <= n <= WRITER_LINES[1]:
        errors.append(f"needs {WRITER_LINES[0]}-{WRITER_LINES[1]} beats, has {n}")
    if len(data.get("visuals") or []) != n:
        errors.append(f"visuals ({len(data.get('visuals') or [])}) must match beats ({n})")
    max_words = int(float(st.get("scene_max_s", 4.0)) * WORDS_PER_S)
    for i, line in enumerate(lines):
        if len(line.split()) > max_words:
            errors.append(f"line {i}: {len(line.split())} words, over {max_words} (> {st.get('scene_max_s', 4)} s spoken)")
    pauses = data.get("pauses") or {}
    est = sum(len(x.split()) for x in lines) / WORDS_PER_S + LINE_GAP_S * max(0, n - 1) + sum(float(v) for v in pauses.values() if isinstance(v, (int, float)))
    lo, hi = float(st.get("min_s", 15)), float(st.get("max_s", 60))
    if not lo * 0.85 <= est <= hi * 1.1:
        errors.append(f"estimated {est:.0f} s spoken, outside {lo:.0f}-{hi:.0f} s")
    hindi = str(series.get("language", "")).startswith("hi")
    wrong = [i for i, x in enumerate(lines) if is_hindi(x) != hindi]
    if wrong:
        errors.append(f"lines {wrong} are not in the series language ({series.get('language')})")
    if hindi and not HINDI_FONT.is_file():
        errors.append(f"Hindi captions need {HINDI_FONT.name} (Nirmala UI)")
    for key, text in (data.get("callouts") or {}).items():
        if len(str(text)) > CALLOUT_MAX:
            errors.append(f"callout {key}: over {CALLOUT_MAX} characters")
        if not re.search(r"\d", str(text)) and VAGUE & set(str(text).lower().split()):
            warnings.append(f"callout {key} '{text}' is vague: show a number (e.g. 0.2s DELAY)")
    for issue in lint(lines):
        (errors if issue.hard else warnings).append(f"line {issue.line}: {issue.rule}: {issue.message}")
    if series.get("viral_rules"):
        prompts = _prompts(data, n)
        missing = [i for i, p in enumerate(prompts) if not p.strip()]
        if missing:
            errors.append(f"beats {missing} have no image prompt (this format draws every shot)")
        flagged = set(data.get("metaphors") or []) | {i for i, p in enumerate(prompts) if any(h in p.lower() for h in METAPHOR_HINTS)}
        if len(flagged) < MIN_METAPHORS:
            errors.append(f"needs {MIN_METAPHORS}+ visual metaphors or gags, has {len(flagged)} (mark beats with \"metaphor\": true)")
        still = [i for i, p in enumerate(prompts) if p.strip() and not _ACTION.search(p)]
        if still:
            warnings.append(f"beats {still}: no clear action in the image prompt (mute test)")
    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series", required=True)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    import yaml

    root = Path(__file__).resolve().parents[2]
    all_series = (yaml.safe_load((root / "configs" / "series.yaml").read_text(encoding="utf-8")) or {}).get("series") or {}
    series = all_series.get(args.series)
    if series is None:
        print(f"PREFLIGHT FAIL: unknown series {args.series}")
        return 1
    failed = False
    for path in args.files:
        try:
            errors, warnings = check(load(path), series)
        except (OSError, ValueError) as exc:
            errors, warnings = [f"unreadable: {exc}"], []
        failed = failed or bool(errors)
        print(f"{'FAIL' if errors else 'OK  '} {path}")
        for e in errors:
            print(f"   error: {e}")
        for w in warnings:
            print(f"   warn:  {w}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.exit(main())
