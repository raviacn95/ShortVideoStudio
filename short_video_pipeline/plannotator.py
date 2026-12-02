"""
plannotator.py — Interactive Storyboard, Contact-Sheet & Beat Annotator
=======================================================================
Inspired by `backnotprop/plannotator`:
Generates a self-contained visual review workbench (*_plannotator.html) for any
ShortVideoStudio job or case so creators can:
- Inspect every beat's narration, safe-zone caption card, asset provenance & license
- View deterministic Hybrid QA findings inline at the exact offending beat
- Inspect the FFmpeg proof contact sheet + front thumbnail
- Click Approve / Cut / Rewrite / Swap Media + type inline notes per beat
- Export or POST a single 1-click compact JSON feedback payload back to the agent/API
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import html
import json
from pathlib import Path
from typing import Any, Optional, Sequence


class StoryboardPlannotator:
    def __init__(self, feedback_dir: Path | str = "output/feedback"):
        self.feedback_dir = Path(feedback_dir)
        self.feedback_dir.mkdir(parents=True, exist_ok=True)

    def save_feedback(self, job_id: str, annotations: Sequence[dict[str, Any]], global_note: str = "") -> Path:
        payload = {
            "job_id": job_id,
            "submitted_at": datetime.now(timezone.utc).isoformat(),
            "global_note": global_note,
            "annotations": list(annotations),
        }
        out = self.feedback_dir / f"{job_id}_feedback.json"
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return out

    @staticmethod
    def build_html(
        job_id: str,
        topic: str,
        beats: Sequence[dict[str, Any]],
        cuts: Sequence[dict[str, Any]] = (),
        qa_report: Optional[Any] = None,
        contact_sheet_url: str = "",
        cover_url: str = "",
        engine_badge: str = "",
    ) -> str:
        qa_dict = asdict(qa_report) if (qa_report is not None and hasattr(qa_report, "__dataclass_fields__")) else (qa_report or {})
        findings_by_beat: dict[str, list[dict[str, Any]]] = {}
        for f in qa_dict.get("findings", []):
            bid = str(f.get("beat_id", ""))
            findings_by_beat.setdefault(bid, []).append(f)

        cuts_by_beat: dict[str, list[dict[str, Any]]] = {}
        for c in cuts:
            bid = str(c.get("beat_id", ""))
            cuts_by_beat.setdefault(bid, []).append(c)

        beat_cards_html: list[str] = []
        for idx, b in enumerate(beats):
            bid = str(b.get("beat_id", f"beat_{idx:02d}"))
            act = html.escape(str(b.get("act", "BEAT")))
            narr = html.escape(str(b.get("narration") or b.get("narration_hi") or ""))
            cap = html.escape(str(b.get("caption") or ""))
            dur = float(b.get("duration_s") or b.get("target_duration_s") or 4.0)

            b_cuts = cuts_by_beat.get(bid, [])
            cut_pills = "".join(
                f'<span class="pill pill-{html.escape(str(c.get("type", "asset")))}">'
                f'{html.escape(str(c.get("type", "asset")).upper())}: {html.escape(Path(str(c.get("src", ""))).name)} '
                f'({float(c.get("duration_s") or c.get("dur") or 0):.1f}s | {html.escape(str(c.get("license") or "procedural"))})</span>'
                for c in b_cuts
            ) or '<span class="pill">No cut mapping provided</span>'

            b_flags = findings_by_beat.get(bid, [])
            flag_html = "".join(
                f'<div class="flag flag-{html.escape(str(f.get("severity", "warning")))}">'
                f'<b>{html.escape(str(f.get("rule_id", "")))}</b>: {html.escape(str(f.get("message", "")))} '
                f'<span class="hint">Fix: {html.escape(str(f.get("fix_hint", "")))}</span></div>'
                for f in b_flags
            )

            beat_cards_html.append(f"""
            <div class="card beat-card" data-beat-id="{html.escape(bid)}">
              <div class="beat-head">
                <div><span class="act-badge">{act}</span> <b>{html.escape(bid)}</b> <span class="muted">({dur:.1f}s)</span></div>
                <select class="action-sel" data-beat-id="{html.escape(bid)}">
                  <option value="approve">Approve</option>
                  <option value="rewrite_hook">Rewrite / Tighten Line</option>
                  <option value="swap_media">Swap Photo / Clip</option>
                  <option value="trim_cut">Shorten Cut (&lt;=4s)</option>
                </select>
              </div>
              <p class="narr">{narr}</p>
              <div class="cap-box">CAPTION SAFE ZONE: {cap or '—'}</div>
              <div class="cuts-row">{cut_pills}</div>
              {flag_html}
              <textarea class="note-box" data-beat-id="{html.escape(bid)}" placeholder="Add note for agent (e.g. 'Use police photo from Loksatta here')"></textarea>
            </div>""")

        qa_score = qa_dict.get("score", "N/A")
        qa_status = "PASSED" if qa_dict.get("passed", False) else f"{qa_dict.get('error_count', 0)} ERRORS"
        media_html = ""
        if cover_url or contact_sheet_url:
            media_html = '<div class="media-strip">'
            if cover_url:
                media_html += f'<div class="preview-box"><div class="muted">FRONT COVER</div><img src="{html.escape(cover_url)}" alt="Cover"/></div>'
            if contact_sheet_url:
                media_html += f'<div class="preview-box"><div class="muted">CONTACT SHEET PROOF</div><img src="{html.escape(contact_sheet_url)}" alt="Proof"/></div>'
            media_html += "</div>"

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Plannotator — {html.escape(topic)}</title>
<style>
  :root {{ --bg:#0B131E; --card:#101B2B; --line:#2A3C52; --cyan:#38BDF8; --amber:#F59E0B; --red:#EF4444; --green:#22C55E; --fg:#F1F5F9; --muted:#94A3B8; }}
  body {{ margin:0; font-family:Segoe UI, system-ui, sans-serif; background:var(--bg); color:var(--fg); padding:24px; }}
  .wrap {{ max-width:1100px; margin:0 auto; }}
  .topbar {{ display:flex; justify-content:space-between; align-items:center; gap:16px; border:1px solid var(--line); background:var(--card); padding:18px 22px; border-radius:14px; margin-bottom:18px; }}
  .qa-badge {{ padding:6px 12px; border-radius:8px; font-weight:700; background:#162438; border:1px solid var(--cyan); color:var(--cyan); }}
  .media-strip {{ display:grid; grid-template-columns:1fr 2fr; gap:14px; margin-bottom:18px; }}
  .preview-box {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px; }}
  .preview-box img {{ width:100%; border-radius:8px; margin-top:8px; }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; margin-bottom:14px; }}
  .beat-head {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }}
  .act-badge {{ background:var(--cyan); color:#07101A; font-weight:800; padding:2px 8px; border-radius:6px; font-size:12px; margin-right:8px; }}
  .muted {{ color:var(--muted); font-size:13px; }}
  .narr {{ font-size:16px; line-height:1.45; margin:8px 0; }}
  .cap-box {{ font-family:Consolas, monospace; font-size:13px; color:var(--amber); background:#09111B; padding:8px 12px; border-radius:8px; border:1px dashed var(--line); margin-bottom:8px; }}
  .cuts-row {{ display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px; }}
  .pill {{ font-size:12px; padding:4px 9px; border-radius:999px; background:#17273C; border:1px solid var(--line); }}
  .pill-photo {{ border-color:var(--green); }}
  .pill-video_clip {{ border-color:var(--amber); }}
  .pill-graphic {{ border-color:var(--cyan); }}
  .flag {{ font-size:13px; padding:7px 10px; border-radius:8px; margin:6px 0; background:#241418; border-left:4px solid var(--red); }}
  .flag-warning {{ background:#231D12; border-left-color:var(--amber); }}
  .hint {{ display:block; color:var(--muted); margin-top:2px; }}
  select, textarea, button {{ background:#09111B; color:var(--fg); border:1px solid var(--line); border-radius:8px; padding:8px 10px; font-family:inherit; }}
  .note-box {{ width:100%; box-sizing:border-box; min-height:46px; margin-top:8px; }}
  .toolbar {{ position:sticky; bottom:14px; background:#0F1C2E; border:1px solid var(--cyan); border-radius:12px; padding:14px 18px; display:flex; justify-content:space-between; align-items:center; gap:12px; }}
  button.primary {{ background:var(--cyan); color:#07101A; font-weight:800; border:none; cursor:pointer; padding:10px 18px; }}
  pre {{ background:#070E17; border:1px solid var(--line); padding:12px; border-radius:10px; overflow:auto; display:none; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <div>
      <div class="muted">SHORTVIDEOSTUDIO PLANNOTATOR • JOB {html.escape(job_id)}</div>
      <h2 style="margin:4px 0 0 0;">{html.escape(topic)}</h2>
    </div>
    <div class="qa-badge">HYBRID QA: {qa_score}/100 ({qa_status}){f" • {html.escape(engine_badge)}" if engine_badge else ""}</div>
  </div>
  {media_html}
  {"".join(beat_cards_html)}
  <div class="card">
    <div class="muted" style="margin-bottom:6px;">GLOBAL DIRECTION NOTE</div>
    <textarea id="globalNote" class="note-box" placeholder="Overall pacing, voice, or music notes..."></textarea>
  </div>
  <div class="toolbar">
    <span class="muted">Annotate any beat above and export crisp JSON instructions for the pipeline agent.</span>
    <div style="display:flex; gap:10px;">
      <button class="primary" onclick="buildPayload()">Build Agent Feedback JSON</button>
      <button onclick="sendFeedback()">Save to Server API</button>
    </div>
  </div>
  <pre id="outJson"></pre>
</div>
<script>
function collectPayload() {{
  const annotations = [];
  document.querySelectorAll('.beat-card').forEach(card => {{
    const bid = card.dataset.beatId;
    const action = card.querySelector('.action-sel').value;
    const note = card.querySelector('.note-box').value.trim();
    if (action !== 'approve' || note) {{
      annotations.push({{ beat_id: bid, action, note }});
    }}
  }});
  return {{
    job_id: {json.dumps(job_id)},
    topic: {json.dumps(topic)},
    global_note: document.getElementById('globalNote').value.trim(),
    annotations
  }};
}}
function buildPayload() {{
  const pre = document.getElementById('outJson');
  const txt = JSON.stringify(collectPayload(), null, 2);
  pre.textContent = txt;
  pre.style.display = 'block';
  if (navigator.clipboard) navigator.clipboard.writeText(txt).catch(()=>{{}});
}}
async function sendFeedback() {{
  const payload = collectPayload();
  buildPayload();
  try {{
    const r = await fetch('/api/v1/plannotator/feedback', {{
      method:'POST', headers:{{'Content-Type':'application/json'}}, body: JSON.stringify(payload)
    }});
    if (r.ok) alert('Feedback saved for agent pickup!');
  }} catch(e) {{}}
}}
</script>
</body>
</html>"""

    def write_plannotator_html(
        self,
        out_path: str | Path,
        job_id: str,
        topic: str,
        beats: Sequence[dict[str, Any]],
        cuts: Sequence[dict[str, Any]] = (),
        qa_report: Optional[Any] = None,
        contact_sheet_url: str = "",
        cover_url: str = "",
        engine_badge: str = "",
    ) -> Path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            self.build_html(
                job_id=job_id,
                topic=topic,
                beats=beats,
                cuts=cuts,
                qa_report=qa_report,
                contact_sheet_url=contact_sheet_url,
                cover_url=cover_url,
                engine_badge=engine_badge,
            ),
            encoding="utf-8",
        )
        return p


plannotator = StoryboardPlannotator()
