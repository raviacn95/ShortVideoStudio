from __future__ import annotations

import json
from pathlib import Path

from studio.config import Config
from studio.analytics.fetch import load_rules
from studio.analytics.learned import read_learned


def build_plan(cfg: Config, days: int, series_id: str | None = None) -> Path:
    series = cfg.series_cfg(series_id)
    pillars = list(series.get("pillars") or ["general"])
    rules = load_rules(cfg)
    share = float(rules.get("experiment_share") or 0.2)
    experiments = max(1, round(days * share)) if days else 0
    learned = read_learned(cfg.configs_dir)
    topics = list(learned.get("topics") or []) if learned.get("applied") else []
    ideas = []
    for index in range(days):
        experiment = index < experiments
        pillar = pillars[index % len(pillars)]
        if experiment:
            topic = f"experiment: {pillar} from another angle"
            kind = "experiment"
        elif topics:
            topic = topics[index % len(topics)]
            kind = "series"
        else:
            topic = f"{series_id or cfg.default_series}: {pillar} episode {index + 1}"
            kind = "series"
        ideas.append({"day": index + 1, "pillar": pillar, "topic": topic, "kind": kind})
    path = cfg.home / "plan.json"
    path.write_text(json.dumps({"days": days, "ideas": ideas}, indent=2), encoding="utf-8")
    return path
