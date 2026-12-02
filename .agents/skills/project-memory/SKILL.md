---
name: project-memory
description: Query and update ShortVideoStudio's persistent SQLite FTS5 cross-session project memory (architecture decisions, bug fixes, pipeline constraints, and recent file edits).
---

# ShortVideoStudio Project Memory (`claude-mem` + `agentmemory` + `mem0` Hybrid)

Use this local-first memory system to recall past architectural changes, QA rules, rendering bottlenecks, and resolved bugs without burning tokens re-reading the whole repository.

## Storage & Architecture
- **Live SQLite FTS5 WAL Store:** `.agents/memory/project_memory.sqlite`
- **Human-Readable Committed Snapshot:** `.agents/memory/MEMORY.md`
- **Automatic Lifecycle Capture:** `.agents/hooks.json` triggers `scripts/memory_hook.py` on `SessionStart`, `PostToolUse` (`edit_file|write_file|run_command`), and `Stop`.
- **Shared Cross-IDE MCP Server:** `scripts/memory_mcp.py` (configured in `.agents/mcp_config.json` & `.cursor/mcp.json`).

## 3-Layer Progressive Lookup Workflow
1. **Index (`timeline`)**: Call `memory_timeline(limit=15)` or `python scripts/memory_hook.py search "<topic>"` to inspect compact titles and IDs.
2. **Search (`search`)**: Filter via BM25 + file path (`memory_search(query="validate_mix", file_hint="produce_apollo13_video.py")`).
3. **Expand (`get_observations`)**: Fetch full details only for the needed observation IDs.

## Persisting New Knowledge
- **Architecture / Benchmark Update (Mem0-style upsert):** Call `memory_consolidate_fact(fact_key=..., title=..., summary=..., details=..., files=[...])` so updated numbers cleanly replace old facts.
- **Bug Fix / Gotcha (AgentMemory procedural tier):** Call `memory_record_lesson(title=..., summary=..., fix_hint=..., files=[...], fact_key=...)`.
