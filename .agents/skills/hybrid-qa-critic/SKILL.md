---
name: hybrid-qa-critic
description: Hybrid deterministic ruleset + compact LLM delegate review (alibaba/open-code-review pattern) validating all ShortVideoStudio AGENTS.md constraints across hook speed, <=5s cuts, safe zones, zero emojis/tofu, 7-10 real photos + >=2 video clips, license disclosures, and FFmpeg LUFS verification.
---
# Hybrid QA Critic Skill

## Execution
```python
from short_video_pipeline.hybrid_qa_critic import hybrid_qa_critic

report = hybrid_qa_critic.audit(beats=beats, cuts=cuts, mp4_path="Master.mp4")
if not report.passed:
    print(report.findings)
print(report.delegate_prompt)
```
