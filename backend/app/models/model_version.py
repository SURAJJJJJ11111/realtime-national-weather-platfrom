"""
ModelVersion — tracks trained ML model artifacts and their evaluation metrics.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, DateTime, Text, Boolean
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database.session import Base


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)        # "classifier" | "deduplicator"
    version = Column(String(30), nullable=False)      # "v1.0.0"
    algorithm = Column(String(100), nullable=True)    # "TF-IDF + LogisticRegression"
    file_path = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=False)
    # Evaluation metrics (stored as JSONB for flexibility)
    metrics = Column(JSONB, nullable=True)
    # e.g. {"accuracy": 0.87, "macro_f1": 0.84, "per_class": {...}}
    training_samples = Column(String(20), nullable=True)
    trained_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
