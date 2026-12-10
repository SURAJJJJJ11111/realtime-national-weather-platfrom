"""
Stations endpoint — IoT station registration and data ingestion.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timedelta, timezone

from app.database.session import get_db
from app.models.station import Station, SensorReading
import structlog

router = APIRouter()
logger = structlog.get_logger()


class SensorPayload(BaseModel):
    """ESP32-compatible MQTT/HTTP payload."""
    station_id: str
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    pressure: Optional[float] = None
    rain: Optional[bool] = None
    rain_mm: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    timestamp: Optional[str] = None


class StationRegisterPayload(BaseModel):
    id: str
    name: str
    state: str
    city: Optional[str] = None
    district: Optional[str] = None
    latitude: float
    longitude: float
    is_simulated: bool = False


@router.post("/register", summary="Register a hardware or simulated IoT station")
def register_station(payload: StationRegisterPayload, db: Session = Depends(get_db)):
    existing = db.query(Station).filter(Station.id == payload.id).first()
    if existing:
        existing.name = payload.name
        existing.state = payload.state
        existing.city = payload.city
        existing.district = payload.district or payload.city
        existing.latitude = payload.latitude
        existing.longitude = payload.longitude
        existing.is_simulated = payload.is_simulated
        existing.status = "active"
        db.commit()
        return {"station_id": existing.id, "is_simulated": existing.is_simulated, "status": "updated"}

    station = Station(
        id=payload.id,
        name=payload.name,
        state=payload.state,
        city=payload.city,
        district=payload.district or payload.city,
        latitude=payload.latitude,
        longitude=payload.longitude,
        status="active",
        is_simulated=payload.is_simulated,
        last_seen=datetime.now(timezone.utc),
    )
    db.add(station)
    db.commit()
    logger.info("station.registered", station_id=station.id, is_simulated=station.is_simulated)
    return {"station_id": station.id, "is_simulated": station.is_simulated, "status": "created"}


@router.post("/data", summary="Ingest a sensor reading from an IoT station")
def ingest_sensor_data(payload: SensorPayload, db: Session = Depends(get_db)):
    station = db.query(Station).filter(Station.id == payload.station_id).first()
    if not station:
        raise HTTPException(status_code=404, detail=f"Station {payload.station_id} not registered")

    # Parse timestamp
    recorded_at = datetime.now(timezone.utc)
    if payload.timestamp:
        try:
            recorded_at = datetime.fromisoformat(payload.timestamp)
        except ValueError:
            pass

    reading = SensorReading(
        station_id=payload.station_id,
        recorded_at=recorded_at,
        temperature=payload.temperature,
        humidity=payload.humidity,
        pressure=payload.pressure,
        rain=payload.rain,
        rain_mm=payload.rain_mm,
        wind_speed=payload.wind_speed,
        wind_direction=payload.wind_direction,
    )
    station.last_seen = datetime.now(timezone.utc)

    db.add(reading)
    db.commit()
    db.refresh(reading)

    logger.info("sensor.reading_stored", station_id=payload.station_id)
    return {"reading_id": str(reading.id), "station_id": payload.station_id, "recorded_at": recorded_at.isoformat()}


@router.get("", summary="List all registered IoT stations")
def list_stations(db: Session = Depends(get_db)):
    stations = db.query(Station).order_by(Station.state).all()
    return {
        "stations": [
            {
                "id": s.id,
                "name": s.name,
                "state": s.state,
                "city": s.city,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "status": s.status,
                "is_simulated": s.is_simulated,
                "last_seen": s.last_seen.isoformat() if s.last_seen else None,
            }
            for s in stations
        ],
        "total": len(stations),
    }


@router.get("/{station_id}", summary="Get a single station with its latest reading and time-series")
def get_station(
    station_id: str,
    window: str = Query("24h", pattern="^(24h|7d)$"),
    db: Session = Depends(get_db),
):
    station = db.query(Station).filter(Station.id == station_id).first()
    if not station:
        raise HTTPException(status_code=404, detail="Station not found")

    cutoff = datetime.now(timezone.utc) - (timedelta(days=7) if window == "7d" else timedelta(hours=24))
    series = (
        db.query(SensorReading)
        .filter(SensorReading.station_id == station_id, SensorReading.recorded_at >= cutoff)
        .order_by(SensorReading.recorded_at.asc())
        .limit(200)
        .all()
    )
    latest = series[-1] if series else (
        db.query(SensorReading)
        .filter(SensorReading.station_id == station_id)
        .order_by(desc(SensorReading.recorded_at))
        .first()
    )

    return {
        "id": station.id,
        "name": station.name,
        "state": station.state,
        "city": station.city,
        "latitude": station.latitude,
        "longitude": station.longitude,
        "status": station.status,
        "is_simulated": station.is_simulated,
        "latest_reading": {
            "temperature": latest.temperature,
            "humidity": latest.humidity,
            "pressure": latest.pressure,
            "rain": latest.rain,
            "recorded_at": latest.recorded_at.isoformat(),
        } if latest else None,
        "readings": [
            {
                "temperature": r.temperature,
                "humidity": r.humidity,
                "pressure": r.pressure,
                "rain": r.rain,
                "rain_mm": r.rain_mm,
                "recorded_at": r.recorded_at.isoformat(),
            }
            for r in series
        ],
    }
