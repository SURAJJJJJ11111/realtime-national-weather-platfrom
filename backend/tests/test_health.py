import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "platform" in data
    assert "version" in data


def test_health_endpoint():
    with patch("app.api.v1.endpoints.health.get_db") as mock_get_db:
        mock_db = MagicMock()
        mock_db.execute.return_value.scalar.return_value = "PostgreSQL 16"
        mock_get_db.return_value = iter([mock_db])
        response = client.get("/api/v1/health")
    assert response.status_code == 200
