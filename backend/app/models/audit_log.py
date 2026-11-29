"""
AuditLog — immutable record of every admin/moderator action.
Never updated or deleted; append-only.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database.session import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    actor_role = Column(String(50), nullable=True)
    action = Column(String(100), nullable=False)   # e.g. "report.approve"
    target_type = Column(String(50), nullable=True) # e.g. "weather_report"
    target_id = Column(String(100), nullable=True)
    detail = Column(JSONB, nullable=True)           # structured metadata
    ip_address = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
