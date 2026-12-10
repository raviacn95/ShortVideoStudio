"""Spoken lines from Ollama. Never required: callers fall back to templates.

Speed notes, measured on an integrated-GPU laptop: generation runs ~6 tok/s for an
8B model and ~13 tok/s for a 3B one, so the cost is the number of output tokens and
the number of calls. One call writes and ranks the hooks; output is capped and
constrained to a JSON schema; cloud models that answer 401/402/404 are skipped for
the rest of the process instead of being retried on every call.

Claude: when ANTHROPIC_API_KEY is set, Claude writes first (a few seconds, strongest
facts); names starting with "claude-" go to the Anthropic Messages API, everything
else to Ollama. Models without a usable key are skipped.

Without API credit, Claude is reached through the signed-in ``claude`` CLI (Claude
subscription). STUDIO_WRITER_FILE=path.json ({"model", "hooks", "lines"}) supplies
lines written elsewhere (e.g. by Claude in a chat) and skips every model call.

Models: STUDIO_OLLAMA_MODELS="model-a,model-b" (tried in order), else MODELS.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any

log = logging.getLogger("studio.story")
HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
# Cloud first (fast, strong) when the account allows it; then the best local writer.
CLAUDE_MODEL = os.environ.get("STUDIO_CLAUDE_MODEL", "claude-sonnet-5-5")
MODELS = (CLAUDE_MODEL, "kimi-k2.6:cloud", "qwen3:latest", "qwen2.5:3b")
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
_ANTHROPIC_VERSION = "2023-06-01"
_DEAD_STATUS = (401, 402, 403, 404)  # no plan, no auth, or model not pulled: never retry this run
_dead: set[str] = set()
_TOKENS_BASE = 90      # 3 hooks + JSON syntax
_TOKENS_PER_LINE = 32  # one 6-12 word line + its 2-4 word stock search, with quotes and commas
_TEMPERATURE = 0.5
_KEEP_ALIVE = "30m"    # keep the writer loaded between jobs; a reload costs ~6 s

_LINES_SCHEMA = {
    "type": "object",
    "properties": {
        "hooks": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 3},
        "lines": {"type": "array", "items": {"type": "string"}},
        "visuals": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["hooks", "lines"],
}


def lines_schema(count: int) -> dict[str, Any]:
    """Structured output that forces exactly ``count`` lines, so the reply is never short."""
    exact = {"type": "array", "items": {"type": "string"}, "minItems": count, "maxItems": count}
    return {**_LINES_SCHEMA, "properties": {**_LINES_SCHEMA["properties"], "lines": exact, "visuals": exact}}


def max_tokens(count: int) -> int:
    return _TOKENS_BASE + _TOKENS_PER_LINE * count


def models() -> tuple[str, ...]:
    raw = os.environ.get("STUDIO_OLLAMA_MODELS", "")
    picked = tuple(m.strip() for m in raw.split(",") if m.strip())
    usable = (m for m in (picked or MODELS) if m not in _dead)
    return tuple(m for m in usable if not _is_claude(m) or os.environ.get("ANTHROPIC_API_KEY") or shutil.which("claude"))


def _is_claude(model: str) -> bool:
    return model.startswith("claude-")


def _timeout(model: str) -> int:
    return 60 if "cloud" in model or _is_claude(model) else 150


def build_prompt(topic: str, count: int, series: dict[str, Any] | None = None) -> str:
    series = series or {}
    niche = str(series.get("niche") or "short explainer videos")
    tone = str(series.get("tone") or "plain, warm, spoken")
    return (
        f"You write narration for a 30-second vertical video in a channel about {niche}.\n"
        f"Topic: {topic}\nTone: {tone}\n"
        "Rules:\n"
        "- Be accurate. Explain the real cause or mechanism with specific, correct facts. "
        "Leave out anything you are not sure is true. No invented numbers, results, people or companies.\n"
        "- No medical or money advice. No celebrities.\n"
        "- hooks: 3 different opening lines, 5 to 9 words, each names the topic and makes the viewer "
        "want the answer. Best hook first. Never 'did you know', 'in this video', 'secret', or a day count.\n"
        f"- lines: exactly {count} spoken lines, 6 to 11 words each, one complete sentence per line, simple words, "
        "no emojis or hashtags. Line 1 states the puzzle. The middle lines explain it step by step. "
        "The second-to-last line lands the answer. The last line is a loop line that leads "
        "straight back into line 1 so the video replays seamlessly; do not repeat a hook word for word.\n"
        f"- visuals: {count} stock-photo search terms, one per line, 2 to 4 concrete nouns a camera can "
        "photograph (e.g. 'airplane window clouds'). No people's names, brands, logos, text or artworks.\n"
        'Return JSON only: {"hooks": [3 strings], "lines": [' + str(count) + ' strings], "visuals": [' + str(count) + " strings]}."
    )


def ollama_lines(topic: str, count: int = 7, series: dict[str, Any] | None = None) -> dict[str, object] | None:
    supplied = _writer_file(count)
    if supplied:
        return supplied
    prompt = build_prompt(topic, count, series)
    for model in models():
        try:
            raw = _chat(model, prompt, _timeout(model), lines_schema(count), max_tokens(count))
        except (OSError, urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
            log.info("writer_failed", extra={"model": model, "error": str(exc)[:160]})
            continue
        try:
            parsed = _parse(raw, count)
        except (json.JSONDecodeError, ValueError):
            parsed = None
        if parsed:
            return {"model": model, **parsed}
        log.info("ollama_unusable", extra={"model": model, "reason": "reply did not match the line count"})
    return None


def _chat(model: str, prompt: str, timeout: int, schema: dict[str, Any] | None = None, tokens: int = 420) -> str:
    if _is_claude(model):
        return _claude(model, prompt, timeout, tokens)
    body = json.dumps({
        "model": model,
        "stream": False,
        "think": False,
        "format": schema or "json",
        "keep_alive": _KEEP_ALIVE,
        "options": {"num_predict": tokens, "temperature": _TEMPERATURE},
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(HOST + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in _DEAD_STATUS:
            _dead.add(model)
            log.warning("ollama_model_unavailable", extra={"model": model, "status": exc.code})
        raise
    return str(data["message"]["content"])


def _writer_file(count: int) -> dict[str, object] | None:
    path = os.environ.get("STUDIO_WRITER_FILE")
    if not path:
        return None
    from studio.story.writer_board import extras, load

    data = load(path)  # atomic beats or parallel arrays
    raw = json.dumps(data, ensure_ascii=False)
    given = data.get("lines") or []
    if len(given) != count:  # the story stage sizes the beats from the writer: a mismatch is a bug, not padding
        raise ValueError(f"STUDIO_WRITER_FILE {path}: has {len(given)} lines; the story has {count} beats (writer files need 9-12 lines)")
    parsed = _parse(raw, count)
    if parsed:
        parsed = {**parsed, **extras(data, count)}  # type: ignore[dict-item]
    if not parsed:
        raise ValueError(f"STUDIO_WRITER_FILE {path}: need 3 hooks and {count} lines")
    from studio.story.viral_rules import lint

    hard = [f"line {i.line}: {i.message}" for i in lint([str(x) for x in given]) if i.hard]
    if hard:  # fail before voice and visuals are spent on a script QA would reject
        raise ValueError(f"STUDIO_WRITER_FILE {path}: VIRAL_SHORTS_BIBLE rules: " + "; ".join(hard))
    return {"model": str(json.loads(raw).get("model") or "writer-file"), **parsed}


def _claude(model: str, prompt: str, timeout: int, tokens: int) -> str:
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return _claude_api(model, prompt, timeout, tokens)
        except urllib.error.HTTPError:
            if not shutil.which("claude"):
                raise  # e.g. 400 "credit balance is too low": try the subscription CLI instead
    return _claude_cli(prompt, timeout)


def _claude_cli(prompt: str, timeout: int) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise OSError("claude CLI not found")
    cmd = [exe, "-p", "--model", "sonnet", "--tools", "", "--no-session-persistence"]
    done = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout, encoding="utf-8")
    if done.returncode != 0 or "{" not in done.stdout:
        raise OSError(f"claude CLI failed: {(done.stdout or done.stderr).strip()[:120]}")
    return done.stdout


def _claude_api(model: str, prompt: str, timeout: int, tokens: int) -> str:
    body = json.dumps({
        "model": model,
        "max_tokens": tokens + 200,  # Claude's tokenizer and JSON spacing run longer than the local cap
        "temperature": _TEMPERATURE,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    headers = {
        "Content-Type": "application/json",
        "x-api-key": os.environ["ANTHROPIC_API_KEY"],
        "anthropic-version": _ANTHROPIC_VERSION,
    }
    req = urllib.request.Request(ANTHROPIC_URL, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in _DEAD_STATUS:
            _dead.add(model)
            log.warning("claude_unavailable", extra={"model": model, "status": exc.code})
        raise
    return "".join(part.get("text", "") for part in data.get("content", []) if part.get("type") == "text")


def _parse(raw: str, count: int) -> dict[str, list[str]] | None:
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None
    data = json.loads(raw[start : end + 1])
    hooks = _strings(data.get("hooks"))[:3]
    lines = _strings(data.get("lines"))[:count]
    if len(hooks) < 3 or len(lines) < count:
        return None
    out: dict[str, list[str]] = {"hooks": hooks, "lines": lines}
    raw_visuals = data.get("visuals") if isinstance(data.get("visuals"), list) else []
    visuals = [" ".join(str(v).split()[:4]) for v in raw_visuals if str(v).strip()][:count]  # 1-4 word searches
    if len(visuals) == count:
        out["visuals"] = visuals
    diagrams = {int(k): v for k, v in (data.get("diagrams") or {}).items() if str(k).isdigit() and int(k) < count and diagram_ok(v)} if isinstance(data.get("diagrams"), dict) else {}
    if diagrams:
        out["diagrams"] = diagrams  # type: ignore[assignment]
    images = _ai_images(data.get("ai_images"), count)
    if images:
        out["ai_images"] = images  # type: ignore[assignment]
    callouts = _callouts(data.get("callouts"), count)
    if callouts:
        out["callouts"] = callouts  # type: ignore[assignment]
    pauses = _pauses(data.get("pauses"), count)
    if pauses:
        out["pauses"] = pauses  # type: ignore[assignment]
    return out


def diagram_ok(spec: object) -> bool:
    from studio.visuals.diagram import valid

    return valid(spec)


def _ai_images(raw: object, count: int) -> dict[int, str | list[str]]:
    """Sparse {line index: image prompt} for scenes stock photos cannot show.

    A list of two prompts gives the line two shots: the second cuts in on a word edge.
    """
    if not isinstance(raw, dict):
        return {}
    picked: dict[int, str | list[str]] = {}
    for key, prompt in raw.items():
        prompts = prompt if isinstance(prompt, list) else [prompt]
        texts = [t for t in (" ".join(str(p).split())[:300] for p in prompts[:2]) if t]
        if str(key).isdigit() and 0 <= int(key) < count and texts:
            picked[int(key)] = texts if len(texts) > 1 else texts[0]
    return picked


PAUSE_RANGE = (0.15, 0.7)  # QA fails a silence over 0.8 s


def _pauses(raw: object, count: int) -> dict[int, float]:
    """Sparse {line index: seconds of silence before it}; line 0 has no pause."""
    if not isinstance(raw, dict):
        return {}
    out: dict[int, float] = {}
    for key, value in raw.items():
        try:
            seconds = float(value)
        except (TypeError, ValueError):
            continue
        if str(key).isdigit() and 0 < int(key) < count:
            out[int(key)] = round(min(max(seconds, PAUSE_RANGE[0]), PAUSE_RANGE[1]), 2)
    return out


def _callouts(raw: object, count: int) -> dict[int, str]:
    """Sparse {line index: short big-text card} such as "26 FAKE CBI"."""
    if not isinstance(raw, dict):
        return {}
    return {int(k): " ".join(str(v).split())[:28] for k, v in raw.items() if str(k).isdigit() and 0 <= int(k) < count and str(v).strip()}


def judge_hooks(hooks: list[str], topic: str) -> dict[str, object] | None:
    """Score hook variants. None means Ollama is down or the reply is unusable."""
    prompt = (
        "Judge these short-video hooks for retention. "
        "Score curiosity and clarity from 0 to 10. "
        "pass is false when the hook has 12 or more words, omits the topic, "
        "or uses a banned pattern (did you know, in this video, day N, fake results, like and subscribe). "
        "Return JSON only: {\"scores\":[{\"index\":0,\"curiosity\":0,\"clarity\":0,\"pass\":true}]}. "
        + json.dumps({"topic": topic, "hooks": [{"index": i, "text": text} for i, text in enumerate(hooks)]})
    )
    for model in models():
        try:
            raw = _chat(model, prompt, _timeout(model))
        except (OSError, urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError, ValueError):
            continue
        scores = _judge_scores(raw)
        if scores:
            return {"model": model, "scores": scores}
    return None


def _judge_scores(raw: str) -> list[dict[str, object]] | None:
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None
    data = json.loads(raw[start : end + 1])
    rows = data.get("scores")
    if not isinstance(rows, list):
        return None
    scores: list[dict[str, object]] = []
    for row in rows:
        if not isinstance(row, dict) or "index" not in row:
            continue
        scores.append({
            "index": int(row["index"]),
            "curiosity": float(row.get("curiosity") or 0),
            "clarity": float(row.get("clarity") or 0),
            "pass": bool(row.get("pass", True)),
        })
    return scores or None


def _strings(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    out = []
    for item in value:
        if not isinstance(item, str):
            continue
        text = _clip(item)
        if len(text.split()) >= 3:
            out.append(text)
    return out


_SOFT_MAX_WORDS = 12   # a line longer than this is trimmed at a natural break
_HARD_MAX_WORDS = 14   # only past this is it cut mid-phrase


def _clip(text: str) -> str:
    """Shorten long lines without leaving them mid-sentence ("pass the nectar to")."""
    words = re.sub(r"\s+", " ", text).strip().strip('"').split()
    if len(words) <= _SOFT_MAX_WORDS:
        return " ".join(words)
    for end in range(_SOFT_MAX_WORDS, 3, -1):  # last clause break within the soft limit
        if words[end - 1][-1:] in ",;:.!?":
            return " ".join(words[:end]).rstrip(",;:") + "."
    return " ".join(words[:_HARD_MAX_WORDS])
