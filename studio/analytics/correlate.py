from __future__ import annotations

from typing import Any


def pearson(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 2 or n != len(ys):
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = dx = dy = 0.0
    for x, y in zip(xs, ys, strict=True):
        num += (x - mx) * (y - my)
        dx += (x - mx) ** 2
        dy += (y - my) ** 2
    if not dx or not dy:
        return 0.0
    return num / (dx * dy) ** 0.5


def correlations(rows: list[dict[str, Any]]) -> list[str]:
    """Join logged posts with watch time and sends.

    Instagram labels sends as shares. hold3 is not in the Graph API, so it is
    not invented here.
    """
    usable = [row for row in rows if row.get("hook_text") and isinstance(row.get("metric"), dict)]
    if len(usable) < 8:
        return [f"retention n={len(usable)} need 8"]
    features = {
        "hookWords": lambda row: float(len(str(row.get("hook_text") or "").split())),
        "duration": lambda row: float(row.get("duration") or 0),
    }
    targets = {
        "avd": lambda row: float(row["metric"].get("avg_watch_time") or 0),
        "sends": lambda row: float(row["metric"].get("shares") or 0),
    }
    lines = ["retention"]
    for name, feature in features.items():
        bits = []
        for target, pick in targets.items():
            xs = [feature(row) for row in usable]
            ys = [pick(row) for row in usable]
            bits.append(f"{target}={pearson(xs, ys):.2f}")
        lines.append(f"  {name} " + " ".join(bits))
    return lines
