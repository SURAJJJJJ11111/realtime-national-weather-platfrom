"""
Pydantic v2 schemas for weather events.
"""
from pydantic import BaseModel, ConfigDict, field_validator
from typing import Optional, List
from datetime import datetime
import uuid


class WeatherEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: Optional[str]
    category: str
    city: Optional[str]
    district: Optional[str]
    state: str
    latitude: float
    longitude: float

    @field_validator("latitude", "longitude", mode="after")
    @classmethod
    def _round_coords_for_privacy(cls, v: float) -> float:
        return round(v, 2)
    severity: int
    verification_status: str
    credibility_score: float
    report_count: int
    source_count: int
    risk_level: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class WeatherEventList(BaseModel):
    items: List[WeatherEventOut]
    total: int
    page: int
    page_size: int
    pages: int
