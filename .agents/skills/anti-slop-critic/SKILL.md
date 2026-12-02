---
name: anti-slop-critic
description: Anti-AI-slop caption linter, humanizer, and 26 scored Instagram hook formulas inspired by instagram-agent-skill, hallmark, and impeccable.
---
# Anti-Slop Critic & Humanizer Skill

## Execution
```python
from short_video_pipeline.anti_slop_critic import anti_slop_critic, HOOK_FORMULAS_26
clean = anti_slop_critic.humanize(raw_summary)
report = anti_slop_critic.lint_caption(caption_text, hashtags)
```
