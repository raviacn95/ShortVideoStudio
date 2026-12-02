---
name: retention-qa
description: Pre-render retention gate checking 2-second hook punch, <=5.0s sub-shot pacing, caption density, and seamless loop closure before video rendering.
---
# Retention QA Skill

## Execution
```python
from short_video_pipeline.storyline_studio import retention_qa
report = retention_qa.validate(blueprint)
```
