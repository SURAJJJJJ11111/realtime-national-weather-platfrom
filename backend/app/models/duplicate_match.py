"""
DuplicateMatch — records a detected semantic duplicate pair.
Original reports are NEVER deleted; this table stores the relationship.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, Float, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from app.database.session import Base


class DuplicateMatch(Base):
    __tablename__ = "duplicate_matches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # The two reports being compared
    report_a_id = Column(UUID(as_uuid=True), ForeignKey("weather_reports.id"), nullable=False)
    report_b_id = Column(UUID(as_uuid=True), ForeignKey("weather_reports.id"), nullable=False)
    # Scores
    similarity_score = Column(Float, nullable=False)      # cosine similarity 0–1
    geographic_distance_km = Column(Float, nullable=True) # haversine km
    time_delta_minutes = Column(Float, nullable=True)
    # Merge decision
    is_duplicate = Column(Boolean, nullable=False, default=False)
    merge_recommended = Column(Boolean, nullable=False, default=False)
    merged_into_event_id = Column(UUID(as_uuid=True), nullable=True)
    merge_status = Column(String(30), nullable=False, default="pending")
    # Evidence
    matched_category = Column(Boolean, default=False)
    evidence_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
