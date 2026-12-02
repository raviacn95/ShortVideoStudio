from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from studio.config import Config
from studio.analytics.fetch import _ORDER, load_rules
from studio.analytics.correlate import correlations
from studio.analytics.score import score
from studio.analytics.store import metrics_for, posts_since


def _best(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    rank = {name: i for i, name in enumerate(_ORDER)}
    picked = [row for row in rows if row["window"] in rank]
    if not picked:
        return None
    return sorted(picked, key=lambda row: rank[row["window"]])[0]


def rows(cfg: Config, days: int) -> list[dict[str, Any]]:
    rules = load_rules(cfg)
    weights = dict(rules.get("weights") or {})
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    out: list[dict[str, Any]] = []
    for post in posts_since(cfg.path("db"), since):
        metrics = [dict(item) for item in metrics_for(cfg.path("db"), post["media_id"])]
        best = _best(metrics)
        if best is None:
            continue
        item = dict(post)
        item["metric"] = best
        item["score"] = score(best, weights, float(post["duration"] or 0))
        item["followers_known"] = bool(best.get("followers"))
        out.append(item)
    return out


def _group(items: list[dict[str, Any]], key: str) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        grouped[str(item.get(key) or "unknown")].append(item)
    return grouped


def render(cfg: Config, days: int) -> str:
    rules = load_rules(cfg)
    minimum = int(rules.get("min_group") or 10)
    items = [item for item in rows(cfg, days) if item["score"] is not None]
    lines = [f"posts {len(items)} days {days}"]
    lines.extend(correlations(items))
    if len(items) < minimum:
        lines.append("not enough data")
    ranked = sorted(items, key=lambda item: float(item["score"]), reverse=True)
    lines.append("top")
    for item in ranked[:5]:
        lines.append(f"  {item['media_id']} score={item['score']:.4f} hook={item['hook_variant']}")
    lines.append("bottom")
    for item in ranked[-5:]:
        lines.append(f"  {item['media_id']} score={item['score']:.4f}")
    for label, key in (("series", "series"), ("topic", "topic"), ("hook", "hook_variant"), ("slot", "posted_slot")):
        lines.append(label)
        for name, group in sorted(_group(items, key).items()):
            if len(group) < minimum:
                lines.append(f"  {name} n={len(group)} not enough data")
                continue
            avg = sum(float(item["score"]) for item in group) / len(group)
            lines.append(f"  {name} n={len(group)} avg={avg:.4f}")
    return "\n".join(lines)
