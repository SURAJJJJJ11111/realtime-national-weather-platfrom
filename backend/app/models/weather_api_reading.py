"""
WeatherApiReading model — stores readings from external weather API providers.
One row per API poll per city; never modified after insert.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, DateTime, Boolean
from sqlalchemy.dialects.postgresql import UUID
from app.database.session import Base


class WeatherApiReading(Base):
    __tablename__ = "weather_api_readings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Source metadata
    source_name = Column(String(100), nullable=False, default="OpenWeatherMap")
    location_name = Column(String(150), nullable=False)
    country = Column(String(10), nullable=False, default="IN")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    # Atmospheric readings
    temperature = Column(Float, nullable=True)      # °C
    feels_like = Column(Float, nullable=True)       # °C
    humidity = Column(Float, nullable=True)          # %
    pressure = Column(Float, nullable=True)          # hPa
    wind_speed = Column(Float, nullable=True)        # m/s
    wind_direction = Column(Float, nullable=True)    # degrees
    precipitation = Column(Float, nullable=True)     # mm
    weather_condition = Column(String(100), nullable=True)
    weather_description = Column(String(200), nullable=True)
    # Data provenance
    is_simulated = Column(Boolean, nullable=False, default=False)
    recorded_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
