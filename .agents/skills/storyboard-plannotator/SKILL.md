---
name: storyboard-plannotator
description: Interactive Storyboard, Contact-Sheet & Beat Annotator (backnotprop/plannotator pattern) plus Obsidian JSON Canvas & Production Ledger export (obsidianmd/obsidian-skills pattern).
---
# Storyboard Plannotator & Vault Skill

## Execution
```python
from short_video_pipeline.plannotator import plannotator
from short_video_pipeline.vault_and_ledger import vault_and_ledger, LedgerEntry

plannotator.write_plannotator_html("output/review.html", job_id, topic, beats, cuts, qa_report)
vault_and_ledger.export_obsidian_case(job_id, topic, niche, beats, evidence_sources, deliverables, qa_score)
vault_and_ledger.record_ledger_entry(LedgerEntry(...))
```
