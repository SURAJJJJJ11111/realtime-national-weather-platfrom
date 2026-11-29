"""
WeatherReport — raw incoming report from any source (citizen, API, IoT).
Never deleted after processing; original records are always preserved.
"""
import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Float, DateTime, Text,
    Boolean, Enum as SAEnum, ForeignKey, Integer
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from app.database.session import Base
from app.models.weather_event import EventCategory, VerificationStatus


class SourceType(str, enum.Enum):
    api = "api"
    citizen = "citizen"
    iot = "iot"
    social = "social"


class WeatherReport(Base):
    __tablename__ = "weather_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Parent event (set after deduplication/merging)
    event_id = Column(UUID(as_uuid=True), ForeignKey("weather_events.id"), nullable=True)
    # Reporter (nullable for anonymous reports)
    reporter_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    # Content
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(SAEnum(EventCategory), nullable=True)
    # Location
    city = Column(String(150), nullable=True)
    district = Column(String(150), nullable=True)
    state = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    # Source
    source_type = Column(SAEnum(SourceType), nullable=False, default=SourceType.citizen)
    source_id = Column(String(100), nullable=True)  # e.g. station_id or API name
    # Media
    photo_url = Column(String(500), nullable=True)
    video_url = Column(String(500), nullable=True)
    # Timestamps
    reported_at = Column(DateTime(timezone=True), nullable=True)   # user-reported time
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    # AI pipeline outputs
    verification_status = Column(
        SAEnum(VerificationStatus), nullable=False, default=VerificationStatus.pending
    )
    credibility_score = Column(Float, nullable=True)
    classification_confidence = Column(Float, nullable=True)
    is_duplicate = Column(Boolean, default=False)
    duplicate_of_id = Column(UUID(as_uuid=True), nullable=True)
    # Semantic embedding for duplicate detection (384-dim Sentence Transformer)
    embedding = Column(Vector(384), nullable=True)
    # Processing state
    is_processed = Column(Boolean, default=False)
    processing_error = Column(Text, nullable=True)

    # Relationships
    event = relationship("WeatherEvent", back_populates="reports")
    verification = relationship(
        "VerificationResult", back_populates="report", uselist=False
    )
