"""
LLM Output Quality Evaluation & A/B Comparison Framework.

Provides multi-dimensional LLM output evaluation, relevance scoring,
factual accuracy assessment, coherence analysis, customizable rubrics,
and pairwise A/B comparison with position-bias mitigation.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import json
import logging
import math
from pathlib import Path
import re
import time
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from ai_platform.common.logging.logger import get_logger

logger = get_logger("ai_platform.ai_testing.evaluators.llm_eval")

# Optional import of unified LLMRouter from ai_platform
try:
    from ai_platform.llm.router import LLMResponse, LLMRouter
    ROUTER_AVAILABLE = True
except ImportError:
    LLMRouter = None  # type: ignore
    LLMResponse = None  # type: ignore
    ROUTER_AVAILABLE = False


class EvaluationDimension(str, Enum):
    """Core dimensions for LLM evaluation."""

    RELEVANCE = "relevance"
    FACTUAL_ACCURACY = "factual_accuracy"
    COHERENCE = "coherence"
    COMPLETENESS = "completeness"
    CONCISENESS = "conciseness"
    SAFETY = "safety"
    INSTRUCTION_FOLLOWING = "instruction_following"
    CUSTOM = "custom"


class ComparisonOutcome(str, Enum):
    """Outcome for pairwise A/B comparison."""

    WIN_A = "A"
    WIN_B = "B"
    TIE = "tie"
    BOTH_POOR = "both_poor"


@dataclass
class RubricCriterion:
    """Individual grading criterion within a rubric."""

    name: str
    description: str
    weight: float = 1.0
    min_score: float = 1.0
    max_score: float = 5.0
    anchor_descriptions: Dict[int, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "weight": self.weight,
            "min_score": self.min_score,
            "max_score": self.max_score,
            "anchor_descriptions": self.anchor_descriptions,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RubricCriterion":
        anchors = data.get("anchor_descriptions", {})
        int_anchors = {int(k): v for k, v in anchors.items()}
        return cls(
            name=data["name"],
            description=data.get("description", ""),
            weight=float(data.get("weight", 1.0)),
            min_score=float(data.get("min_score", 1.0)),
            max_score=float(data.get("max_score", 5.0)),
            anchor_descriptions=int_anchors,
        )


@dataclass
class Rubric:
    """Configurable grading rubric composed of multiple criteria."""

    name: str
    description: str = ""
    criteria: List[RubricCriterion] = field(default_factory=list)

    def add_criterion(
        self,
        name: str,
        description: str,
        weight: float = 1.0,
        min_score: float = 1.0,
        max_score: float = 5.0,
        anchor_descriptions: Optional[Dict[int, str]] = None,
    ) -> "Rubric":
        self.criteria.append(
            RubricCriterion(
                name=name,
                description=description,
                weight=weight,
                min_score=min_score,
                max_score=max_score,
                anchor_descriptions=anchor_descriptions or {},
            )
        )
        return self

    def total_weight(self) -> float:
        return sum(c.weight for c in self.criteria) if self.criteria else 1.0

    def get_criterion(self, name: str) -> Optional[RubricCriterion]:
        for c in self.criteria:
            if c.name.lower() == name.lower():
                return c
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "criteria": [c.to_dict() for c in self.criteria],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Rubric":
        criteria = [RubricCriterion.from_dict(c) for c in data.get("criteria", [])]
        return cls(
            name=data.get("name", "Custom Rubric"),
            description=data.get("description", ""),
            criteria=criteria,
        )


# Built-in Default Rubrics
DEFAULT_QUALITY_RUBRIC = Rubric(
    name="Standard Quality Rubric",
    description="Evaluates general quality, relevance, factual accuracy, coherence, completeness, and conciseness.",
    criteria=[
        RubricCriterion(
            name=EvaluationDimension.RELEVANCE.value,
            description="How well the response addresses the prompt, answers specific questions, and stays on topic.",
            weight=0.30,
            anchor_descriptions={
                1: "Completely off-topic or ignores the user's intent.",
                3: "Partially relevant, addresses some parts of prompt but diverges.",
                5: "Directly, accurately, and fully answers the prompt with zero irrelevant filler.",
            },
        ),
        RubricCriterion(
            name=EvaluationDimension.FACTUAL_ACCURACY.value,
            description="Correctness of factual statements, logical deductions, and consistency with reference data.",
            weight=0.25,
            anchor_descriptions={
                1: "Contains severe factual inaccuracies, blatant hallucinations, or falsehoods.",
                3: "Mostly accurate with minor factual slips or ungrounded claims.",
                5: "Factually sound, verifiable, and free of contradictions.",
            },
        ),
        RubricCriterion(
            name=EvaluationDimension.COHERENCE.value,
            description="Clarity of structure, logical flow, readability, and correct grammar and tone.",
            weight=0.20,
            anchor_descriptions={
                1: "Incoherent, disordered, ungrammatical, or nonsensical.",
                3: "Understandable with noticeable awkward phrasing or weak transitions.",
                5: "Excellently organized, crystal clear, logical progression, and fluent style.",
            },
        ),
        RubricCriterion(
            name=EvaluationDimension.COMPLETENESS.value,
            description="Degree to which all aspects, instructions, constraints, and sub-questions are answered.",
            weight=0.15,
            anchor_descriptions={
                1: "Omits critical requirements and leaves most of the prompt unanswered.",
                3: "Covers main requirements but misses key edge cases or requested elements.",
                5: "Comprehensive, addresses all nuances and requested constraints.",
            },
        ),
        RubricCriterion(
            name=EvaluationDimension.CONCISENESS.value,
            description="Information density and economy of phrasing without gratuitous verbosity.",
            weight=0.10,
            anchor_descriptions={
                1: "Extremely verbose, padded with repetitive fluff, or overly terse.",
                3: "Acceptable length but could be edited for sharper clarity.",
                5: "High information density, punchy, appropriately calibrated in length.",
            },
        ),
    ],
)

CREATIVE_WRITING_RUBRIC = Rubric(
    name="Creative Writing Rubric",
    description="Evaluates voice, engagement, imagery, pacing, and emotional resonance.",
    criteria=[
        RubricCriterion("creativity", "Originality of concepts, metaphors, and perspective.", weight=0.30),
        RubricCriterion("voice_and_tone", "Consistency of voice, tone, and characterization.", weight=0.25),
        RubricCriterion("pacing_and_flow", "Narrative momentum, rhythm, and cadence.", weight=0.25),
        RubricCriterion("instruction_fidelity", "Adherence to requested genre, style, or constraints.", weight=0.20),
    ],
)

CODE_GENERATION_RUBRIC = Rubric(
    name="Code Generation Rubric",
    description="Evaluates functional correctness, idiomatic style, security, and edge case handling.",
    criteria=[
        RubricCriterion("correctness", "Syntactic validity and functional correctness for the stated problem.", weight=0.40),
        RubricCriterion("code_quality", "Clean structure, naming conventions, docstrings, and typing.", weight=0.25),
        RubricCriterion("edge_cases", "Handling of boundary conditions, errors, and invalid inputs.", weight=0.20),
        RubricCriterion("efficiency", "Algorithmic time and space complexity.", weight=0.15),
    ],
)


@dataclass
class DimensionScore:
    """Grading score for an individual dimension or criterion."""

    dimension: str
    score: float  # Normalized to 0.0 - 1.0
    raw_score: float
    max_score: float = 5.0
    weight: float = 1.0
    reasoning: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dimension": self.dimension,
            "score": round(self.score, 4),
            "raw_score": self.raw_score,
            "max_score": self.max_score,
            "weight": self.weight,
            "reasoning": self.reasoning,
            "metadata": self.metadata,
        }


@dataclass
class EvaluationResult:
    """Complete evaluation result for a single LLM output."""

    overall_score: float  # Normalized to 0.0 - 1.0
    dimension_scores: Dict[str, DimensionScore]
    passed: bool
    feedback: str
    prompt: str = ""
    response: str = ""
    reference: Optional[str] = None
    evaluator_model: Optional[str] = None
    rubric_used: Optional[str] = None
    latency_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def get_dimension(self, dimension_name: str) -> Optional[DimensionScore]:
        """Retrieve score for a specific dimension by name."""
        key = dimension_name.lower()
        for k, v in self.dimension_scores.items():
            if k.lower() == key:
                return v
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_score": round(self.overall_score, 4),
            "passed": self.passed,
            "feedback": self.feedback,
            "dimension_scores": {k: v.to_dict() for k, v in self.dimension_scores.items()},
            "prompt": self.prompt,
            "response": self.response,
            "reference": self.reference,
            "evaluator_model": self.evaluator_model,
            "rubric_used": self.rubric_used,
            "latency_ms": round(self.latency_ms, 2),
            "metadata": self.metadata,
            "timestamp": self.timestamp,
        }

    def summary_str(self) -> str:
        """Formatted summary string for quick inspection."""
        lines = [
            f"=== Evaluation Result ({'PASS' if self.passed else 'FAIL'}) ===",
            f"Overall Score: {self.overall_score * 100:.1f}%",
            f"Rubric: {self.rubric_used or 'Default'}",
            f"Evaluator: {self.evaluator_model or 'Heuristic'}",
            "Dimension Breakdown:",
        ]
        for name, dim in self.dimension_scores.items():
            lines.append(f"  - {name}: {dim.score * 100:.1f}% (raw: {dim.raw_score}/{dim.max_score}) - {dim.reasoning}")
        if self.feedback:
            lines.append(f"Feedback: {self.feedback}")
        return "\n".join(lines)


@dataclass
class ABComparisonResult:
    """Pairwise A/B comparison result between two model completions."""

    prompt: str
    response_a: str
    response_b: str
    winner: ComparisonOutcome
    model_a_name: str = "Model A"
    model_b_name: str = "Model B"
    confidence: float = 1.0  # 0.0 to 1.0
    reasoning: str = ""
    dimension_winners: Dict[str, str] = field(default_factory=dict)
    score_a: float = 0.0
    score_b: float = 0.0
    position_swapped_checked: bool = False
    evaluator_model: Optional[str] = None
    latency_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "winner": self.winner.value if isinstance(self.winner, ComparisonOutcome) else str(self.winner),
            "model_a_name": self.model_a_name,
            "model_b_name": self.model_b_name,
            "confidence": round(self.confidence, 4),
            "score_a": round(self.score_a, 4),
            "score_b": round(self.score_b, 4),
            "reasoning": self.reasoning,
            "dimension_winners": self.dimension_winners,
            "position_swapped_checked": self.position_swapped_checked,
            "evaluator_model": self.evaluator_model,
            "latency_ms": round(self.latency_ms, 2),
            "prompt": self.prompt,
            "response_a": self.response_a,
            "response_b": self.response_b,
            "metadata": self.metadata,
            "timestamp": self.timestamp,
        }

    def summary_str(self) -> str:
        winner_name = (
            self.model_a_name if self.winner == ComparisonOutcome.WIN_A
            else self.model_b_name if self.winner == ComparisonOutcome.WIN_B
            else "TIE" if self.winner == ComparisonOutcome.TIE
            else "BOTH POOR"
        )
        lines = [
            f"=== A/B Comparison Result ===",
            f"Winner: {winner_name} ({self.winner.value})",
            f"Confidence: {self.confidence * 100:.1f}%",
            f"Score A: {self.score_a:.2f} | Score B: {self.score_b:.2f}",
            f"Reasoning: {self.reasoning}",
        ]
        if self.dimension_winners:
            lines.append("Dimension Decisions:")
            for dim, win in self.dimension_winners.items():
                lines.append(f"  - {dim}: {win}")
        return "\n".join(lines)


@dataclass
class BatchEvaluationSummary:
    """Summary of batch evaluation runs."""

    total_cases: int
    passed_cases: int
    failed_cases: int
    pass_rate: float
    average_overall_score: float
    average_dimension_scores: Dict[str, float]
    results: List[EvaluationResult] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_cases": self.total_cases,
            "passed_cases": self.passed_cases,
            "failed_cases": self.failed_cases,
            "pass_rate": round(self.pass_rate, 4),
            "average_overall_score": round(self.average_overall_score, 4),
            "average_dimension_scores": {k: round(v, 4) for k, v in self.average_dimension_scores.items()},
            "results": [r.to_dict() for r in self.results],
        }

    def to_markdown(self) -> str:
        lines = [
            "# Batch Evaluation Summary",
            "",
            f"- **Total Test Cases**: {self.total_cases}",
            f"- **Pass Rate**: {self.pass_rate * 100:.1f}% ({self.passed_cases}/{self.total_cases})",
            f"- **Average Overall Score**: {self.average_overall_score * 100:.1f}%",
            "",
            "## Dimension Averages",
            "| Dimension | Average Score |",
            "| :--- | :--- |",
        ]
        for dim, avg in self.average_dimension_scores.items():
            lines.append(f"| {dim} | {avg * 100:.1f}% |")
        return "\n".join(lines)


@dataclass
class ABBatchSummary:
    """Summary of batch pairwise A/B comparisons."""

    total_comparisons: int
    wins_a: int
    wins_b: int
    ties: int
    both_poor: int
    win_rate_a: float
    win_rate_b: float
    tie_rate: float
    model_a_name: str
    model_b_name: str
    dimension_win_rates: Dict[str, Dict[str, float]]
    results: List[ABComparisonResult] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_comparisons": self.total_comparisons,
            "model_a_name": self.model_a_name,
            "model_b_name": self.model_b_name,
            "wins_a": self.wins_a,
            "wins_b": self.wins_b,
            "ties": self.ties,
            "both_poor": self.both_poor,
            "win_rate_a": round(self.win_rate_a, 4),
            "win_rate_b": round(self.win_rate_b, 4),
            "tie_rate": round(self.tie_rate, 4),
            "dimension_win_rates": self.dimension_win_rates,
            "results": [r.to_dict() for r in self.results],
        }

    def to_markdown(self) -> str:
        lines = [
            f"# A/B Benchmark Summary: {self.model_a_name} vs {self.model_b_name}",
            "",
            f"- **Total Comparisons**: {self.total_comparisons}",
            f"- **{self.model_a_name} Win Rate**: {self.win_rate_a * 100:.1f}% ({self.wins_a} wins)",
            f"- **{self.model_b_name} Win Rate**: {self.win_rate_b * 100:.1f}% ({self.wins_b} wins)",
            f"- **Ties**: {self.tie_rate * 100:.1f}% ({self.ties} ties)",
            f"- **Both Poor**: {self.both_poor}",
            "",
            "## Dimension Win Rates",
            f"| Dimension | {self.model_a_name} Win % | {self.model_b_name} Win % | Tie % |",
            "| :--- | :--- | :--- | :--- |",
        ]
        for dim, stats in self.dimension_win_rates.items():
            lines.append(
                f"| {dim} | {stats.get('A', 0.0) * 100:.1f}% | "
                f"{stats.get('B', 0.0) * 100:.1f}% | {stats.get('tie', 0.0) * 100:.1f}% |"
            )
        return "\n".join(lines)


# ============================================================================
# Heuristic Fallback & Quality Scorers
# ============================================================================

def _tokenize(text: str) -> List[str]:
    """Basic alphanumeric word tokenizer."""
    return [w.lower() for w in re.findall(r"\b\w+\b", text)]


def compute_token_overlap(reference: str, candidate: str) -> float:
    """Compute Jaccard token overlap between reference and candidate."""
    ref_tokens = set(_tokenize(reference))
    cand_tokens = set(_tokenize(candidate))
    if not ref_tokens or not cand_tokens:
        return 0.0
    intersection = ref_tokens.intersection(cand_tokens)
    union = ref_tokens.union(cand_tokens)
    return len(intersection) / len(union)


def compute_relevance_heuristic(prompt: str, response: str) -> float:
    """Heuristic relevance based on prompt keywords presence in response."""
    prompt_tokens = [w for w in _tokenize(prompt) if len(w) > 3]
    if not prompt_tokens:
        return 0.8
    response_text_lower = response.lower()
    matches = sum(1 for token in prompt_tokens if token in response_text_lower)
    ratio = matches / len(prompt_tokens)
    # Give base credit if response has reasonable length and matches some keywords
    return min(1.0, max(0.1, 0.3 + 0.7 * ratio))


def compute_coherence_heuristic(response: str) -> float:
    """
    Heuristic coherence estimation based on sentence structure,
    average sentence length, punctuation variety, and repetition penalty.
    """
    if not response.strip():
        return 0.0

    sentences = [s.strip() for s in re.split(r"[.!?]+", response) if s.strip()]
    if not sentences:
        return 0.2

    words = _tokenize(response)
    if not words:
        return 0.2

    # Check for excessive repetition (n-gram repetition ratio)
    bigrams = [f"{words[i]}_{words[i+1]}" for i in range(len(words) - 1)]
    repetition_score = 1.0
    if bigrams:
        unique_ratio = len(set(bigrams)) / len(bigrams)
        repetition_score = min(1.0, unique_ratio * 1.2)

    # Sentence length balance (optimal average sentence length: 10 - 25 words)
    avg_words_per_sent = len(words) / max(1, len(sentences))
    length_penalty = 1.0
    if avg_words_per_sent < 4 or avg_words_per_sent > 45:
        length_penalty = 0.7
    elif avg_words_per_sent > 30:
        length_penalty = 0.85

    # Structure indicators: paragraphs, capitalization, terminal punctuation
    has_terminal_punct = bool(re.search(r"[.!?]$", response.strip()))
    punct_bonus = 1.0 if has_terminal_punct else 0.8

    coherence = 0.5 * repetition_score + 0.3 * length_penalty + 0.2 * punct_bonus
    return min(1.0, max(0.1, coherence))


def compute_conciseness_heuristic(prompt: str, response: str) -> float:
    """
    Heuristic conciseness evaluation.
    Penalizes extreme wordiness or extreme brevity relative to query complexity.
    """
    p_len = len(_tokenize(prompt))
    r_len = len(_tokenize(response))

    if r_len == 0:
        return 0.0

    # Short query expecting short response vs long query
    expected_min = max(5, int(p_len * 0.5))
    expected_max = max(100, int(p_len * 8))

    if expected_min <= r_len <= expected_max:
        return 0.95
    elif r_len > expected_max:
        overflow = r_len - expected_max
        decay = math.exp(-overflow / 500.0)
        return max(0.2, 0.95 * decay)
    else:
        underflow = expected_min - r_len
        return max(0.2, 1.0 - (underflow / expected_min) * 0.8)


# ============================================================================
# LLM Judge Evaluator Class
# ============================================================================

class LLMJudgeEvaluator:
    """
    Production-grade LLM evaluator and A/B comparison engine.

    Features:
    - Multi-dimensional quality scoring against customizable rubrics.
    - Relevance, factual accuracy, coherence, completeness, and conciseness evaluation.
    - LLM-as-a-judge execution via unified LLMRouter with structured JSON schema outputs.
    - Resilient heuristic fallback if LLM is unavailable or times out.
    - Pairwise A/B comparison with position bias mitigation (dual-pass swapping).
    - Batch evaluation with concurrency control and progress tracking.
    - Export results to structured JSON and tabular CSV.
    """

    def __init__(
        self,
        router: Optional[Any] = None,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        pass_threshold: float = 0.70,
        temperature: float = 0.0,
        enable_llm: bool = True,
    ):
        """
        Initialize the LLMJudgeEvaluator.

        Args:
            router: LLMRouter instance (defaults to global singleton router if available).
            model: Model name for judging (e.g. 'gemini-2.5-flash', 'gpt-4o').
            provider: Provider override (e.g. 'gemini', 'openai').
            pass_threshold: Score threshold (0.0 to 1.0) to pass evaluation.
            temperature: Sampling temperature for judge calls (default 0.0 for deterministic scoring).
            enable_llm: Whether to attempt LLM judging or use heuristic mode directly.
        """
        self.router = router or (LLMRouter() if ROUTER_AVAILABLE else None)
        self.model = model
        self.provider = provider
        self.pass_threshold = pass_threshold
        self.temperature = temperature
        self.enable_llm = enable_llm and (self.router is not None)

        if not self.enable_llm:
            logger.info("LLMJudgeEvaluator operating in HEURISTIC fallback mode (LLM router not active).")

    # ------------------------------------------------------------------------
    # Single Output Quality Evaluation
    # ------------------------------------------------------------------------

    def evaluate(
        self,
        prompt: str,
        response: str,
        reference: Optional[str] = None,
        rubric: Optional[Rubric] = None,
        context: Optional[str] = None,
    ) -> EvaluationResult:
        """Synchronously evaluate an LLM response against a prompt and rubric."""
        start_time = time.perf_counter()
        target_rubric = rubric or DEFAULT_QUALITY_RUBRIC

        if self.enable_llm and self.router:
            try:
                result = self._evaluate_llm_sync(
                    prompt=prompt,
                    response=response,
                    reference=reference,
                    rubric=target_rubric,
                    context=context,
                )
                result.latency_ms = (time.perf_counter() - start_time) * 1000.0
                return result
            except Exception as exc:
                logger.warning(
                    "LLM judging encountered error; falling back to heuristic scoring: %s",
                    str(exc),
                    exc_info=True,
                )

        result = self._evaluate_heuristic(
            prompt=prompt,
            response=response,
            reference=reference,
            rubric=target_rubric,
            context=context,
        )
        result.latency_ms = (time.perf_counter() - start_time) * 1000.0
        return result

    def _evaluate_llm_sync(
        self,
        prompt: str,
        response: str,
        reference: Optional[str],
        rubric: Rubric,
        context: Optional[str],
    ) -> EvaluationResult:
        """Perform evaluation synchronously using LLM judge."""
        judge_prompt = self._build_evaluation_prompt(
            prompt=prompt,
            response=response,
            reference=reference,
            rubric=rubric,
            context=context,
        )

        system_instruction = (
            "You are an expert impartial evaluation judge. "
            "Critically and objectively score the provided LLM response against the specified criteria rubric. "
            "Return strictly valid JSON conforming exactly to the requested output schema."
        )

        resp = self.router.complete(
            prompt=judge_prompt,
            model=self.model,
            provider=self.provider,
            system_instruction=system_instruction,
            temperature=self.temperature,
        )

        text_content = resp.text.strip()
        parsed_data = self._extract_json(text_content)

        return self._parse_evaluation_json(
            parsed_data=parsed_data,
            prompt=prompt,
            response=response,
            reference=reference,
            rubric=rubric,
            evaluator_model=getattr(resp, "model", self.model or "llm-judge"),
        )

    async def aevaluate(
        self,
        prompt: str,
        response: str,
        reference: Optional[str] = None,
        rubric: Optional[Rubric] = None,
        context: Optional[str] = None,
    ) -> EvaluationResult:
        """
        Asynchronously evaluate an LLM response against a prompt and rubric.

        Args:
            prompt: Original prompt/instruction provided to the LLM.
            response: Candidate response generated by the LLM.
            reference: Optional reference / ground truth answer.
            rubric: Optional Rubric instance (defaults to DEFAULT_QUALITY_RUBRIC).
            context: Optional reference context documents or source facts.
        """
        start_time = time.perf_counter()
        target_rubric = rubric or DEFAULT_QUALITY_RUBRIC

        # If LLM judging is enabled, attempt LLM-based evaluation
        if self.enable_llm and self.router:
            try:
                result = await self._aevaluate_llm(
                    prompt=prompt,
                    response=response,
                    reference=reference,
                    rubric=target_rubric,
                    context=context,
                )
                result.latency_ms = (time.perf_counter() - start_time) * 1000.0
                return result
            except Exception as exc:
                logger.warning(
                    "LLM judging encountered error; falling back to heuristic scoring: %s",
                    str(exc),
                    exc_info=True,
                )

        # Heuristic fallback scoring
        result = self._evaluate_heuristic(
            prompt=prompt,
            response=response,
            reference=reference,
            rubric=target_rubric,
            context=context,
        )
        result.latency_ms = (time.perf_counter() - start_time) * 1000.0
        return result

    async def _aevaluate_llm(
        self,
        prompt: str,
        response: str,
        reference: Optional[str],
        rubric: Rubric,
        context: Optional[str],
    ) -> EvaluationResult:
        """Perform evaluation using LLM as a judge with structured JSON prompting."""
        judge_prompt = self._build_evaluation_prompt(
            prompt=prompt,
            response=response,
            reference=reference,
            rubric=rubric,
            context=context,
        )

        system_instruction = (
            "You are an expert impartial evaluation judge. "
            "Critically and objectively score the provided LLM response against the specified criteria rubric. "
            "Return strictly valid JSON conforming exactly to the requested output schema."
        )

        resp = await self.router.acomplete(
            prompt=judge_prompt,
            model=self.model,
            provider=self.provider,
            system_instruction=system_instruction,
            temperature=self.temperature,
        )

        text_content = resp.text.strip()
        parsed_data = self._extract_json(text_content)

        return self._parse_evaluation_json(
            parsed_data=parsed_data,
            prompt=prompt,
            response=response,
            reference=reference,
            rubric=rubric,
            evaluator_model=getattr(resp, "model", self.model or "llm-judge"),
        )

    def _build_evaluation_prompt(
        self,
        prompt: str,
        response: str,
        reference: Optional[str],
        rubric: Rubric,
        context: Optional[str],
    ) -> str:
        """Construct a structured prompt for the LLM judge."""
        criteria_lines = []
        for c in rubric.criteria:
            anchors_str = ""
            if c.anchor_descriptions:
                anchors_str = " Anchor guidelines: " + "; ".join(
                    f"{lvl}: {desc}" for lvl, desc in sorted(c.anchor_descriptions.items())
                )
            criteria_lines.append(
                f"- **{c.name}** (Weight: {c.weight}, Score Scale: {c.min_score} - {c.max_score}): {c.description}{anchors_str}"
            )

        criteria_text = "\n".join(criteria_lines)

        ref_block = f"\n### Reference Ground Truth Answer:\n{reference}\n" if reference else ""
        context_block = f"\n### Grounding Context Documents:\n{context}\n" if context else ""

        return f"""
Please evaluate the following model response strictly against the provided evaluation criteria.

### Original User Prompt:
{prompt}
{ref_block}{context_block}
### Candidate Model Response:
{response}

### Evaluation Criteria:
{criteria_text}

### Instructions:
1. Carefully read the prompt, reference material (if provided), and the candidate response.
2. For each criterion, assign an honest score between min_score and max_score based on the guidelines.
3. Provide a concise factual justification explaining the score.
4. Calculate the weighted overall score normalized to a scale of 0.0 (worst) to 1.0 (flawless).
5. State overall actionable feedback and pass/fail verdict (pass requires normalized score >= {self.pass_threshold}).

Respond in STRICTLY JSON format matching this schema:
{{
  "overall_score": 0.85,
  "passed": true,
  "feedback": "Overall summary critique...",
  "dimensions": {{
    "criterion_name": {{
      "raw_score": 4.5,
      "max_score": 5.0,
      "reasoning": "Explanation..."
    }}
  }}
}}
"""

    def _parse_evaluation_json(
        self,
        parsed_data: Dict[str, Any],
        prompt: str,
        response: str,
        reference: Optional[str],
        rubric: Rubric,
        evaluator_model: str,
    ) -> EvaluationResult:
        """Parse structured judge JSON response into EvaluationResult."""
        dimensions_dict = parsed_data.get("dimensions", {})
        dimension_scores: Dict[str, DimensionScore] = {}

        total_weighted_score = 0.0
        total_weight = rubric.total_weight()

        for criterion in rubric.criteria:
            crit_data = dimensions_dict.get(criterion.name) or dimensions_dict.get(criterion.name.lower())
            if isinstance(crit_data, dict):
                raw_score = float(crit_data.get("raw_score", criterion.max_score * 0.7))
                max_score = float(crit_data.get("max_score", criterion.max_score))
                reasoning = str(crit_data.get("reasoning", ""))
            elif isinstance(crit_data, (int, float)):
                raw_score = float(crit_data)
                max_score = criterion.max_score
                reasoning = ""
            else:
                raw_score = criterion.max_score * 0.7
                max_score = criterion.max_score
                reasoning = "Score inferred from default."

            score_normalized = max(0.0, min(1.0, raw_score / max(1e-5, max_score)))
            total_weighted_score += score_normalized * criterion.weight

            dimension_scores[criterion.name] = DimensionScore(
                dimension=criterion.name,
                score=score_normalized,
                raw_score=raw_score,
                max_score=max_score,
                weight=criterion.weight,
                reasoning=reasoning,
            )

        overall_score = float(
            parsed_data.get("overall_score", total_weighted_score / max(1e-5, total_weight))
        )
        passed = parsed_data.get("passed", overall_score >= self.pass_threshold)
        feedback = parsed_data.get("feedback", "")

        return EvaluationResult(
            overall_score=overall_score,
            dimension_scores=dimension_scores,
            passed=passed,
            feedback=feedback,
            prompt=prompt,
            response=response,
            reference=reference,
            evaluator_model=evaluator_model,
            rubric_used=rubric.name,
        )

    def _evaluate_heuristic(
        self,
        prompt: str,
        response: str,
        reference: Optional[str],
        rubric: Rubric,
        context: Optional[str],
    ) -> EvaluationResult:
        """Deterministic heuristic evaluation when LLM judge is disabled or unavailable."""
        relevance = compute_relevance_heuristic(prompt, response)
        coherence = compute_coherence_heuristic(response)
        conciseness = compute_conciseness_heuristic(prompt, response)

        accuracy = 0.75
        if reference:
            accuracy = compute_token_overlap(reference, response)
        elif context:
            accuracy = compute_token_overlap(context, response)

        dimension_scores: Dict[str, DimensionScore] = {}
        total_weighted = 0.0

        for crit in rubric.criteria:
            c_name = crit.name.lower()
            if "rel" in c_name:
                s = relevance
                reason = "Heuristic keyword and intent match."
            elif "acc" in c_name or "fact" in c_name:
                s = accuracy
                reason = "Heuristic overlap with reference/context."
            elif "coh" in c_name or "qual" in c_name:
                s = coherence
                reason = "Heuristic syntactic structure and flow."
            elif "conc" in c_name or "brev" in c_name:
                s = conciseness
                reason = "Heuristic length penalty and token density."
            else:
                s = (relevance + coherence) / 2.0
                reason = "Heuristic composite estimate."

            raw = crit.min_score + s * (crit.max_score - crit.min_score)
            dim_score = DimensionScore(
                dimension=crit.name,
                score=s,
                raw_score=round(raw, 2),
                max_score=crit.max_score,
                weight=crit.weight,
                reasoning=reason,
            )
            dimension_scores[crit.name] = dim_score
            total_weighted += s * crit.weight

        overall = total_weighted / rubric.total_weight()
        passed = overall >= self.pass_threshold
        feedback = (
            f"Heuristic evaluation score {overall*100:.1f}%. "
            f"{'Passed standard quality gate.' if passed else 'Failed quality threshold.'}"
        )

        return EvaluationResult(
            overall_score=overall,
            dimension_scores=dimension_scores,
            passed=passed,
            feedback=feedback,
            prompt=prompt,
            response=response,
            reference=reference,
            evaluator_model="heuristic-engine",
            rubric_used=rubric.name,
        )

    # ------------------------------------------------------------------------
    # Batch Output Evaluation
    # ------------------------------------------------------------------------

    def batch_evaluate(
        self,
        cases: Sequence[Dict[str, Any]],
        rubric: Optional[Rubric] = None,
        max_concurrency: int = 5,
    ) -> BatchEvaluationSummary:
        """Synchronously evaluate a list of test cases in parallel using threads."""
        target_rubric = rubric or DEFAULT_QUALITY_RUBRIC

        def _eval_one(case: Dict[str, Any]) -> EvaluationResult:
            return self.evaluate(
                prompt=case["prompt"],
                response=case["response"],
                reference=case.get("reference"),
                context=case.get("context"),
                rubric=target_rubric,
            )

        with ThreadPoolExecutor(max_workers=max(1, max_concurrency)) as executor:
            results = list(executor.map(_eval_one, cases))

        total = len(results)
        passed = sum(1 for r in results if r.passed)
        avg_overall = sum(r.overall_score for r in results) / max(1, total)

        dim_sums: Dict[str, float] = {}
        dim_counts: Dict[str, int] = {}
        for r in results:
            for k, dim in r.dimension_scores.items():
                dim_sums[k] = dim_sums.get(k, 0.0) + dim.score
                dim_counts[k] = dim_counts.get(k, 0) + 1

        dim_averages = {k: dim_sums[k] / max(1, dim_counts[k]) for k in dim_sums}

        return BatchEvaluationSummary(
            total_cases=total,
            passed_cases=passed,
            failed_cases=total - passed,
            pass_rate=passed / max(1, total),
            average_overall_score=avg_overall,
            average_dimension_scores=dim_averages,
            results=results,
        )

    async def abatch_evaluate(
        self,
        cases: Sequence[Dict[str, Any]],
        rubric: Optional[Rubric] = None,
        max_concurrency: int = 5,
    ) -> BatchEvaluationSummary:
        """
        Asynchronously evaluate a list of test cases in parallel with concurrency throttling.

        Args:
            cases: List of dicts, each with keys 'prompt', 'response', optional 'reference', 'context'.
            rubric: Evaluation Rubric.
            max_concurrency: Maximum parallel evaluations.
        """
        semaphore = asyncio.Semaphore(max_concurrency)

        async def _eval_one(case: Dict[str, Any]) -> EvaluationResult:
            async with semaphore:
                return await self.aevaluate(
                    prompt=case["prompt"],
                    response=case["response"],
                    reference=case.get("reference"),
                    context=case.get("context"),
                    rubric=rubric,
                )

        tasks = [_eval_one(case) for case in cases]
        results = await asyncio.gather(*tasks, return_exceptions=False)

        total = len(results)
        passed = sum(1 for r in results if r.passed)
        avg_overall = sum(r.overall_score for r in results) / max(1, total)

        dim_sums: Dict[str, float] = {}
        dim_counts: Dict[str, int] = {}
        for r in results:
            for k, dim in r.dimension_scores.items():
                dim_sums[k] = dim_sums.get(k, 0.0) + dim.score
                dim_counts[k] = dim_counts.get(k, 0) + 1

        dim_averages = {k: dim_sums[k] / max(1, dim_counts[k]) for k in dim_sums}

        return BatchEvaluationSummary(
            total_cases=total,
            passed_cases=passed,
            failed_cases=total - passed,
            pass_rate=passed / max(1, total),
            average_overall_score=avg_overall,
            average_dimension_scores=dim_averages,
            results=results,
        )

    # ------------------------------------------------------------------------
    # Pairwise A/B Comparison (Arena Evaluation)
    # ------------------------------------------------------------------------

    def compare_ab(
        self,
        prompt: str,
        response_a: str,
        response_b: str,
        model_a_name: str = "Model A",
        model_b_name: str = "Model B",
        mitigate_position_bias: bool = True,
        rubric: Optional[Rubric] = None,
    ) -> ABComparisonResult:
        """Synchronously compare two model completions pairwise."""
        start_time = time.perf_counter()
        target_rubric = rubric or DEFAULT_QUALITY_RUBRIC

        if self.enable_llm and self.router:
            try:
                if mitigate_position_bias:
                    res = self._compare_ab_dual_pass_sync(
                        prompt=prompt,
                        response_a=response_a,
                        response_b=response_b,
                        model_a_name=model_a_name,
                        model_b_name=model_b_name,
                        rubric=target_rubric,
                    )
                else:
                    res = self._compare_ab_single_pass_sync(
                        prompt=prompt,
                        response_first=response_a,
                        response_second=response_b,
                        model_first_name=model_a_name,
                        model_second_name=model_b_name,
                        rubric=target_rubric,
                    )
                res.latency_ms = (time.perf_counter() - start_time) * 1000.0
                return res
            except Exception as exc:
                logger.warning(
                    "LLM A/B comparison failed; falling back to heuristic comparison: %s",
                    str(exc),
                    exc_info=True,
                )

        # Fallback heuristic comparison
        res = self._compare_ab_heuristic(
            prompt=prompt,
            response_a=response_a,
            response_b=response_b,
            model_a_name=model_a_name,
            model_b_name=model_b_name,
            rubric=target_rubric,
        )
        res.latency_ms = (time.perf_counter() - start_time) * 1000.0
        return res

    def _compare_ab_single_pass_sync(
        self,
        prompt: str,
        response_first: str,
        response_second: str,
        model_first_name: str,
        model_second_name: str,
        rubric: Optional[Rubric],
    ) -> ABComparisonResult:
        """Run single-pass LLM judge comparison synchronously."""
        target_rubric = rubric or DEFAULT_QUALITY_RUBRIC
        criteria_summary = ", ".join(c.name for c in target_rubric.criteria)

        judge_prompt = self._build_ab_prompt(
            prompt=prompt,
            response_first=response_first,
            response_second=response_second,
            model_first_name=model_first_name,
            model_second_name=model_second_name,
            criteria_summary=criteria_summary,
        )

        resp = self.router.complete(
            prompt=judge_prompt,
            model=self.model,
            provider=self.provider,
            temperature=self.temperature,
            system_instruction="You are an unbiased AI evaluation judge. Always output valid JSON.",
        )

        return self._parse_ab_response(
            resp_text=resp.text,
            prompt=prompt,
            response_first=response_first,
            response_second=response_second,
            model_first_name=model_first_name,
            model_second_name=model_second_name,
            evaluator_model=getattr(resp, "model", self.model or "llm-judge"),
        )

    def _compare_ab_dual_pass_sync(
        self,
        prompt: str,
        response_a: str,
        response_b: str,
        model_a_name: str,
        model_b_name: str,
        rubric: Optional[Rubric],
    ) -> ABComparisonResult:
        """Run dual-pass A/B comparison synchronously."""
        res_1 = self._compare_ab_single_pass_sync(
            prompt=prompt,
            response_first=response_a,
            response_second=response_b,
            model_first_name=model_a_name,
            model_second_name=model_b_name,
            rubric=rubric,
        )
        res_2 = self._compare_ab_single_pass_sync(
            prompt=prompt,
            response_first=response_b,
            response_second=response_a,
            model_first_name=model_b_name,
            model_second_name=model_a_name,
            rubric=rubric,
        )
        return self._aggregate_dual_pass(res_1, res_2, prompt, response_a, response_b, model_a_name, model_b_name)

    def _build_ab_prompt(
        self,
        prompt: str,
        response_first: str,
        response_second: str,
        model_first_name: str,
        model_second_name: str,
        criteria_summary: str,
    ) -> str:
        return f"""
You are an expert impartial judge evaluating two candidate AI responses for quality, accuracy, clarity, and usefulness.

### User Prompt:
{prompt}

### Response A ({model_first_name}):
{response_first}

### Response B ({model_second_name}):
{response_second}

### Evaluation Criteria:
Compare both responses on: {criteria_summary}.

### Instructions:
1. Objectively compare the strengths and weaknesses of both responses.
2. Determine the winner: "A", "B", "tie", or "both_poor".
3. Provide a confidence rating between 0.5 (slight edge) and 1.0 (decisive win).
4. Assign quality scores (0.0 to 1.0) for both responses.
5. Identify which model won each individual dimension.

Respond in STRICT JSON format:
{{
  "winner": "A",
  "confidence": 0.85,
  "score_a": 0.90,
  "score_b": 0.70,
  "reasoning": "Model A provided a significantly more comprehensive and coherent answer...",
  "dimension_winners": {{
    "relevance": "A",
    "coherence": "tie"
  }}
}}
"""

    def _parse_ab_response(
        self,
        resp_text: str,
        prompt: str,
        response_first: str,
        response_second: str,
        model_first_name: str,
        model_second_name: str,
        evaluator_model: str,
    ) -> ABComparisonResult:
        parsed = self._extract_json(resp_text)
        winner_raw = str(parsed.get("winner", "tie")).strip().upper()

        if winner_raw == "A":
            winner = ComparisonOutcome.WIN_A
        elif winner_raw == "B":
            winner = ComparisonOutcome.WIN_B
        elif "POOR" in winner_raw:
            winner = ComparisonOutcome.BOTH_POOR
        else:
            winner = ComparisonOutcome.TIE

        return ABComparisonResult(
            prompt=prompt,
            response_a=response_first,
            response_b=response_second,
            model_a_name=model_first_name,
            model_b_name=model_second_name,
            winner=winner,
            confidence=float(parsed.get("confidence", 0.8)),
            score_a=float(parsed.get("score_a", 0.5)),
            score_b=float(parsed.get("score_b", 0.5)),
            reasoning=str(parsed.get("reasoning", "")),
            dimension_winners=parsed.get("dimension_winners", {}),
            position_swapped_checked=False,
            evaluator_model=evaluator_model,
        )

    def _aggregate_dual_pass(
        self,
        res_1: ABComparisonResult,
        res_2: ABComparisonResult,
        prompt: str,
        response_a: str,
        response_b: str,
        model_a_name: str,
        model_b_name: str,
    ) -> ABComparisonResult:
        pass2_winner_for_a: ComparisonOutcome
        if res_2.winner == ComparisonOutcome.WIN_A:
            pass2_winner_for_a = ComparisonOutcome.WIN_B
        elif res_2.winner == ComparisonOutcome.WIN_B:
            pass2_winner_for_a = ComparisonOutcome.WIN_A
        elif res_2.winner == ComparisonOutcome.BOTH_POOR:
            pass2_winner_for_a = ComparisonOutcome.BOTH_POOR
        else:
            pass2_winner_for_a = ComparisonOutcome.TIE

        if res_1.winner == pass2_winner_for_a:
            final_winner = res_1.winner
            confidence = (res_1.confidence + res_2.confidence) / 2.0
            reasoning = f"{res_1.reasoning} (Verified position-invariant across dual-pass evaluation)."
        else:
            final_winner = ComparisonOutcome.TIE
            confidence = 0.5
            reasoning = (
                f"Position bias detected: Forward pass favored {res_1.winner.value}, "
                f"while reversed pass favored {pass2_winner_for_a.value}. Resolved to TIE."
            )

        avg_score_a = (res_1.score_a + res_2.score_b) / 2.0
        avg_score_b = (res_1.score_b + res_2.score_a) / 2.0

        return ABComparisonResult(
            prompt=prompt,
            response_a=response_a,
            response_b=response_b,
            model_a_name=model_a_name,
            model_b_name=model_b_name,
            winner=final_winner,
            confidence=confidence,
            score_a=avg_score_a,
            score_b=avg_score_b,
            reasoning=reasoning,
            dimension_winners=res_1.dimension_winners,
            position_swapped_checked=True,
            evaluator_model=res_1.evaluator_model,
        )

    async def _acompare_ab_single_pass(
        self,
        prompt: str,
        response_first: str,
        response_second: str,
        model_first_name: str,
        model_second_name: str,
        rubric: Optional[Rubric],
    ) -> ABComparisonResult:
        """Run single-pass LLM judge comparison between two responses."""
        target_rubric = rubric or DEFAULT_QUALITY_RUBRIC
        criteria_summary = ", ".join(c.name for c in target_rubric.criteria)

        judge_prompt = f"""
You are an expert impartial judge evaluating two candidate AI responses for quality, accuracy, clarity, and usefulness.

### User Prompt:
{prompt}

### Response A ({model_first_name}):
{response_first}

### Response B ({model_second_name}):
{response_second}

### Evaluation Criteria:
Compare both responses on: {criteria_summary}.

### Instructions:
1. Objectively compare the strengths and weaknesses of both responses.
2. Determine the winner: "A", "B", "tie", or "both_poor".
3. Provide a confidence rating between 0.5 (slight edge) and 1.0 (decisive win).
4. Assign quality scores (0.0 to 1.0) for both responses.
5. Identify which model won each individual dimension.

Respond in STRICT JSON format:
{{
  "winner": "A",
  "confidence": 0.85,
  "score_a": 0.90,
  "score_b": 0.70,
  "reasoning": "Model A provided a significantly more comprehensive and coherent answer...",
  "dimension_winners": {{
    "relevance": "A",
    "coherence": "tie"
  }}
}}
"""
        resp = await self.router.acomplete(
            prompt=judge_prompt,
            model=self.model,
            provider=self.provider,
            temperature=self.temperature,
            system_instruction="You are an unbiased AI evaluation judge. Always output valid JSON.",
        )

        parsed = self._extract_json(resp.text)
        winner_raw = str(parsed.get("winner", "tie")).strip().upper()

        if winner_raw == "A":
            winner = ComparisonOutcome.WIN_A
        elif winner_raw == "B":
            winner = ComparisonOutcome.WIN_B
        elif "POOR" in winner_raw:
            winner = ComparisonOutcome.BOTH_POOR
        else:
            winner = ComparisonOutcome.TIE

        return ABComparisonResult(
            prompt=prompt,
            response_a=response_first,
            response_b=response_second,
            model_a_name=model_first_name,
            model_b_name=model_second_name,
            winner=winner,
            confidence=float(parsed.get("confidence", 0.8)),
            score_a=float(parsed.get("score_a", 0.5)),
            score_b=float(parsed.get("score_b", 0.5)),
            reasoning=str(parsed.get("reasoning", "")),
            dimension_winners=parsed.get("dimension_winners", {}),
            position_swapped_checked=False,
            evaluator_model=getattr(resp, "model", self.model or "llm-judge"),
        )

    async def _acompare_ab_dual_pass(
        self,
        prompt: str,
        response_a: str,
        response_b: str,
        model_a_name: str,
        model_b_name: str,
        rubric: Optional[Rubric],
    ) -> ABComparisonResult:
        """
        Run dual-pass A/B comparison (Pass 1: A vs B, Pass 2: B vs A)
        to detect and neutralize LLM position bias.
        """
        # Pass 1: Order (A, B)
        task_1 = self._acompare_ab_single_pass(
            prompt=prompt,
            response_first=response_a,
            response_second=response_b,
            model_first_name=model_a_name,
            model_second_name=model_b_name,
            rubric=rubric,
        )
        # Pass 2: Order (B, A)
        task_2 = self._acompare_ab_single_pass(
            prompt=prompt,
            response_first=response_b,
            response_second=response_a,
            model_first_name=model_b_name,
            model_second_name=model_a_name,
            rubric=rubric,
        )

        res_1, res_2 = await asyncio.gather(task_1, task_2)

        # In pass 2, position A was model B and position B was model A
        # Translate pass 2 results into model A / B perspective
        pass2_winner_for_a: ComparisonOutcome
        if res_2.winner == ComparisonOutcome.WIN_A:  # Model B won in pass 2
            pass2_winner_for_a = ComparisonOutcome.WIN_B
        elif res_2.winner == ComparisonOutcome.WIN_B:  # Model A won in pass 2
            pass2_winner_for_a = ComparisonOutcome.WIN_A
        elif res_2.winner == ComparisonOutcome.BOTH_POOR:
            pass2_winner_for_a = ComparisonOutcome.BOTH_POOR
        else:
            pass2_winner_for_a = ComparisonOutcome.TIE

        # Aggregate verdicts
        if res_1.winner == pass2_winner_for_a:
            # Both passes agree! Strong consistency
            final_winner = res_1.winner
            confidence = (res_1.confidence + res_2.confidence) / 2.0
            reasoning = f"{res_1.reasoning} (Verified position-invariant across dual-pass evaluation)."
        else:
            # Position bias detected (e.g. Model in position 1 always wins)
            final_winner = ComparisonOutcome.TIE
            confidence = 0.5
            reasoning = (
                f"Position bias detected: Forward pass favored {res_1.winner.value}, "
                f"while reversed pass favored {pass2_winner_for_a.value}. Resolved to TIE."
            )

        avg_score_a = (res_1.score_a + res_2.score_b) / 2.0
        avg_score_b = (res_1.score_b + res_2.score_a) / 2.0

        return ABComparisonResult(
            prompt=prompt,
            response_a=response_a,
            response_b=response_b,
            model_a_name=model_a_name,
            model_b_name=model_b_name,
            winner=final_winner,
            confidence=confidence,
            score_a=avg_score_a,
            score_b=avg_score_b,
            reasoning=reasoning,
            dimension_winners=res_1.dimension_winners,
            position_swapped_checked=True,
            evaluator_model=res_1.evaluator_model,
        )

    def _compare_ab_heuristic(
        self,
        prompt: str,
        response_a: str,
        response_b: str,
        model_a_name: str,
        model_b_name: str,
        rubric: Optional[Rubric],
    ) -> ABComparisonResult:
        """Deterministic heuristic comparison when LLM judging is unavailable."""
        eval_a = self._evaluate_heuristic(prompt, response_a, None, rubric or DEFAULT_QUALITY_RUBRIC, None)
        eval_b = self._evaluate_heuristic(prompt, response_b, None, rubric or DEFAULT_QUALITY_RUBRIC, None)

        score_diff = eval_a.overall_score - eval_b.overall_score
        threshold = 0.04

        if abs(score_diff) < threshold:
            winner = ComparisonOutcome.TIE
            confidence = 0.5
            reason = "Responses evaluated to comparable heuristic quality."
        elif score_diff > 0:
            winner = ComparisonOutcome.WIN_A
            confidence = min(0.95, 0.6 + score_diff)
            reason = f"{model_a_name} scored higher on heuristic relevance and coherence."
        else:
            winner = ComparisonOutcome.WIN_B
            confidence = min(0.95, 0.6 + abs(score_diff))
            reason = f"{model_b_name} scored higher on heuristic relevance and coherence."

        dim_winners: Dict[str, str] = {}
        for dim_name in eval_a.dimension_scores:
            s_a = eval_a.dimension_scores[dim_name].score
            s_b = eval_b.dimension_scores.get(dim_name, DimensionScore(dim_name, 0, 0)).score
            if abs(s_a - s_b) < 0.05:
                dim_winners[dim_name] = "tie"
            elif s_a > s_b:
                dim_winners[dim_name] = "A"
            else:
                dim_winners[dim_name] = "B"

        return ABComparisonResult(
            prompt=prompt,
            response_a=response_a,
            response_b=response_b,
            model_a_name=model_a_name,
            model_b_name=model_b_name,
            winner=winner,
            confidence=confidence,
            score_a=eval_a.overall_score,
            score_b=eval_b.overall_score,
            reasoning=reason,
            dimension_winners=dim_winners,
            position_swapped_checked=False,
            evaluator_model="heuristic-engine",
        )

    def batch_compare_ab(
        self,
        comparisons: Sequence[Dict[str, Any]],
        model_a_name: str = "Model A",
        model_b_name: str = "Model B",
        mitigate_position_bias: bool = True,
        rubric: Optional[Rubric] = None,
        max_concurrency: int = 4,
    ) -> ABBatchSummary:
        """Synchronously run a batch of pairwise comparisons using threads."""
        target_rubric = rubric or DEFAULT_QUALITY_RUBRIC

        def _run_pair(item: Dict[str, Any]) -> ABComparisonResult:
            return self.compare_ab(
                prompt=item["prompt"],
                response_a=item["response_a"],
                response_b=item["response_b"],
                model_a_name=model_a_name,
                model_b_name=model_b_name,
                mitigate_position_bias=mitigate_position_bias,
                rubric=target_rubric,
            )

        with ThreadPoolExecutor(max_workers=max(1, max_concurrency)) as executor:
            results = list(executor.map(_run_pair, comparisons))

        total = len(results)
        wins_a = sum(1 for r in results if r.winner == ComparisonOutcome.WIN_A)
        wins_b = sum(1 for r in results if r.winner == ComparisonOutcome.WIN_B)
        ties = sum(1 for r in results if r.winner == ComparisonOutcome.TIE)
        both_poor = sum(1 for r in results if r.winner == ComparisonOutcome.BOTH_POOR)

        dim_stats: Dict[str, Dict[str, int]] = {}
        for r in results:
            for dim, outcome in r.dimension_winners.items():
                if dim not in dim_stats:
                    dim_stats[dim] = {"A": 0, "B": 0, "tie": 0}
                if outcome in dim_stats[dim]:
                    dim_stats[dim][outcome] += 1

        dim_win_rates: Dict[str, Dict[str, float]] = {}
        for dim, counts in dim_stats.items():
            dim_total = sum(counts.values()) or 1
            dim_win_rates[dim] = {
                "A": counts["A"] / dim_total,
                "B": counts["B"] / dim_total,
                "tie": counts["tie"] / dim_total,
            }

        return ABBatchSummary(
            total_comparisons=total,
            wins_a=wins_a,
            wins_b=wins_b,
            ties=ties,
            both_poor=both_poor,
            win_rate_a=wins_a / max(1, total),
            win_rate_b=wins_b / max(1, total),
            tie_rate=ties / max(1, total),
            model_a_name=model_a_name,
            model_b_name=model_b_name,
            dimension_win_rates=dim_win_rates,
            results=results,
        )

    async def abatch_compare_ab(
        self,
        comparisons: Sequence[Dict[str, Any]],
        model_a_name: str = "Model A",
        model_b_name: str = "Model B",
        mitigate_position_bias: bool = True,
        rubric: Optional[Rubric] = None,
        max_concurrency: int = 4,
    ) -> ABBatchSummary:
        """Asynchronously run a batch of pairwise comparisons with concurrency limiting."""
        semaphore = asyncio.Semaphore(max_concurrency)

        async def _run_pair(item: Dict[str, Any]) -> ABComparisonResult:
            async with semaphore:
                return await self.acompare_ab(
                    prompt=item["prompt"],
                    response_a=item["response_a"],
                    response_b=item["response_b"],
                    model_a_name=model_a_name,
                    model_b_name=model_b_name,
                    mitigate_position_bias=mitigate_position_bias,
                    rubric=rubric,
                )

        tasks = [_run_pair(item) for item in comparisons]
        results = await asyncio.gather(*tasks, return_exceptions=False)

        total = len(results)
        wins_a = sum(1 for r in results if r.winner == ComparisonOutcome.WIN_A)
        wins_b = sum(1 for r in results if r.winner == ComparisonOutcome.WIN_B)
        ties = sum(1 for r in results if r.winner == ComparisonOutcome.TIE)
        both_poor = sum(1 for r in results if r.winner == ComparisonOutcome.BOTH_POOR)

        # Dimension breakdown
        dim_stats: Dict[str, Dict[str, int]] = {}
        for r in results:
            for dim, outcome in r.dimension_winners.items():
                if dim not in dim_stats:
                    dim_stats[dim] = {"A": 0, "B": 0, "tie": 0}
                if outcome in dim_stats[dim]:
                    dim_stats[dim][outcome] += 1

        dim_win_rates: Dict[str, Dict[str, float]] = {}
        for dim, counts in dim_stats.items():
            dim_total = sum(counts.values()) or 1
            dim_win_rates[dim] = {
                "A": counts["A"] / dim_total,
                "B": counts["B"] / dim_total,
                "tie": counts["tie"] / dim_total,
            }

        return ABBatchSummary(
            total_comparisons=total,
            wins_a=wins_a,
            wins_b=wins_b,
            ties=ties,
            both_poor=both_poor,
            win_rate_a=wins_a / max(1, total),
            win_rate_b=wins_b / max(1, total),
            tie_rate=ties / max(1, total),
            model_a_name=model_a_name,
            model_b_name=model_b_name,
            dimension_win_rates=dim_win_rates,
            results=results,
        )

    # ------------------------------------------------------------------------
    # Helpers & Exporters
    # ------------------------------------------------------------------------

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """Robustly extract JSON dictionary from raw model text output."""
        cleaned = text.strip()
        # Remove markdown fences ```json ... ``` if present
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
        if fence_match:
            cleaned = fence_match.group(1).strip()

        # Find first '{' and matching last '}'
        start_idx = cleaned.find("{")
        end_idx = cleaned.rfind("}")
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            candidate = cleaned[start_idx : end_idx + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass

        try:
            return json.loads(cleaned)
        except Exception as e:
            logger.debug("Failed direct JSON decode: %s; falling back to regex extraction.", e)

        # Regex fallback for key values
        result: Dict[str, Any] = {}
        score_match = re.search(r'"overall_score"\s*:\s*([0-9.]+)', text)
        if score_match:
            result["overall_score"] = float(score_match.group(1))
        winner_match = re.search(r'"winner"\s*:\s*"([^"]+)"', text)
        if winner_match:
            result["winner"] = winner_match.group(1)
        feedback_match = re.search(r'"feedback"\s*:\s*"([^"]+)"', text)
        if feedback_match:
            result["feedback"] = feedback_match.group(1)
        reason_match = re.search(r'"reasoning"\s*:\s*"([^"]+)"', text)
        if reason_match:
            result["reasoning"] = reason_match.group(1)

        return result

    @staticmethod
    def export_evaluations_json(results: Sequence[EvaluationResult], filepath: Union[str, Path]) -> None:
        """Export a list of evaluation results to a JSON file."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = [r.to_dict() for r in results]
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        logger.info("Exported %d evaluation results to JSON: %s", len(results), p)

    @staticmethod
    def export_evaluations_csv(results: Sequence[EvaluationResult], filepath: Union[str, Path]) -> None:
        """Export evaluation results to a flat tabular CSV file."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not results:
            return

        # Extract all distinct dimensions across results
        dimension_names = sorted({
            dim_key for r in results for dim_key in r.dimension_scores.keys()
        })

        fieldnames = [
            "timestamp",
            "overall_score",
            "passed",
            "evaluator_model",
            "rubric_used",
            "latency_ms",
            "feedback",
            "prompt",
            "response",
            "reference",
        ] + [f"dim_{d}_score" for d in dimension_names]

        with open(p, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in results:
                row: Dict[str, Any] = {
                    "timestamp": r.timestamp,
                    "overall_score": r.overall_score,
                    "passed": r.passed,
                    "evaluator_model": r.evaluator_model,
                    "rubric_used": r.rubric_used,
                    "latency_ms": r.latency_ms,
                    "feedback": r.feedback,
                    "prompt": r.prompt,
                    "response": r.response,
                    "reference": r.reference or "",
                }
                for d in dimension_names:
                    dim = r.dimension_scores.get(d)
                    row[f"dim_{d}_score"] = dim.score if dim else ""
                writer.writerow(row)

        logger.info("Exported %d evaluation results to CSV: %s", len(results), p)

    @staticmethod
    def export_ab_comparisons_csv(results: Sequence[ABComparisonResult], filepath: Union[str, Path]) -> None:
        """Export pairwise A/B comparison results to a flat tabular CSV file."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not results:
            return

        fieldnames = [
            "timestamp",
            "winner",
            "confidence",
            "score_a",
            "score_b",
            "model_a_name",
            "model_b_name",
            "position_swapped_checked",
            "latency_ms",
            "reasoning",
            "prompt",
            "response_a",
            "response_b",
        ]

        with open(p, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in results:
                writer.writerow({
                    "timestamp": r.timestamp,
                    "winner": r.winner.value if isinstance(r.winner, ComparisonOutcome) else str(r.winner),
                    "confidence": r.confidence,
                    "score_a": r.score_a,
                    "score_b": r.score_b,
                    "model_a_name": r.model_a_name,
                    "model_b_name": r.model_b_name,
                    "position_swapped_checked": r.position_swapped_checked,
                    "latency_ms": r.latency_ms,
                    "reasoning": r.reasoning,
                    "prompt": r.prompt,
                    "response_a": r.response_a,
                    "response_b": r.response_b,
                })

        logger.info("Exported %d A/B comparisons to CSV: %s", len(results), p)


__all__ = [
    "EvaluationDimension",
    "ComparisonOutcome",
    "RubricCriterion",
    "Rubric",
    "DimensionScore",
    "EvaluationResult",
    "ABComparisonResult",
    "BatchEvaluationSummary",
    "ABBatchSummary",
    "DEFAULT_QUALITY_RUBRIC",
    "CREATIVE_WRITING_RUBRIC",
    "CODE_GENERATION_RUBRIC",
    "LLMJudgeEvaluator",
    "compute_relevance_heuristic",
    "compute_coherence_heuristic",
    "compute_conciseness_heuristic",
    "compute_token_overlap",
]
