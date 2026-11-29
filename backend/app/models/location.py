"""
Location master table — reusable across events and reports.
Uses PostGIS geometry for spatial queries.
"""
import uuid
from sqlalchemy import Column, String, Float, DateTime
from sqlalchemy.dialects.postgresql import UUID
from geoalchemy2 import Geometry
from datetime import datetime, timezone
from app.database.session import Base


class Location(Base):
    __tablename__ = "locations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    city = Column(String(150), nullable=True)
    district = Column(String(150), nullable=True)
    state = Column(String(100), nullable=False)
    country = Column(String(100), nullable=False, default="India")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    # PostGIS point geometry (SRID 4326 = WGS84)
    geom = Column(Geometry(geometry_type="POINT", srid=4326), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
