"""Spoken lines from Ollama. Kimi cloud first, then a local model. Never required for dry-run."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
MODELS = ("kimi-k2.6:cloud", "qwen2.5:3b")


def ollama_lines(topic: str, count: int = 7) -> dict[str, object] | None:
    prompt = (
        "Write an original short-video narration for people who do not follow this account. "
        "Rankers use watch time and sends. About half the audience watches muted. "
        "No real company, no celebrity, no medical or money advice, no invented results. "
        f"Topic: {topic}. Return JSON only. "
        "hooks is 3 strings, 5 to 9 words, each names the topic, no day-count, no secret. "
        f"lines is {count} short spoken strings, one idea each, last line loops back to the first. "
        "Simple words. No markdown."
    )
    for model in MODELS:
        try:
            raw = _chat(model, prompt, 90 if "cloud" in model else 180)
        except (OSError, urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError):
            continue
        parsed = _parse(raw, count)
        if parsed:
            return {"model": model, **parsed}
    return None


def _chat(model: str, prompt: str, timeout: int) -> str:
    body = json.dumps({
        "model": model,
        "stream": False,
        "think": False,
        "format": "json",
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(HOST + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["message"]["content"])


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
    return {"hooks": hooks, "lines": lines}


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
    for model in MODELS:
        try:
            raw = _chat(model, prompt, 90 if "cloud" in model else 180)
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


def _clip(text: str) -> str:
    words = re.sub(r"\s+", " ", text).strip().strip('"').split()
    return " ".join(words[:11])
