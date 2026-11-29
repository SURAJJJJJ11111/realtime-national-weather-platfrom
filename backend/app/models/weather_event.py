"""
WeatherEvent — a verified, deduplicated weather incident.
Created/updated by the processing pipeline when enough supporting
reports or sensor readings confirm an event.
"""
import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Float, DateTime, Integer,
    Text, Boolean, Enum as SAEnum, ForeignKey
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from app.database.session import Base


class EventCategory(str, enum.Enum):
    rainfall = "Rainfall"
    thunderstorm = "Thunderstorm"
    flood = "Flood"
    heatwave = "Heatwave"
    fog = "Fog"
    dust_storm = "DustStorm"
    strong_wind = "StrongWind"


class VerificationStatus(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    flagged = "flagged"
    rejected = "rejected"


class WeatherEvent(Base):
    __tablename__ = "weather_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(SAEnum(EventCategory), nullable=False)
    # Location fields (denormalized for query performance)
    city = Column(String(150), nullable=True)
    district = Column(String(150), nullable=True)
    state = Column(String(100), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    geom = Column(Geometry(geometry_type="POINT", srid=4326), nullable=True)
    # Severity: 1 (low) → 5 (extreme)
    severity = Column(Integer, nullable=False, default=1)
    # AI outputs
    verification_status = Column(
        SAEnum(VerificationStatus), nullable=False, default=VerificationStatus.pending
    )
    credibility_score = Column(Float, nullable=False, default=0.5)
    classification_confidence = Column(Float, nullable=True)
    # Aggregation metadata
    report_count = Column(Integer, nullable=False, default=0)
    source_count = Column(Integer, nullable=False, default=0)
    # Time range
    event_start = Column(DateTime(timezone=True), nullable=True)
    event_end = Column(DateTime(timezone=True), nullable=True)
    # Risk level (Phase 7 — risk prediction)
    risk_level = Column(String(20), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    reports = relationship("WeatherReport", back_populates="event", lazy="select")
    alerts = relationship("Alert", back_populates="event", lazy="select")
