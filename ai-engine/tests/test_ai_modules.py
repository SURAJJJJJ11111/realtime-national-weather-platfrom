"""
Direct unit tests for AI engine modules (no DB, no FastAPI needed).
Run from project root: cd national-weather-platform && python -m pytest ai-engine/tests/ -v
"""
import sys
import os
import pytest

# Add ai-engine to path
_AI_DIR = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, _AI_DIR)

from verification.verifier import compute_credibility


class TestCredibilityVerifier:
    def test_normal_report_accepted(self):
        r = compute_credibility(
            "Heavy rainfall near the river for 3 hours causing waterlogging.",
            declared_lat=19.07,
            declared_lon=72.87,
            state="Maharashtra",
        )
        assert r.outcome == "accepted"
        assert r.credibility_score >= 0.65

    def test_text_pattern_extreme_temperature_flagged(self):
        """
        68°C in text lowers text_score (is_physically_implausible=True).
        When ALSO providing reported_temp=68.0, physical_score drops to 0.3,
        driving the combined score below the flagged threshold.
        """
        r = compute_credibility(
            "Temperature today is 68°C in Delhi.",
            declared_lat=28.6,
            declared_lon=77.2,
            reported_temp=68.0,  # triggers physical_score penalty too
        )
        assert r.is_physically_implausible is True
        assert r.outcome in ("flagged", "pending_review")
        assert r.credibility_score < 0.65

    def test_reported_temp_above_physical_limit(self):
        """reported_temp=70 → physical_score=0.3 → combined pushes down."""
        r = compute_credibility(
            "Very hot today, temperature seems extreme.",
            reported_temp=70.0,
        )
        # Physical score: 0.3 (penalty for > 55°C hard limit)
        assert r.physical_plausibility_score == pytest.approx(0.3, abs=0.01)
        # Outcome may be pending_review or flagged depending on other scores
        assert r.outcome in ("pending_review", "flagged")

    def test_location_outside_india_flagged(self):
        r = compute_credibility(
            "Rain observed near the coast.",
            declared_lat=51.5,  # London
            declared_lon=-0.1,
            state="Delhi",
        )
        assert r.is_location_mismatch is True
        assert r.location_consistency_score == pytest.approx(0.1, abs=0.01)

    def test_very_short_description_penalized(self):
        r = compute_credibility("Rain")  # < 5 words
        assert r.text_score <= 0.7

    def test_all_scores_in_range(self):
        r = compute_credibility("Moderate fog in the morning.")
        for score in [
            r.text_score,
            r.source_reliability_score,
            r.location_consistency_score,
            r.physical_plausibility_score,
            r.credibility_score,
        ]:
            assert 0.0 <= score <= 1.0

    def test_outcome_field_valid(self):
        r = compute_credibility("Strong winds observed near the airport.")
        assert r.outcome in ("accepted", "pending_review", "flagged")

    def test_api_temp_large_deviation_penalized(self):
        """25°C claimed vs 0°C API → delta=25 → physical_score penalty."""
        r = compute_credibility(
            "Warm weather today.",
            reported_temp=25.0,
            api_temp=0.0,
        )
        # delta > 20 → score -= 0.3
        assert r.physical_plausibility_score <= 0.7


class TestClassifier:
    @pytest.fixture(scope="module")
    def clf(self):
        from classification.classifier import WeatherClassifier
        return WeatherClassifier()

    def test_model_loads(self, clf):
        assert clf.version is not None
        assert "v" in clf.version

    def test_rainfall_prediction(self, clf):
        result = clf.predict("Heavy rain pouring down causing waterlogging in the streets since morning.")
        assert result["category"] == "Rainfall"
        assert 0.0 <= result["confidence"] <= 1.0

    def test_heatwave_prediction(self, clf):
        result = clf.predict("Extremely hot weather with temperatures exceeding 45 degrees celsius heatwave conditions.")
        assert result["category"] == "Heatwave"

    def test_fog_prediction(self, clf):
        result = clf.predict("Dense fog reduces visibility to near zero on the national highway early morning.")
        assert result["category"] == "Fog"

    def test_confidence_range(self, clf):
        result = clf.predict("Strong thunderstorm with lightning and heavy rain.")
        assert 0.0 <= result["confidence"] <= 1.0

    def test_result_has_required_fields(self, clf):
        result = clf.predict("Dust storm approaching from the west with reduced visibility.")
        assert "category" in result
        assert "confidence" in result
        assert "model_version" in result
        assert "processed_at" in result
