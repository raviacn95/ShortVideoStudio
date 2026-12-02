"""gemini_video_critic.py - judge the FINISHED video the way a viewer sees it, within Gemini's free tier.

Samples ~10 downscaled 540px frames from the finished MP4 (3 in the hook, rest across
body + end) and asks Gemini for an advisory structured rubric report.
Never raises and never blocks a render when offline, unauthenticated, or capped.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Sequence

from .free_tier import FreeTierExceeded, PeriodicCounter

DEFAULT_MODEL = "gemini-3.5-flash"

SCORE_WEIGHTS = {
    "hook_clarity": 0.25,
    "caption_quality": 0.20,
    "keyword_visibility": 0.15,
    "visual_text_match": 0.15,
    "payoff_delivery": 0.15,
    "pacing_variety": 0.10,
}
ISSUE_CODES = (
    "HOOK_UNCLEAR",
    "KEYWORD_NOT_VISIBLE",
    "CAPTION_SPELLING",
    "CAPTION_UNSAFE_ZONE",
    "VISUAL_TEXT_MISMATCH",
    "LOW_VISUAL_VARIETY",
    "TEXT_HEAVY",
    "PAYOFF_LATE",
    "BORDER_LOOK",
    "WATERMARK",
    "LOW_QUALITY_FRAME",
    "FACE_CROPPED",
    "OTHER",
)
SEVERITIES = ("low", "medium", "high")


class CriticParseError(ValueError):
    pass


def _load_env_fallback() -> dict[str, str]:
    values: dict[str, str] = {}
    env_path = Path(".env")
    if not env_path.exists():
        return values
    try:
        from dotenv import dotenv_values
        raw = dotenv_values(env_path)
        return {k: str(v) for k, v in raw.items() if k and v is not None}
    except Exception:
        return values


def make_daily_budget(path: str | os.PathLike, daily_cap: int = 50, now_fn=None) -> PeriodicCounter:
    """Requests-per-day counter. Gemini RPD quotas reset at midnight Pacific."""
    return PeriodicCounter(path, daily_cap, period="day_pt", now_fn=now_fn)


def plan_review_times(duration_s: float, n_total: int = 10) -> list[float]:
    """3 hook frames (0.3/1.2/2.8 s), evenly spread body frames, and one near the end."""
    if duration_s <= 0:
        return []
    hook = [t for t in (0.3, 1.2, 2.8) if t < duration_s - 0.2]
    last = max(0.0, duration_s - 0.4)
    n_body = max(0, n_total - len(hook) - 1)
    body: list[float] = []
    if n_body and duration_s > 5.0:
        lo, hi = 4.0, max(4.0, duration_s - 1.5)
        body = (
            [lo + (hi - lo) * i / max(1, n_body - 1) for i in range(n_body)]
            if n_body > 1
            else [(lo + hi) / 2]
        )
    times = sorted({round(t, 2) for t in hook + body + [last]})
    return times[:n_total]


def extract_frames(
    video_path: str | os.PathLike,
    times: Sequence[float],
    out_dir: str | os.PathLike,
    *,
    width: int = 540,
    ffmpeg: str = "ffmpeg",
    runner=subprocess.run,
) -> list[tuple[float, Path]]:
    """Grab one downscaled JPEG per timestamp. Frames that fail to extract are skipped."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames: list[tuple[float, Path]] = []
    for i, t in enumerate(times):
        out = out_dir / f"review_{i:02d}_{t:06.2f}.jpg"
        cmd = [
            ffmpeg, "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video_path),
            "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "5", str(out),
        ]
        try:
            runner(cmd, check=True, capture_output=True, timeout=120)
        except Exception:
            continue
        if out.exists() and out.stat().st_size > 0:
            frames.append((t, out))
    return frames


def build_prompt(context: Mapping[str, str], frame_times: Sequence[float]) -> str:
    """Rubric prompt. context keys (all optional): primary_keyword, hook_line, narration, captions."""
    labels = ", ".join(f"frame {i + 1} = {t:.1f}s" for i, t in enumerate(frame_times))
    return f"""You are a strict QA reviewer for vertical 9:16 short videos (Reels/Shorts/TikTok).
You see {len(frame_times)} frames in time order ({labels}). Judge only what is visible plus the text below.

Primary keyword: {context.get('primary_keyword', '(none)')}
Opening line: {context.get('hook_line', '(none)')}
Narration: {context.get('narration', '(none)')[:1500]}
Caption text: {context.get('captions', '(none)')[:1500]}

Score each from 0 to 10 (10 = excellent):
- hook_clarity: do frames 1-3 make the topic and the tension obvious within about 3 seconds?
- keyword_visibility: is the primary keyword readable on screen early (frames 1-2)?
- caption_quality: legible, inside the safe area (not in the bottom 20% or at the right edge),
  correctly spelled. Devanagari: check matras and conjuncts; do not "correct" deliberate phonetic spellings.
- visual_text_match: does each frame fit what the narration is saying at that time?
- payoff_delivery: do the later frames deliver what the opening promised?
- pacing_variety: do the frames differ enough (subject, framing, motion), or is it repetitive?

List concrete issues. Allowed codes: {', '.join(ISSUE_CODES)}.
Severity is one of: low, medium, high. Give a timestamp in seconds when the issue is tied to a frame.
fix_hint is at most 20 words and must be an action ("move keyword text above the hook line").
Do not invent issues. If a frame is fine, say nothing about it.

Return ONLY JSON in this shape:
{{"scores": {{"hook_clarity": 0, "keyword_visibility": 0, "caption_quality": 0,
  "visual_text_match": 0, "payoff_delivery": 0, "pacing_variety": 0}},
 "issues": [{{"code": "HOOK_UNCLEAR", "severity": "high", "timestamp_s": 1.2,
  "detail": "short reason", "fix_hint": "short action"}}]}}"""


def _extract_json(raw: str) -> dict:
    text = (raw or "").strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise CriticParseError("no JSON object in critic output")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise CriticParseError(f"bad JSON: {exc}") from exc


@dataclass
class CriticIssue:
    code: str
    severity: str
    detail: str = ""
    fix_hint: str = ""
    timestamp_s: float | None = None


@dataclass
class CriticReport:
    skipped: bool = False
    reason: str = ""
    scores: dict = field(default_factory=dict)
    overall: float | None = None
    issues: list[CriticIssue] = field(default_factory=list)
    passed: bool | None = None
    model: str = ""
    frames_used: int = 0

    def issue_codes(self, min_severity: str = "low") -> set[str]:
        floor = SEVERITIES.index(min_severity)
        return {i.code for i in self.issues if SEVERITIES.index(i.severity) >= floor}


def parse_report(raw: str, *, pass_score: float = 6.5, model: str = "", frames_used: int = 0) -> CriticReport:
    data = _extract_json(raw)
    scores: dict[str, float] = {}
    for key in SCORE_WEIGHTS:
        value = (data.get("scores") or {}).get(key)
        if isinstance(value, (int, float)):
            scores[key] = max(0.0, min(10.0, float(value)))
    if not scores:
        raise CriticParseError("no valid scores in critic output")
    weight_sum = sum(SCORE_WEIGHTS[k] for k in scores)
    overall = sum(scores[k] * SCORE_WEIGHTS[k] for k in scores) / weight_sum
    issues: list[CriticIssue] = []
    for item in data.get("issues") or []:
        if not isinstance(item, dict):
            continue
        code = str(item.get("code", "OTHER")).upper()
        sev = str(item.get("severity", "medium")).lower()
        ts = item.get("timestamp_s")
        issues.append(
            CriticIssue(
                code if code in ISSUE_CODES else "OTHER",
                sev if sev in SEVERITIES else "medium",
                str(item.get("detail", ""))[:200],
                str(item.get("fix_hint", ""))[:160],
                float(ts) if isinstance(ts, (int, float)) else None,
            )
        )
    passed = overall >= pass_score and not any(i.severity == "high" for i in issues)
    return CriticReport(False, "", scores, round(overall, 2), issues, passed, model, frames_used)


def default_generate(prompt: str, images: Sequence[bytes], *, model: str, api_key: str) -> str:
    """Call Gemini via google-genai SDK."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    parts = [types.Part.from_bytes(data=img, mime_type="image/jpeg") for img in images] + [prompt]
    response = client.models.generate_content(
        model=model,
        contents=parts,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
    )
    return response.text or ""


class GeminiFrameCritic:
    def __init__(
        self,
        *,
        model: str | None = None,
        api_key: str | None = None,
        generate_fn: Callable[[str, Sequence[bytes]], str] | None = None,
        budget: PeriodicCounter | None = None,
        n_frames: int = 10,
        width: int = 540,
        pass_score: float = 6.5,
        retries: int = 1,
        ffmpeg: str = "ffmpeg",
        runner=subprocess.run,
        sleep_fn: Callable[[float], None] = time.sleep,
    ):
        env_fallback = _load_env_fallback() if not api_key else {}
        self.model = model or os.environ.get("GEMINI_MODEL") or env_fallback.get("GEMINI_MODEL") or DEFAULT_MODEL
        self.api_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or env_fallback.get("GEMINI_API_KEY")
            or env_fallback.get("GOOGLE_API_KEY")
        )
        self._generate = generate_fn
        self.budget = budget
        self.n_frames = n_frames
        self.width = width
        self.pass_score = pass_score
        self.retries = retries
        self.ffmpeg = ffmpeg
        self._runner = runner
        self._sleep = sleep_fn

    def _skip(self, reason: str, frames: int = 0) -> CriticReport:
        return CriticReport(skipped=True, reason=reason, model=self.model, frames_used=frames)

    def review(
        self,
        video_path: str | os.PathLike,
        context: Mapping[str, str],
        *,
        duration_s: float,
        work_dir: str | os.PathLike,
    ) -> CriticReport:
        """Never raises. Returns a skipped report when offline, unauthenticated, or capped."""
        if self._generate is None and not self.api_key:
            return self._skip("no GEMINI_API_KEY / GOOGLE_API_KEY")
        times = plan_review_times(duration_s, self.n_frames)
        frames = extract_frames(
            video_path, times, work_dir, width=self.width, ffmpeg=self.ffmpeg, runner=self._runner
        )
        if len(frames) < 3:
            return self._skip("frame extraction failed", len(frames))
        if self.budget is not None:
            try:
                self.budget.reserve(1)
            except FreeTierExceeded as exc:
                return self._skip(f"daily free-tier cap: {exc}", len(frames))
        prompt = build_prompt(context, [t for t, _ in frames])
        images = [p.read_bytes() for _, p in frames]
        generate = self._generate or (
            lambda pr, im: default_generate(pr, im, model=self.model, api_key=self.api_key or "")
        )
        last_error = ""
        for attempt in range(self.retries + 1):
            try:
                return parse_report(
                    generate(prompt, images),
                    pass_score=self.pass_score,
                    model=self.model,
                    frames_used=len(frames),
                )
            except CriticParseError as exc:
                last_error = f"unparseable critic output: {exc}"
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {str(exc)[:160]}"
            if attempt < self.retries:
                self._sleep(2.0 * (attempt + 1))
        return self._skip(last_error, len(frames))
