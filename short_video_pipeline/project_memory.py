"""
project_memory.py — Hybrid Local-First Project Memory Engine for ShortVideoStudio
===================================================================================
Unifies the strongest verified mechanisms from all three leading OSS agent-memory repos
zero-config, 100% offline/local (no external vector DB or cloud API key required):

1. `thedotmack/claude-mem` pattern:
   - Lifecycle observation capture (`SessionStart`, `PostToolUse`, `Stop`)
   - SQLite WAL + FTS5 storage with 3-layer progressive disclosure:
     `timeline()` -> `search()` -> `get_observations(ids)` (high recall, low tokens)
2. `rohitg00/agentmemory` pattern:
   - 4 structured memory tiers (`working`, `episodic`, `semantic`, `procedural`)
   - Hybrid BM25 (`fts5 bm25()`) + file/entity overlap + tier/recency scoring
   - Automatic secret/token scrubbing before persistence + cross-IDE MCP portability
3. `mem0ai/mem0` pattern:
   - Consolidated stateful facts (`upsert_fact(fact_key, ...)` updates/supersedes old
     architectural or benchmark facts cleanly without duplicate stale clutter).
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence


VALID_TIERS = ("working", "episodic", "semantic", "procedural")
TIER_WEIGHTS = {
    "procedural": 1.35,  # bug fixes & regression lessons rank highest
    "semantic": 1.25,    # consolidated architecture facts
    "episodic": 1.00,    # session handoffs & file edits
    "working": 0.90,     # transient recent runs
}

_SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"sk-[0-9A-Za-z\-_]{16,}"),
    re.compile(r"ghp_[0-9A-Za-z]{20,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9\._\-]{16,}", re.IGNORECASE),
    re.compile(r"([A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD)\s*=\s*)([^\s\"']+)", re.IGNORECASE),
)

_HIGH_SIGNAL_CMD_RE = re.compile(
    r"(pytest|rustc|cargo|ffmpeg|produce_|py_compile|npm\s+test|git\s+commit|memory_hook)",
    re.IGNORECASE,
)


def scrub_secrets(text: str) -> str:
    """Redact API keys, bearer tokens, and credential assignments before persisting."""
    out = text or ""
    for pat in _SECRET_PATTERNS[:-1]:
        out = pat.sub("[REDACTED]", out)
    out = _SECRET_PATTERNS[-1].sub(r"\1[REDACTED]", out)
    return out


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_fts_query(query: str) -> str:
    tokens = re.findall(r"[0-9A-Za-z_\u0900-\u097F]{2,}", query or "")
    if not tokens:
        return ""
    return " OR ".join(f'"{t}"' for t in tokens[:10])


@dataclass
class MemoryItem:
    id: int
    tier: str
    kind: str
    fact_key: Optional[str]
    title: str
    summary: str
    details: str
    files: list[str]
    tags: list[str]
    session_id: str
    status: str
    created_at: str
    updated_at: str
    score: float = 0.0


class ProjectMemory:
    """SQLite WAL + FTS5 local persistent memory shared by hooks, CLI, and MCP."""

    def __init__(self, repo_root: str | Path, db_path: str | Path | None = None):
        self.repo_root = Path(repo_root).resolve()
        self.mem_dir = self.repo_root / ".agents" / "memory"
        self.mem_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(db_path).resolve() if db_path else (self.mem_dir / "project_memory.sqlite")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ledger_md = self.mem_dir / "MEMORY.md"
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tier TEXT NOT NULL CHECK(tier IN ('working','episodic','semantic','procedural')),
                    kind TEXT NOT NULL,
                    fact_key TEXT UNIQUE,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    details TEXT NOT NULL DEFAULT '',
                    files_json TEXT NOT NULL DEFAULT '[]',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    session_id TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                    title,
                    summary,
                    details,
                    files_text,
                    tags_text,
                    content='memories',
                    content_rowid='id',
                    tokenize='unicode61'
                );

                CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                    INSERT INTO memories_fts(rowid, title, summary, details, files_text, tags_text)
                    VALUES (new.id, new.title, new.summary, new.details, new.files_json, new.tags_json);
                END;

                CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
                    INSERT INTO memories_fts(memories_fts, rowid, title, summary, details, files_text, tags_text)
                    VALUES ('delete', old.id, old.title, old.summary, old.details, old.files_json, old.tags_json);
                END;

                CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
                    INSERT INTO memories_fts(memories_fts, rowid, title, summary, details, files_text, tags_text)
                    VALUES ('delete', old.id, old.title, old.summary, old.details, old.files_json, old.tags_json);
                    INSERT INTO memories_fts(rowid, title, summary, details, files_text, tags_text)
                    VALUES (new.id, new.title, new.summary, new.details, new.files_json, new.tags_json);
                END;

                CREATE TABLE IF NOT EXISTS tool_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL DEFAULT '',
                    tool_name TEXT NOT NULL,
                    target_path TEXT NOT NULL DEFAULT '',
                    ok INTEGER NOT NULL DEFAULT 1,
                    summary TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_memories_tier_upd ON memories(tier, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_tool_events_created ON tool_events(created_at DESC);
                """
            )

    def _rel_path(self, raw_path: str) -> str:
        if not raw_path:
            return ""
        try:
            p = Path(raw_path).resolve()
            return p.relative_to(self.repo_root).as_posix()
        except Exception:
            return raw_path.replace("\\", "/")

    @staticmethod
    def _row_to_item(row: sqlite3.Row, score: float = 0.0) -> MemoryItem:
        return MemoryItem(
            id=int(row["id"]),
            tier=str(row["tier"]),
            kind=str(row["kind"]),
            fact_key=row["fact_key"],
            title=str(row["title"]),
            summary=str(row["summary"]),
            details=str(row["details"]),
            files=list(json.loads(row["files_json"] or "[]")),
            tags=list(json.loads(row["tags_json"] or "[]")),
            session_id=str(row["session_id"]),
            status=str(row["status"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            score=round(float(score), 4),
        )

    def add_memory(
        self,
        *,
        tier: str,
        kind: str,
        title: str,
        summary: str,
        details: str = "",
        files: Sequence[str] = (),
        tags: Sequence[str] = (),
        session_id: str = "",
        fact_key: Optional[str] = None,
    ) -> int:
        if tier not in VALID_TIERS:
            raise ValueError(f"Unsupported tier '{tier}', expected one of {VALID_TIERS}")
        clean_title = scrub_secrets(title).strip()[:180]
        clean_summary = scrub_secrets(summary).strip()[:600]
        clean_details = scrub_secrets(details).strip()[:4000]
        clean_files = sorted({self._rel_path(f) for f in files if f})
        clean_tags = sorted({t.strip().lower() for t in tags if t and t.strip()})
        now = _utc_now()

        with self._connect() as conn:
            if fact_key:
                cur = conn.execute(
                    """
                    INSERT INTO memories(tier, kind, fact_key, title, summary, details, files_json, tags_json, session_id, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
                    ON CONFLICT(fact_key) DO UPDATE SET
                        tier=excluded.tier,
                        kind=excluded.kind,
                        title=excluded.title,
                        summary=excluded.summary,
                        details=excluded.details,
                        files_json=excluded.files_json,
                        tags_json=excluded.tags_json,
                        session_id=excluded.session_id,
                        status='active',
                        updated_at=excluded.updated_at
                    """,
                    (
                        tier, kind, fact_key, clean_title, clean_summary, clean_details,
                        json.dumps(clean_files), json.dumps(clean_tags), session_id, now, now,
                    ),
                )
                row = conn.execute("SELECT id FROM memories WHERE fact_key = ?", (fact_key,)).fetchone()
                return int(row["id"]) if row else int(cur.lastrowid)

            cur = conn.execute(
                """
                INSERT INTO memories(tier, kind, fact_key, title, summary, details, files_json, tags_json, session_id, status, created_at, updated_at)
                VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
                """,
                (
                    tier, kind, clean_title, clean_summary, clean_details,
                    json.dumps(clean_files), json.dumps(clean_tags), session_id, now, now,
                ),
            )
            return int(cur.lastrowid)

    def upsert_fact(
        self,
        fact_key: str,
        title: str,
        summary: str,
        *,
        kind: str = "architecture",
        details: str = "",
        files: Sequence[str] = (),
        tags: Sequence[str] = (),
        session_id: str = "",
    ) -> int:
        """Mem0-style consolidated persistent fact update keyed by logical `fact_key`."""
        return self.add_memory(
            tier="semantic",
            kind=kind,
            fact_key=fact_key.strip()[:120],
            title=title,
            summary=summary,
            details=details,
            files=files,
            tags=tags,
            session_id=session_id,
        )

    def record_lesson(
        self,
        title: str,
        summary: str,
        *,
        fix_hint: str = "",
        files: Sequence[str] = (),
        tags: Sequence[str] = (),
        fact_key: Optional[str] = None,
        session_id: str = "",
    ) -> int:
        """AgentMemory-style procedural bug fix / lesson learned."""
        return self.add_memory(
            tier="procedural",
            kind="lesson",
            fact_key=fact_key,
            title=title,
            summary=summary,
            details=fix_hint,
            files=files,
            tags=[*tags, "lesson"],
            session_id=session_id,
        )

    def timeline(self, limit: int = 15, tiers: Sequence[str] = ()) -> list[dict[str, Any]]:
        """Layer 1 (claude-mem style): compact chronological index (~25 tokens/item)."""
        q = "SELECT id, tier, kind, fact_key, title, updated_at FROM memories WHERE status='active'"
        params: list[Any] = []
        if tiers:
            placeholders = ",".join("?" for _ in tiers)
            q += f" AND tier IN ({placeholders})"
            params.extend(tiers)
        q += " ORDER BY updated_at DESC, id DESC LIMIT ?"
        params.append(max(1, min(100, int(limit))))
        with self._connect() as conn:
            rows = conn.execute(q, params).fetchall()
        return [dict(r) for r in rows]

    def search(
        self,
        query: str,
        *,
        limit: int = 8,
        tiers: Sequence[str] = (),
        file_hint: str = "",
    ) -> list[MemoryItem]:
        """Layer 2: Hybrid FTS5 BM25 + file-path + tier-weighted ranked retrieval."""
        fts_q = _safe_fts_query(query)
        rel_hint = self._rel_path(file_hint).lower() if file_hint else ""
        lim = max(1, min(50, int(limit)))

        with self._connect() as conn:
            if fts_q:
                sql = (
                    "SELECT m.*, (-bm25(memories_fts, 4.0, 2.5, 1.0, 2.0, 1.5)) AS bm25_pos "
                    "FROM memories_fts JOIN memories m ON m.id = memories_fts.rowid "
                    "WHERE memories_fts MATCH ? AND m.status = 'active'"
                )
                params: list[Any] = [fts_q]
                if tiers:
                    placeholders = ",".join("?" for _ in tiers)
                    sql += f" AND m.tier IN ({placeholders})"
                    params.extend(tiers)
                sql += " ORDER BY bm25_pos DESC, m.updated_at DESC LIMIT ?"
                params.append(lim * 3)
                rows = conn.execute(sql, params).fetchall()
            else:
                sql = "SELECT m.*, 0.5 AS bm25_pos FROM memories m WHERE m.status='active'"
                params = []
                if tiers:
                    placeholders = ",".join("?" for _ in tiers)
                    sql += f" AND m.tier IN ({placeholders})"
                    params.extend(tiers)
                sql += " ORDER BY m.updated_at DESC LIMIT ?"
                params.append(lim * 3)
                rows = conn.execute(sql, params).fetchall()

        scored: list[MemoryItem] = []
        for r in rows:
            tier_w = TIER_WEIGHTS.get(str(r["tier"]), 1.0)
            base = max(0.1, float(r["bm25_pos"])) * tier_w
            files_list = json.loads(r["files_json"] or "[]")
            if rel_hint and any(rel_hint in f.lower() for f in files_list):
                base += 2.0
            scored.append(self._row_to_item(r, score=base))

        scored.sort(key=lambda item: (item.score, item.updated_at), reverse=True)
        return scored[:lim]

    def get_observations(self, ids: Iterable[int]) -> list[MemoryItem]:
        """Layer 3 (claude-mem style): fetch full details only for selected IDs."""
        id_list = [int(i) for i in ids if int(i) > 0]
        if not id_list:
            return []
        placeholders = ",".join("?" for _ in id_list)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM memories WHERE id IN ({placeholders}) ORDER BY updated_at DESC",
                id_list,
            ).fetchall()
        return [self._row_to_item(r, score=1.0) for r in rows]

    def observe_tool_use(self, payload: Mapping[str, Any]) -> Optional[int]:
        """Handle Antigravity (`toolCall`) or Claude/Cursor (`tool_name`) PostToolUse events."""
        session_id = str(payload.get("conversationId") or payload.get("session_id") or "")
        tc = payload.get("toolCall") if isinstance(payload.get("toolCall"), Mapping) else {}
        tool_name = str(tc.get("name") or payload.get("tool_name") or "").lower()
        args = tc.get("args") if isinstance(tc.get("args"), Mapping) else (payload.get("tool_input") or {})
        err_text = str(payload.get("error") or "")
        ok = 0 if err_text else 1

        if tool_name in ("edit_file", "write_file", "edit", "write", "multiedit"):
            fpath = self._rel_path(str(args.get("Path") or args.get("file_path") or args.get("path") or ""))
            snippet = scrub_secrets(str(args.get("Replacement") or args.get("Content") or args.get("new_string") or ""))[:180].replace("\n", " ")
            title = f"{'Write' if 'write' in tool_name else 'Edit'}: {Path(fpath).name or fpath}"
            summary = f"Modified `{fpath}`" + (f" -> `{snippet}`" if snippet else "")
            if err_text:
                summary += f" [ERROR: {scrub_secrets(err_text)[:120]}]"
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO tool_events(session_id, tool_name, target_path, ok, summary, created_at) VALUES (?,?,?,?,?,?)",
                    (session_id, tool_name, fpath, ok, summary[:300], _utc_now()),
                )
            return self.add_memory(
                tier="episodic",
                kind="code_edit",
                fact_key=f"edit:{fpath}" if fpath else None,
                title=title,
                summary=summary,
                files=[fpath] if fpath else (),
                tags=["code_edit", Path(fpath).suffix.lstrip(".") or "file"],
                session_id=session_id,
            )

        if tool_name in ("run_command", "bash", "run_in_terminal"):
            cmd = scrub_secrets(str(args.get("CommandLine") or args.get("command") or "")).strip()
            if not cmd or not _HIGH_SIGNAL_CMD_RE.search(cmd):
                return None
            status_lbl = "FAIL" if err_text else "PASS"
            summary = f"[{status_lbl}] `{cmd[:180]}`" + (f" ({scrub_secrets(err_text)[:120]})" if err_text else "")
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO tool_events(session_id, tool_name, target_path, ok, summary, created_at) VALUES (?,?,?,?,?,?)",
                    (session_id, tool_name, "", ok, summary[:300], _utc_now()),
                )
            # Record failures immediately as procedural warnings & verification passes cleanly
            tier = "procedural" if err_text else "working"
            kind = "command_failure" if err_text else "verification_run"
            return self.add_memory(
                tier=tier,
                kind=kind,
                title=f"Cmd {status_lbl}: {cmd.split()[0] if cmd.split() else 'cmd'}",
                summary=summary,
                details=scrub_secrets(err_text)[:600],
                tags=["command", status_lbl.lower()],
                session_id=session_id,
            )
        return None

    def build_session_context(self, *, query_hint: str = "", max_chars: int = 1800) -> str:
        """Build progressive-disclosure startup context for SessionStart hook injection."""
        lessons = self.search(query_hint or "bug fix lesson rule architecture", limit=5, tiers=("procedural",))
        facts = self.search(query_hint or "architecture pipeline engine benchmark", limit=6, tiers=("semantic",))
        recent_edits = self.timeline(limit=6, tiers=("episodic",))

        lines = [
            "## ShortVideoStudio Persistent Project Memory (`.agents/memory/project_memory.sqlite`)",
            "Loaded across sessions (claude-mem timeline + agentmemory tiers + mem0 consolidated facts):",
        ]
        if facts:
            lines.append("**Key Architecture & Consolidated Facts:**")
            for f in facts:
                lines.append(f"- [#{f.id} {f.fact_key or f.kind}] {f.title}: {f.summary}")
        if lessons:
            lines.append("**Bug Fixes & Procedural Lessons (avoid repeating):**")
            for ls in lessons:
                lines.append(f"- [#{ls.id}] {ls.title} — {ls.summary}")
        if recent_edits:
            lines.append("**Recent Modified Files / Edits:**")
            for ed in recent_edits:
                lines.append(f"- [#{ed['id']}] {ed['title']} ({ed['updated_at'][:16]})")
        lines.append("Use MCP tools (`memory_search`, `memory_record_lesson`, `memory_consolidate_fact`) or `scripts/memory_hook.py` to query/update.")

        text = "\n".join(lines)
        if len(text) > max_chars:
            text = text[: max_chars - 24].rstrip() + "\n... [use memory_search]"
        return text

    def export_markdown_snapshot(self) -> Path:
        """Render clean committed human-readable ledger `.agents/memory/MEMORY.md`."""
        with self._connect() as conn:
            facts = [self._row_to_item(r) for r in conn.execute("SELECT * FROM memories WHERE tier='semantic' AND status='active' ORDER BY updated_at DESC").fetchall()]
            lessons = [self._row_to_item(r) for r in conn.execute("SELECT * FROM memories WHERE tier='procedural' AND status='active' ORDER BY updated_at DESC LIMIT 25").fetchall()]
            edits = [self._row_to_item(r) for r in conn.execute("SELECT * FROM memories WHERE tier='episodic' AND status='active' ORDER BY updated_at DESC LIMIT 25").fetchall()]
            total = int(conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0])

        md = [
            "# ShortVideoStudio Project Memory Ledger",
            "",
            f"- **Total Stored Memories:** `{total}` (SQLite WAL + FTS5 `.agents/memory/project_memory.sqlite`)",
            f"- **Last Exported:** `{_utc_now()}`",
            "",
            "## Consolidated Architecture & Pipeline Facts (Mem0 Tier)",
            "",
        ]
        for f in facts:
            md.append(f"- **`{f.fact_key or f.kind}`** — **{f.title}**: {f.summary}")
        md.extend(["", "## Bug Fixes & Procedural Lessons Learned (AgentMemory Tier)", ""])
        for ls in lessons:
            md.append(f"- **#{ls.id} {ls.title}**: {ls.summary}" + (f" _(Fix: {ls.details})_" if ls.details else ""))
        md.extend(["", "## Recent Tracked Code Edits & Sessions (Claude-Mem Hook Stream)", ""])
        for ed in edits:
            md.append(f"- **#{ed.id}** `{ed.updated_at[:19]}` — **{ed.title}**: {ed.summary}")
        self.ledger_md.write_text("\n".join(md) + "\n", encoding="utf-8")
        return self.ledger_md

    def stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            counts = {
                str(r["tier"]): int(r["c"])
                for r in conn.execute("SELECT tier, COUNT(*) AS c FROM memories WHERE status='active' GROUP BY tier").fetchall()
            }
            ev_count = int(conn.execute("SELECT COUNT(*) FROM tool_events").fetchone()[0])
        return {
            "db_path": str(self.db_path),
            "ledger_md": str(self.ledger_md),
            "tiers": counts,
            "total_memories": sum(counts.values()),
            "tool_events": ev_count,
        }
