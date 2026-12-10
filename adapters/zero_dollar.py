"""Beat gate from TheNoumanDev/zero-dollar-studio make-video QA.

Pin: c6ad3cc5fbc4c71231019cc308198f938a50efac (MIT).
A cut must land within 120 ms of a music beat. The Mac-only stack is not started:
Chatterbox, Remotion, JoyVASA, LivePortrait, cartoonsmith lip-sync.
"""
from __future__ import annotations

from typing import Any

PIN = "c6ad3cc5fbc4c71231019cc308198f938a50efac"
TOLERANCE_MS = 120


def worst_offbeat_ms(cut_times_s: list[float], bpm: float) -> float:
    beat_s = 60.0 / bpm
    worst = 0.0
    for t in cut_times_s:
        nearest = round(t / beat_s) * beat_s
        worst = max(worst, abs(t - nearest) * 1000.0)
    return worst


def cuts_on_beat(cut_times_s: list[float], bpm: float, tolerance_ms: int = TOLERANCE_MS) -> dict[str, Any]:
    worst = worst_offbeat_ms(cut_times_s, bpm)
    return {
        "ok": worst <= tolerance_ms,
        "worst_ms": round(worst, 1),
        "limit_ms": tolerance_ms,
        "bpm": bpm,
        "pin": PIN,
    }


class ZeroDollar:
    def __init__(self, **options: Any) -> None:
        self.options = options

    def run(self, job: Any, stage: Any, ctx: Any) -> dict[str, str]:
        return {"zero_dollar": PIN}
