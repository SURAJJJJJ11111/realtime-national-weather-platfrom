"""
User model — supports three roles: citizen, moderator, administrator.
Passwords are stored as bcrypt hashes; never stored in plaintext.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from app.database.session import Base
import enum


class UserRole(str, enum.Enum):
    citizen = "citizen"
    moderator = "moderator"
    administrator = "administrator"


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(200), nullable=True)
    role = Column(SAEnum(UserRole), nullable=False, default=UserRole.citizen)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    phone = Column(String(20), nullable=True)
    # Reporter reliability score (0.0–1.0); updated as reports are verified
    reliability_score = Column(String(10), nullable=False, default="0.5")
    report_count = Column(String(10), nullable=False, default="0")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    last_login = Column(DateTime(timezone=True), nullable=True)
