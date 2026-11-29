"""
AI REST endpoints — Phase 4.

Exposes:
  POST /ai/classify        – classify a report description into 7 event categories
  POST /ai/verify          – compute credibility score for a report
  POST /ai/detect-duplicates – check if two texts describe the same event
"""
import sys
import os
import logging
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field
from app.core.rate_limit import limiter

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Path helpers so ai-engine modules are importable ─────────────────────────
# In Docker, /app is backend/. The ai-engine lives at /ai-engine/.
# Locally it lives at ../../ai-engine relative to this file.
_HERE = os.path.dirname(__file__)
_AI_ENGINE_PATH = os.path.abspath(os.path.join(_HERE, "..", "..", "..", "..", "..", "ai-engine"))
if _AI_ENGINE_PATH not in sys.path:
    sys.path.insert(0, _AI_ENGINE_PATH)

# ── Schemas ───────────────────────────────────────────────────────────────────

class ClassifyRequest(BaseModel):
    description: str = Field(..., min_length=3, max_length=5000, description="Report text to classify")

class ClassifyResponse(BaseModel):
    category: str
    confidence: float
    model_version: str
    processed_at: str

class VerifyRequest(BaseModel):
    description: str = Field(..., min_length=3, max_length=5000)
    reporter_reliability: float = Field(default=0.5, ge=0.0, le=1.0)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    state: Optional[str] = None
    reported_temperature: Optional[float] = None
    api_temperature: Optional[float] = None
    api_humidity: Optional[float] = None

class VerifyResponse(BaseModel):
    credibility_score: float
    text_score: float
    source_reliability_score: float
    location_consistency_score: float
    physical_plausibility_score: float
    outcome: str
    explanation: str
    is_physically_implausible: bool
    is_location_mismatch: bool
    api_reference_temp: Optional[float]
    api_reference_humidity: Optional[float]
    processed_at: str

class DuplicateRequest(BaseModel):
    text_a: str = Field(..., min_length=3, max_length=5000)
    text_b: str = Field(..., min_length=3, max_length=5000)
    lat_a: Optional[float] = None
    lon_a: Optional[float] = None
    lat_b: Optional[float] = None
    lon_b: Optional[float] = None
    time_a: Optional[datetime] = None
    time_b: Optional[datetime] = None
    category_a: Optional[str] = None
    category_b: Optional[str] = None
    similarity_threshold: float = Field(default=0.85, ge=0.0, le=1.0)

class DuplicateResponse(BaseModel):
    is_candidate_duplicate: bool
    similarity_score: float
    geographic_distance_km: Optional[float]
    time_delta_hours: Optional[float]
    merge_recommended: bool
    evidence_summary: str
    processed_at: str


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post(
    "/classify",
    response_model=ClassifyResponse,
    summary="Classify a weather report into one of 7 event categories",
)
@limiter.limit("30/minute")
def classify_report(request: Request, payload: ClassifyRequest):
    """
    Run the trained TF-IDF + LogisticRegression classifier on the given
    description and return the predicted category and confidence score.
    """
    try:
        from classification.classifier import WeatherClassifier
        clf = WeatherClassifier()
        result = clf.predict(payload.description)
        return ClassifyResponse(
            category=result["category"],
            confidence=round(result["confidence"], 4),
            model_version=result["model_version"],
            processed_at=result["processed_at"],
        )
    except FileNotFoundError as e:
        logger.error("Classifier model not found: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Classification model not loaded. Run ai-engine/classification/train.py first.",
        )
    except Exception as e:
        logger.error("Classification error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Classification failed: {str(e)}",
        )


@router.post(
    "/verify",
    response_model=VerifyResponse,
    summary="Compute a credibility score for an incoming weather report",
)
@limiter.limit("30/minute")
def verify_report(request: Request, payload: VerifyRequest):
    """
    Run the credibility verification engine on the submitted report fields.
    Returns four sub-scores, a combined credibility score, and a human-readable
    explanation suitable for the admin moderation panel.
    """
    try:
        from verification.verifier import compute_credibility
        result = compute_credibility(
            description=payload.description,
            reporter_reliability=payload.reporter_reliability,
            declared_lat=payload.latitude,
            declared_lon=payload.longitude,
            state=payload.state,
            reported_temp=payload.reported_temperature,
            api_temp=payload.api_temperature,
            api_humidity=payload.api_humidity,
        )
        return VerifyResponse(
            credibility_score=result.credibility_score,
            text_score=result.text_score,
            source_reliability_score=result.source_reliability_score,
            location_consistency_score=result.location_consistency_score,
            physical_plausibility_score=result.physical_plausibility_score,
            outcome=result.outcome,
            explanation=result.explanation,
            is_physically_implausible=result.is_physically_implausible,
            is_location_mismatch=result.is_location_mismatch,
            api_reference_temp=result.api_reference_temp,
            api_reference_humidity=result.api_reference_humidity,
            processed_at=result.processed_at,
        )
    except Exception as e:
        logger.error("Verification error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Verification failed: {str(e)}",
        )


@router.post(
    "/detect-duplicates",
    response_model=DuplicateResponse,
    summary="Check whether two reports likely describe the same weather event",
)
@limiter.limit("30/minute")
def detect_duplicates(request: Request, payload: DuplicateRequest):
    """
    Use Sentence Transformers (all-MiniLM-L6-v2) + geographic distance + time
    delta to determine whether two reports are plausible duplicates.

    Note: Sentence Transformers downloads ~90 MB on first call. Subsequent
    calls use the cached model (~1-2 seconds per pair).
    """
    try:
        from deduplication.deduplicator import check_duplicate
        result = check_duplicate(
            text_a=payload.text_a,
            text_b=payload.text_b,
            lat_a=payload.lat_a,
            lon_a=payload.lon_a,
            lat_b=payload.lat_b,
            lon_b=payload.lon_b,
            time_a=payload.time_a,
            time_b=payload.time_b,
            category_a=payload.category_a,
            category_b=payload.category_b,
            similarity_threshold=payload.similarity_threshold,
        )
        return DuplicateResponse(
            is_candidate_duplicate=result.is_candidate_duplicate,
            similarity_score=result.similarity_score,
            geographic_distance_km=result.geographic_distance_km,
            time_delta_hours=result.time_delta_hours,
            merge_recommended=result.merge_recommended,
            evidence_summary=result.evidence_summary,
            processed_at=result.processed_at,
        )
    except Exception as e:
        logger.error("Duplicate detection error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Duplicate detection failed: {str(e)}",
        )
