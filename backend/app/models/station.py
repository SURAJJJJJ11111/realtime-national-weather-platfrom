"""
IoT weather station models.
Station = device metadata.
SensorReading = individual timestamped measurement (TimescaleDB hypertable).
"""
import uuid
import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Float, DateTime, Boolean,
    Text, Enum as SAEnum, Integer, ForeignKey
)
from sqlalchemy.dialects.postgresql import UUID
from geoalchemy2 import Geometry
from sqlalchemy.orm import relationship
from app.database.session import Base


class StationStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"
    maintenance = "maintenance"
    offline = "offline"


class Station(Base):
    __tablename__ = "stations"

    id = Column(String(50), primary_key=True)       # e.g. "PB001"
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    city = Column(String(150), nullable=True)
    district = Column(String(150), nullable=True)
    state = Column(String(100), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    geom = Column(Geometry(geometry_type="POINT", srid=4326), nullable=True)
    status = Column(SAEnum(StationStatus), nullable=False, default=StationStatus.active)
    firmware_version = Column(String(50), nullable=True)
    last_seen = Column(DateTime(timezone=True), nullable=True)
    is_simulated = Column(Boolean, default=False)   # True for demo/test stations
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    readings = relationship("SensorReading", back_populates="station", lazy="select")


class SensorReading(Base):
    """
    TimescaleDB hypertable — partitioned by time.
    Migration will call SELECT create_hypertable('sensor_readings', 'recorded_at').
    """
    __tablename__ = "sensor_readings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    station_id = Column(String(50), ForeignKey("stations.id", ondelete="CASCADE"), nullable=False)
    recorded_at = Column(DateTime(timezone=True), primary_key=True, nullable=False)   # hypertable partition key
    temperature = Column(Float, nullable=True)      # °C
    humidity = Column(Float, nullable=True)         # %
    pressure = Column(Float, nullable=True)         # hPa
    rain = Column(Boolean, nullable=True)
    rain_mm = Column(Float, nullable=True)          # mm/hr
    wind_speed = Column(Float, nullable=True)       # km/h
    wind_direction = Column(Float, nullable=True)   # degrees
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    station = relationship("Station", back_populates="readings")
