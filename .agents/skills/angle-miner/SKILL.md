---
name: angle-miner
description: Extracts 4 distinct viral angles (consequence_stakes, contrarian, mystery_explainer, human_story) from a topic and its Best Takes lines.
---
# Angle Miner Skill

## Input
- `topic` (str) and `best_takes` (list[str]).

## Execution
```python
from short_video_pipeline.storyline_studio import angle_miner
angles = angle_miner.mine_angles(topic, best_takes)
```

## Output
List of `ViralAngle` objects with `angle_type`, `hook_premise`, `core_tension`, and `target_emotion`.
