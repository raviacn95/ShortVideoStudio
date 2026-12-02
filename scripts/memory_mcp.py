"""
memory_mcp.py — Local-First Shared Project Memory MCP Server (Stdio)
====================================================================
Shares `.agents/memory/project_memory.sqlite` across Antigravity, Cursor,
Gemini CLI, and Claude Code using zero cloud APIs or hosted vector DBs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Sequence

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from short_video_pipeline.project_memory import ProjectMemory  # noqa: E402

mcp = FastMCP("shortvideostudio-memory")
_MEM = ProjectMemory(ROOT)


@mcp.tool()
def memory_search(query: str, limit: int = 8, tier: str = "", file_hint: str = "") -> str:
    """Hybrid FTS5 BM25 + file-path search over bugs, edits, lessons, and architecture facts."""
    tiers = (tier,) if tier in ("working", "episodic", "semantic", "procedural") else ()
    hits = _MEM.search(query, limit=limit, tiers=tiers, file_hint=file_hint)
    return json.dumps([h.__dict__ for h in hits], ensure_ascii=False, indent=2)


@mcp.tool()
def memory_timeline(limit: int = 15, tier: str = "") -> str:
    """Layer-1 progressive index: compact recent IDs/titles before expanding full details."""
    tiers = (tier,) if tier in ("working", "episodic", "semantic", "procedural") else ()
    return json.dumps(_MEM.timeline(limit=limit, tiers=tiers), ensure_ascii=False, indent=2)


@mcp.tool()
def memory_get_observations(ids: Sequence[int]) -> str:
    """Layer-3 progressive fetch: retrieve full details for specific observation IDs."""
    items = _MEM.get_observations(ids)
    return json.dumps([item.__dict__ for item in items], ensure_ascii=False, indent=2)


@mcp.tool()
def memory_record_lesson(
    title: str,
    summary: str,
    fix_hint: str = "",
    files: Sequence[str] = (),
    fact_key: str = "",
) -> str:
    """Persist a verified bug fix or regression rule in procedural memory."""
    mid = _MEM.record_lesson(
        title=title,
        summary=summary,
        fix_hint=fix_hint,
        files=files,
        fact_key=fact_key or None,
    )
    _MEM.export_markdown_snapshot()
    return json.dumps({"stored_id": mid, "tier": "procedural"}, ensure_ascii=False)


@mcp.tool()
def memory_consolidate_fact(
    fact_key: str,
    title: str,
    summary: str,
    details: str = "",
    files: Sequence[str] = (),
) -> str:
    """Mem0-style upsert of an authoritative architecture/pipeline decision."""
    mid = _MEM.upsert_fact(
        fact_key=fact_key,
        title=title,
        summary=summary,
        details=details,
        files=files,
    )
    _MEM.export_markdown_snapshot()
    return json.dumps({"stored_id": mid, "fact_key": fact_key, "tier": "semantic"}, ensure_ascii=False)


@mcp.tool()
def memory_stats() -> str:
    """Return memory tier counts, database path, and captured tool event count."""
    return json.dumps(_MEM.stats(), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run()
