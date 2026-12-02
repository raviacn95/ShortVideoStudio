"""
memory_hook.py — Fast (<40ms) Lifecycle Hook Runner for Antigravity, Cursor & Gemini CLI
======================================================================================
Uses ONLY Python stdlib + `short_video_pipeline/project_memory.py` so Pre/Post hooks
never lag tool calls or agent startup.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from short_video_pipeline.project_memory import ProjectMemory, scrub_secrets  # noqa: E402


def _read_stdin_json() -> dict:
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw and raw.strip() else {}
    except Exception:
        return {}


def _resolve_root(payload: dict) -> Path:
    ws = payload.get("workspacePaths")
    if isinstance(ws, list) and ws:
        p = Path(str(ws[0]))
        if p.exists():
            return p.resolve()
    cwd = payload.get("cwd")
    if cwd and Path(str(cwd)).exists():
        return Path(str(cwd)).resolve()
    return ROOT


def main() -> int:
    event = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lower()
    payload = _read_stdin_json()
    mem = ProjectMemory(_resolve_root(payload))

    if event == "session-start":
        hint = str(payload.get("lastUserInput") or "")
        ctx = mem.build_session_context(query_hint=hint)
        print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": ctx}}]}, ensure_ascii=False))
        return 0

    if event == "post-tool":
        mem.observe_tool_use(payload)
        print("{}")
        return 0

    if event == "stop":
        sess = str(payload.get("conversationId") or payload.get("session_id") or "")
        reason = str(payload.get("terminationReason") or "completed")
        prompt = scrub_secrets(str(payload.get("lastUserInput") or ""))[:220]
        if prompt or sess:
            mem.add_memory(
                tier="episodic",
                kind="session_handoff",
                title=f"Session stop ({reason})",
                summary=prompt or f"Session `{sess}` completed cleanly.",
                tags=["session", reason.lower()],
                session_id=sess,
            )
        mem.export_markdown_snapshot()
        print("{}")
        return 0

    if event == "search":
        q = " ".join(sys.argv[2:])
        hits = mem.search(q, limit=8)
        print(json.dumps([h.__dict__ for h in hits], ensure_ascii=False, indent=2))
        return 0

    if event == "export":
        p = mem.export_markdown_snapshot()
        print(json.dumps({"exported": str(p), "stats": mem.stats()}, ensure_ascii=False, indent=2))
        return 0

    print("{}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
