"""Beat-spec validation for the documentary style engine.

A spec is JSON: {"topic_id", "facts": "path/facts.tsv", "assets": {key: path}, "beats": [{"style","start","dur","data"}]}.
`check(spec)` returns (errors, warnings); `spec_hash(spec)` ties output names to topic + beats so a frame cache can
never be reused by another documentary (guardrail 3).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

STYLES_2D = {"swiss_grid", "doc_cinema", "callout_kit", "quote_cinema", "vhs", "evidence_board", "parchment_map",
             "terminal", "breaking_desk", "timeline_rail", "data_story", "isotype", "woodcut"}
STYLES_3D = {"globe_arcs", "low_poly_atlas", "exploded_view", "iso_cutaway", "deep_layers"}
PHOTO_STYLES = {"doc_cinema", "callout_kit", "vhs", "breaking_desk", "evidence_board"}   # composited over real media
NEEDS_SOURCE = {"data_story"}
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def spec_hash(spec: dict) -> str:
    body = json.dumps({"topic": spec.get("topic_id", ""), "beats": spec.get("beats", [])}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(body.encode("utf-8")).hexdigest()[:10]


def strings_in(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in {"photo", "source", "credit"} for s in strings_in(v)]
    if isinstance(value, list):
        return [s for v in value for s in strings_in(v)]
    return []


def photo_keys(value) -> list[str]:
    if isinstance(value, dict):
        out = [value["photo"]] if isinstance(value.get("photo"), str) else []
        return out + [k for v in value.values() if isinstance(v, (dict, list)) for k in photo_keys(v)]
    if isinstance(value, list):
        return [k for v in value for k in photo_keys(v)]
    return []


def facts_numbers(facts_text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(facts_text)}


def check(spec: dict, base: Path | None = None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    base = base or Path.cwd()
    beats = spec.get("beats") or []
    if not beats:
        return ["spec has no beats"], warnings
    assets = spec.get("assets", {})
    for key, path in assets.items():
        if not (base / path).is_file() and not Path(path).is_file():
            errors.append(f"asset '{key}' not found: {path}")
    facts_path = spec.get("facts")
    facts_text = ""
    if facts_path and (base / facts_path).is_file():
        facts_text = (base / facts_path).read_text(encoding="utf-8-sig")
    elif facts_path:
        errors.append(f"facts file not found: {facts_path}")
    known = facts_numbers(facts_text)
    prev_end = 0.0
    real = code = 0.0
    for i, beat in enumerate(beats, 1):
        style, start, dur, data = beat.get("style"), beat.get("start", 0), beat.get("dur", 0), beat.get("data", {})
        tag = f"beat {i} ({style})"
        if style not in STYLES_2D | STYLES_3D:
            errors.append(f"{tag}: unknown style")
        if dur <= 0:
            errors.append(f"{tag}: dur must be > 0")
        if start < prev_end - 0.001:
            errors.append(f"{tag}: starts at {start} before the previous beat ends at {prev_end}")
        elif start > prev_end + 0.05:
            warnings.append(f"{tag}: gap of {start - prev_end:.2f}s after the previous beat (shows the last beat again)")
        prev_end = max(prev_end, start + dur)
        photos = photo_keys(data)
        for key in photos:
            if key not in assets:
                errors.append(f"{tag}: photo '{key}' is not in assets")
        if style in PHOTO_STYLES and style != "evidence_board" and not photos:
            errors.append(f"{tag}: needs data.photo (a real archival image)")
        if style in NEEDS_SOURCE and not data.get("source"):
            errors.append(f"{tag}: data.source is required (shown as the SOURCE: footer)")
        if facts_text:
            for s in strings_in(data):
                for n in NUMBER.findall(s):
                    plain = n.replace(",", "")
                    if len(plain) >= 2 and plain not in known:
                        warnings.append(f"{tag}: number '{n}' on screen is not in facts.tsv")
        if photos or style in PHOTO_STYLES:
            real += dur
        else:
            code += dur
    total = real + code
    if total and real / total < 0.5:
        warnings.append(f"only {real / total:.0%} of the runtime is over real media; AGENTS.md wants 50-60% real evidence")
    return errors, warnings
