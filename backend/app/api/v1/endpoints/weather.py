"""
Weather events endpoint — public-facing read-only API.
"""
import json
import math
import os
import time
import uuid
from datetime import date, datetime, time as dt_time, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, or_

from app.database.session import get_db
from app.models.alert import Alert
from app.models.station import SensorReading, Station
from app.models.verification import VerificationResult
from app.models.weather_event import WeatherEvent
from app.models.weather_report import WeatherReport
from app.models.weather_api_reading import WeatherApiReading
from app.schemas.weather import WeatherEventDetailOut, WeatherEventOut, WeatherEventList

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


def _is_demo_title(title: Optional[str]) -> bool:
    return bool(title and title.strip().upper().startswith("[DEMO]"))


def _event_source_breakdown(db: Session, event: WeatherEvent) -> dict[str, int]:
    rows = (
        db.query(WeatherReport.source_type, func.count(WeatherReport.id))
        .filter(WeatherReport.event_id == event.id)
        .group_by(WeatherReport.source_type)
        .all()
    )
    breakdown = {"citizen": 0, "iot": 0, "api": 0, "social": 0}
    for stype, cnt in rows:
        key = stype.value if hasattr(stype, "value") else str(stype)
        breakdown[key] = int(cnt)

    if not _is_demo_title(event.title):
        api_match = (
            db.query(WeatherApiReading.id)
            .filter(
                WeatherApiReading.provider != "simulated",
                WeatherApiReading.latitude.between(event.latitude - 0.6, event.latitude + 0.6),
                WeatherApiReading.longitude.between(event.longitude - 0.6, event.longitude + 0.6),
            )
            .first()
        )
        if api_match and breakdown["api"] == 0:
            breakdown["api"] = 1

        real_iot = (
            db.query(SensorReading.id)
            .join(Station, Station.id == SensorReading.station_id)
            .filter(
                Station.is_simulated == False,
                Station.latitude.between(event.latitude - 0.6, event.latitude + 0.6),
                Station.longitude.between(event.longitude - 0.6, event.longitude + 0.6),
            )
            .first()
        )
        if real_iot and breakdown["iot"] == 0:
            breakdown["iot"] = 1

    return breakdown


@router.get("/events", response_model=WeatherEventList, summary="List weather events")
def list_events(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=500),
    state: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None, description="pending|accepted|flagged|rejected"),
    min_severity: Optional[int] = Query(None, ge=1, le=5),
    severity: Optional[int] = Query(None, ge=1, le=5),
    search: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    include_demo: bool = Query(False, description="Include explicitly labeled [DEMO] events"),
    db: Session = Depends(get_db),
):
    base_q = db.query(WeatherEvent).filter(
        or_(WeatherEvent.severity < 4, WeatherEvent.verification_status == "accepted")
    )
    demo_available = base_q.filter(WeatherEvent.title.ilike("[DEMO]%")).count()

    mode_q = base_q if include_demo else base_q.filter(~WeatherEvent.title.ilike("[DEMO]%"))
    summary = {
        "total": mode_q.count(),
        "verified": mode_q.filter(WeatherEvent.verification_status == "accepted").count(),
        "pending": mode_q.filter(WeatherEvent.verification_status == "pending").count(),
        "rejected": mode_q.filter(WeatherEvent.verification_status.in_(["rejected", "flagged"])).count(),
        "demo_available": demo_available,
    }

    query = mode_q
    if state:
        query = query.filter(WeatherEvent.state.ilike(f"%{state}%"))
    if district:
        query = query.filter(
            or_(WeatherEvent.district.ilike(f"%{district}%"), WeatherEvent.city.ilike(f"%{district}%"))
        )
    if category:
        query = query.filter(WeatherEvent.category == category)
    if verification_status:
        query = query.filter(WeatherEvent.verification_status == verification_status)
    if severity is not None:
        query = query.filter(WeatherEvent.severity == severity)
    elif min_severity is not None:
        query = query.filter(WeatherEvent.severity >= min_severity)
    if search:
        pat = f"%{search.strip()}%"
        query = query.filter(or_(WeatherEvent.title.ilike(pat), WeatherEvent.description.ilike(pat)))
    if date_from:
        query = query.filter(WeatherEvent.created_at >= datetime.combine(date_from, dt_time.min, tzinfo=timezone.utc))
    if date_to:
        query = query.filter(WeatherEvent.created_at <= datetime.combine(date_to, dt_time.max, tzinfo=timezone.utc))

    total = query.count()
    pages = math.ceil(total / page_size) if total > 0 else 1
    rows = query.order_by(desc(WeatherEvent.created_at)).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    items = []
    for ev in rows:
        out = WeatherEventOut.model_validate(ev)
        out.is_demo = _is_demo_title(ev.title)
        out.source_breakdown = _event_source_breakdown(db, ev)
        items.append(out)

    return WeatherEventList(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
        summary=summary,
    )


@router.get("/events/{event_id}", response_model=WeatherEventDetailOut, summary="Get event by ID with evidence")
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

    reports = (
        db.query(WeatherReport)
        .filter(WeatherReport.event_id == event.id)
        .order_by(desc(WeatherReport.created_at))
        .limit(50)
        .all()
    )
    citizen_reports = []
    verification_history = []
    for rep in reports:
        stype = rep.source_type.value if hasattr(rep.source_type, "value") else str(rep.source_type)
        vstat = rep.verification_status.value if hasattr(rep.verification_status, "value") else str(rep.verification_status)
        citizen_reports.append({
            "id": str(rep.id),
            "title": rep.title,
            "description": rep.description,
            "source_type": stype,
            "verification_status": vstat,
            "credibility_score": rep.credibility_score,
            "created_at": rep.created_at.isoformat() if rep.created_at else None,
        })
        vr = db.query(VerificationResult).filter(VerificationResult.report_id == rep.id).first()
        if vr:
            verification_history.append({
                "id": str(vr.id),
                "report_id": str(rep.id),
                "credibility_score": vr.credibility_score,
                "text_score": vr.text_score,
                "source_reliability_score": vr.source_reliability_score,
                "location_consistency_score": vr.location_consistency_score,
                "physical_plausibility_score": vr.physical_plausibility_score,
                "outcome": vr.outcome,
                "explanation": vr.explanation,
                "api_reference_temp": vr.api_reference_temp,
                "reviewed_by_human": bool(vr.reviewed_by_human),
                "created_at": vr.created_at.isoformat() if vr.created_at else None,
            })

    nearby_stations = (
        db.query(Station)
        .filter(
            Station.latitude.between(event.latitude - 1.0, event.latitude + 1.0),
            Station.longitude.between(event.longitude - 1.0, event.longitude + 1.0),
        )
        .all()
    )
    iot_readings = []
    for st in nearby_stations:
        sr = (
            db.query(SensorReading)
            .filter(SensorReading.station_id == st.id)
            .order_by(desc(SensorReading.recorded_at))
            .first()
        )
        if sr:
            iot_readings.append({
                "station_id": st.id,
                "station_name": st.name,
                "city": st.city,
                "state": st.state,
                "is_simulated": bool(st.is_simulated),
                "temperature": sr.temperature,
                "humidity": sr.humidity,
                "pressure": sr.pressure,
                "rain_mm": sr.rain_mm,
                "recorded_at": sr.recorded_at.isoformat() if sr.recorded_at else None,
            })

    api_rows = (
        db.query(WeatherApiReading)
        .filter(
            WeatherApiReading.provider != "simulated",
            WeatherApiReading.latitude.between(event.latitude - 0.6, event.latitude + 0.6),
            WeatherApiReading.longitude.between(event.longitude - 0.6, event.longitude + 0.6),
        )
        .order_by(desc(WeatherApiReading.recorded_at))
        .limit(3)
        .all()
    )
    api_readings = [
        {
            "provider": ar.provider,
            "city": ar.city,
            "state": ar.state,
            "temperature": ar.temperature,
            "humidity": ar.humidity,
            "pressure": ar.pressure,
            "wind_speed": ar.wind_speed,
            "rain_1h": ar.rain_1h,
            "weather_condition": ar.weather_condition,
            "recorded_at": ar.recorded_at.isoformat() if ar.recorded_at else None,
        }
        for ar in api_rows
    ]

    linked_alert_rows = (
        db.query(Alert)
        .filter(Alert.event_id == event.id)
        .order_by(desc(Alert.created_at))
        .all()
    )
    linked_alerts = [
        {
            "id": str(al.id),
            "title": al.title,
            "severity": al.severity.value if hasattr(al.severity, "value") else str(al.severity),
            "level": _map_alert_level(al.severity.value if hasattr(al.severity, "value") else str(al.severity)),
            "source_type": _classify_alert_source(al.title),
            "is_active": bool(al.is_active),
            "created_at": al.created_at.isoformat() if al.created_at else None,
            "expires_at": al.expires_at.isoformat() if al.expires_at else None,
        }
        for al in linked_alert_rows
    ]

    breakdown = _event_source_breakdown(db, event)
    if _is_demo_title(event.title):
        issued_by = "NWIP Demo Seeder"
        data_source = "Synthetic Demo Dataset ([DEMO])"
    elif any(al["source_type"] == "official_imd" for al in linked_alerts):
        issued_by = "India Meteorological Department (IMD)"
        data_source = "Official IMD Warning Feed"
    elif breakdown.get("citizen", 0) > 0 and breakdown.get("iot", 0) > 0:
        issued_by = "NWIP Multi-Source Verification Pipeline"
        data_source = "Citizen Reports + Hardware IoT + OpenWeatherMap"
    elif breakdown.get("citizen", 0) > 0:
        issued_by = "NWIP Citizen Verification Pipeline"
        data_source = "Citizen Report + OpenWeatherMap / Climatology"
    elif breakdown.get("api", 0) > 0:
        issued_by = "NWIP Automated Advisory Engine"
        data_source = "Live OpenWeatherMap API (Threshold-Validated)"
    else:
        issued_by = "NWIP Processing Pipeline"
        data_source = "Multi-Source Observation"

    out = WeatherEventDetailOut.model_validate(event)
    out.is_demo = _is_demo_title(event.title)
    out.source_breakdown = breakdown
    out.issued_by = issued_by
    out.data_source = data_source
    out.linked_alerts = linked_alerts
    if not out.risk_level and api_readings:
        try:
            import sys
            _ai_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "..", "ai-engine"))
            if _ai_path not in sys.path:
                sys.path.insert(0, _ai_path)
            from risk_prediction.predictor import WeatherRiskPredictor
            ar0 = api_readings[0]
            if ar0.get("temperature") is not None:
                pred = WeatherRiskPredictor().predict(
                    temperature_c=float(ar0["temperature"]),
                    humidity_pct=float(ar0.get("humidity") or 60.0),
                    precipitation_mm=float(ar0.get("rain_1h") or 0.0),
                    wind_speed_kmh=float(ar0.get("wind_speed") or 10.0),
                    surface_pressure_hpa=float(ar0.get("pressure") or 1013.0),
                )
                out.risk_level = pred["risk_level"]
        except Exception:
            pass
    out.citizen_reports = citizen_reports
    out.verification_history = verification_history
    out.iot_readings = iot_readings
    out.api_readings = api_readings
    return out


def _map_alert_level(sev_str: str) -> str:
    s = sev_str.lower()
    if s in ("critical",):
        return "Critical"
    if s in ("high", "warning"):
        return "Warning"
    return "Watch"


def _classify_alert_source(title: str) -> str:
    t = title.strip().upper()
    if t.startswith("[DEMO]"):
        return "demo"
    if t.startswith("[IMD]") or "OFFICIAL IMD" in t:
        return "official_imd"
    return "platform_advisory"


@router.get("/alerts", summary="List weather alerts and platform advisories")
def list_alerts(
    status: str = Query("active", pattern="^(active|expired|all)$"),
    severity: Optional[str] = Query(None, description="Critical|Warning|Watch"),
    include_demo: bool = Query(False, description="Include explicitly labeled [DEMO] alerts"),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    demo_available = db.query(Alert).filter(Alert.title.ilike("[DEMO]%")).count()

    mode_q = db.query(Alert) if include_demo else db.query(Alert).filter(~Alert.title.ilike("[DEMO]%"))
    all_rows = mode_q.order_by(desc(Alert.created_at)).limit(200).all()

    from app.services.live_weather_poller import load_all_india_districts
    dist_coords = {
        (d["state"].lower(), d["city"].lower()): (d["lat"], d["lon"])
        for d in load_all_india_districts()
    }

    counts = {"critical": 0, "warning": 0, "watch": 0, "active": 0, "expired": 0, "total": 0, "demo_available": demo_available}
    items = []
    for a in all_rows:
        sev_val = a.severity.value if hasattr(a.severity, "value") else str(a.severity)
        level = _map_alert_level(sev_val)
        exp = a.expires_at
        if exp and exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        is_expired = (not bool(a.is_active)) or (exp is not None and exp < now)

        counts["total"] += 1
        if is_expired:
            counts["expired"] += 1
        else:
            counts["active"] += 1
            if level == "Critical":
                counts["critical"] += 1
            elif level == "Warning":
                counts["warning"] += 1
            else:
                counts["watch"] += 1

        if status == "active" and is_expired:
            continue
        if status == "expired" and not is_expired:
            continue
        if severity and level.lower() != severity.lower():
            continue

        lat, lon = None, None
        if a.event_id:
            ev = db.query(WeatherEvent).filter(WeatherEvent.id == a.event_id).first()
            if ev:
                lat, lon = round(ev.latitude, 2), round(ev.longitude, 2)
        if lat is None and a.state and a.district:
            coords = dist_coords.get((a.state.lower(), a.district.lower()))
            if coords:
                lat, lon = round(coords[0], 2), round(coords[1], 2)

        src_type = _classify_alert_source(a.title)
        if src_type == "official_imd":
            issued_by = "India Meteorological Department (IMD)"
            data_source = "Official IMD Warning Feed"
        elif src_type == "demo":
            issued_by = "NWIP Demo Seeder"
            data_source = "Synthetic Demo Dataset ([DEMO])"
        else:
            issued_by = "NWIP Automated Advisory Engine"
            data_source = "Live OpenWeatherMap API (Threshold-Validated)"

        items.append({
            "id": str(a.id),
            "event_id": str(a.event_id) if a.event_id else None,
            "title": a.title,
            "message": a.message,
            "severity": sev_val,
            "level": level,
            "state": a.state,
            "district": a.district,
            "is_active": bool(a.is_active) and not is_expired,
            "is_expired": is_expired,
            "is_demo": _is_demo_title(a.title),
            "source_type": src_type,
            "issued_by": issued_by,
            "data_source": data_source,
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "expires_at": a.expires_at.isoformat() if a.expires_at else None,
            "latitude": lat,
            "longitude": lon,
        })

    return {"items": items, "counts": counts}


_API_READINGS_CACHE: dict = {"ts": 0.0, "payload": None}


@router.get("/api-readings", summary="Latest real weather API readings per district/city")
def latest_api_readings(db: Session = Depends(get_db)):
    """Return the most recent non-simulated API reading per (city, state) with 30s cache."""
    now_mono = time.monotonic()
    if _API_READINGS_CACHE["payload"] is not None and (now_mono - _API_READINGS_CACHE["ts"]) < 30.0:
        return _API_READINGS_CACHE["payload"]

    rows = (
        db.query(WeatherApiReading)
        .filter(WeatherApiReading.provider != "simulated")
        .distinct(WeatherApiReading.city, WeatherApiReading.state)
        .order_by(WeatherApiReading.city, WeatherApiReading.state, desc(WeatherApiReading.recorded_at))
        .all()
    )
    latest = []
    last_updated_at: Optional[str] = None
    max_ts = None
    for r in rows:
        ts = r.fetched_at or r.recorded_at
        if ts and (max_ts is None or ts > max_ts):
            max_ts = ts
        latest.append({
            "id": str(r.id),
            "provider": r.provider,
            "city": r.city,
            "state": r.state,
            "latitude": round(r.latitude, 4) if r.latitude is not None else None,
            "longitude": round(r.longitude, 4) if r.longitude is not None else None,
            "temperature": r.temperature,
            "feels_like": r.feels_like,
            "humidity": r.humidity,
            "pressure": r.pressure,
            "wind_speed": r.wind_speed,
            "rain_1h": r.rain_1h,
            "weather_condition": r.weather_condition,
            "weather_description": r.weather_description,
            "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
            "fetched_at": r.fetched_at.isoformat() if r.fetched_at else None,
        })

    if max_ts is not None:
        last_updated_at = max_ts.isoformat()

    from app.services.live_weather_poller import get_owm_quota_usage, load_all_india_districts
    catalog_total = len(load_all_india_districts())
    quota = get_owm_quota_usage(db)
    payload = {
        "readings": latest,
        "total": len(latest),
        "catalog_total": catalog_total,
        "last_updated_at": last_updated_at,
        "quota": quota,
    }
    _API_READINGS_CACHE["ts"] = now_mono
    _API_READINGS_CACHE["payload"] = payload
    return payload


@router.post("/refresh-live", summary="Trigger an immediate OpenWeatherMap refresh across India")
def refresh_live_readings(state: Optional[str] = Query(None, description="Optional state filter")):
    """Fetch fresh live readings from OpenWeatherMap (enforces 45/min, 25k/24h, 15-min cache)."""
    from app.services.live_weather_poller import poll_openweathermap_all_india
    stored = poll_openweathermap_all_india(batch_size=45, stale_minutes=15, state_filter=state)
    _API_READINGS_CACHE["ts"] = 0.0
    _API_READINGS_CACHE["payload"] = None
    return {"status": "ok", "readings_stored": stored}


_HISTORICAL_CACHE: dict = {"mtime": None, "data": None}


def _load_historical_comparison() -> Optional[dict]:
    candidates = [
        "/ai-engine/data/historical_comparison.json",
        os.path.abspath(
            os.path.join(
                os.path.dirname(__file__),
                "..", "..", "..", "..", "..", "ai-engine", "data", "historical_comparison.json",
            )
        ),
    ]
    for path in candidates:
        if os.path.exists(path):
            mtime = os.path.getmtime(path)
            if _HISTORICAL_CACHE["data"] is not None and _HISTORICAL_CACHE["mtime"] == mtime:
                return _HISTORICAL_CACHE["data"]
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            _HISTORICAL_CACHE["mtime"] = mtime
            _HISTORICAL_CACHE["data"] = data
            return data
    return None


@router.get(
    "/historical-comparison",
    summary="Historical weather comparison (NASA POWER vs Open-Meteo, 2015-2024)",
)
def historical_comparison(
    city: Optional[str] = Query(None, description="City name (e.g. Delhi, Mumbai)"),
    year: Optional[int] = Query(None, ge=2015, le=2024, description="Optional year filter (2015-2024)"),
):
    """
    Returns historical gridded climatology & monthly/annual comparison between
    NASA POWER and Open-Meteo (2015-2024). Clearly marked as historical data,
    distinct from live OpenWeatherMap / IoT station readings.
    """
    data = _load_historical_comparison()
    if data is None:
        return {
            "available": False,
            "is_historical": True,
            "message": "Historical comparison dataset not yet generated. Run experiments/fetch_nasa_power.py.",
            "sources": {},
            "cities": [],
            "selected_city": city or "Delhi",
            "monthly_comparison": [],
            "annual_comparison": [],
            "cross_source_metrics": {},
        }

    cities = data.get("cities", [])
    selected_city = city if city in cities else (cities[0] if cities else "Delhi")
    city_data = data.get("by_city", {}).get(selected_city, {})

    monthly = city_data.get("monthly_climatology", [])
    if year is not None:
        monthly = city_data.get("monthly_by_year", {}).get(str(year), monthly)

    return {
        "available": True,
        "is_historical": True,
        "data_category": "historical_gridded_reference",
        "sources": data.get("sources", {}),
        "cities": cities,
        "selected_city": selected_city,
        "selected_year": year,
        "monthly_comparison": monthly,
        "annual_comparison": city_data.get("annual_summary", []),
        "cross_source_metrics": {
            "overall": data.get("overall_cross_source", {}),
            "city": city_data.get("cross_source_metrics", {}),
        },
    }
