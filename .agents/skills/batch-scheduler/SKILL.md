---
name: batch-scheduler
description: Runs skills 1-6 (trend-radar -> virality-scorer -> angle-miner -> storyline-architect -> style-skill-library -> retention-qa) and writes ready-to-render scripts into output/nightly_queue/.
---
# Batch Scheduler Skill

## Execution
```python
from short_video_pipeline.storyline_studio import batch_scheduler
queued_files = batch_scheduler.run_nightly_batch(top_n=5, style_id="cosmic_documentary")
```
