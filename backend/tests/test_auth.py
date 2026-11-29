"""
Tests for authentication endpoints.

These tests use FastAPI's TestClient with database mocked out,
so they run without a live PostgreSQL instance.
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app

client = TestClient(app)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _mock_db():
    """Return a mock SQLAlchemy Session."""
    return MagicMock()


def _make_user(email="test@nwip.dev", role="citizen", is_active=True):
    user = MagicMock()
    user.id = "00000000-0000-0000-0000-000000000001"
    user.email = email
    user.full_name = "Test User"
    user.role = MagicMock(value=role)
    user.is_active = is_active
    user.hashed_password = "$2b$12$WkDQ.placeholder.hash"
    return user


# ── Registration tests ────────────────────────────────────────────────────────

class TestRegister:
    def test_register_missing_fields(self):
        r = client.post("/api/v1/auth/register", json={})
        assert r.status_code == 422

    def test_register_weak_password(self):
        r = client.post(
            "/api/v1/auth/register",
            json={
                "email": "user@nwip.dev",
                "password": "123",
                "full_name": "Test",
            },
        )
        # Pydantic validator should reject short password
        assert r.status_code == 422

    def test_register_invalid_email(self):
        r = client.post(
            "/api/v1/auth/register",
            json={
                "email": "not-an-email",
                "password": "StrongPass1!",
                "full_name": "Test",
            },
        )
        assert r.status_code == 422


# ── Login tests ───────────────────────────────────────────────────────────────

class TestLogin:
    def test_login_missing_body(self):
        r = client.post("/api/v1/auth/login", json={})
        assert r.status_code == 422

    def test_login_wrong_credentials(self):
        """With a mock DB that returns None for the user query."""
        with patch("app.api.v1.endpoints.auth.get_db") as mock_get_db, \
             patch("app.core.security.get_user_by_email", return_value=None):
            mock_get_db.return_value = iter([_mock_db()])
            r = client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@nwip.dev", "password": "WrongPass1!"},
            )
        # Should return 401
        assert r.status_code == 401

    def test_login_inactive_user(self):
        """An inactive user account must be rejected."""
        inactive_user = _make_user(is_active=False)
        with patch("app.api.v1.endpoints.auth.get_db") as mock_get_db, \
             patch("app.core.security.get_user_by_email", return_value=inactive_user), \
             patch("app.core.security.verify_password", return_value=True):
            mock_get_db.return_value = iter([_mock_db()])
            r = client.post(
                "/api/v1/auth/login",
                json={"email": inactive_user.email, "password": "AnyPass1!"},
            )
        assert r.status_code in (401, 403)
