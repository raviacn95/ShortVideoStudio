"""Hallucination detection package."""

from ai_platform.ai_testing.hallucination.detector import (
    ClaimType,
    ClaimVerificationResult,
    ExtractedClaim,
    HallucinationDetector,
    HallucinationReport,
    HallucinationSeverity,
    OverallVerdict,
    VerificationStatus,
    extract_claims_heuristic,
    verify_claim_heuristic,
)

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
