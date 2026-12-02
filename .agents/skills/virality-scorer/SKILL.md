---
name: virality-scorer
description: Scores discovered topics across engagement velocity, cross-platform convergence, emotional trigger, visualizability, and saturation penalty to output a ranked shortlist.
---
# Virality Scorer Skill

## Input
- `topics`: list of `TrendTopic` objects from `trend-radar`.

## Execution
```python
from short_video_pipeline.storyline_studio import virality_scorer
shortlist = virality_scorer.score_topics(topics)
```

## Output
Sorted list of `ScoredTopic` objects ranked by `total_virality_score`.
