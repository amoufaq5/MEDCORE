"""Uncertainty quantification for inference responses."""

import re
from dataclasses import dataclass


@dataclass
class UncertaintyScore:
    confidence: float  # 0.0 - 1.0
    confidence_level: str  # HIGH, MODERATE, LOW
    factors: list[str]


# Phrases that indicate high/low certainty in generated text
HIGH_CERTAINTY_PHRASES = [
    "well-established", "strong evidence", "clearly indicates", "definitively",
    "well-documented", "conclusive", "standard of care", "first-line treatment",
]

LOW_CERTAINTY_PHRASES = [
    "may", "might", "possibly", "could be", "uncertain", "unclear",
    "limited evidence", "further research", "not well understood",
    "differential diagnosis", "rule out", "cannot exclude",
]

HEDGING_PHRASES = [
    "it is important to note", "consult your doctor", "seek professional",
    "individual variation", "depends on", "various factors",
]


def estimate_confidence(
    response_text: str,
    router_confidence: float,
    domain: str,
    has_patient_context: bool = False,
) -> UncertaintyScore:
    """Estimate confidence score for a model response.

    Combines router confidence with textual analysis of the response.
    """
    factors = []
    score = router_confidence * 0.4  # Router contributes 40%

    response_lower = response_text.lower()

    # Textual certainty analysis (30%)
    high_count = sum(1 for p in HIGH_CERTAINTY_PHRASES if p in response_lower)
    low_count = sum(1 for p in LOW_CERTAINTY_PHRASES if p in response_lower)
    hedge_count = sum(1 for p in HEDGING_PHRASES if p in response_lower)

    if high_count > low_count:
        text_score = min(0.3, 0.15 + high_count * 0.03)
        factors.append(f"High certainty language ({high_count} indicators)")
    elif low_count > high_count:
        text_score = max(0.05, 0.15 - low_count * 0.02)
        factors.append(f"Uncertainty language ({low_count} indicators)")
    else:
        text_score = 0.15

    if hedge_count > 2:
        text_score *= 0.8
        factors.append(f"Heavy hedging ({hedge_count} phrases)")

    score += text_score

    # Response length and structure (15%)
    word_count = len(response_text.split())
    if word_count < 20:
        score += 0.05
        factors.append("Very short response")
    elif word_count > 50:
        score += 0.12
        factors.append("Detailed response")
    else:
        score += 0.08

    # Patient context bonus (15%)
    if has_patient_context:
        score += 0.12
        factors.append("Patient context available")
    else:
        score += 0.05
        factors.append("No patient context")

    # Domain-specific calibration
    domain_adjustments = {
        "radiology": -0.05,  # Radiology inherently harder
        "clinical": 0.0,
        "pharmacology": 0.02,  # Drug info is more factual
        "pharma_qa": 0.03,
        "general": -0.02,
    }
    adj = domain_adjustments.get(domain, 0.0)
    score += adj
    if adj != 0:
        factors.append(f"Domain adjustment: {domain} ({adj:+.2f})")

    # Clamp
    score = max(0.05, min(0.99, score))

    # Determine level
    if score >= 0.80:
        level = "HIGH"
    elif score >= 0.60:
        level = "MODERATE"
    else:
        level = "LOW"

    return UncertaintyScore(confidence=round(score, 3), confidence_level=level, factors=factors)
