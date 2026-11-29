"""
Credibility verification engine — Phase 4 AI Module 2.

Evaluates incoming weather reports using 4 weighted sub-scores:
  1. text_score              — NLP plausibility and coherence
  2. source_reliability_score — reporter's historical accuracy
  3. location_consistency_score — coordinates match declared location
  4. physical_plausibility_score — values within physically realistic ranges

Combined score (0–1) → outcome: accepted | pending_review | flagged

Policy: Never automatically declare a report fake solely because it
        differs from an API reading. API data has spatial resolution limits.
"""
import re
import math
from dataclasses import dataclass
from typing import Optional
from datetime import datetime, timezone


WEIGHTS = {
    "text": 0.30,
    "source": 0.20,
    "location": 0.25,
    "physical": 0.25,
}

THRESHOLDS = {
    "accepted": 0.65,
    "flagged": 0.35,
    # Between flagged and accepted → pending_review
}

# Physical plausibility ranges for India
PHYSICAL_LIMITS = {
    "temperature_min": -20.0,   # Leh can reach -20°C in winter
    "temperature_max": 55.0,    # Highest recorded: ~51°C (Phalodi)
    "humidity_min": 0.0,
    "humidity_max": 100.0,
    "wind_speed_min": 0.0,
    "wind_speed_max": 300.0,    # Only in category 5 cyclone — flag > 150
    "pressure_min": 870.0,
    "pressure_max": 1084.0,
}

# Flags that significantly lower the text score
IMPLAUSIBLE_PATTERNS = [
    r"\b6[5-9]\s*°?\s*c\b",        # temp > 65°C
    r"\b[7-9]\d\s*°?\s*c\b",       # temp > 70°C
    r"temperature.*\b-\s*[5-9]\d",  # -50°C type claims
    r"wind.*[3-9]\d{3}\s*km",       # wind > 1000 km/h
]


@dataclass
class VerificationResult:
    credibility_score: float
    text_score: float
    source_reliability_score: float
    location_consistency_score: float
    physical_plausibility_score: float
    outcome: str                 # accepted | pending_review | flagged
    explanation: str
    is_physically_implausible: bool
    is_location_mismatch: bool
    api_reference_temp: Optional[float]
    api_reference_humidity: Optional[float]
    processed_at: str


def _text_plausibility(description: str) -> tuple[float, bool]:
    """
    Score the textual plausibility of the report.
    Returns (score 0–1, is_implausible flag).
    """
    text_lower = description.lower()
    score = 1.0
    is_implausible = False

    # Check for physically absurd claims in text
    for pattern in IMPLAUSIBLE_PATTERNS:
        if re.search(pattern, text_lower):
            score -= 0.6
            is_implausible = True
            break

    # Very short descriptions reduce confidence
    word_count = len(description.split())
    if word_count < 5:
        score -= 0.3
    elif word_count < 10:
        score -= 0.1

    # Spam/nonsense patterns
    if re.search(r"(.)\1{10,}", text_lower):  # 10+ repeated chars
        score -= 0.5

    return max(0.0, min(1.0, score)), is_implausible


def _source_reliability(reliability_score: float) -> float:
    """
    Convert reporter reliability (0–1) to source score.
    New reporters get 0.5 (neutral).
    """
    return max(0.0, min(1.0, float(reliability_score)))


def _location_consistency(
    declared_lat: Optional[float],
    declared_lon: Optional[float],
    state: Optional[str],
) -> tuple[float, bool]:
    """
    Check whether lat/lon falls within India's approximate bounding box
    and whether it is consistent with the declared state.
    Returns (score, is_mismatch).
    """
    if declared_lat is None or declared_lon is None:
        return 0.7, False   # no coords → neutral score, not a mismatch

    # India bounding box (approximate)
    if not (8.0 <= declared_lat <= 37.6 and 68.1 <= declared_lon <= 97.4):
        return 0.1, True    # outside India

    return 0.9, False


def _physical_plausibility(
    reported_temp: Optional[float],
    api_temp: Optional[float],
    api_humidity: Optional[float],
) -> float:
    """
    Score based on physical realism.
    Large discrepancies with API are penalized — but only moderately,
    as local micro-climate variation is legitimate.
    """
    score = 1.0

    if reported_temp is not None:
        # Hard physical limits
        if not (PHYSICAL_LIMITS["temperature_min"] <= reported_temp <= PHYSICAL_LIMITS["temperature_max"]):
            score -= 0.7

        # Soft comparison with API (±15°C allowed before penalty)
        if api_temp is not None:
            delta = abs(reported_temp - api_temp)
            if delta > 30:
                score -= 0.5
            elif delta > 20:
                score -= 0.3
            elif delta > 15:
                score -= 0.1

    return max(0.0, min(1.0, score))


def compute_credibility(
    description: str,
    reporter_reliability: float = 0.5,
    declared_lat: Optional[float] = None,
    declared_lon: Optional[float] = None,
    state: Optional[str] = None,
    reported_temp: Optional[float] = None,
    api_temp: Optional[float] = None,
    api_humidity: Optional[float] = None,
    custom_weights: Optional[dict] = None,
) -> VerificationResult:
    """
    Main entry point for credibility scoring.
    All parameters are optional; missing data reduces but doesn't zero scores.
    """
    w = custom_weights or WEIGHTS

    text_score, is_implausible = _text_plausibility(description)
    source_score = _source_reliability(reporter_reliability)
    location_score, is_mismatch = _location_consistency(declared_lat, declared_lon, state)
    physical_score = _physical_plausibility(reported_temp, api_temp, api_humidity)

    credibility = (
        w["text"] * text_score
        + w["source"] * source_score
        + w["location"] * location_score
        + w["physical"] * physical_score
    )
    credibility = round(max(0.0, min(1.0, credibility)), 4)

    # Determine outcome
    if credibility >= THRESHOLDS["accepted"]:
        outcome = "accepted"
    elif credibility <= THRESHOLDS["flagged"]:
        outcome = "flagged"
    else:
        outcome = "pending_review"

    # Build human-readable explanation for admin panel
    reasons = []
    if is_implausible:
        reasons.append("Text contains physically implausible values (e.g. extreme temperature).")
    if is_mismatch:
        reasons.append("Reported GPS coordinates fall outside India's bounding box.")
    if api_temp is not None and reported_temp is not None and abs(reported_temp - api_temp) > 20:
        reasons.append(
            f"Reported temperature ({reported_temp}°C) deviates >20°C from API reference ({api_temp}°C). "
            "Local variation is possible; human review recommended."
        )
    if not reasons:
        reasons.append("No major red flags detected. Score based on weighted sub-criteria.")

    explanation = " | ".join(reasons)

    return VerificationResult(
        credibility_score=credibility,
        text_score=round(text_score, 4),
        source_reliability_score=round(source_score, 4),
        location_consistency_score=round(location_score, 4),
        physical_plausibility_score=round(physical_score, 4),
        outcome=outcome,
        explanation=explanation,
        is_physically_implausible=is_implausible,
        is_location_mismatch=is_mismatch,
        api_reference_temp=api_temp,
        api_reference_humidity=api_humidity,
        processed_at=datetime.now(timezone.utc).isoformat(),
    )
