---
name: storyline-architect
description: Converts a viral angle and niche style preset into a 5-beat arc (Hook, Tension, Turn, Payoff, Loop) with 3 A/B hook variants wired to ShortVideoStudio's 9:16 pipeline.
---
# Storyline Architect Skill

## Input
- `topic` (str), `angle` (`ViralAngle`), `style` (`NicheStylePreset`).

## Execution
```python
from short_video_pipeline.storyline_studio import storyline_architect
blueprint = storyline_architect.build_storyline(topic, angle, style)
```

## Output
`StorylineBlueprint` containing `ab_hooks` and 5 structured `beats` (`HOOK`, `TENSION`, `TURN`, `PAYOFF`, `LOOP`).
