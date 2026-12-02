"""free_tier.py - persistent usage counters that keep API calls inside configured free quotas.

The counters are CLIENT-SIDE guards. They stop this pipeline from calling a metered API once
its own cap is reached. They do not replace a quota cap set in the Google Cloud / AI Studio
console.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable


class FreeTierExceeded(RuntimeError):
    """Raised instead of making a call that would pass the configured free-tier cap."""


class PeriodicCounter:
    """A counter that resets each period and survives restarts (JSON file).

    period="month"  -> resets on the 1st (UTC).
    period="day_pt" -> resets at midnight Pacific (approximated as UTC-8). Gemini API
                       requests-per-day quotas reset at midnight Pacific.
    """

    def __init__(
        self,
        path: str | os.PathLike,
        cap: int,
        period: str = "month",
        now_fn: Callable[[], datetime] | None = None,
    ):
        if period not in ("month", "day_pt"):
            raise ValueError("period must be 'month' or 'day_pt'")
        self.path = Path(path)
        self.cap = int(cap)
        self.period = period
        self._now = now_fn or (lambda: datetime.now(timezone.utc))

    def _key(self) -> str:
        now = self._now()
        if self.period == "month":
            return now.strftime("%Y-%m")
        return (now - timedelta(hours=8)).strftime("%Y-%m-%d")

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            data = {}
        if data.get("period_key") != self._key():
            return {"period_key": self._key(), "used": 0}
        return {"period_key": data["period_key"], "used": int(data.get("used", 0))}

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, self.path)

    def used(self) -> int:
        return self._read()["used"]

    def remaining(self) -> int:
        return max(0, self.cap - self.used())

    def reserve(self, n: int = 1) -> None:
        """Add n to the counter, or raise FreeTierExceeded without changing it."""
        data = self._read()
        if data["used"] + n > self.cap:
            raise FreeTierExceeded(
                f"{self.period} cap reached: {data['used']} used + {n} requested > cap {self.cap}"
            )
        data["used"] += n
        self._write(data)

    def refund(self, n: int = 1) -> None:
        data = self._read()
        data["used"] = max(0, data["used"] - n)
        self._write(data)
