"""
vault_and_ledger.py — Obsidian Vault (.md + .canvas) & Production ROI Ledger
=============================================================================
Combines:
- `obsidianmd/obsidian-skills`: Exports each case/video into an Obsidian-flavored
  Markdown note (YAML frontmatter + wikilinks) AND a visual JSON Canvas (.canvas)
  graph linking Story Arc beats, verified press evidence, B-roll clips, and outputs.
- `we-promise/sure` & `dream-num/univer`: Maintains a clean JSON + CSV production
  & token ledger (`output/vault/production_ledger.csv` / `.json`) tracking
  duration, LUFS, asset mix, QA score, render time, and agent token cost.
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any, Optional, Sequence


@dataclass
class LedgerEntry:
    case_id: str
    title: str
    niche: str
    duration_s: float
    cut_count: int
    unique_photos: int
    video_clips: int
    qa_score: float
    lufs: float
    render_time_s: float = 0.0
    pipeline_llm_tokens: int = 0
    agent_noncached_tokens: int = 0
    master_mp4: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class VaultAndLedger:
    def __init__(self, vault_root: Path | str = "output/vault"):
        self.vault_root = Path(vault_root)
        self.cases_dir = self.vault_root / "cases"
        self.cases_dir.mkdir(parents=True, exist_ok=True)
        self.ledger_json = self.vault_root / "production_ledger.json"
        self.ledger_csv = self.vault_root / "production_ledger.csv"

    @staticmethod
    def _slug(text: str) -> str:
        return re.sub(r"[^a-zA-Z0-9_-]+", "_", text).strip("_")[:64] or "case"

    def export_obsidian_case(
        self,
        case_id: str,
        title: str,
        niche: str,
        beats: Sequence[dict[str, Any]],
        evidence_sources: Sequence[str] = (),
        deliverables: Optional[dict[str, str]] = None,
        qa_score: float = 0.0,
    ) -> dict[str, Path]:
        """Writes both <case_id>.md (Obsidian note) and <case_id>.canvas (JSON Canvas graph)."""
        slug = self._slug(case_id)
        md_path = self.cases_dir / f"{slug}.md"
        canvas_path = self.cases_dir / f"{slug}.canvas"
        delivs = deliverables or {}

        # 1. Obsidian Markdown Note with YAML frontmatter & wikilinks
        src_links = "\n".join(f"- [[{s}]]" for s in evidence_sources) or "- (None recorded)"
        beat_md = "\n".join(
            f"{i+1}. **{b.get('act', 'BEAT')}** (`{b.get('beat_id', f'b{i}')}`, {float(b.get('duration_s') or b.get('target_duration_s') or 4.0):.1f}s): "
            f"{b.get('narration') or b.get('narration_hi') or ''}"
            for i, b in enumerate(beats)
        )
        deliv_md = "\n".join(f"- **{k}**: `{v}`" for k, v in delivs.items()) or "- (None)"
        md = (
            f"---\n"
            f"case_id: \"{slug}\"\n"
            f"title: \"{title.replace('\"', '')}\"\n"
            f"niche: \"{niche}\"\n"
            f"qa_score: {qa_score}\n"
            f"created_at: \"{datetime.now(timezone.utc).isoformat()}\"\n"
            f"tags: [shortvideostudio, {niche}]\n"
            f"---\n\n"
            f"# {title}\n\n"
            f"## Storyline Beats\n{beat_md}\n\n"
            f"## Verified Sources & Domains\n{src_links}\n\n"
            f"## Deliverables\n{deliv_md}\n"
        )
        md_path.write_text(md, encoding="utf-8")

        # 2. Obsidian JSON Canvas 1.0 Graph
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []

        # Root topic node
        nodes.append({
            "id": "topic_root",
            "type": "text",
            "x": 0,
            "y": 0,
            "width": 360,
            "height": 140,
            "color": "5",
            "text": f"# {title}\nNiche: `{niche}`\nQA Score: **{qa_score}/100**",
        })

        prev_id = "topic_root"
        for i, b in enumerate(beats[:16]):
            nid = f"beat_{i:02d}"
            txt = str(b.get("narration") or b.get("narration_hi") or "")[:160]
            nodes.append({
                "id": nid,
                "type": "text",
                "x": (i % 4) * 380,
                "y": 220 + (i // 4) * 200,
                "width": 340,
                "height": 150,
                "color": "6" if i == 0 else ("1" if "PAYOFF" in str(b.get("act", "")).upper() else "4"),
                "text": f"### {b.get('act', 'BEAT')} ({b.get('beat_id', nid)})\n{txt}",
            })
            edges.append({
                "id": f"edge_{prev_id}_{nid}",
                "fromNode": prev_id,
                "fromSide": "right" if prev_id != "topic_root" else "bottom",
                "toNode": nid,
                "toSide": "left" if prev_id != "topic_root" else "top",
            })
            prev_id = nid

        if evidence_sources:
            nodes.append({
                "id": "evidence_vault",
                "type": "text",
                "x": 0,
                "y": -220,
                "width": 520,
                "height": 150,
                "color": "4",
                "text": "### Verified Sources\n" + "\n".join(f"- {s}" for s in evidence_sources[:8]),
            })
            edges.append({
                "id": "edge_ev_root",
                "fromNode": "evidence_vault",
                "fromSide": "bottom",
                "toNode": "topic_root",
                "toSide": "top",
            })

        canvas_path.write_text(json.dumps({"nodes": nodes, "edges": edges}, indent=2, ensure_ascii=False), encoding="utf-8")
        return {"markdown": md_path, "canvas": canvas_path}

    def record_ledger_entry(self, entry: LedgerEntry) -> dict[str, Path]:
        existing: list[dict[str, Any]] = []
        if self.ledger_json.exists():
            try:
                existing = json.loads(self.ledger_json.read_text(encoding="utf-8"))
            except Exception:
                existing = []

        row = asdict(entry)
        existing = [r for r in existing if r.get("case_id") != entry.case_id]
        existing.append(row)
        self.ledger_json.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")

        fieldnames = list(LedgerEntry.__dataclass_fields__.keys())
        with self.ledger_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in existing:
                writer.writerow({k: r.get(k, "") for k in fieldnames})

        return {"ledger_json": self.ledger_json, "ledger_csv": self.ledger_csv}


vault_and_ledger = VaultAndLedger()
