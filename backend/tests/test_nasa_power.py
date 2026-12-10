"""
Tests for NASA POWER historical comparison and multi-source AI verification endpoints.
"""
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_historical_comparison_endpoint():
    r = client.get("/api/v1/weather/historical-comparison?city=Delhi")
    assert r.status_code == 200
    data = r.json()
    assert data["is_historical"] is True
    assert "sources" in data
    assert "monthly_comparison" in data
    assert "annual_comparison" in data


def test_verify_with_city_and_nasa_power():
    r = client.post(
        "/api/v1/ai/verify",
        json={
            "description": "Clear sky with moderate afternoon warmth in Delhi.",
            "latitude": 28.61,
            "longitude": 77.21,
            "state": "Delhi",
            "city": "Delhi",
            "reported_temperature": 25.0,
            "use_nasa_power": True,
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert 0.0 <= data["credibility_score"] <= 1.0
    assert data["outcome"] in ("accepted", "pending_review", "flagged")
    assert "nasa_reference_temp" in data
