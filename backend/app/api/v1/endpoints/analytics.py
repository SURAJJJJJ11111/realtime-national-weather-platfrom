"""
Analytics endpoint — all statistics derived from actual DB records.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, case

from app.database.session import get_db
from app.models.weather_event import WeatherEvent
from app.models.weather_report import WeatherReport
from app.models.station import Station, SensorReading

router = APIRouter()


@router.get("/summary", summary="High-level platform statistics")
def analytics_summary(db: Session = Depends(get_db)):
    total_events = db.query(func.count(WeatherEvent.id)).scalar()
    verified_events = db.query(func.count(WeatherEvent.id)).filter(
        WeatherEvent.verification_status == "accepted"
    ).scalar()
    pending_events = db.query(func.count(WeatherEvent.id)).filter(
        WeatherEvent.verification_status == "pending"
    ).scalar()
    flagged_events = db.query(func.count(WeatherEvent.id)).filter(
        WeatherEvent.verification_status == "flagged"
    ).scalar()

    total_reports = db.query(func.count(WeatherReport.id)).scalar()
    citizen_reports = db.query(func.count(WeatherReport.id)).filter(
        WeatherReport.source_type == "citizen"
    ).scalar()

    active_stations = db.query(func.count(Station.id)).filter(
        Station.status == "active"
    ).scalar()

    return {
        "events": {
            "total": total_events,
            "verified": verified_events,
            "pending": pending_events,
            "flagged": flagged_events,
        },
        "reports": {
            "total": total_reports,
            "citizen": citizen_reports,
        },
        "stations": {
            "active": active_stations,
        },
    }


@router.get("/events", summary="Event breakdown by category and state")
def analytics_events(db: Session = Depends(get_db)):
    # Count by category
    by_category = (
        db.query(WeatherEvent.category, func.count(WeatherEvent.id).label("count"))
        .group_by(WeatherEvent.category)
        .all()
    )
    # Count by state (top 10)
    by_state = (
        db.query(WeatherEvent.state, func.count(WeatherEvent.id).label("count"))
        .group_by(WeatherEvent.state)
        .order_by(func.count(WeatherEvent.id).desc())
        .limit(10)
        .all()
    )
    return {
        "by_category": [{"category": r.category, "count": r.count} for r in by_category],
        "by_state": [{"state": r.state, "count": r.count} for r in by_state],
    }


@router.get("/rainfall", summary="Rainfall trend from sensor readings")
def analytics_rainfall(db: Session = Depends(get_db)):
    # Aggregate daily rainfall readings
    rows = (
        db.query(
            func.date_trunc("day", SensorReading.recorded_at).label("day"),
            func.avg(SensorReading.rain_mm).label("avg_rain_mm"),
            func.count(SensorReading.id).label("readings"),
        )
        .filter(SensorReading.rain_mm.isnot(None))
        .group_by(func.date_trunc("day", SensorReading.recorded_at))
        .order_by(func.date_trunc("day", SensorReading.recorded_at).desc())
        .limit(30)
        .all()
    )
    return {
        "trend": [
            {"date": str(r.day)[:10], "avg_rain_mm": round(r.avg_rain_mm, 2), "readings": r.readings}
            for r in rows
        ]
    }


@router.get("/flood-risk", summary="Current flood risk summary by state")
def analytics_flood_risk(db: Session = Depends(get_db)):
    """
    Derives flood risk from active flood/rainfall events.
    Risk prediction (ML model) will be integrated in Phase 7.
    """
    high_risk = (
        db.query(WeatherEvent.state, func.count(WeatherEvent.id).label("active_events"))
        .filter(
            WeatherEvent.category.in_(["Flood", "Rainfall"]),
            WeatherEvent.verification_status == "accepted",
            WeatherEvent.is_active == True,
            WeatherEvent.severity >= 3,
        )
        .group_by(WeatherEvent.state)
        .order_by(func.count(WeatherEvent.id).desc())
        .all()
    )
    return {
        "flood_risk_by_state": [
            {
                "state": r.state,
                "active_events": r.active_events,
                "risk_level": "high" if r.active_events >= 3 else "moderate" if r.active_events >= 1 else "low",
            }
            for r in high_risk
        ],
        "note": "Risk derived from active verified events. ML-based risk prediction available in Phase 7.",
    }
