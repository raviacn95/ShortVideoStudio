"""
Benchmark Suite, Multi-Provider Comparison & Performance Runner.

Provides end-to-end benchmarking for LLMs and AI providers:
- Latency profiling (wall-clock, Time to First Token, statistical percentiles).
- Token usage tracking and comprehensive multi-model cost estimation.
- Multi-provider side-by-side comparative benchmarking.
- Concurrency management, warm-up runs, and multi-iteration execution.
- Rich results reporting and export to JSON, flat CSV, and Markdown.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
import logging
import math
from pathlib import Path
import re
import statistics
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

logger = get_logger("ai_platform.ai_testing.benchmarks.runner")

# Optional import of unified LLMRouter from ai_platform
try:
    from ai_platform.llm.router import LLMResponse, LLMRouter
    ROUTER_AVAILABLE = True
except ImportError:
    LLMRouter = None  # type: ignore
    LLMResponse = None  # type: ignore
    ROUTER_AVAILABLE = False


# ============================================================================
# Pricing Engine & Catalog
# ============================================================================

@dataclass
class ModelPricing:
    """Pricing rates in USD per 1 Million tokens."""

    input_cost_per_million: float
    output_cost_per_million: float
    cached_input_cost_per_million: Optional[float] = None

    def calculate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """Calculate total request cost in USD."""
        in_cost = (prompt_tokens / 1_000_000.0) * self.input_cost_per_million
        out_cost = (completion_tokens / 1_000_000.0) * self.output_cost_per_million
        return in_cost + out_cost


# Comprehensive Pricing Catalog (Prices in USD per 1,000,000 tokens)
MODEL_PRICING_CATALOG: Dict[str, ModelPricing] = {
    # OpenAI Models
    "gpt-4o": ModelPricing(2.50, 10.00, cached_input_cost_per_million=1.25),
    "gpt-4o-mini": ModelPricing(0.15, 0.60, cached_input_cost_per_million=0.075),
    "o1": ModelPricing(15.00, 60.00),
    "o1-mini": ModelPricing(3.00, 12.00),
    "o3-mini": ModelPricing(1.10, 4.40),
    "gpt-4-turbo": ModelPricing(10.00, 30.00),
    "gpt-3.5-turbo": ModelPricing(0.50, 1.50),

    # Anthropic Models
    "claude-3-7-sonnet": ModelPricing(3.00, 15.00),
    "claude-3-7-sonnet-latest": ModelPricing(3.00, 15.00),
    "claude-3-5-sonnet": ModelPricing(3.00, 15.00),
    "claude-3-5-sonnet-latest": ModelPricing(3.00, 15.00),
    "claude-3-5-haiku": ModelPricing(0.80, 4.00),
    "claude-3-5-haiku-latest": ModelPricing(0.80, 4.00),
    "claude-3-opus": ModelPricing(15.00, 75.00),
    "claude-3-haiku": ModelPricing(0.25, 1.25),

    # Google Gemini Models
    "gemini-2.5-flash": ModelPricing(0.15, 0.60),
    "gemini-2.5-pro": ModelPricing(1.25, 5.00),
    "gemini-2.0-flash": ModelPricing(0.10, 0.40),
    "gemini-1.5-pro": ModelPricing(1.25, 5.00),
    "gemini-1.5-flash": ModelPricing(0.075, 0.30),
    "gemini-1.5-flash-8b": ModelPricing(0.0375, 0.15),

    # Groq Models
    "llama-3.3-70b-versatile": ModelPricing(0.59, 0.79),
    "llama-3.1-8b-instant": ModelPricing(0.05, 0.08),
    "deepseek-r1-distill-llama-70b": ModelPricing(0.59, 0.79),
    "mixtral-8x7b-32768": ModelPricing(0.24, 0.24),

    # Local / Free
    "ollama": ModelPricing(0.0, 0.0),
    "mock": ModelPricing(0.0, 0.0),
}


def get_model_pricing(model_name: str) -> ModelPricing:
    """Resolve pricing for a given model string (exact match or fuzzy prefix match)."""
    norm = model_name.lower().strip()
    # Strip provider prefix like 'openai/gpt-4o' or 'gemini/'
    if "/" in norm:
        norm = norm.split("/")[-1]

    # Exact match
    if norm in MODEL_PRICING_CATALOG:
        return MODEL_PRICING_CATALOG[norm]

    # Partial prefix match
    for k, v in MODEL_PRICING_CATALOG.items():
        if k in norm or norm in k:
            return v

    # Default fallback: $1.00 input / $3.00 output per million
    return ModelPricing(1.00, 3.00)


def estimate_request_cost(model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Calculate cost for token counts using the pricing catalog."""
    pricing = get_model_pricing(model_name)
    return pricing.calculate_cost(prompt_tokens, completion_tokens)


# ============================================================================
# Benchmark Test Case & Target Data Models
# ============================================================================

@dataclass
class BenchmarkCase:
    """Individual test prompt or scenario within a benchmark suite."""

    id: str
    name: str
    prompt: str
    system_prompt: Optional[str] = None
    expected_output: Optional[str] = None
    category: str = "general"
    tags: List[str] = field(default_factory=list)
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "prompt": self.prompt,
            "system_prompt": self.system_prompt,
            "expected_output": self.expected_output,
            "category": self.category,
            "tags": self.tags,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BenchmarkCase":
        return cls(
            id=str(data["id"]),
            name=data.get("name", f"Case {data['id']}"),
            prompt=data["prompt"],
            system_prompt=data.get("system_prompt"),
            expected_output=data.get("expected_output"),
            category=data.get("category", "general"),
            tags=list(data.get("tags", [])),
            max_tokens=data.get("max_tokens"),
            temperature=data.get("temperature"),
            metadata=data.get("metadata", {}),
        )


@dataclass
class BenchmarkTarget:
    """Model or provider configuration to benchmark."""

    provider: str
    model: str
    label: Optional[str] = None
    pricing_override: Optional[ModelPricing] = None
    extra_params: Dict[str, Any] = field(default_factory=dict)

    @property
    def display_name(self) -> str:
        return self.label or f"{self.provider}/{self.model}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "label": self.display_name,
            "extra_params": self.extra_params,
        }


@dataclass
class BenchmarkSuite:
    """A collection of test cases with suite metadata."""

    suite_id: str
    name: str
    description: str = ""
    cases: List[BenchmarkCase] = field(default_factory=list)

    def add_case(self, case: BenchmarkCase) -> "BenchmarkSuite":
        self.cases.append(case)
        return self

    def to_dict(self) -> Dict[str, Any]:
        return {
            "suite_id": self.suite_id,
            "name": self.name,
            "description": self.description,
            "cases": [c.to_dict() for c in self.cases],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BenchmarkSuite":
        return cls(
            suite_id=data.get("suite_id", "suite-default"),
            name=data.get("name", "Default Suite"),
            description=data.get("description", ""),
            cases=[BenchmarkCase.from_dict(c) for c in data.get("cases", [])],
        )

    @classmethod
    def from_json(cls, filepath: Union[str, Path]) -> "BenchmarkSuite":
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

    def to_json(self, filepath: Union[str, Path]) -> None:
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def create_synthetic_suite(cls, suite_id: str = "core-standard-suite") -> "BenchmarkSuite":
        """Generate a standard cross-domain benchmark suite."""
        cases = [
            BenchmarkCase(
                id="qa_factual",
                name="Factual QA",
                prompt="What is the speed of light in meters per second?",
                expected_output="299,792,458 meters per second",
                category="knowledge",
            ),
            BenchmarkCase(
                id="code_algo",
                name="Fibonacci Algorithm",
                prompt="Write a Python function to compute the nth Fibonacci number in O(n) time.",
                category="coding",
            ),
            BenchmarkCase(
                id="reasoning_math",
                name="Multi-Step Word Problem",
                prompt="A store offers a 20% discount on a $150 jacket, followed by an additional 10% coupon. What is the final price?",
                expected_output="$108",
                category="reasoning",
            ),
            BenchmarkCase(
                id="summarization",
                name="Executive Summarization",
                prompt="Summarize the key advantages of containerization with Docker in 3 concise bullet points.",
                category="summarization",
            ),
            BenchmarkCase(
                id="instruction_following",
                name="Strict JSON Formatting",
                prompt="Provide three major cloud providers in a valid JSON list under the key 'providers'. Output only JSON.",
                category="instruction_following",
            ),
        ]
        return cls(
            suite_id=suite_id,
            name="Core LLM Performance Benchmark Suite",
            description="Evaluates factual retrieval, coding, multi-step reasoning, summarization, and instruction following.",
            cases=cases,
        )


# ============================================================================
# Benchmark Results & Aggregate Metrics
# ============================================================================

@dataclass
class SingleRunResult:
    """Result of an individual test case run against a specific target."""

    case_id: str
    case_name: str
    target_label: str
    provider: str
    model: str
    iteration: int
    success: bool
    latency_ms: float
    ttft_ms: Optional[float] = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    tokens_per_second: float = 0.0
    cost_usd: float = 0.0
    output_text: str = ""
    error_message: Optional[str] = None
    exact_match: Optional[bool] = None
    similarity_score: Optional[float] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "case_name": self.case_name,
            "target_label": self.target_label,
            "provider": self.provider,
            "model": self.model,
            "iteration": self.iteration,
            "success": self.success,
            "latency_ms": round(self.latency_ms, 2),
            "ttft_ms": round(self.ttft_ms, 2) if self.ttft_ms is not None else None,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "tokens_per_second": round(self.tokens_per_second, 2),
            "cost_usd": round(self.cost_usd, 6),
            "output_text": self.output_text,
            "error_message": self.error_message,
            "exact_match": self.exact_match,
            "similarity_score": round(self.similarity_score, 4) if self.similarity_score is not None else None,
            "timestamp": self.timestamp,
        }


@dataclass
class TargetAggregateMetrics:
    """Aggregated statistical performance metrics for a specific target model/provider."""

    target_label: str
    provider: str
    model: str
    total_runs: int
    successful_runs: int
    failed_runs: int
    success_rate: float
    latency_mean_ms: float
    latency_median_ms: float
    latency_p90_ms: float
    latency_p95_ms: float
    latency_p99_ms: float
    latency_min_ms: float
    latency_max_ms: float
    latency_std_ms: float
    ttft_mean_ms: Optional[float]
    throughput_mean_tps: float
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_cost_usd: float
    cost_per_1k_runs: float
    average_similarity: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_label": self.target_label,
            "provider": self.provider,
            "model": self.model,
            "total_runs": self.total_runs,
            "successful_runs": self.successful_runs,
            "failed_runs": self.failed_runs,
            "success_rate": round(self.success_rate, 4),
            "latency_mean_ms": round(self.latency_mean_ms, 2),
            "latency_median_ms": round(self.latency_median_ms, 2),
            "latency_p90_ms": round(self.latency_p90_ms, 2),
            "latency_p95_ms": round(self.latency_p95_ms, 2),
            "latency_p99_ms": round(self.latency_p99_ms, 2),
            "latency_min_ms": round(self.latency_min_ms, 2),
            "latency_max_ms": round(self.latency_max_ms, 2),
            "latency_std_ms": round(self.latency_std_ms, 2),
            "ttft_mean_ms": round(self.ttft_mean_ms, 2) if self.ttft_mean_ms is not None else None,
            "throughput_mean_tps": round(self.throughput_mean_tps, 2),
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_tokens,
            "total_cost_usd": round(self.total_cost_usd, 6),
            "cost_per_1k_runs": round(self.cost_per_1k_runs, 4),
            "average_similarity": round(self.average_similarity, 4) if self.average_similarity is not None else None,
        }


@dataclass
class SuiteRunResult:
    """Complete benchmark execution report across all targets and test cases."""

    suite_id: str
    suite_name: str
    start_time: str
    end_time: str
    duration_seconds: float
    target_metrics: Dict[str, TargetAggregateMetrics]
    raw_results: List[SingleRunResult] = field(default_factory=list)
    fastest_target: Optional[str] = None
    cheapest_target: Optional[str] = None
    highest_throughput_target: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "suite_id": self.suite_id,
            "suite_name": self.suite_name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_seconds": round(self.duration_seconds, 2),
            "fastest_target": self.fastest_target,
            "cheapest_target": self.cheapest_target,
            "highest_throughput_target": self.highest_throughput_target,
            "target_metrics": {k: v.to_dict() for k, v in self.target_metrics.items()},
            "raw_results": [r.to_dict() for r in self.raw_results],
        }

    def to_json(self, filepath: Union[str, Path]) -> None:
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
        logger.info("Saved benchmark suite run result to %s", p)

    def to_csv(self, filepath: Union[str, Path]) -> None:
        """Export raw run records to flat CSV."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not self.raw_results:
            return

        fieldnames = list(self.raw_results[0].to_dict().keys())
        with open(p, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in self.raw_results:
                writer.writerow(r.to_dict())
        logger.info("Saved raw benchmark runs CSV to %s", p)

    def to_summary_csv(self, filepath: Union[str, Path]) -> None:
        """Export aggregate metrics per target to CSV."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not self.target_metrics:
            return

        sample = next(iter(self.target_metrics.values()))
        fieldnames = list(sample.to_dict().keys())
        with open(p, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for tm in self.target_metrics.values():
                writer.writerow(tm.to_dict())
        logger.info("Saved aggregate benchmark summary CSV to %s", p)

    def to_markdown_table(self) -> str:
        """Generate comparative Markdown table for reports."""
        lines = [
            f"# Multi-Provider Benchmark Comparison: {self.suite_name}",
            "",
            f"- **Suite ID**: `{self.suite_id}`",
            f"- **Execution Time**: {self.duration_seconds:.2f}s",
            f"- **Fastest Target**: {self.fastest_target or 'N/A'}",
            f"- **Highest Throughput**: {self.highest_throughput_target or 'N/A'}",
            f"- **Most Cost Effective**: {self.cheapest_target or 'N/A'}",
            "",
            "## Aggregate Target Comparison",
            "| Target Model | Success Rate | Median Latency | P95 Latency | Throughput (tps) | Total Cost | Cost / 1k Runs |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for name, m in self.target_metrics.items():
            lines.append(
                f"| **{name}** | {m.success_rate * 100:.1f}% | {m.latency_median_ms:.1f} ms | "
                f"{m.latency_p95_ms:.1f} ms | {m.throughput_mean_tps:.1f} tps | "
                f"${m.total_cost_usd:.6f} | ${m.cost_per_1k_runs:.4f} |"
            )
        return "\n".join(lines)

    def print_summary(self) -> None:
        """Print concise console summary."""
        print(self.to_markdown_table())


# ============================================================================
# Benchmark Runner Engine
# ============================================================================

class BenchmarkRunner:
    """
    High-performance benchmark suite execution engine.

    Features:
    - Multi-provider and multi-model comparison.
    - Concurrency throttling with threads and async tasks.
    - Warm-up execution to prime models/connections.
    - Multiple repeat iterations per test case.
    - Automatic latency, TTFT, throughput, token usage, and cost estimation.
    - Built-in mock provider for offline integration testing.
    - Comprehensive CSV, JSON, and Markdown exporters.
    """

    def __init__(
        self,
        router: Optional[Any] = None,
        concurrency: int = 4,
        iterations: int = 1,
        warmup_runs: int = 0,
        timeout_seconds: float = 60.0,
        enable_mock: bool = False,
    ):
        """
        Initialize BenchmarkRunner.

        Args:
            router: LLMRouter instance (optional, defaults to global router).
            concurrency: Maximum concurrent requests across targets.
            iterations: Number of repeat iterations per test case.
            warmup_runs: Number of discardable warmup runs before measuring.
            timeout_seconds: Max seconds to wait for a completion.
            enable_mock: If True, uses mock completion generator instead of actual network calls.
        """
        self.router = router or (LLMRouter() if ROUTER_AVAILABLE else None)
        self.concurrency = max(1, concurrency)
        self.iterations = max(1, iterations)
        self.warmup_runs = max(0, warmup_runs)
        self.timeout_seconds = timeout_seconds
        self.enable_mock = enable_mock or (self.router is None)

    # ------------------------------------------------------------------------
    # Synchronous Execution API
    # ------------------------------------------------------------------------

    def run_suite(
        self,
        suite: BenchmarkSuite,
        targets: Sequence[BenchmarkTarget],
    ) -> SuiteRunResult:
        """
        Synchronously execute benchmark suite across all target models using thread pool concurrency.
        """
        start_wall = time.perf_counter()
        start_iso = datetime.now(timezone.utc).isoformat()
        logger.info(
            "Starting benchmark suite '%s' (%d cases) across %d targets with %d iterations.",
            suite.name,
            len(suite.cases),
            len(targets),
            self.iterations,
        )

        # 1. Warm-up Phase
        if self.warmup_runs > 0 and suite.cases:
            warmup_case = suite.cases[0]
            logger.info("Executing %d warm-up runs...", self.warmup_runs)
            for _ in range(self.warmup_runs):
                for target in targets:
                    self._execute_single_run_sync(warmup_case, target, iteration=0)

        # 2. Main Execution Work Items
        work_items: List[Tuple[BenchmarkCase, BenchmarkTarget, int]] = []
        for iteration in range(1, self.iterations + 1):
            for target in targets:
                for case in suite.cases:
                    work_items.append((case, target, iteration))

        raw_results: List[SingleRunResult] = []
        with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
            future_to_item = {
                executor.submit(self._execute_single_run_sync, c, t, iter_num): (c, t, iter_num)
                for c, t, iter_num in work_items
            }
            for future in as_completed(future_to_item):
                try:
                    res = future.result()
                    raw_results.append(res)
                except Exception as exc:
                    c, t, iter_num = future_to_item[future]
                    logger.error("Error executing case %s on target %s: %s", c.id, t.display_name, exc)
                    raw_results.append(
                        SingleRunResult(
                            case_id=c.id,
                            case_name=c.name,
                            target_label=t.display_name,
                            provider=t.provider,
                            model=t.model,
                            iteration=iter_num,
                            success=False,
                            latency_ms=0.0,
                            error_message=str(exc),
                        )
                    )

        end_wall = time.perf_counter()
        end_iso = datetime.now(timezone.utc).isoformat()
        duration = end_wall - start_wall

        # 3. Aggregate Statistical Metrics
        target_metrics = self._aggregate_metrics(targets, raw_results)

        # Determine winners
        fastest_target = None
        cheapest_target = None
        highest_tps_target = None

        valid_targets = [tm for tm in target_metrics.values() if tm.successful_runs > 0]
        if valid_targets:
            fastest_target = min(valid_targets, key=lambda x: x.latency_median_ms).target_label
            cheapest_target = min(valid_targets, key=lambda x: x.cost_per_1k_runs).target_label
            highest_tps_target = max(valid_targets, key=lambda x: x.throughput_mean_tps).target_label

        return SuiteRunResult(
            suite_id=suite.suite_id,
            suite_name=suite.name,
            start_time=start_iso,
            end_time=end_iso,
            duration_seconds=duration,
            target_metrics=target_metrics,
            raw_results=raw_results,
            fastest_target=fastest_target,
            cheapest_target=cheapest_target,
            highest_throughput_target=highest_tps_target,
        )

    # ------------------------------------------------------------------------
    # Asynchronous Execution API
    # ------------------------------------------------------------------------

    async def arun_suite(
        self,
        suite: BenchmarkSuite,
        targets: Sequence[BenchmarkTarget],
    ) -> SuiteRunResult:
        """
        Asynchronously execute benchmark suite across all target models with concurrency semaphore.
        """
        start_wall = time.perf_counter()
        start_iso = datetime.now(timezone.utc).isoformat()

        semaphore = asyncio.Semaphore(self.concurrency)

        async def _run_task(c: BenchmarkCase, t: BenchmarkTarget, i: int) -> SingleRunResult:
            async with semaphore:
                return await self._execute_single_run_async(c, t, i)

        # Warm-up phase
        if self.warmup_runs > 0 and suite.cases:
            warmup_case = suite.cases[0]
            for _ in range(self.warmup_runs):
                for target in targets:
                    await self._execute_single_run_async(warmup_case, target, iteration=0)

        tasks = []
        for iteration in range(1, self.iterations + 1):
            for target in targets:
                for case in suite.cases:
                    tasks.append(_run_task(case, target, iteration))

        raw_results = await asyncio.gather(*tasks, return_exceptions=False)

        end_wall = time.perf_counter()
        end_iso = datetime.now(timezone.utc).isoformat()
        duration = end_wall - start_wall

        target_metrics = self._aggregate_metrics(targets, list(raw_results))

        fastest_target = None
        cheapest_target = None
        highest_tps_target = None

        valid_targets = [tm for tm in target_metrics.values() if tm.successful_runs > 0]
        if valid_targets:
            fastest_target = min(valid_targets, key=lambda x: x.latency_median_ms).target_label
            cheapest_target = min(valid_targets, key=lambda x: x.cost_per_1k_runs).target_label
            highest_tps_target = max(valid_targets, key=lambda x: x.throughput_mean_tps).target_label

        return SuiteRunResult(
            suite_id=suite.suite_id,
            suite_name=suite.name,
            start_time=start_iso,
            end_time=end_iso,
            duration_seconds=duration,
            target_metrics=target_metrics,
            raw_results=list(raw_results),
            fastest_target=fastest_target,
            cheapest_target=cheapest_target,
            highest_throughput_target=highest_tps_target,
        )

    # ------------------------------------------------------------------------
    # Single Run Dispatchers (Sync & Async)
    # ------------------------------------------------------------------------

    def _execute_single_run_sync(
        self,
        case: BenchmarkCase,
        target: BenchmarkTarget,
        iteration: int,
    ) -> SingleRunResult:
        """Execute a single test case synchronously."""
        if self.enable_mock or target.provider == "mock" or not self.router:
            return self._mock_execution(case, target, iteration)

        start = time.perf_counter()
        try:
            kwargs: Dict[str, Any] = dict(target.extra_params)
            if case.max_tokens is not None:
                kwargs["max_tokens"] = case.max_tokens
            if case.temperature is not None:
                kwargs["temperature"] = case.temperature

            resp = self.router.complete(
                prompt=case.prompt,
                model=target.model,
                provider=target.provider,
                system_instruction=case.system_prompt,
                **kwargs,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            output_text = resp.text

            prompt_tokens, completion_tokens, total_tokens = self._extract_token_usage(resp, case.prompt, output_text)
            tps = (completion_tokens / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

            pricing = target.pricing_override or get_model_pricing(target.model)
            cost = pricing.calculate_cost(prompt_tokens, completion_tokens)

            # Accuracy / similarity evaluation against expected output
            exact_match, similarity = self._evaluate_accuracy(output_text, case.expected_output)

            return SingleRunResult(
                case_id=case.id,
                case_name=case.name,
                target_label=target.display_name,
                provider=target.provider,
                model=target.model,
                iteration=iteration,
                success=True,
                latency_ms=elapsed_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                tokens_per_second=tps,
                cost_usd=cost,
                output_text=output_text,
                exact_match=exact_match,
                similarity_score=similarity,
            )
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return SingleRunResult(
                case_id=case.id,
                case_name=case.name,
                target_label=target.display_name,
                provider=target.provider,
                model=target.model,
                iteration=iteration,
                success=False,
                latency_ms=elapsed_ms,
                error_message=str(exc),
            )

    async def _execute_single_run_async(
        self,
        case: BenchmarkCase,
        target: BenchmarkTarget,
        iteration: int,
    ) -> SingleRunResult:
        """Execute a single test case asynchronously."""
        if self.enable_mock or target.provider == "mock" or not self.router:
            return self._mock_execution(case, target, iteration)

        start = time.perf_counter()
        try:
            kwargs: Dict[str, Any] = dict(target.extra_params)
            if case.max_tokens is not None:
                kwargs["max_tokens"] = case.max_tokens
            if case.temperature is not None:
                kwargs["temperature"] = case.temperature

            resp = await self.router.acomplete(
                prompt=case.prompt,
                model=target.model,
                provider=target.provider,
                system_instruction=case.system_prompt,
                **kwargs,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            output_text = resp.text

            prompt_tokens, completion_tokens, total_tokens = self._extract_token_usage(resp, case.prompt, output_text)
            tps = (completion_tokens / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

            pricing = target.pricing_override or get_model_pricing(target.model)
            cost = pricing.calculate_cost(prompt_tokens, completion_tokens)

            exact_match, similarity = self._evaluate_accuracy(output_text, case.expected_output)

            return SingleRunResult(
                case_id=case.id,
                case_name=case.name,
                target_label=target.display_name,
                provider=target.provider,
                model=target.model,
                iteration=iteration,
                success=True,
                latency_ms=elapsed_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                tokens_per_second=tps,
                cost_usd=cost,
                output_text=output_text,
                exact_match=exact_match,
                similarity_score=similarity,
            )
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            return SingleRunResult(
                case_id=case.id,
                case_name=case.name,
                target_label=target.display_name,
                provider=target.provider,
                model=target.model,
                iteration=iteration,
                success=False,
                latency_ms=elapsed_ms,
                error_message=str(exc),
            )

    # ------------------------------------------------------------------------
    # Mock Provider Execution
    # ------------------------------------------------------------------------

    def _mock_execution(
        self,
        case: BenchmarkCase,
        target: BenchmarkTarget,
        iteration: int,
    ) -> SingleRunResult:
        """Deterministic simulated execution for testing without API keys."""
        # Simulated latency based on target name
        base_ms = 120.0 if "flash" in target.model or "mini" in target.model else 350.0
        # Add small deterministic jitter
        jitter = ((hash(f"{case.id}_{target.model}_{iteration}") % 50))
        latency_ms = base_ms + jitter

        output_text = case.expected_output or f"Synthesized response for '{case.name}' by {target.display_name}."
        p_tokens = max(10, len(case.prompt.split()) * 4 // 3)
        c_tokens = max(15, len(output_text.split()) * 4 // 3)
        t_tokens = p_tokens + c_tokens

        tps = c_tokens / (latency_ms / 1000.0)
        pricing = target.pricing_override or get_model_pricing(target.model)
        cost = pricing.calculate_cost(p_tokens, c_tokens)

        exact_match, sim = self._evaluate_accuracy(output_text, case.expected_output)

        return SingleRunResult(
            case_id=case.id,
            case_name=case.name,
            target_label=target.display_name,
            provider=target.provider,
            model=target.model,
            iteration=iteration,
            success=True,
            latency_ms=latency_ms,
            ttft_ms=latency_ms * 0.35,
            prompt_tokens=p_tokens,
            completion_tokens=c_tokens,
            total_tokens=t_tokens,
            tokens_per_second=tps,
            cost_usd=cost,
            output_text=output_text,
            exact_match=exact_match,
            similarity_score=sim,
        )

    # ------------------------------------------------------------------------
    # Aggregation & Analysis
    # ------------------------------------------------------------------------

    def _aggregate_metrics(
        self,
        targets: Sequence[BenchmarkTarget],
        results: Sequence[SingleRunResult],
    ) -> Dict[str, TargetAggregateMetrics]:
        """Compute statistical aggregations per target."""
        metrics: Dict[str, TargetAggregateMetrics] = {}

        for target in targets:
            label = target.display_name
            target_runs = [r for r in results if r.target_label == label]
            total_runs = len(target_runs)
            successful_runs = [r for r in target_runs if r.success]
            failed_count = total_runs - len(successful_runs)

            if not successful_runs:
                metrics[label] = TargetAggregateMetrics(
                    target_label=label,
                    provider=target.provider,
                    model=target.model,
                    total_runs=total_runs,
                    successful_runs=0,
                    failed_runs=failed_count,
                    success_rate=0.0,
                    latency_mean_ms=0.0,
                    latency_median_ms=0.0,
                    latency_p90_ms=0.0,
                    latency_p95_ms=0.0,
                    latency_p99_ms=0.0,
                    latency_min_ms=0.0,
                    latency_max_ms=0.0,
                    latency_std_ms=0.0,
                    ttft_mean_ms=None,
                    throughput_mean_tps=0.0,
                    total_prompt_tokens=0,
                    total_completion_tokens=0,
                    total_tokens=0,
                    total_cost_usd=0.0,
                    cost_per_1k_runs=0.0,
                    average_similarity=None,
                )
                continue

            latencies = sorted(r.latency_ms for r in successful_runs)
            ttfts = [r.ttft_ms for r in successful_runs if r.ttft_ms is not None]

            mean_lat = statistics.mean(latencies)
            median_lat = statistics.median(latencies)
            min_lat = latencies[0]
            max_lat = latencies[-1]
            std_lat = statistics.stdev(latencies) if len(latencies) > 1 else 0.0

            p90 = self._percentile(latencies, 0.90)
            p95 = self._percentile(latencies, 0.95)
            p99 = self._percentile(latencies, 0.99)

            mean_tps = statistics.mean(r.tokens_per_second for r in successful_runs)
            tot_p_tokens = sum(r.prompt_tokens for r in successful_runs)
            tot_c_tokens = sum(r.completion_tokens for r in successful_runs)
            tot_tokens = sum(r.total_tokens for r in successful_runs)
            tot_cost = sum(r.cost_usd for r in successful_runs)

            cost_per_1k = (tot_cost / len(successful_runs)) * 1000.0

            sim_scores = [r.similarity_score for r in successful_runs if r.similarity_score is not None]
            avg_sim = statistics.mean(sim_scores) if sim_scores else None

            metrics[label] = TargetAggregateMetrics(
                target_label=label,
                provider=target.provider,
                model=target.model,
                total_runs=total_runs,
                successful_runs=len(successful_runs),
                failed_runs=failed_count,
                success_rate=len(successful_runs) / max(1, total_runs),
                latency_mean_ms=mean_lat,
                latency_median_ms=median_lat,
                latency_p90_ms=p90,
                latency_p95_ms=p95,
                latency_p99_ms=p99,
                latency_min_ms=min_lat,
                latency_max_ms=max_lat,
                latency_std_ms=std_lat,
                ttft_mean_ms=statistics.mean(ttfts) if ttfts else None,
                throughput_mean_tps=mean_tps,
                total_prompt_tokens=tot_p_tokens,
                total_completion_tokens=tot_c_tokens,
                total_tokens=tot_tokens,
                total_cost_usd=tot_cost,
                cost_per_1k_runs=cost_per_1k,
                average_similarity=avg_sim,
            )

        return metrics

    def _percentile(self, sorted_values: List[float], p: float) -> float:
        """Compute the p-th percentile from an already sorted list."""
        if not sorted_values:
            return 0.0
        k = (len(sorted_values) - 1) * p
        f = math.floor(k)
        c = math.ceil(k)
        if f == c:
            return sorted_values[int(k)]
        d0 = sorted_values[int(f)] * (c - k)
        d1 = sorted_values[int(c)] * (k - f)
        return d0 + d1

    def _extract_token_usage(self, resp: Any, prompt: str, output: str) -> Tuple[int, int, int]:
        """Extract or approximate token usage from LLM response."""
        usage = getattr(resp, "usage", {}) or {}
        p_tokens = usage.get("prompt_tokens") or usage.get("input_tokens")
        c_tokens = usage.get("completion_tokens") or usage.get("output_tokens")

        if p_tokens is None:
            p_tokens = max(1, len(prompt.split()) * 4 // 3)
        if c_tokens is None:
            c_tokens = max(1, len(output.split()) * 4 // 3)

        total = usage.get("total_tokens", p_tokens + c_tokens)
        return int(p_tokens), int(c_tokens), int(total)

    def _evaluate_accuracy(
        self,
        output: str,
        expected: Optional[str],
    ) -> Tuple[Optional[bool], Optional[float]]:
        """Compute exact match and token overlap similarity against expected output."""
        if not expected:
            return None, None

        out_clean = output.strip().lower()
        exp_clean = expected.strip().lower()

        exact_match = (out_clean == exp_clean) or (exp_clean in out_clean)

        out_words = set(re.findall(r"\b\w+\b", out_clean))
        exp_words = set(re.findall(r"\b\w+\b", exp_clean))
        if not exp_words:
            similarity = 1.0 if not out_words else 0.0
        else:
            intersection = out_words.intersection(exp_words)
            similarity = len(intersection) / len(exp_words)

        return exact_match, similarity


__all__ = [
    "ModelPricing",
    "MODEL_PRICING_CATALOG",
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
