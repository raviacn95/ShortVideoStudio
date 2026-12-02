from __future__ import annotations

from collections import Counter
from pathlib import Path

from studio.config import Config
from studio.analytics.bench import pick
from studio.analytics.fetch import load_rules
from studio.analytics.learned import write_proposals
from studio.analytics.report import rows


def build(cfg: Config, days: int = 30) -> Path:
    rules = load_rules(cfg)
    minimum = int(rules.get("min_group") or 10)
    items = [item for item in rows(cfg, days) if item["score"] is not None]
    if len(items) < minimum:
        return write_proposals(cfg.configs_dir, {
            "sample_too_small": True,
            "hooks": [],
            "topics": [],
            "slots": [],
            "drop": [],
        })
    ranked = sorted(items, key=lambda item: float(item["score"]), reverse=True)
    winners = ranked[: max(1, len(ranked) // 5)]
    losers = ranked[-max(1, len(ranked) // 5):]
    hooks = [text for text, _ in Counter(str(item.get("hook_text") or "") for item in winners).most_common(3) if text]
    topics = [text for text, _ in Counter(str(item.get("topic") or "") for item in winners).most_common(3) if text]
    slots = [text for text, _ in Counter(str(item.get("posted_slot") or "") for item in winners).most_common(3) if text]
    drop = [text for text, _ in Counter(str(item.get("topic") or "") for item in losers).most_common(3) if text and text not in topics]
    return write_proposals(cfg.configs_dir, {
        "sample_too_small": False,
        "hooks": hooks,
        "topics": topics,
        "slots": slots,
        "drop": drop,
        "model": pick(items),
    })
