"""
Weather events endpoint — public-facing read-only API.
"""
import math
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_, and_

from app.database.session import get_db
from app.models.weather_event import WeatherEvent
from app.models.weather_api_reading import WeatherApiReading
from app.schemas.weather import WeatherEventOut, WeatherEventList

router = APIRouter()


@router.get("/current", summary="Current weather snapshot (from latest API readings)")
def current_weather(db: Session = Depends(get_db)):
    """Returns a summary of the most recent verified events per state."""
    events = (
        db.query(WeatherEvent)
        .filter(WeatherEvent.verification_status == "accepted", WeatherEvent.is_active == True)
        .order_by(desc(WeatherEvent.updated_at))
        .limit(10)
        .all()
    )
    return {"events": [WeatherEventOut.model_validate(e) for e in events], "count": len(events)}


@router.get("/events", response_model=WeatherEventList, summary="List weather events")
def list_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    state: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None, description="pending|accepted|flagged|rejected"),
    min_severity: Optional[int] = Query(None, ge=1, le=5),
    db: Session = Depends(get_db),
):
    query = db.query(WeatherEvent).filter(
        or_(WeatherEvent.severity < 4, WeatherEvent.verification_status == "accepted")
    )

    if state:
        query = query.filter(WeatherEvent.state.ilike(f"%{state}%"))
    if category:
        query = query.filter(WeatherEvent.category == category)
    if verification_status:
        query = query.filter(WeatherEvent.verification_status == verification_status)
    if min_severity:
        query = query.filter(WeatherEvent.severity >= min_severity)

    total = query.count()
    pages = math.ceil(total / page_size) if total > 0 else 1
    items = query.order_by(desc(WeatherEvent.created_at)).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return WeatherEventList(items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.get("/events/{event_id}", response_model=WeatherEventOut, summary="Get event by ID")
def get_event(event_id: uuid.UUID, db: Session = Depends(get_db)):
    event = (
        db.query(WeatherEvent)
        .filter(
            WeatherEvent.id == event_id,
            or_(WeatherEvent.severity < 4, WeatherEvent.verification_status == "accepted"),
        )
        .first()
    )
    if not event:
        raise HTTPException(status_code=404, detail="Weather event not found")
    return event


@router.get("/api-readings", summary="Latest real weather API readings per city")
def latest_api_readings(db: Session = Depends(get_db)):
    """Return the most recent non-simulated API reading per city."""
    rows = (
        db.query(WeatherApiReading)
        .filter(WeatherApiReading.provider != "simulated")
        .order_by(desc(WeatherApiReading.recorded_at))
        .limit(100)
        .all()
    )
    seen = set()
    latest = []
    for r in rows:
        key = r.city or ""
        if key in seen:
            continue
        seen.add(key)
        latest.append({
            "id": str(r.id),
            "provider": r.provider,
            "city": r.city,
            "state": r.state,
            "latitude": round(r.latitude, 2) if r.latitude is not None else None,
            "longitude": round(r.longitude, 2) if r.longitude is not None else None,
            "temperature": r.temperature,
            "feels_like": r.feels_like,
            "humidity": r.humidity,
            "pressure": r.pressure,
            "wind_speed": r.wind_speed,
            "rain_1h": r.rain_1h,
            "weather_condition": r.weather_condition,
            "weather_description": r.weather_description,
            "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
        })
    return {"readings": latest, "total": len(latest)}
