"""
Pydantic v2 schemas for weather reports (citizen submission and API responses).
"""
from pydantic import BaseModel, ConfigDict, field_validator
from typing import Optional, List
from datetime import datetime
import uuid


class ReportCreate(BaseModel):
    """Schema for citizen report submission."""
    title: str
    description: str
    category: Optional[str] = None
    state: str
    district: Optional[str] = None
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    reported_at: Optional[datetime] = None

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 5:
            raise ValueError("Title must be at least 5 characters")
        return v

    @field_validator("description")
    @classmethod
    def description_not_empty(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 10:
            raise ValueError("Description must be at least 10 characters")
        return v

    @field_validator("latitude")
    @classmethod
    def valid_latitude(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-90 <= v <= 90):
            raise ValueError("Latitude must be between -90 and 90")
        return v

    @field_validator("longitude")
    @classmethod
    def valid_longitude(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-180 <= v <= 180):
            raise ValueError("Longitude must be between -180 and 180")
        return v


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str
    category: Optional[str]
    state: Optional[str]
    district: Optional[str]
    city: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    source_type: str
    verification_status: str
    credibility_score: Optional[float]
    photo_url: Optional[str]
    video_url: Optional[str]
    reported_at: Optional[datetime]
    created_at: datetime


class ReportList(BaseModel):
    items: List[ReportOut]
    total: int
    page: int
    page_size: int
    pages: int
