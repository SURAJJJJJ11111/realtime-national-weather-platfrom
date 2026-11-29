"""
Unit tests for deduplicator gates, verifier learnable weights, and climatology lookup.
Runs without Docker or internet access.
"""
import os
import sys
from datetime import datetime, timedelta, timezone
import numpy as np

AI_ENGINE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if AI_ENGINE not in sys.path:
    sys.path.insert(0, AI_ENGINE)

from deduplication.deduplicator import check_duplicate, cosine_similarity, haversine_km
from verification.verifier import compute_credibility, extract_reported_temperature, fit_verifier_weights


def test_haversine_delhi_mumbai():
    d = haversine_km(28.6139, 77.2090, 19.0760, 72.8777)
    assert 1100 < d < 1200


def test_cosine_similarity_unit():
    a = np.array([1.0, 0.0, 0.0])
    b = np.array([1.0, 0.0, 0.0])
    c = np.array([0.0, 1.0, 0.0])
    assert abs(cosine_similarity(a, b) - 1.0) < 1e-6
    assert abs(cosine_similarity(a, c)) < 1e-6


def test_check_duplicate_gates_with_precomputed_embeddings():
    emb = np.zeros(384, dtype=float)
    emb[0] = 1.0
    now = datetime.now(timezone.utc)

    # Same city, within 24h, same category -> duplicate
    res_same = check_duplicate(
        text_a="Heavy rain in Delhi",
        text_b="Torrential rainfall in Delhi",
        lat_a=28.61, lon_a=77.21,
        lat_b=28.62, lon_b=77.22,
        time_a=now, time_b=now + timedelta(hours=2),
        category_a="Rainfall", category_b="Rainfall",
        emb_a=emb, emb_b=emb,
    )
    assert res_same.is_candidate_duplicate is True
    assert res_same.merge_recommended is True

    # Different city (> 50 km) -> NOT duplicate
    res_far = check_duplicate(
        text_a="Heavy rain in Delhi",
        text_b="Heavy rain in Mumbai",
        lat_a=28.61, lon_a=77.21,
        lat_b=19.08, lon_b=72.88,
        time_a=now, time_b=now + timedelta(hours=2),
        category_a="Rainfall", category_b="Rainfall",
        emb_a=emb, emb_b=emb,
    )
    assert res_far.is_candidate_duplicate is False

    # Different category -> merge_recommended False
    res_cat = check_duplicate(
        text_a="Heavy rain",
        text_b="Heavy rain",
        lat_a=28.61, lon_a=77.21,
        lat_b=28.62, lon_b=77.22,
        time_a=now, time_b=now + timedelta(hours=1),
        category_a="Rainfall", category_b="Heatwave",
        emb_a=emb, emb_b=emb,
    )
    assert res_cat.merge_recommended is False


def test_extract_reported_temperature():
    assert extract_reported_temperature("Temperature reached 44.5°C today") == 44.5
    assert extract_reported_temperature("Heavy rain without temp") is None


def test_cross_source_and_fit_weights():
    res = compute_credibility(
        description="Severe heatwave reported at 48°C in city center",
        declared_lat=28.61,
        declared_lon=77.21,
        reported_temp=48.0,
        station_temp=31.0,
        api_temp=30.5,
        climatology_mean=30.0,
        climatology_std=2.5,
        daily_temp_min=24.0,
        daily_temp_max=34.0,
    )
    assert res.physical_plausibility_score < 0.5

    # Fit logistic regression weights on synthetic sub-scores
    sub_scores = [
        [0.9, 0.8, 0.9, 0.9],
        [0.85, 0.7, 0.9, 0.8],
        [0.95, 0.9, 0.9, 0.95],
        [0.2, 0.3, 0.1, 0.1],
        [0.3, 0.2, 0.1, 0.2],
        [0.1, 0.2, 0.2, 0.1],
    ]
    labels = [1, 1, 1, 0, 0, 0]
    fitted = fit_verifier_weights(sub_scores, labels, target_fpr=0.05)
    assert abs(sum(fitted["weights"].values()) - 1.0) < 0.01
    assert fitted["thresholds"]["flagged"] < fitted["thresholds"]["accepted"]
