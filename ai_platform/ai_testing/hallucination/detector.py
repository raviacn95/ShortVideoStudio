"""
Hallucination Detection, Source Grounding & Fact-Checking Framework.

Provides atomic claim extraction, source grounding, context-based fact verification,
contradiction detection, confidence scoring, and structured hallucination reports.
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
    Set,
    Tuple,
    Union,
)

from ai_platform.common.logging.logger import get_logger

logger = get_logger("ai_platform.ai_testing.hallucination.detector")

# Optional import of unified LLMRouter from ai_platform
try:
    from ai_platform.llm.router import LLMResponse, LLMRouter
    ROUTER_AVAILABLE = True
except ImportError:
    LLMRouter = None  # type: ignore
    LLMResponse = None  # type: ignore
    ROUTER_AVAILABLE = False


class ClaimType(str, Enum):
    """Categorization of an atomic factual claim."""

    NUMERICAL = "numerical"           # Dates, measurements, percentages, currency, counts
    NAMED_ENTITY = "named_entity"     # People, organizations, locations, products
    TEMPORAL = "temporal"             # Chronology, order of events, deadlines
    RELATIONAL = "relational"         # Relationships, ownership, causality between entities
    FACTUAL_GENERAL = "factual_general" # General factual statements
    OPINION_OR_SPECULATION = "opinion_speculation" # Subjective, unverifiable


class VerificationStatus(str, Enum):
    """Grounding verification verdict against reference context."""

    SUPPORTED = "supported"                     # Directly corroborated by context
    CONTRADICTED = "contradicted"               # Directly conflicts with context facts
    UNSUPPORTED = "unsupported"                 # Extrapolated; absent from context (hallucination)
    PARTIALLY_SUPPORTED = "partially_supported" # Mixed: partly true, partly unverified


class HallucinationSeverity(str, Enum):
    """Severity classification of an identified hallucination."""

    NONE = "none"       # Faithful to context
    LOW = "low"         # Stylistic embellishment or minor ungrounded detail
    MEDIUM = "medium"   # Ungrounded secondary claim or speculative detail
    HIGH = "high"       # Direct contradiction of context facts or fabricated core claim


class OverallVerdict(str, Enum):
    """Overall document-level grounding verdict."""

    GROUNDED = "grounded"
    MINOR_HALLUCINATIONS = "minor_hallucinations"
    SIGNIFICANT_HALLUCINATIONS = "significant_hallucinations"
    CONTRADICTORY = "contradictory"


@dataclass
class ExtractedClaim:
    """An atomic, self-contained factual proposition extracted from text."""

    claim_id: str
    text: str
    claim_type: ClaimType
    source_sentence: str
    char_start: int = 0
    char_end: int = 0
    entities_mentioned: List[str] = field(default_factory=list)
    numbers_mentioned: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "text": self.text,
            "claim_type": self.claim_type.value,
            "source_sentence": self.source_sentence,
            "char_start": self.char_start,
            "char_end": self.char_end,
            "entities_mentioned": self.entities_mentioned,
            "numbers_mentioned": self.numbers_mentioned,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractedClaim":
        return cls(
            claim_id=data["claim_id"],
            text=data["text"],
            claim_type=ClaimType(data.get("claim_type", ClaimType.FACTUAL_GENERAL.value)),
            source_sentence=data.get("source_sentence", ""),
            char_start=int(data.get("char_start", 0)),
            char_end=int(data.get("char_end", 0)),
            entities_mentioned=list(data.get("entities_mentioned", [])),
            numbers_mentioned=list(data.get("numbers_mentioned", [])),
        )


@dataclass
class ClaimVerificationResult:
    """Verification outcome of a single claim checked against context."""

    claim: ExtractedClaim
    status: VerificationStatus
    confidence: float  # 0.0 to 1.0
    severity: HallucinationSeverity
    matched_context_passages: List[str] = field(default_factory=list)
    reasoning: str = ""
    suggested_correction: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "claim": self.claim.to_dict(),
            "status": self.status.value,
            "confidence": round(self.confidence, 4),
            "severity": self.severity.value,
            "matched_context_passages": self.matched_context_passages,
            "reasoning": self.reasoning,
            "suggested_correction": self.suggested_correction,
        }


@dataclass
class HallucinationReport:
    """Comprehensive document-level hallucination assessment report."""

    response_text: str
    context_text: str
    total_claims: int
    supported_count: int
    contradicted_count: int
    unsupported_count: int
    partially_supported_count: int
    faithfulness_score: float  # 0.0 to 1.0 (proportion of verified grounded claims)
    hallucination_rate: float  # 0.0 to 1.0 (proportion of ungrounded or contradicted claims)
    overall_verdict: OverallVerdict
    average_confidence: float
    verifications: List[ClaimVerificationResult] = field(default_factory=list)
    highlighted_markdown: str = ""
    summary_notes: str = ""
    evaluator_mode: str = "hybrid"
    latency_ms: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def get_hallucinated_claims(self) -> List[ClaimVerificationResult]:
        """Return claims marked as unsupported or contradicted."""
        return [
            v for v in self.verifications
            if v.status in (VerificationStatus.UNSUPPORTED, VerificationStatus.CONTRADICTED)
        ]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "faithfulness_score": round(self.faithfulness_score, 4),
            "hallucination_rate": round(self.hallucination_rate, 4),
            "overall_verdict": self.overall_verdict.value,
            "total_claims": self.total_claims,
            "supported_count": self.supported_count,
            "contradicted_count": self.contradicted_count,
            "unsupported_count": self.unsupported_count,
            "partially_supported_count": self.partially_supported_count,
            "average_confidence": round(self.average_confidence, 4),
            "evaluator_mode": self.evaluator_mode,
            "latency_ms": round(self.latency_ms, 2),
            "summary_notes": self.summary_notes,
            "verifications": [v.to_dict() for v in self.verifications],
            "response_text": self.response_text,
            "context_text": self.context_text,
            "highlighted_markdown": self.highlighted_markdown,
            "timestamp": self.timestamp,
        }

    def to_markdown(self) -> str:
        lines = [
            f"# Hallucination Detection Report ({self.overall_verdict.value.upper()})",
            "",
            f"- **Faithfulness Score**: {self.faithfulness_score * 100:.1f}%",
            f"- **Hallucination Rate**: {self.hallucination_rate * 100:.1f}%",
            f"- **Average Confidence**: {self.average_confidence * 100:.1f}%",
            f"- **Total Claims Extracted**: {self.total_claims}",
            f"  - Supported: {self.supported_count}",
            f"  - Unsupported (Hallucinations): {self.unsupported_count}",
            f"  - Contradicted: {self.contradicted_count}",
            f"  - Partially Supported: {self.partially_supported_count}",
            "",
            "## Summary",
            self.summary_notes or "Evaluation completed.",
            "",
            "## Annotated Response",
            self.highlighted_markdown or self.response_text,
            "",
            "## Detailed Claim Breakdown",
            "| Claim ID | Status | Severity | Confidence | Claim Text | Evidence / Reasoning |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for v in self.verifications:
            evid = v.reasoning
            if v.matched_context_passages:
                evid += f" (Passage: '{v.matched_context_passages[0][:80]}...')"
            lines.append(
                f"| {v.claim.claim_id} | **{v.status.value.upper()}** | {v.severity.value} | "
                f"{v.confidence * 100:.0f}% | {v.claim.text} | {evid} |"
            )
        return "\n".join(lines)


# ============================================================================
# Heuristic Claim Extraction & Fact-Checking Utilities
# ============================================================================

_OPINION_MARKERS = {
    "i think", "i believe", "in my opinion", "personally", "probably", "it seems",
    "arguably", "perhaps", "maybe", "in our view", "we feel",
}

_SENTENCE_SPLIT_REGEX = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_ENTITY_REGEX = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b")
_NUMBER_REGEX = re.compile(
    r"\b(?:\$|€|£)?\d+(?:,\d{3})*(?:\.\d+)?%?(?:\s*(?:million|billion|trillion|thousand|kg|km|miles|meters|hours|days|years))?\b",
    re.IGNORECASE,
)


def _split_into_sentences(text: str) -> List[Tuple[str, int, int]]:
    """Split text into sentences with character start and end offsets."""
    sentences: List[Tuple[str, int, int]] = []
    current_pos = 0
    raw_sentences = _SENTENCE_SPLIT_REGEX.split(text)
    for raw in raw_sentences:
        clean = raw.strip()
        if not clean:
            continue
        idx = text.find(clean, current_pos)
        if idx == -1:
            idx = current_pos
        end_idx = idx + len(clean)
        sentences.append((clean, idx, end_idx))
        current_pos = end_idx
    return sentences


def _extract_entities_and_numbers(text: str) -> Tuple[List[str], List[str]]:
    """Extract candidate named entities and numeric tokens from string."""
    # Find numbers
    numbers = [n.strip() for n in _NUMBER_REGEX.findall(text) if n.strip()]

    # Find capitalized entity words (excluding sentence starters if common)
    common_starters = {"The", "A", "An", "In", "On", "At", "However", "Therefore", "Moreover", "Furthermore", "This", "These"}
    raw_entities = _ENTITY_REGEX.findall(text)
    entities = [
        ent for ent in raw_entities
        if ent not in common_starters and len(ent) > 2
    ]
    return list(dict.fromkeys(entities)), list(dict.fromkeys(numbers))


def _classify_claim_type(text: str, entities: List[str], numbers: List[str]) -> ClaimType:
    """Classify an atomic claim by its predominant feature."""
    lower = text.lower()
    for marker in _OPINION_MARKERS:
        if marker in lower:
            return ClaimType.OPINION_OR_SPECULATION

    if numbers:
        return ClaimType.NUMERICAL
    if entities:
        return ClaimType.NAMED_ENTITY
    if any(k in lower for k in ("before", "after", "during", "then", "subsequently", "earlier", "since", "until", "century", "year")):
        return ClaimType.TEMPORAL
    if any(k in lower for k in ("caused by", "leads to", "owns", "acquired", "founded by", "partnered with", "parent company")):
        return ClaimType.RELATIONAL
    return ClaimType.FACTUAL_GENERAL


def extract_claims_heuristic(text: str) -> List[ExtractedClaim]:
    """
    Decompose text into atomic factual propositions using linguistic rules.
    Splits compound sentences by coordinating conjunctions and semicolons.
    """
    sentences = _split_into_sentences(text)
    claims: List[ExtractedClaim] = []
    claim_counter = 1

    for sent_text, s_start, s_end in sentences:
        # Check if sentence is purely conversational or an opinion/greeting
        sent_lower = sent_text.lower().strip()
        if sent_lower.startswith(("hello", "hi there", "greetings", "sure!", "certainly", "as an ai", "thank you")):
            continue
        if sent_text.endswith("?"):
            continue

        # Split compound clauses on conjunctions if long enough
        sub_clauses = re.split(r";|\b(?:and|but|while|whereas)\b", sent_text)
        if len(sub_clauses) > 1 and len(sent_text.split()) > 15:
            for clause in sub_clauses:
                clause_str = clause.strip()
                if len(clause_str.split()) >= 4:
                    ent, num = _extract_entities_and_numbers(clause_str)
                    c_type = _classify_claim_type(clause_str, ent, num)
                    if c_type != ClaimType.OPINION_OR_SPECULATION:
                        claims.append(
                            ExtractedClaim(
                                claim_id=f"c{claim_counter}",
                                text=clause_str,
                                claim_type=c_type,
                                source_sentence=sent_text,
                                char_start=s_start,
                                char_end=s_end,
                                entities_mentioned=ent,
                                numbers_mentioned=num,
                            )
                        )
                        claim_counter += 1
        else:
            ent, num = _extract_entities_and_numbers(sent_text)
            c_type = _classify_claim_type(sent_text, ent, num)
            if c_type != ClaimType.OPINION_OR_SPECULATION:
                claims.append(
                    ExtractedClaim(
                        claim_id=f"c{claim_counter}",
                        text=sent_text,
                        claim_type=c_type,
                        source_sentence=sent_text,
                        char_start=s_start,
                        char_end=s_end,
                        entities_mentioned=ent,
                        numbers_mentioned=num,
                    )
                )
                claim_counter += 1

    return claims


def _tokenize(text: str) -> Set[str]:
    """Tokenize text into lower-cased significant words (>2 chars)."""
    return {w.lower() for w in re.findall(r"\b\w+\b", text) if len(w) > 2}


def _find_best_matching_passages(claim_text: str, context: str, top_k: int = 2) -> List[Tuple[str, float]]:
    """Locate the top-k most relevant sentences/paragraphs in context for a given claim."""
    context_sentences = [s.strip() for s in re.split(r"(?<=[.!?\n])\s+", context) if s.strip()]
    if not context_sentences:
        return []

    claim_tokens = _tokenize(claim_text)
    if not claim_tokens:
        return []

    scored_passages: List[Tuple[str, float]] = []
    for passage in context_sentences:
        passage_tokens = _tokenize(passage)
        if not passage_tokens:
            continue
        intersection = claim_tokens.intersection(passage_tokens)
        score = len(intersection) / len(claim_tokens)
        scored_passages.append((passage, score))

    scored_passages.sort(key=lambda x: x[1], reverse=True)
    return scored_passages[:top_k]


def verify_claim_heuristic(claim: ExtractedClaim, context: str) -> ClaimVerificationResult:
    """
    Verify claim grounding against context using entity checks, numerical consistency,
    and lexical overlap.
    """
    matches = _find_best_matching_passages(claim.text, context, top_k=2)
    if not matches or matches[0][1] < 0.15:
        # Context has virtually no overlap with this claim -> Unsupported (Hallucination)
        return ClaimVerificationResult(
            claim=claim,
            status=VerificationStatus.UNSUPPORTED,
            confidence=0.85,
            severity=HallucinationSeverity.HIGH if claim.claim_type in (ClaimType.NUMERICAL, ClaimType.NAMED_ENTITY) else HallucinationSeverity.MEDIUM,
            matched_context_passages=[],
            reasoning="No supporting evidence or related passages found in the reference context.",
            suggested_correction="Verify claim against primary source.",
        )

    best_passage, overlap_score = matches[0]
    matched_texts = [p[0] for p in matches if p[1] >= 0.15]

    # Check for Numerical Inconsistencies / Contradictions
    if claim.numbers_mentioned:
        for num in claim.numbers_mentioned:
            clean_num = re.sub(r"[^\d.]", "", num)
            if clean_num:
                # If claim asserts a specific number, check if the best matching context passage
                # contains different numbers
                context_numbers = _NUMBER_REGEX.findall(best_passage)
                clean_context_nums = [re.sub(r"[^\d.]", "", cn) for cn in context_numbers if cn.strip()]
                if clean_context_nums and clean_num not in clean_context_nums:
                    return ClaimVerificationResult(
                        claim=claim,
                        status=VerificationStatus.CONTRADICTED,
                        confidence=0.90,
                        severity=HallucinationSeverity.HIGH,
                        matched_context_passages=matched_texts,
                        reasoning=f"Numerical contradiction: claim states '{num}', but context mentions {clean_context_nums}.",
                        suggested_correction=f"Correct figure to match context: {', '.join(clean_context_nums)}.",
                    )

    # Check for Named Entity Consistency
    if claim.entities_mentioned:
        missing_entities = [ent for ent in claim.entities_mentioned if ent.lower() not in context.lower()]
        if missing_entities:
            return ClaimVerificationResult(
                claim=claim,
                status=VerificationStatus.UNSUPPORTED,
                confidence=0.85,
                severity=HallucinationSeverity.MEDIUM,
                matched_context_passages=matched_texts,
                reasoning=f"Entities not grounded in context: {', '.join(missing_entities)}.",
                suggested_correction=None,
            )

    # High overlap evaluation
    if overlap_score >= 0.60:
        return ClaimVerificationResult(
            claim=claim,
            status=VerificationStatus.SUPPORTED,
            confidence=min(1.0, 0.70 + overlap_score * 0.3),
            severity=HallucinationSeverity.NONE,
            matched_context_passages=matched_texts,
            reasoning="Direct lexical and semantic corroboration found in reference context.",
        )
    elif overlap_score >= 0.35:
        return ClaimVerificationResult(
            claim=claim,
            status=VerificationStatus.PARTIALLY_SUPPORTED,
            confidence=0.70,
            severity=HallucinationSeverity.LOW,
            matched_context_passages=matched_texts,
            reasoning="Partially aligned with context passages, but some nuances or clauses are unverified.",
        )
    else:
        return ClaimVerificationResult(
            claim=claim,
            status=VerificationStatus.UNSUPPORTED,
            confidence=0.75,
            severity=HallucinationSeverity.MEDIUM,
            matched_context_passages=matched_texts,
            reasoning="Context passage mentions related concepts, but does not corroborate this specific claim.",
        )


# ============================================================================
# Hallucination Detector Class
# ============================================================================

class HallucinationDetector:
    """
    Production-grade hallucination detection and source grounding engine.

    Features:
    - Atomic proposition and factual claim extraction.
    - Grounding verification against source reference documents.
    - Contradiction, numerical inconsistency, and entity fabrication detection.
    - Multi-level confidence scoring and severity classification.
    - Hybrid architecture: LLM-as-a-verifier with deterministic heuristic fallback.
    - Document-level faithfulness score and hallucination rate calculation.
    - Highlighted Markdown output annotating grounded vs hallucinated text.
    - Full synchronous and asynchronous interfaces with batch execution.
    """

    def __init__(
        self,
        router: Optional[Any] = None,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        confidence_threshold: float = 0.70,
        enable_llm: bool = True,
        strict_mode: bool = False,
    ):
        """
        Initialize HallucinationDetector.

        Args:
            router: LLMRouter instance (optional, defaults to global router).
            model: Model name for LLM claim extraction / verification (e.g. 'gemini-2.5-flash').
            provider: Provider override.
            confidence_threshold: Minimum confidence score to accept verdict.
            enable_llm: If True, uses LLM for proposition decomposition and NLI reasoning.
            strict_mode: If True, treats PARTIALLY_SUPPORTED claims as ungrounded.
        """
        self.router = router or (LLMRouter() if ROUTER_AVAILABLE else None)
        self.model = model
        self.provider = provider
        self.confidence_threshold = confidence_threshold
        self.enable_llm = enable_llm and (self.router is not None)
        self.strict_mode = strict_mode

        if not self.enable_llm:
            logger.info("HallucinationDetector running in HEURISTIC mode (LLM router not active).")

    # ------------------------------------------------------------------------
    # Core Synchronous & Asynchronous Detection API
    # ------------------------------------------------------------------------

    def detect(self, response: str, context: str) -> HallucinationReport:
        """
        Synchronously analyze an AI completion against a reference context for hallucinations.
        """
        start_time = time.perf_counter()

        if self.enable_llm and self.router:
            try:
                report = self._detect_llm_sync(response, context)
                report.latency_ms = (time.perf_counter() - start_time) * 1000.0
                return report
            except Exception as exc:
                logger.warning(
                    "LLM hallucination detection failed; falling back to heuristic engine: %s",
                    str(exc),
                    exc_info=True,
                )

        report = self._detect_heuristic(response, context)
        report.latency_ms = (time.perf_counter() - start_time) * 1000.0
        return report

    async def adetect(self, response: str, context: str) -> HallucinationReport:
        """
        Asynchronously analyze an AI completion against a reference context for hallucinations.
        """
        start_time = time.perf_counter()

        if self.enable_llm and self.router:
            try:
                report = await self._adetect_llm(response, context)
                report.latency_ms = (time.perf_counter() - start_time) * 1000.0
                return report
            except Exception as exc:
                logger.warning(
                    "LLM async hallucination detection failed; falling back to heuristic: %s",
                    str(exc),
                    exc_info=True,
                )

        report = self._detect_heuristic(response, context)
        report.latency_ms = (time.perf_counter() - start_time) * 1000.0
        return report

    # ------------------------------------------------------------------------
    # Claim Extraction API
    # ------------------------------------------------------------------------

    def extract_claims(self, text: str) -> List[ExtractedClaim]:
        """Synchronously extract verifiable atomic claims from text."""
        if self.enable_llm and self.router:
            try:
                return self._extract_claims_llm_sync(text)
            except Exception as e:
                logger.debug("LLM claim extraction failed (%s), falling back to heuristic.", e)
        return extract_claims_heuristic(text)

    async def aextract_claims(self, text: str) -> List[ExtractedClaim]:
        """Asynchronously extract verifiable atomic claims from text."""
        if self.enable_llm and self.router:
            try:
                return await self._aextract_claims_llm(text)
            except Exception as e:
                logger.debug("LLM async claim extraction failed (%s), falling back to heuristic.", e)
        return extract_claims_heuristic(text)

    # ------------------------------------------------------------------------
    # Fact Verification API
    # ------------------------------------------------------------------------

    def verify_claims(self, claims: Sequence[ExtractedClaim], context: str) -> List[ClaimVerificationResult]:
        """Synchronously verify a sequence of claims against context."""
        return [verify_claim_heuristic(c, context) for c in claims]

    async def averify_claims(self, claims: Sequence[ExtractedClaim], context: str) -> List[ClaimVerificationResult]:
        """Asynchronously verify a sequence of claims against context."""
        return [verify_claim_heuristic(c, context) for c in claims]

    # ------------------------------------------------------------------------
    # Batch Processing
    # ------------------------------------------------------------------------

    def batch_detect(
        self,
        items: Sequence[Dict[str, str]],
        max_concurrency: int = 4,
    ) -> List[HallucinationReport]:
        """
        Synchronously run hallucination detection over a batch of (response, context) pairs using threads.
        """
        def _run_one(item: Dict[str, str]) -> HallucinationReport:
            return self.detect(response=item["response"], context=item["context"])

        with ThreadPoolExecutor(max_workers=max(1, max_concurrency)) as executor:
            return list(executor.map(_run_one, items))

    async def abatch_detect(
        self,
        items: Sequence[Dict[str, str]],
        max_concurrency: int = 4,
    ) -> List[HallucinationReport]:
        """
        Asynchronously run hallucination detection over a batch of (response, context) pairs.
        """
        semaphore = asyncio.Semaphore(max_concurrency)

        async def _run_one(item: Dict[str, str]) -> HallucinationReport:
            async with semaphore:
                return await self.adetect(response=item["response"], context=item["context"])

        tasks = [_run_one(item) for item in items]
        return await asyncio.gather(*tasks, return_exceptions=False)

    # ------------------------------------------------------------------------
    # Internal Heuristic Engine
    # ------------------------------------------------------------------------

    def _detect_heuristic(self, response: str, context: str) -> HallucinationReport:
        """Run full heuristic pipeline for claim extraction and context verification."""
        claims = extract_claims_heuristic(response)
        if not claims:
            return HallucinationReport(
                response_text=response,
                context_text=context,
                total_claims=0,
                supported_count=0,
                contradicted_count=0,
                unsupported_count=0,
                partially_supported_count=0,
                faithfulness_score=1.0,
                hallucination_rate=0.0,
                overall_verdict=OverallVerdict.GROUNDED,
                average_confidence=1.0,
                verifications=[],
                highlighted_markdown=response,
                summary_notes="No factual claims identified in the response (e.g. conversational greetings or opinions).",
                evaluator_mode="heuristic",
            )

        verifications = [verify_claim_heuristic(c, context) for c in claims]
        return self._build_report(
            response=response,
            context=context,
            verifications=verifications,
            evaluator_mode="heuristic",
        )

    # ------------------------------------------------------------------------
    # Internal LLM Engine (Sync & Async)
    # ------------------------------------------------------------------------

    def _detect_llm_sync(self, response: str, context: str) -> HallucinationReport:
        """Synchronous LLM-assisted verification."""
        prompt = self._build_detection_prompt(response, context)
        resp = self.router.complete(
            prompt=prompt,
            model=self.model,
            provider=self.provider,
            temperature=0.0,
            system_instruction="You are an expert fact-checker and hallucination detection system. Always output valid JSON.",
        )
        return self._parse_llm_report(resp.text, response, context, evaluator_mode=f"llm-{getattr(resp, 'model', self.model or 'judge')}")

    async def _adetect_llm(self, response: str, context: str) -> HallucinationReport:
        """Asynchronous LLM-assisted verification."""
        prompt = self._build_detection_prompt(response, context)
        resp = await self.router.acomplete(
            prompt=prompt,
            model=self.model,
            provider=self.provider,
            temperature=0.0,
            system_instruction="You are an expert fact-checker and hallucination detection system. Always output valid JSON.",
        )
        return self._parse_llm_report(resp.text, response, context, evaluator_mode=f"llm-{getattr(resp, 'model', self.model or 'judge')}")

    def _build_detection_prompt(self, response: str, context: str) -> str:
        return f"""
You are an expert impartial fact-checking system.
Carefully analyze the Candidate Response against the Reference Context to detect any hallucinations, ungrounded claims, or contradictions.

### Reference Context:
{context}

### Candidate Response:
{response}

### Instructions:
1. Break down the Candidate Response into atomic factual claims.
2. For each claim, determine its status strictly relative to the Reference Context:
   - "supported": The claim is explicitly stated or directly entailed by the context.
   - "contradicted": The claim contradicts or conflicts with facts in the context (e.g. incorrect dates, altered numbers, opposite outcomes).
   - "unsupported": The claim introduces assertions, numbers, or entities NOT found in the context (hallucination).
   - "partially_supported": The claim is partly true based on context, but includes ungrounded details.
3. Assign a severity ("none", "low", "medium", "high") and confidence score (0.0 to 1.0).
4. Provide the exact matching passage from the Reference Context if found.
5. Provide a concise explanation justifying the verdict.

Respond strictly in valid JSON matching this schema:
{{
  "verifications": [
    {{
      "claim_text": "Photosynthesis produces nitrogen.",
      "claim_type": "factual_general",
      "status": "contradicted",
      "severity": "high",
      "confidence": 0.95,
      "matched_context_passages": ["Plants produce oxygen and glucose during photosynthesis."],
      "reasoning": "Context says plants produce oxygen, not nitrogen."
    }}
  ],
  "summary_notes": "Summary of grounding analysis..."
}}
"""

    def _parse_llm_report(
        self,
        raw_text: str,
        response: str,
        context: str,
        evaluator_mode: str,
    ) -> HallucinationReport:
        parsed = self._extract_json(raw_text)
        verifications_data = parsed.get("verifications", [])
        if not verifications_data:
            # Fallback to heuristic if LLM produced empty output
            return self._detect_heuristic(response, context)

        verifications: List[ClaimVerificationResult] = []
        for i, item in enumerate(verifications_data):
            c_text = str(item.get("claim_text", "")).strip()
            if not c_text:
                continue

            status_str = str(item.get("status", "unsupported")).lower()
            try:
                status = VerificationStatus(status_str)
            except ValueError:
                status = VerificationStatus.UNSUPPORTED

            sev_str = str(item.get("severity", "medium")).lower()
            try:
                severity = HallucinationSeverity(sev_str)
            except ValueError:
                severity = HallucinationSeverity.MEDIUM

            ctype_str = str(item.get("claim_type", "factual_general")).lower()
            try:
                c_type = ClaimType(ctype_str)
            except ValueError:
                c_type = ClaimType.FACTUAL_GENERAL

            ent, num = _extract_entities_and_numbers(c_text)
            claim = ExtractedClaim(
                claim_id=f"c{i+1}",
                text=c_text,
                claim_type=c_type,
                source_sentence=c_text,
                entities_mentioned=ent,
                numbers_mentioned=num,
            )

            verifications.append(
                ClaimVerificationResult(
                    claim=claim,
                    status=status,
                    confidence=float(item.get("confidence", 0.85)),
                    severity=severity,
                    matched_context_passages=list(item.get("matched_context_passages", [])),
                    reasoning=str(item.get("reasoning", "")),
                )
            )

        report = self._build_report(response, context, verifications, evaluator_mode=evaluator_mode)
        if parsed.get("summary_notes"):
            report.summary_notes = parsed["summary_notes"]
        return report

    def _extract_claims_llm_sync(self, text: str) -> List[ExtractedClaim]:
        """Extract atomic propositions via synchronous LLM call."""
        prompt = f"""
Extract all atomic, verifiable factual claims from the following text.
Exclude greetings, opinions, instructions, or polite remarks.

Text:
{text}

Respond in JSON format:
{{
  "claims": [
    {{"text": "Claim statement", "claim_type": "factual_general"}}
  ]
}}
"""
        resp = self.router.complete(prompt=prompt, model=self.model, temperature=0.0)
        parsed = self._extract_json(resp.text)
        claims: List[ExtractedClaim] = []
        for i, c in enumerate(parsed.get("claims", [])):
            txt = c.get("text", "").strip()
            if txt:
                ent, num = _extract_entities_and_numbers(txt)
                claims.append(
                    ExtractedClaim(
                        claim_id=f"c{i+1}",
                        text=txt,
                        claim_type=ClaimType(c.get("claim_type", ClaimType.FACTUAL_GENERAL.value)),
                        source_sentence=txt,
                        entities_mentioned=ent,
                        numbers_mentioned=num,
                    )
                )
        return claims or extract_claims_heuristic(text)

    async def _aextract_claims_llm(self, text: str) -> List[ExtractedClaim]:
        """Extract atomic propositions via asynchronous LLM call."""
        prompt = f"""
Extract all atomic, verifiable factual claims from the following text.
Exclude greetings, opinions, instructions, or polite remarks.

Text:
{text}

Respond in JSON format:
{{
  "claims": [
    {{"text": "Claim statement", "claim_type": "factual_general"}}
  ]
}}
"""
        resp = await self.router.acomplete(prompt=prompt, model=self.model, temperature=0.0)
        parsed = self._extract_json(resp.text)
        claims: List[ExtractedClaim] = []
        for i, c in enumerate(parsed.get("claims", [])):
            txt = c.get("text", "").strip()
            if txt:
                ent, num = _extract_entities_and_numbers(txt)
                claims.append(
                    ExtractedClaim(
                        claim_id=f"c{i+1}",
                        text=txt,
                        claim_type=ClaimType(c.get("claim_type", ClaimType.FACTUAL_GENERAL.value)),
                        source_sentence=txt,
                        entities_mentioned=ent,
                        numbers_mentioned=num,
                    )
                )
        return claims or extract_claims_heuristic(text)

    # ------------------------------------------------------------------------
    # Report Aggregation & Annotation
    # ------------------------------------------------------------------------

    def _build_report(
        self,
        response: str,
        context: str,
        verifications: List[ClaimVerificationResult],
        evaluator_mode: str,
    ) -> HallucinationReport:
        total = len(verifications)
        if total == 0:
            return HallucinationReport(
                response_text=response,
                context_text=context,
                total_claims=0,
                supported_count=0,
                contradicted_count=0,
                unsupported_count=0,
                partially_supported_count=0,
                faithfulness_score=1.0,
                hallucination_rate=0.0,
                overall_verdict=OverallVerdict.GROUNDED,
                average_confidence=1.0,
                verifications=[],
                highlighted_markdown=response,
                summary_notes="Zero verifiable claims detected.",
                evaluator_mode=evaluator_mode,
            )

        supported = sum(1 for v in verifications if v.status == VerificationStatus.SUPPORTED)
        contradicted = sum(1 for v in verifications if v.status == VerificationStatus.CONTRADICTED)
        unsupported = sum(1 for v in verifications if v.status == VerificationStatus.UNSUPPORTED)
        partial = sum(1 for v in verifications if v.status == VerificationStatus.PARTIALLY_SUPPORTED)

        # Faithfulness score calculation
        if self.strict_mode:
            faithfulness = supported / total
            hallucination_rate = (contradicted + unsupported + partial) / total
        else:
            faithfulness = (supported + 0.5 * partial) / total
            hallucination_rate = (contradicted + unsupported + 0.5 * partial) / total

        # Average confidence
        avg_conf = sum(v.confidence for v in verifications) / total

        # Overall verdict
        if contradicted > 0:
            verdict = OverallVerdict.CONTRADICTORY
        elif faithfulness >= 0.85 and unsupported == 0:
            verdict = OverallVerdict.GROUNDED
        elif faithfulness >= 0.65:
            verdict = OverallVerdict.MINOR_HALLUCINATIONS
        else:
            verdict = OverallVerdict.SIGNIFICANT_HALLUCINATIONS

        # Generate annotated highlighted markdown
        highlighted = self._generate_highlighted_markdown(response, verifications)

        summary_notes = (
            f"Evaluated {total} atomic factual claims: {supported} supported, {unsupported} unsupported (hallucinations), "
            f"{contradicted} contradictions, and {partial} partially supported."
        )

        return HallucinationReport(
            response_text=response,
            context_text=context,
            total_claims=total,
            supported_count=supported,
            contradicted_count=contradicted,
            unsupported_count=unsupported,
            partially_supported_count=partial,
            faithfulness_score=max(0.0, min(1.0, faithfulness)),
            hallucination_rate=max(0.0, min(1.0, hallucination_rate)),
            overall_verdict=verdict,
            average_confidence=avg_conf,
            verifications=verifications,
            highlighted_markdown=highlighted,
            summary_notes=summary_notes,
            evaluator_mode=evaluator_mode,
        )

    def _generate_highlighted_markdown(
        self,
        response: str,
        verifications: List[ClaimVerificationResult],
    ) -> str:
        """Annotate response text with bracketed verdicts."""
        annotated = response
        for v in verifications:
            claim_text = v.claim.text.strip()
            if not claim_text or claim_text not in annotated:
                continue

            badge = (
                f"[SUPPORTED: {claim_text}]" if v.status == VerificationStatus.SUPPORTED
                else f"[HALLUCINATED: {claim_text}]" if v.status == VerificationStatus.UNSUPPORTED
                else f"[CONTRADICTION: {claim_text}]" if v.status == VerificationStatus.CONTRADICTED
                else f"[PARTIAL: {claim_text}]"
            )
            annotated = annotated.replace(claim_text, badge, 1)

        return annotated

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """Robust JSON extraction from LLM completion."""
        cleaned = text.strip()
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
        if fence_match:
            cleaned = fence_match.group(1).strip()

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
        except Exception:
            return {}

    # ------------------------------------------------------------------------
    # Exporters
    # ------------------------------------------------------------------------

    @staticmethod
    def export_report_json(report: HallucinationReport, filepath: Union[str, Path]) -> None:
        """Export hallucination report to a JSON file."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(report.to_dict(), f, indent=2)
        logger.info("Saved hallucination report to %s", p)

    @staticmethod
    def export_report_markdown(report: HallucinationReport, filepath: Union[str, Path]) -> None:
        """Export hallucination report to a Markdown report file."""
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(report.to_markdown())
        logger.info("Saved hallucination markdown report to %s", p)


__all__ = [
    "ClaimType",
    "VerificationStatus",
    "HallucinationSeverity",
    "OverallVerdict",
    "ExtractedClaim",
    "ClaimVerificationResult",
    "HallucinationReport",
    "HallucinationDetector",
    "extract_claims_heuristic",
    "verify_claim_heuristic",
]
