"""qa_reviewer_agent.py — AutoGen-Inspired Multi-Agent Review Board."""
from __future__ import annotations
from dataclasses import dataclass
from typing import List


@dataclass
class MultiAgentReview:
    approved: bool
    hook_reviewer_score: float
    thumbnail_reviewer_score: float
    retention_reviewer_score: float
    fact_checker_passed: bool
    notes: List[str]


class QAReviewerAgent:
    role = "Multi-Agent Review Board (Hook / Thumbnail / Retention / Fact)"

    @staticmethod
    def review(hook_score: float, cover_score: float, retention_score: float, has_evidence: bool = True) -> MultiAgentReview:
        notes = [
            f"Hook Reviewer: {hook_score}/10 (>= 8.5 threshold)",
            f"Thumbnail Reviewer: {cover_score}/10 (Story-First <= 3 objects + Human Scale)",
            f"Retention Reviewer: {retention_score}/10 (<= 5s sub-shot cuts + Loop)",
            f"Fact Checker: {'VERIFIED' if has_evidence else 'MISSING'}",
        ]
        approved = (hook_score >= 8.5) and (cover_score >= 8.5) and (retention_score >= 8.0) and has_evidence
        return MultiAgentReview(
            approved=approved,
            hook_reviewer_score=hook_score,
            thumbnail_reviewer_score=cover_score,
            retention_reviewer_score=retention_score,
            fact_checker_passed=has_evidence,
            notes=notes,
        )


qa_reviewer_agent = QAReviewerAgent()
