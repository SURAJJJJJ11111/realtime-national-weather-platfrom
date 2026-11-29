"""
Semantic duplicate detection engine — Phase 4 AI Module 3.

Uses Sentence Transformers (all-MiniLM-L6-v2, 384-dim) to generate
embeddings, then cosine similarity + geographic distance + time delta
to decide whether two reports are plausible duplicates of the same event.

Original reports are NEVER deleted. This module only records relationships.
"""
import math
from dataclasses import dataclass
from typing import Optional
from datetime import datetime, timezone
import numpy as np

# Lazy-import sentence_transformers (large package, only loaded when needed)
_model = None
MODEL_NAME = "all-MiniLM-L6-v2"


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(MODEL_NAME)
    return _model


# Configurable thresholds
SIMILARITY_THRESHOLD = 0.85       # cosine similarity ≥ this → candidate duplicate
GEO_THRESHOLD_KM = 50.0           # max geographic distance for same event
TIME_THRESHOLD_HOURS = 24.0       # max time gap for same event


@dataclass
class DuplicateCheckResult:
    is_candidate_duplicate: bool
    similarity_score: float
    geographic_distance_km: Optional[float]
    time_delta_hours: Optional[float]
    merge_recommended: bool
    evidence_summary: str
    processed_at: str


def embed(text: str) -> np.ndarray:
    """Generate a 384-dimensional embedding for a report description."""
    model = _get_model()
    return model.encode(text, normalize_embeddings=True)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity between two normalized embedding vectors."""
    return float(np.dot(a, b))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Geographic distance in km between two lat/lon coordinates."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


def check_duplicate(
    text_a: str,
    text_b: str,
    lat_a: Optional[float] = None,
    lon_a: Optional[float] = None,
    lat_b: Optional[float] = None,
    lon_b: Optional[float] = None,
    time_a: Optional[datetime] = None,
    time_b: Optional[datetime] = None,
    category_a: Optional[str] = None,
    category_b: Optional[str] = None,
    similarity_threshold: float = SIMILARITY_THRESHOLD,
    emb_a: Optional[np.ndarray] = None,
    emb_b: Optional[np.ndarray] = None,
) -> DuplicateCheckResult:
    """
    Check whether two reports are likely describing the same weather event.
    """
    if emb_a is None:
        emb_a = embed(text_a)
    if emb_b is None:
        emb_b = embed(text_b)
    sim = round(cosine_similarity(emb_a, emb_b), 4)

    # Geographic check
    geo_distance: Optional[float] = None
    geo_ok = True
    if all(v is not None for v in [lat_a, lon_a, lat_b, lon_b]):
        geo_distance = round(haversine_km(lat_a, lon_a, lat_b, lon_b), 2)
        geo_ok = geo_distance <= GEO_THRESHOLD_KM

    # Time check
    time_delta: Optional[float] = None
    time_ok = True
    if time_a is not None and time_b is not None:
        time_delta = round(abs((time_a - time_b).total_seconds()) / 3600, 2)
        time_ok = time_delta <= TIME_THRESHOLD_HOURS

    # Category check (optional signal)
    category_match = (category_a == category_b) if (category_a and category_b) else True

    # Decision
    is_candidate = sim >= similarity_threshold and geo_ok and time_ok
    merge_recommended = is_candidate and category_match

    # Evidence summary
    parts = [f"Semantic similarity: {sim:.4f} (threshold: {similarity_threshold})"]
    if geo_distance is not None:
        parts.append(f"Geographic distance: {geo_distance:.1f} km (limit: {GEO_THRESHOLD_KM} km)")
    if time_delta is not None:
        parts.append(f"Time gap: {time_delta:.1f} h (limit: {TIME_THRESHOLD_HOURS} h)")
    if not category_match:
        parts.append(f"Category mismatch: {category_a} vs {category_b}")

    return DuplicateCheckResult(
        is_candidate_duplicate=is_candidate,
        similarity_score=sim,
        geographic_distance_km=geo_distance,
        time_delta_hours=time_delta,
        merge_recommended=merge_recommended,
        evidence_summary=" | ".join(parts),
        processed_at=datetime.now(timezone.utc).isoformat(),
    )
