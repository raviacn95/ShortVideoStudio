"""
ag_ui_events.py — AG-UI Streaming Telemetry & Event Protocol
=============================================================
Implements an `ag-ui-protocol/ag-ui`-compatible event stream for ShortVideoStudio
so UI dashboards, SSE clients, and orchestrators receive real-time step/state updates:
- RUN_STARTED / RUN_FINISHED / RUN_ERROR
- STEP_STARTED / STEP_FINISHED
- STATE_SNAPSHOT / STATE_DELTA
- TEXT_MESSAGE_CONTENT / TOOL_CALL_RESULT
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Iterator, Optional


@dataclass
class AgUIEvent:
    type: str
    job_id: str
    seq: int
    timestamp: str
    step_name: Optional[str] = None
    payload: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    def to_sse(self) -> str:
        return f"event: {self.type}\ndata: {self.to_json()}\n\n"


class AgUIEmitter:
    def __init__(self, job_id: str, runs_root: Path | str = "output/runs"):
        self.job_id = job_id
        self.run_dir = Path(runs_root) / job_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.events_file = self.run_dir / "events.jsonl"
        self._seq = 0
        self._events: list[AgUIEvent] = []

    def emit(self, event_type: str, step_name: Optional[str] = None, **payload: Any) -> AgUIEvent:
        self._seq += 1
        ev = AgUIEvent(
            type=event_type,
            job_id=self.job_id,
            seq=self._seq,
            timestamp=datetime.now(timezone.utc).isoformat(),
            step_name=step_name,
            payload=payload,
        )
        self._events.append(ev)
        with self.events_file.open("a", encoding="utf-8") as f:
            f.write(ev.to_json() + "\n")
        return ev

    def run_started(self, topic: str, **meta: Any) -> AgUIEvent:
        return self.emit("RUN_STARTED", topic=topic, **meta)

    def step_started(self, step_name: str, **meta: Any) -> AgUIEvent:
        return self.emit("STEP_STARTED", step_name=step_name, **meta)

    def step_finished(self, step_name: str, **meta: Any) -> AgUIEvent:
        return self.emit("STEP_FINISHED", step_name=step_name, **meta)

    def state_delta(self, **delta: Any) -> AgUIEvent:
        return self.emit("STATE_DELTA", **delta)

    def tool_result(self, tool_name: str, summary: dict[str, Any]) -> AgUIEvent:
        return self.emit("TOOL_CALL_RESULT", step_name=tool_name, result=summary)

    def run_finished(self, status: str = "completed", **meta: Any) -> AgUIEvent:
        return self.emit("RUN_FINISHED", status=status, **meta)

    def run_error(self, message: str) -> AgUIEvent:
        return self.emit("RUN_ERROR", message=message)

    @property
    def events(self) -> list[AgUIEvent]:
        return list(self._events)

    @staticmethod
    def read_events(job_id: str, runs_root: Path | str = "output/runs") -> list[dict[str, Any]]:
        p = Path(runs_root) / job_id / "events.jsonl"
        if not p.exists():
            return []
        rows: list[dict[str, Any]] = []
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows

    @staticmethod
    def stream_sse(job_id: str, runs_root: Path | str = "output/runs") -> Iterator[str]:
        for row in AgUIEmitter.read_events(job_id, runs_root=runs_root):
            yield f"event: {row['type']}\ndata: {json.dumps(row, ensure_ascii=False)}\n\n"
