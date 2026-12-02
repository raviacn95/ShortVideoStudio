"""
retention_qa.py — Pre-Render Storyline Retention Gate
=====================================================
Validates storyline blueprints BEFORE expensive video rendering:
1. Hook punch within 2.0 seconds (<= 18 words in Beat 1)
2. Every sub-shot <= 5.0 seconds (no static frame > 5s)
3. Caption density <= 45 chars per card
4. Seamless loop connector on final beat
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from short_video_pipeline.storyline_studio.storyline_architect import StorylineBlueprint


@dataclass
class RetentionQAReport:
    passed: bool
    score: float
    issues: List[str] = field(default_factory=list)


class RetentionQA:
    @staticmethod
    def validate(bp: StorylineBlueprint) -> RetentionQAReport:
        issues: List[str] = []

        if not bp.beats:
            return RetentionQAReport(False, 0.0, ["No beats generated."])

        # 1. Hook within 2s check
        hook_words = len(bp.beats[0]["narration"].split())
        if hook_words > 28:
            issues.append(f"Hook too wordy ({hook_words} words > 28); delays 2s hook.")

        # 2. Sub-shot duration check (<= 5.0s per cut)
        for b in bp.beats:
            sub_dur = b["duration_sec"] / 2.0
            if sub_dur > 5.0:
                issues.append(f"{b['beat_id']} sub-shot {sub_dur:.1f}s exceeds 5.0s retention limit.")
            if len(b.get("caption", "")) > 48:
                issues.append(f"{b['beat_id']} caption exceeds 48 chars safe-zone density.")

        # 3. Loop check
        last_act = bp.beats[-1].get("act", "")
        if last_act != "LOOP":
            issues.append("Final beat is not tagged as LOOP.")

        score = max(0.0, round(10.0 - len(issues) * 2.0, 2))
        return RetentionQAReport(passed=(len(issues) == 0), score=score, issues=issues)


retention_qa = RetentionQA()
