"""
SQLAlchemy model registry — importing here registers all models with Base.metadata
so Alembic can detect them for auto-generate migrations.
"""
from app.models.user import User, UserRole  # noqa: F401
from app.models.location import Location  # noqa: F401
from app.models.weather_event import WeatherEvent, EventCategory, VerificationStatus  # noqa: F401
from app.models.weather_report import WeatherReport, SourceType  # noqa: F401
from app.models.station import Station, SensorReading, StationStatus  # noqa: F401
from app.models.verification import VerificationResult  # noqa: F401
from app.models.duplicate_match import DuplicateMatch  # noqa: F401
from app.models.alert import Alert, AlertSeverity  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.weather_api_reading import WeatherApiReading  # noqa: F401
from app.models.model_version import ModelVersion  # noqa: F401
