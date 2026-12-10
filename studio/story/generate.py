from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any

from studio.story.lyric_board import build_beats, lyrics_payload, parse_lyric_lines
from studio.story.retention import BANNED, apply_retention, wc
from studio.story.schema import validate_script
from studio.story.templates import TemplateSet, parse_topic, template_for

log = logging.getLogger("studio.story")
MIN_SPOKEN_WORDS = 60



def generate(
    topic: str,
    series: dict[str, Any],
    *,
    mode: str = "reel",
    series_id: str = "",
    learned: list[str] | None = None,
    lyrics_text: str | None = None,
    use_ollama: bool = False,
    judge_cache: Path | None = None,
) -> dict[str, Any]:
    topic = _clean(topic)
    if mode == "lyrics" and series.get("format") == "motion_comic_lyric":
        return _motion_comic_lyric(topic, series, series_id=series_id, lyrics_text=lyrics_text)
    st = series["structure"]
    day = int(hashlib.sha1(topic.encode()).hexdigest(), 16) % 90 + 1
    kit = template_for(series)
    hooks = _hook_variants(topic, kit)
    for hook in hooks:
        if learned and any(pattern.lower() in hook["text"].lower() for pattern in learned if pattern):
            hook["score"] += 5
    winner = max(hooks, key=lambda h: h["score"])
    beats = _beats(topic, winner["text"], series, day, st, kit)
    payload = {
        "topic": topic,
        "series": series_id,
        "mode": mode,
        "hook": {"text": winner["text"], "duration": float(st["hook_s"]), "variant": winner["id"]},
        "hook_variants": hooks,
        "beats": beats,
        "twist": next(b["line"] for b in beats if b.get("role") == "payoff"),
        "payoff": next(b["line"] for b in beats if b.get("role") == "payoff"),
        "cta": next(b["line"] for b in beats if b.get("role") == "cta"),
        "caption": _caption(series, day, winner["text"]),
        "hashtags": (series.get("hashtags") or {}).get("core", [])[: (series.get("hashtags") or {}).get("max", 8)],
        "cover_text": " ".join(winner["text"].split()[:4]),
        "disclosure": series["disclosure"],
        "bible": {"look": series["bible"]["look"], "catchphrases": series["bible"].get("catchphrases", [])},
    }
    if use_ollama and mode != "lyrics":
        from studio.story.ollama_lines import ollama_lines
        from studio.story.writer_board import resize, writer_count

        sized = writer_count()
        if sized:  # the writer's beats set the length: no template filler lines (a retention leak)
            payload["beats"] = resize(payload["beats"], sized)
        spoken = ollama_lines(topic, len(payload["beats"]), series)
        if spoken:
            _apply_spoken(payload, spoken, int(st["hook_max_words"]), topic)
            if sized:
                for beat in payload["beats"]:
                    beat["duration"] = _speakable(str(beat["line"]), st)
            payload["caption"] = _caption(series, day, str(payload["hook"]["text"]))
    _select_hook(payload, topic, series, st, day, use_ollama=use_ollama and mode != "lyrics", judge_cache=judge_cache)
    _fill(payload["beats"], st)
    _retain(payload, topic, int(st["hook_max_words"]))
    validate_script(payload, st["min_s"], st["max_s"], st["scene_min_s"], st["scene_max_s"], st["hook_max_words"])
    if mode == "lyrics":
        payload["lyrics"] = generate_lyrics(topic, series)
    return payload


def generate_lyrics(topic: str, series: dict[str, Any]) -> dict[str, Any]:
    theme = _clean(topic)
    bpm = 100
    verse = [
        _lyric_line(f"{theme} on a Monday grind", 8),
        _lyric_line("small steps beat a lucky find", 8),
        _lyric_line("one system you can actually keep", 9),
        _lyric_line("proof in the file, not in the speak", 9),
    ]
    chorus = [
        _lyric_line("save it, send it, try again", 7),
        _lyric_line(str(series["bible"]["catchphrases"][0]).lower().rstrip("."), 8),
    ]
    return {
        "theme": theme,
        "tempo_bpm": bpm,
        "rhyme_scheme": "AABB",
        "original": True,
        "sections": [
            {"type": "verse", "lines": verse},
            {"type": "chorus", "lines": chorus},
            {"type": "bridge", "lines": [_lyric_line("follow for the next small win", 8)]},
        ],
    }


def _lyric_line(text: str, syllables: int) -> dict[str, Any]:
    return {"text": text, "syllables": syllables}


_SATURATED = re.compile(r"\b(secret|day \d+|i applied|heard nothing)\b", re.I)
_MOVES = {
    "hook": "slow push-in, action already happening",
    "tension": "locked close-up, almost still",
    "escalation": "handheld drift toward the object",
    "payoff": "eye-level medium, the action completes",
    "cta": "wide locked-off, same framing as the opening shot",
}
_FEEL = {"hook": "curious", "tension": "tense", "escalation": "urgent", "payoff": "confident", "cta": "warm"}


def _hook_variants(topic: str, kit: TemplateSet) -> list[dict[str, Any]]:
    raw = kit.hooks(parse_topic(topic))
    out = []
    for i, text in enumerate(raw):
        words = text.split()
        if len(words) > 11:
            text = " ".join(words[:11])
        out.append({"id": i, "text": text, "score": _rubric(text, topic)})
    return out


def _rubric(text: str, topic: str = "") -> int:
    words = text.split()
    score = 3 if 4 <= len(words) <= 9 else 1 if len(words) < 12 else 0
    keys = [w.lower() for w in topic.split() if len(w) > 3]
    if keys and any(w in text.lower() for w in keys):
        score += 3
    if re.search(r"\byou(?:r)?\b", text, re.I):
        score += 2
    if re.search(r"\b(until|after|before|change|changed|fixed|only)\b", text, re.I):
        score += 2
    if _SATURATED.search(text):
        score -= 4
    if all(len(w) < 14 for w in words):
        score += 1
    return score


def _beats(topic: str, hook: str, series: dict[str, Any], day: int, st: dict[str, Any], kit: TemplateSet) -> list[dict[str, Any]]:
    look = series["bible"]["look"]
    parts = parse_topic(topic)
    query = parts.subject if kit.subject_led else _noun(topic)
    cta = str(series["bible"]["cta"]).replace("{next}", str(day + 1))
    rows = kit.rows(parts, cta)
    beats = []
    for i, (role, line, action) in enumerate(rows):
        line = hook if role == "hook" else line
        beats.append({
            "id": i,
            "role": role,
            "line": line,
            "visual_query": query,
            "visual_prompt": _shot(series, action, role, loop=role == "cta", subject_led=kit.subject_led),
            "negative_prompt": look["negative_prompt"],
            "camera": _MOVES[role],
            "duration": _speakable(line, st),
            "emotion": _FEEL[role],
        })
    _grow(beats, series, st, kit, parts, query)
    _fill(beats, st)
    return beats


def _speakable(text: str, st: dict[str, Any]) -> float:
    need = len(text.split()) / 2.5
    return round(min(float(st["scene_max_s"]), max(float(st["scene_min_s"]), need)), 1)


def _fill(beats: list[dict[str, Any]], st: dict[str, Any]) -> None:
    lo, hi = float(st["min_s"]), float(st["max_s"])
    cap, floor = float(st["scene_max_s"]), float(st["scene_min_s"])
    if sum(float(b["duration"]) for b in beats) + 1e-6 < lo:
        for beat in (beats[-2], *beats[1:-2], beats[0], beats[-1]):
            room = cap - float(beat["duration"])
            gap = lo - sum(float(b["duration"]) for b in beats)
            if gap <= 0.05:
                break
            beat["duration"] = round(float(beat["duration"]) + min(room, gap), 1)
    while sum(float(b["duration"]) for b in beats) + 1e-6 < lo and float(beats[-2]["duration"]) + 0.1 <= cap:
        beats[-2]["duration"] = round(float(beats[-2]["duration"]) + 0.1, 1)
    gap = sum(float(b["duration"]) for b in beats) - hi
    for beat in reversed(beats):
        if gap <= 0.05:
            break
        cut = min(float(beat["duration"]) - floor, gap)
        beat["duration"] = round(float(beat["duration"]) - cut, 1)
        gap -= cut


def _shot(series: dict[str, Any], action: str, role: str, *, loop: bool, subject_led: bool = False) -> str:
    look = series["bible"]["look"]["style_prompt"]
    end = " Match the opening shot so a replay feels continuous." if loop else ""
    if subject_led:  # stock search reads the first words: lead with the subject itself
        return f"{action}. {_MOVES[role]}. {look}. No text, no logos.{end}"
    chars = (series["bible"].get("characters") or [])
    who = str(chars[0].get("description") or chars[0].get("name") or "one subject").split(",")[0].strip() if chars else "one subject"
    return f"{who}, {action}. {_MOVES[role]}. {look}. No text, no logos.{end}"


def _noun(topic: str) -> str:
    return " ".join(_clean(topic).split()[:4]) or "this"


def _apply_spoken(payload: dict[str, Any], spoken: dict[str, object], hook_max: int, topic: str) -> None:
    hooks = [str(h) for h in spoken["hooks"]]  # type: ignore[index]
    lines = [str(ln) for ln in spoken["lines"]]  # type: ignore[index]
    payload["hook_variants"] = [{"id": i, "text": " ".join(h.split()[:hook_max]), "score": _rubric(h, topic)} for i, h in enumerate(hooks)]
    ranked = [h for h in payload["hook_variants"] if _hook_ok(str(h["text"]), topic)]
    winner = ranked[0] if ranked else max(payload["hook_variants"], key=lambda h: h["score"])  # writer lists its best first
    payload["hook"]["text"] = winner["text"]
    payload["hook"]["variant"] = winner["id"]
    for beat, line in zip(payload["beats"], lines):
        beat["line"] = line
    for beat, shot in zip(payload["beats"], spoken.get("visuals") or []):  # type: ignore[union-attr]
        if str(shot).strip():
            beat["stock_query"] = str(shot).strip()
    for index, prompt in (spoken.get("ai_images") or {}).items():  # type: ignore[union-attr]
        if 0 <= int(index) < len(payload["beats"]):
            prompts = prompt if isinstance(prompt, list) else [prompt]
            payload["beats"][int(index)]["ai_prompt"] = str(prompts[0])
            if len(prompts) > 1:
                payload["beats"][int(index)]["ai_prompt_b"] = str(prompts[1])  # second shot, cut on a word edge
    for index, seconds in (spoken.get("pauses") or {}).items():  # type: ignore[union-attr]
        if 0 < int(index) < len(payload["beats"]):
            payload["beats"][int(index)]["pause_before"] = float(seconds)
    for index, text in (spoken.get("callouts") or {}).items():  # type: ignore[union-attr]
        if 0 <= int(index) < len(payload["beats"]):
            payload["beats"][int(index)]["callout"] = str(text)
    for index, spec in (spoken.get("diagrams") or {}).items():  # type: ignore[union-attr]
        if 0 <= int(index) < len(payload["beats"]):
            payload["beats"][int(index)]["diagram"] = dict(spec)
    for index, kind in (spoken.get("sfx") or {}).items():  # type: ignore[union-attr]
        payload["beats"][int(index)]["sfx"] = str(kind)  # writer-picked sound for this beat
    for index, look in (spoken.get("lighting") or {}).items():  # type: ignore[union-attr]
        payload["beats"][int(index)]["look"] = str(look)  # writer-picked grade, over the act look
    payload["beats"][0]["line"] = winner["text"]
    payload["twist"] = next(b["line"] for b in payload["beats"] if b.get("role") == "payoff")
    payload["payoff"] = payload["twist"]
    payload["cta"] = next(b["line"] for b in payload["beats"] if b.get("role") == "cta")
    payload["cover_text"] = " ".join(winner["text"].split()[:4])
    payload["writer"] = spoken["model"]


def _caption(series: dict[str, Any], day: int, hook: str) -> str:
    title = str(series.get("title", "")).replace("{n}", str(day))
    tags = " ".join((series.get("hashtags") or {}).get("core", [])[:5])
    return f"{title}. {hook} {series['disclosure']}. {tags}".strip()


def spoken_words(script: dict[str, Any]) -> int:
    return sum(len(str(beat.get("line") or "").split()) for beat in script.get("beats") or [])


def enforce_word_floor(script: dict[str, Any], st: dict[str, Any], *, mode: str) -> None:
    """60 spoken words by extra beats. Raise when max_s cannot hold them."""
    if mode == "lyrics" and script.get("format") == "motion_comic_lyric":
        return
    words = spoken_words(script)
    if words >= MIN_SPOKEN_WORDS:
        return
    from studio.pipeline import FatalStageError

    raise FatalStageError(f"story: {words} words cannot reach {MIN_SPOKEN_WORDS} inside {st['max_s']}s")


def _hook_ok(text: str, topic: str) -> bool:
    if not 3 <= wc(text) <= 12:
        return False
    low = text.lower()
    if any(phrase in low for phrase in BANNED) or re.search(r"\bday\s+\d+\b", low) or _SATURATED.search(text):
        return False
    keys = [word.lower() for word in topic.split() if len(word) > 3]
    return not keys or any(word in low for word in keys)


def _best_hook(texts: list[str], topic: str, scores: list[dict[str, Any]]) -> int | None:
    by_index = {int(row["index"]): row for row in scores if isinstance(row, dict) and "index" in row}
    best_i: int | None = None
    best = -1.0
    for index, text in enumerate(texts):
        row = by_index.get(index)
        if row is None or row.get("pass") is False or not _hook_ok(text, topic):
            continue
        total = float(row.get("curiosity") or 0) + float(row.get("clarity") or 0)
        if total > best:
            best = total
            best_i = index
    return best_i


def _read_judge(path: Path | None, texts: list[str]) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if data.get("hooks") != texts or not isinstance(data.get("winner"), int):
        return None
    return data


def _write_judge(path: Path | None, texts: list[str], winner: int, model: str, scores: list[dict[str, Any]]) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"hooks": texts, "winner": winner, "model": model, "scores": scores}, indent=2), encoding="utf-8")


def _select_hook(
    payload: dict[str, Any],
    topic: str,
    series: dict[str, Any],
    st: dict[str, Any],
    day: int,
    *,
    use_ollama: bool,
    judge_cache: Path | None,
) -> None:
    texts = [str(hook["text"]) for hook in payload["hook_variants"]]
    if not use_ollama:
        payload["judge"] = "rubric"
        return
    if payload.get("writer"):  # the writer ranked its hooks in the same call: no second LLM round trip
        payload["judge"] = str(payload["writer"])
        return
    cached = _read_judge(judge_cache, texts)
    model = "cache"
    if cached is not None:
        winner = int(cached["winner"])
    else:
        from studio.story.ollama_lines import judge_hooks

        judged = judge_hooks(texts, topic)
        if not judged:
            log.info("judge_fallback", extra={"reason": "ollama_unavailable"})
            payload["judge"] = "rubric"
            return
        scores = list(judged["scores"])  # type: ignore[arg-type]
        picked = _best_hook(texts, topic, scores)
        if picked is None:
            log.info("judge_fallback", extra={"reason": "no_passing_hook"})
            payload["judge"] = "rubric"
            return
        winner = picked
        model = str(judged.get("model") or "ollama")
        _write_judge(judge_cache, texts, winner, model, scores)
    if not 0 <= winner < len(texts) or not _hook_ok(texts[winner], topic):
        log.info("judge_fallback", extra={"reason": "cached_hook_rejected"})
        payload["judge"] = "rubric"
        return
    hook = payload["hook_variants"][winner]
    payload["judge"] = model
    payload["hook"]["text"] = hook["text"]
    payload["hook"]["variant"] = hook["id"]
    payload["beats"][0]["line"] = hook["text"]
    payload["beats"][0]["duration"] = _speakable(str(hook["text"]), st)
    payload["cover_text"] = " ".join(str(hook["text"]).split()[:4])
    payload["caption"] = _caption(series, day, str(hook["text"]))
    payload["twist"] = next(beat["line"] for beat in payload["beats"] if beat.get("role") == "payoff")
    payload["payoff"] = payload["twist"]


def _grow(beats: list[dict[str, Any]], series: dict[str, Any], st: dict[str, Any], kit: TemplateSet, parts: Any, query: str) -> None:
    """Add one-idea beats until 60 words or the next beat would pass max_s."""
    used = {str(beat["line"]) for beat in beats}
    added = 0
    while spoken_words({"beats": beats}) < MIN_SPOKEN_WORDS and added < 16:
        role = "tension" if added % 2 == 0 else "escalation"
        line = _fresh_line(kit.filler[role], parts, used, added)
        if line is None:
            break
        dur = _speakable(line, st)
        if sum(float(beat["duration"]) for beat in beats) + dur > float(st["max_s"]) + 1e-6:
            break
        action = kit.filler_action[role].format(noun=parts.noun, subject=parts.subject)
        beats.insert(_slot(beats, role), {
            "id": 0,
            "role": role,
            "line": line,
            "visual_query": query,
            "visual_prompt": _shot(series, action, role, loop=False, subject_led=kit.subject_led),
            "negative_prompt": series["bible"]["look"]["negative_prompt"],
            "camera": _MOVES[role],
            "duration": dur,
            "emotion": _FEEL[role],
        })
        used.add(line)
        added += 1
    for index, beat in enumerate(beats):
        beat["id"] = index


def _fresh_line(bank: tuple[str, ...], parts: Any, used: set[str], salt: int) -> str | None:
    for step in range(len(bank)):
        line = bank[(salt + step) % len(bank)].format(noun=parts.noun, subject=parts.subject)
        if line not in used and wc(line) <= 12:
            return line
    return None


def _slot(beats: list[dict[str, Any]], role: str) -> int:
    anchor = "escalation" if role == "tension" else "payoff"
    for index, beat in enumerate(beats):
        if beat["role"] == anchor:
            return index
    return max(len(beats) - 1, 0)


def _retain(payload: dict[str, Any], topic: str, hook_max: int) -> None:
    errors = apply_retention(payload, topic, hook_max=hook_max)
    if errors:
        payload["gate_errors"] = errors
    else:
        payload.pop("gate_errors", None)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().rstrip(".")


def _motion_comic_lyric(
    topic: str,
    series: dict[str, Any],
    *,
    series_id: str,
    lyrics_text: str | None,
) -> dict[str, Any]:
    st = series["structure"]
    lines = parse_lyric_lines(lyrics_text or "")
    beats = build_beats(series, lines)
    hook_line = lines[0] if lines else topic
    hook_words = hook_line.split()
    if len(hook_words) > int(st["hook_max_words"]):
        hook_line = " ".join(hook_words[: int(st["hook_max_words"])])
    tags = (series.get("hashtags") or {}).get("core", [])[: (series.get("hashtags") or {}).get("max", 8)]
    payload = {
        "topic": topic,
        "series": series_id,
        "mode": "lyrics",
        "format": "motion_comic_lyric",
        "hook": {"text": hook_line, "duration": float(st["hook_s"]), "variant": 0},
        "hook_variants": [{"id": 0, "text": hook_line, "score": _rubric(hook_line)}],
        "beats": beats,
        "twist": beats[max(0, len(beats) - 2)]["line"],
        "payoff": beats[max(0, len(beats) - 2)]["line"],
        "cta": beats[-1]["line"],
        "caption": f"{series.get('title', topic)}. {hook_line} {series['disclosure']}.",
        "hashtags": tags,
        "cover_text": " ".join(hook_line.split()[:4]),
        "disclosure": series["disclosure"],
        "bible": {"look": series["bible"]["look"], "catchphrases": series["bible"].get("catchphrases", [])},
        "lyrics": lyrics_payload(topic, lines),
    }
    validate_script(payload, st["min_s"], st["max_s"], st["scene_min_s"], st["scene_max_s"], st["hook_max_words"])
    return payload
