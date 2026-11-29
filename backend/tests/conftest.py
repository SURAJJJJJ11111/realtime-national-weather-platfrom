"""
Pytest configuration for unit tests — mocks database dependency by default
so unit tests run without Docker or a live PostgreSQL instance.
"""
import uuid
from datetime import datetime, timezone
import pytest
from unittest.mock import MagicMock
from app.main import app
from app.database.session import get_db


def _make_mock_db() -> MagicMock:
    mock_db = MagicMock()
    mock_db.execute.return_value.scalar.return_value = "PostgreSQL 16 (mocked)"
    q = mock_db.query.return_value
    q.filter.return_value = q
    q.order_by.return_value = q
    q.offset.return_value = q
    q.limit.return_value = q
    q.first.return_value = None
    q.all.return_value = []
    q.count.return_value = 0

    def _refresh(obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = datetime.now(timezone.utc)

    mock_db.refresh.side_effect = _refresh
    return mock_db


@pytest.fixture(autouse=True)
def _override_get_db():
    mock_db = _make_mock_db()
    app.dependency_overrides[get_db] = lambda: mock_db
    yield
    app.dependency_overrides.pop(get_db, None)
