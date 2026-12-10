"""Public-source script research via last30days (MIT).

Pin: vendor/last30days @ 9549d211bc68559e42d29463c6febee29d57a193
Cookie, browser-session, and private-API lanes stay off.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "vendor" / "last30days" / "skills" / "last30days" / "scripts" / "last30days.py"
PIN = "9549d211bc68559e42d29463c6febee29d57a193"
PUBLIC_SOURCES = "reddit,hackernews,youtube,news_rss,github,arxiv"
_COOKIE_KEYS = ("FROM_BROWSER", "BROWSER_CONSENT", "AGENTCOOKIE", "AUTH_TOKEN", "CT0")


def research_command(topic: str, output: Path, *, mock: bool = False) -> list[str]:
    cmd = [
        sys.executable, str(SCRIPT), topic,
        "--research-only", "--no-browser-cookies",
        "--emit", "json", "--quick",
        "--search", PUBLIC_SOURCES,
        "--web-backend", "none" if mock else "keyless",
        "--output", str(output),
        "--days", "30",
    ]
    if mock:
        cmd.append("--mock")
    return cmd


def _env(use_llm: bool = True) -> dict[str, str]:
    env = os.environ.copy()
    if not use_llm:
        # last30days skips its LLM query planner and uses the deterministic plan.
        env["LAST30DAYS_REASONING_PROVIDER"] = "off"
    for key in _COOKIE_KEYS:
        env.pop(key, None)
    env["REDDIT_BROWSER_CONSENT"] = "false"
    return env


def research_topic(topic: str, output: Path, *, mock: bool = False, timeout_s: float = 90, use_llm: bool = True) -> dict[str, Any]:
    """Write research.json. A failed lookup does not stop the script."""
    output.parent.mkdir(parents=True, exist_ok=True)
    if not SCRIPT.is_file():
        payload = {"skipped": True, "reason": f"missing {SCRIPT.name}", "pin": PIN}
        output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload
    try:
        subprocess.run(research_command(topic, output, mock=mock), check=True, env=_env(use_llm), timeout=timeout_s, cwd=ROOT)
    except (subprocess.SubprocessError, OSError) as exc:
        if not output.is_file():
            payload = {"skipped": True, "reason": type(exc).__name__, "pin": PIN, "query": topic}
            output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            return payload
    data = json.loads(output.read_text(encoding="utf-8"))
    data["pin"] = PIN
    return data


def brief(data: dict[str, Any], limit: int = 8) -> dict[str, Any]:
    rows = []
    for item in (data.get("results") or [])[:limit]:
        if not isinstance(item, dict):
            continue
        rows.append({"source": item.get("source"), "title": item.get("title"), "url": item.get("url")})
    return {"pin": PIN, "query": data.get("query"), "skipped": bool(data.get("skipped")), "findings": rows}


class Last30Days:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        path = job.dir / "research.json"
        if ctx.dry_run:
            path.write_text(json.dumps({"skipped": True, "reason": "dry-run", "pin": PIN}, indent=2), encoding="utf-8")
        else:
            research_topic(job.topic, path, use_llm=getattr(ctx, "ai_mode", "auto") != "off")
        return {"research": "research.json"}
