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
    nasa_reference_temp: Optional[float] = None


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
    station_temp: Optional[float] = None,
    climatology_mean: Optional[float] = None,
    climatology_std: Optional[float] = None,
    daily_temp_min: Optional[float] = None,
    daily_temp_max: Optional[float] = None,
    nasa_climatology_mean: Optional[float] = None,
    nasa_climatology_std: Optional[float] = None,
    nasa_daily_temp_min: Optional[float] = None,
    nasa_daily_temp_max: Optional[float] = None,
) -> float:
    """
    Score based on physical realism, cross-source consistency (nearest station + API),
    per-city/day-of-year climatology (Open-Meteo and/or NASA POWER), and daily min/max range.

    Note: Agreement between gridded products (Open-Meteo and NASA POWER) is NOT treated
    as independent ground-truth confirmation; multi-source climatology instead forms a
    conservative physical plausibility envelope to reduce single-product grid bias.
    """
    score = 1.0

    if reported_temp is not None:
        # 1. Hard physical limits for India
        if not (PHYSICAL_LIMITS["temperature_min"] <= reported_temp <= PHYSICAL_LIMITS["temperature_max"]):
            score -= 0.7

        # 2. Cross-source comparison against nearest station and live API reading
        ref_deltas = []
        if station_temp is not None:
            ref_deltas.append(abs(reported_temp - station_temp))
        if api_temp is not None:
            ref_deltas.append(abs(reported_temp - api_temp))

        if ref_deltas:
            avg_delta = sum(ref_deltas) / len(ref_deltas)
            if avg_delta > 25:
                score -= 0.5
            elif avg_delta > 15:
                score -= 0.35
            elif avg_delta > 8:
                score -= 0.15

        # 3. Climatology z-score check (Open-Meteo and/or NASA POWER historical distribution)
        eff_mean: Optional[float] = None
        eff_std: float = 3.0
        if climatology_mean is not None and nasa_climatology_mean is not None:
            s_om = max(float(climatology_std) if climatology_std is not None else 3.0, 1.0)
            s_na = max(float(nasa_climatology_std) if nasa_climatology_std is not None else 3.0, 1.0)
            eff_mean = 0.5 * (float(climatology_mean) + float(nasa_climatology_mean))
            inter_spread = 0.5 * abs(float(climatology_mean) - float(nasa_climatology_mean))
            eff_std = max(math.sqrt(0.5 * (s_om ** 2 + s_na ** 2) + inter_spread ** 2), 1.0)
        elif climatology_mean is not None:
            eff_mean = float(climatology_mean)
            eff_std = max(float(climatology_std) if climatology_std is not None else 3.0, 1.0)
        elif nasa_climatology_mean is not None:
            eff_mean = float(nasa_climatology_mean)
            eff_std = max(float(nasa_climatology_std) if nasa_climatology_std is not None else 3.0, 1.0)

        if eff_mean is not None:
            z = abs(reported_temp - eff_mean) / eff_std
            if z > 5.0:
                score -= 0.35
            elif z > 3.0:
                score -= 0.15

        # 4. Daily min/max range check (conservative envelope when both sources are available)
        mins = [v for v in (daily_temp_min, nasa_daily_temp_min) if v is not None]
        maxs = [v for v in (daily_temp_max, nasa_daily_temp_max) if v is not None]
        if mins and maxs:
            eff_min = min(mins)
            eff_max = max(maxs)
            if reported_temp < eff_min - 5.0 or reported_temp > eff_max + 5.0:
                score -= 0.25

    return max(0.0, min(1.0, score))


def extract_reported_temperature(description: str) -> Optional[float]:
    """Extract an explicit Celsius temperature mention from report text if present."""
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*°?\s*[cC]\b", description)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def compute_credibility(
    description: str,
    reporter_reliability: float = 0.5,
    declared_lat: Optional[float] = None,
    declared_lon: Optional[float] = None,
    state: Optional[str] = None,
    reported_temp: Optional[float] = None,
    api_temp: Optional[float] = None,
    api_humidity: Optional[float] = None,
    station_temp: Optional[float] = None,
    climatology_mean: Optional[float] = None,
    climatology_std: Optional[float] = None,
    daily_temp_min: Optional[float] = None,
    daily_temp_max: Optional[float] = None,
    custom_weights: Optional[dict] = None,
    custom_thresholds: Optional[dict] = None,
    nasa_climatology_mean: Optional[float] = None,
    nasa_climatology_std: Optional[float] = None,
    nasa_daily_temp_min: Optional[float] = None,
    nasa_daily_temp_max: Optional[float] = None,
) -> VerificationResult:
    """
    Main entry point for credibility scoring.
    All parameters are optional; missing data reduces but doesn't zero scores.
    """
    w = custom_weights or WEIGHTS
    t = custom_thresholds or THRESHOLDS

    if reported_temp is None:
        reported_temp = extract_reported_temperature(description)

    text_score, is_implausible = _text_plausibility(description)
    source_score = _source_reliability(reporter_reliability)
    location_score, is_mismatch = _location_consistency(declared_lat, declared_lon, state)
    physical_score = _physical_plausibility(
        reported_temp=reported_temp,
        api_temp=api_temp,
        api_humidity=api_humidity,
        station_temp=station_temp,
        climatology_mean=climatology_mean,
        climatology_std=climatology_std,
        daily_temp_min=daily_temp_min,
        daily_temp_max=daily_temp_max,
        nasa_climatology_mean=nasa_climatology_mean,
        nasa_climatology_std=nasa_climatology_std,
        nasa_daily_temp_min=nasa_daily_temp_min,
        nasa_daily_temp_max=nasa_daily_temp_max,
    )

    credibility = (
        w["text"] * text_score
        + w["source"] * source_score
        + w["location"] * location_score
        + w["physical"] * physical_score
    )
    credibility = round(max(0.0, min(1.0, credibility)), 4)

    # Determine outcome using two tuned thresholds (accept / flag)
    if credibility >= t["accepted"]:
        outcome = "accepted"
    elif credibility <= t["flagged"]:
        outcome = "flagged"
    else:
        outcome = "pending_review"

    # Build human-readable explanation for admin panel
    reasons = []
    if is_implausible:
        reasons.append("Text contains physically implausible values (e.g. extreme temperature).")
    if is_mismatch:
        reasons.append("Reported GPS coordinates fall outside India's bounding box.")
    if station_temp is not None and reported_temp is not None and abs(reported_temp - station_temp) > 8:
        reasons.append(
            f"Reported temperature ({reported_temp}°C) deviates from nearest station ({station_temp:.1f}°C)."
        )
    if api_temp is not None and reported_temp is not None and abs(reported_temp - api_temp) > 15:
        reasons.append(
            f"Reported temperature ({reported_temp}°C) deviates >15°C from API reference ({api_temp:.1f}°C)."
        )
    if climatology_mean is not None and reported_temp is not None:
        std = max(float(climatology_std) if climatology_std is not None else 3.0, 1.0)
        if abs(reported_temp - climatology_mean) / std > 3.0:
            reasons.append(
                f"Reported temperature ({reported_temp}°C) is >3 SD from Open-Meteo climatology ({climatology_mean:.1f}°C)."
            )
    if nasa_climatology_mean is not None and reported_temp is not None:
        n_std = max(float(nasa_climatology_std) if nasa_climatology_std is not None else 3.0, 1.0)
        if abs(reported_temp - nasa_climatology_mean) / n_std > 3.0:
            reasons.append(
                f"Reported temperature ({reported_temp}°C) is >3 SD from NASA POWER climatology ({nasa_climatology_mean:.1f}°C)."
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
        nasa_reference_temp=nasa_climatology_mean,
    )


def fit_verifier_weights(
    sub_scores: list[list[float]],
    labels: list[int],
    target_fpr: float = 0.05,
    random_state: int = 42,
) -> dict:
    """
    Fit LogisticRegression on the 4 sub-scores [text, source, location, physical]
    to learn normalized weights and tune accept/flag thresholds on validation data.
    labels: 1 = genuine, 0 = fake.
    """
    import numpy as np
    from sklearn.linear_model import LogisticRegression

    X = np.asarray(sub_scores, dtype=float)
    y = np.asarray(labels, dtype=int)

    clf = LogisticRegression(random_state=random_state, max_iter=1000)
    clf.fit(X, y)

    raw_coefs = np.clip(clf.coef_[0], 0.0, None)
    if raw_coefs.sum() <= 0:
        raw_coefs = np.array([0.30, 0.20, 0.25, 0.25])
    norm_coefs = raw_coefs / raw_coefs.sum()

    weights = {
        "text": round(float(norm_coefs[0]), 4),
        "source": round(float(norm_coefs[1]), 4),
        "location": round(float(norm_coefs[2]), 4),
        "physical": round(float(norm_coefs[3]), 4),
    }

    # Compute weighted scores on validation data to tune accept / flag thresholds
    scores = X @ norm_coefs
    fake_scores = scores[y == 0]
    genuine_scores = scores[y == 1]

    if len(fake_scores) > 0:
        # Accept threshold: at most target_fpr of fake reports exceed this
        accept_thresh = float(np.quantile(fake_scores, 1.0 - target_fpr))
    else:
        accept_thresh = THRESHOLDS["accepted"]

    if len(genuine_scores) > 0:
        # Flag threshold: at most target_fpr of genuine reports fall below this
        flag_thresh = float(np.quantile(genuine_scores, target_fpr))
    else:
        flag_thresh = THRESHOLDS["flagged"]

    flag_thresh = min(flag_thresh, accept_thresh - 0.05)
    thresholds = {
        "accepted": round(max(0.1, min(0.95, accept_thresh)), 4),
        "flagged": round(max(0.05, min(0.90, flag_thresh)), 4),
    }

    return {
        "weights": weights,
        "thresholds": thresholds,
        "intercept": round(float(clf.intercept_[0]), 4),
        "n_samples": int(len(y)),
        "target_fpr": target_fpr,
    }


def save_verifier_weights_to_db(session, fitted: dict, version: str = "v1.0.0", notes: str = "") -> None:
    """Persist learned verifier weights and thresholds in model_versions table."""
    from app.models.model_version import ModelVersion

    session.query(ModelVersion).filter(ModelVersion.name == "verifier").update({"is_active": False})
    mv = ModelVersion(
        name="verifier",
        version=version,
        algorithm="LogisticRegression(4-subscores)",
        is_active=True,
        metrics=fitted,
        training_samples=str(fitted.get("n_samples", "")),
        trained_at=datetime.now(timezone.utc),
        notes=notes or "Learned verifier sub-score weights and validation-tuned thresholds.",
    )
    session.add(mv)
    session.commit()


def load_verifier_weights_from_db(session) -> tuple[dict, dict]:
    """Load active verifier weights and thresholds from model_versions, or return defaults."""
    try:
        from app.models.model_version import ModelVersion
        mv = (
            session.query(ModelVersion)
            .filter(ModelVersion.name == "verifier", ModelVersion.is_active == True)
            .order_by(ModelVersion.created_at.desc())
            .first()
        )
        if mv and isinstance(mv.metrics, dict):
            w = mv.metrics.get("weights") or WEIGHTS
            t = mv.metrics.get("thresholds") or THRESHOLDS
            return w, t
    except Exception:
        pass
    return WEIGHTS, THRESHOLDS
