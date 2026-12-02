"""AI Testing and Quality Assurance subsystem.

Provides evaluation, hallucination detection, and benchmark suites for LLMs and AI providers:
- Evaluators: Multi-dimensional quality scoring, rubrics, and A/B pairwise arena comparison.
- Hallucination: Atomic claim extraction, source grounding, and context fact-checking.
- Benchmarks: Latency, token usage, throughput, cost estimation, and multi-provider comparison.
"""

from ai_platform.ai_testing.evaluators.llm_eval import (
    ABBatchSummary,
    ABComparisonResult,
    BatchEvaluationSummary,
    CODE_GENERATION_RUBRIC,
    CREATIVE_WRITING_RUBRIC,
    ComparisonOutcome,
    DEFAULT_QUALITY_RUBRIC,
    DimensionScore,
    EvaluationDimension,
    EvaluationResult,
    LLMJudgeEvaluator,
    Rubric,
    RubricCriterion,
)
from ai_platform.ai_testing.hallucination.detector import (
    ClaimType,
    ClaimVerificationResult,
    ExtractedClaim,
    HallucinationDetector,
    HallucinationReport,
    HallucinationSeverity,
    OverallVerdict,
    VerificationStatus,
)
from ai_platform.ai_testing.benchmarks.runner import (
    BenchmarkCase,
    BenchmarkRunner,
    BenchmarkSuite,
    BenchmarkTarget,
    ModelPricing,
    SingleRunResult,
    SuiteRunResult,
    TargetAggregateMetrics,
    estimate_request_cost,
    get_model_pricing,
)

__all__ = [
    # Evaluators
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
    # Hallucination
    "ClaimType",
    "VerificationStatus",
    "HallucinationSeverity",
    "OverallVerdict",
    "ExtractedClaim",
    "ClaimVerificationResult",
    "HallucinationReport",
    "HallucinationDetector",
    # Benchmarks
    "ModelPricing",
    "get_model_pricing",
    "estimate_request_cost",
    "BenchmarkCase",
    "BenchmarkTarget",
    "BenchmarkSuite",
    "SingleRunResult",
    "TargetAggregateMetrics",
    "SuiteRunResult",
    "BenchmarkRunner",
]
