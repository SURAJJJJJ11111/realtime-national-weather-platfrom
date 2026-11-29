"""
VerificationResult — stores the AI credibility scoring breakdown
for each weather report. Always preserved alongside the original report.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, Float, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database.session import Base


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id = Column(UUID(as_uuid=True), ForeignKey("weather_reports.id"), nullable=False, unique=True)
    # Overall score (0.0 – 1.0)
    credibility_score = Column(Float, nullable=False)
    # Sub-scores
    text_score = Column(Float, nullable=True)
    source_reliability_score = Column(Float, nullable=True)
    location_consistency_score = Column(Float, nullable=True)
    physical_plausibility_score = Column(Float, nullable=True)
    # Outcome: accepted | pending_review | flagged
    outcome = Column(String(30), nullable=False, default="pending_review")
    # Human-readable explanation shown in admin panel
    explanation = Column(Text, nullable=True)
    # Reference values used (JSON-serialized)
    api_reference_temp = Column(Float, nullable=True)
    api_reference_humidity = Column(Float, nullable=True)
    # Flags
    is_physically_implausible = Column(Boolean, default=False)
    is_location_mismatch = Column(Boolean, default=False)
    reviewed_by_human = Column(Boolean, default=False)
    reviewer_id = Column(UUID(as_uuid=True), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    report = relationship("WeatherReport", back_populates="verification")
