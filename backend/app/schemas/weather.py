"""
Pydantic v2 schemas for weather events.
"""
from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Optional, List, Dict, Any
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
    is_demo: bool = False
    source_breakdown: Dict[str, int] = Field(default_factory=dict)


class WeatherEventList(BaseModel):
    items: List[WeatherEventOut]
    total: int
    page: int
    page_size: int
    pages: int
    summary: Dict[str, int] = Field(default_factory=dict)


class WeatherEventDetailOut(WeatherEventOut):
    issued_by: Optional[str] = None
    data_source: Optional[str] = None
    linked_alerts: List[Dict[str, Any]] = Field(default_factory=list)
    citizen_reports: List[Dict[str, Any]] = Field(default_factory=list)
    verification_history: List[Dict[str, Any]] = Field(default_factory=list)
    iot_readings: List[Dict[str, Any]] = Field(default_factory=list)
    api_readings: List[Dict[str, Any]] = Field(default_factory=list)
