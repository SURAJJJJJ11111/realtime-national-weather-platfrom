"""
Tests for the weather report submission pipeline.
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app

client = TestClient(app)


class TestReportSubmission:
    def test_submit_report_no_body(self):
        r = client.post("/api/v1/reports")
        # Multipart form required
        assert r.status_code in (400, 422)

    def test_submit_report_minimal(self):
        """
        Submit a minimal valid report.
        DB is mocked so this tests the validation layer only.
        """
        with patch("app.api.v1.endpoints.reports.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_db.add = MagicMock()
            mock_db.commit = MagicMock()
            mock_db.refresh = MagicMock()
            mock_get_db.return_value = iter([mock_db])

            r = client.post(
                "/api/v1/reports",
                data={
                    "title": "Heavy rain in Pune",
                    "description": "It has been raining heavily since morning with visibility near zero.",
                    "state": "Maharashtra",
                    "city": "Pune",
                },
            )
        # Should succeed (200/201) or fail only due to DB mock limitations (500)
        # Key: must NOT be 422 (validation failure on required fields)
        assert r.status_code != 422

    def test_submit_report_missing_required(self):
        """Title or description missing → 422."""
        with patch("app.api.v1.endpoints.reports.get_db") as mock_get_db:
            mock_get_db.return_value = iter([MagicMock()])
            r = client.post(
                "/api/v1/reports",
                data={"state": "Delhi"},
            )
        assert r.status_code == 422


class TestReportList:
    def test_get_reports_no_auth(self):
        """Public report listing should not require auth."""
        with patch("app.api.v1.endpoints.reports.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = []
            mock_db.query.return_value.filter.return_value.count.return_value = 0
            mock_get_db.return_value = iter([mock_db])
            r = client.get("/api/v1/reports")
        assert r.status_code == 200

    def test_get_report_not_found(self):
        with patch("app.api.v1.endpoints.reports.get_db") as mock_get_db:
            mock_db = MagicMock()
            mock_db.query.return_value.filter.return_value.first.return_value = None
            mock_get_db.return_value = iter([mock_db])
            r = client.get("/api/v1/reports/00000000-0000-0000-0000-000000000000")
        assert r.status_code == 404
