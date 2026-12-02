---
name: trend-radar
description: Topic-less OR topic-scoped 30-day viral trend discovery across Reddit JSON, Hacker News Algolia, Polymarket Gamma odds, Google News RSS, and Wikipedia Pageviews (last30days pattern). Outputs top topics ranked by engagement velocity, cross-platform convergence, niche hint, and Best Takes.
---
# Trend Radar Skill

## Input
- `limit` (int, default `10`): number of top trending topics to return.
- `topic` (str | None): optional search query scoped to the last 30 days.
- `niche` (str, default `"all"`): `all | crime | science | tech | sports`.

## Execution
```python
from short_video_pipeline.storyline_studio import trend_radar
trends = trend_radar.discover_trending(limit=10, topic="insurance scam India", niche="crime")
```

## Output
List of `TrendTopic` objects containing `topic`, `platforms`, `velocity_score`, `convergence_flag`, `best_takes`, `source_urls`, `niche_hint`, and `polymarket_odds`.
