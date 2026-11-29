"""
WeatherApiReading model — stores readings from external weather API providers.
Matches the weather_api_readings table in 0001_initial_schema.py.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, DateTime, Text
from sqlalchemy.dialects.postgresql import UUID
from app.database.session import Base


class WeatherApiReading(Base):
    __tablename__ = "weather_api_readings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider = Column(String(50), nullable=False, default="openweathermap")
    city = Column(String(150), nullable=True)
    state = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    temperature = Column(Float, nullable=True)
    feels_like = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    pressure = Column(Float, nullable=True)
    wind_speed = Column(Float, nullable=True)
    wind_direction = Column(Float, nullable=True)
    rain_1h = Column(Float, nullable=True)
    weather_condition = Column(String(100), nullable=True)
    weather_description = Column(String(200), nullable=True)
    icon_code = Column(String(20), nullable=True)
    recorded_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    fetched_at = Column(
        DateTime(timezone=True),
        nullable=True,
        default=lambda: datetime.now(timezone.utc),
    )
    raw_response = Column(Text, nullable=True)
