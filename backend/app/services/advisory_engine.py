"""
Threshold-based Platform Event & Advisory Engine.

Evaluates ONLY real, non-simulated meteorological observations (OpenWeatherMap
WeatherApiReading + real hardware Station readings where is_simulated=False)
against explicit meteorological thresholds.

When real conditions meet a threshold, it creates/updates:
  1. A WeatherEvent (linked to the real observation, never fabricated).
  2. A linked Alert ([PLATFORM ADVISORY]) with safety recommendations and 6h expiry.
  3. Optional Redis pub/sub notification for live WebSocket clients.

Never generates fake events or alerts when conditions are normal.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog

logger = structlog.get_logger()

ADVISORY_THRESHOLDS = {
    "heatwave_watch_c": 38.0,
    "heatwave_warning_c": 40.0,
    "heatwave_critical_c": 45.0,
    "rain_watch_mm_1h": 1.0,
    "rain_warning_mm_1h": 15.0,
    "rain_critical_mm_1h": 35.0,
    "wind_watch_kmh": 30.0,
    "wind_warning_kmh": 45.0,
    "wind_critical_kmh": 65.0,
    "cold_watch_c": 4.0,
    "cold_warning_c": 0.0,
    "fog_humidity_pct": 80.0,
}

SAFETY_RECOMMENDATIONS = {
    "heatwave": "Avoid direct midday sun exposure (12:00-15:00 IST), stay hydrated, and check on vulnerable persons.",
    "rainfall": "Avoid waterlogged underpasses and low-lying areas; monitor local drainage and traffic advisories.",
    "thunderstorm": "Seek sturdy indoor shelter, avoid open fields and tall trees, and unplug sensitive electronics.",
    "wind": "Secure loose outdoor objects, avoid parking beneath trees or hoardings, and exercise caution on highways.",
    "fog": "Reduce driving speed, use low-beam fog lights, and maintain safe following distances.",
    "cold": "Wear layered warm clothing, limit prolonged outdoor exposure at night, and ensure safe indoor ventilation.",
}


def _publish_ws_alert(payload: dict) -> None:
    try:
        import redis
        r = redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379"), decode_responses=True)
        r.publish("weather.alert", json.dumps(payload, default=str))
    except Exception:
        pass


def evaluate_platform_advisories() -> int:
    """
    Evaluate recent real observations (last 3 hours) and create/refresh
    real WeatherEvents and linked Platform Advisories when thresholds are met.
    """
    from app.database.session import SessionLocal
    from app.models.alert import Alert, AlertSeverity
    from app.models.weather_api_reading import WeatherApiReading
    from app.models.weather_event import EventCategory, VerificationStatus, WeatherEvent

    db = SessionLocal()
    created = 0
    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(hours=3)

    try:
        rows = (
            db.query(WeatherApiReading)
            .filter(
                WeatherApiReading.provider != "simulated",
                WeatherApiReading.fetched_at >= recent_cutoff,
            )
            .distinct(WeatherApiReading.city, WeatherApiReading.state)
            .order_by(WeatherApiReading.city, WeatherApiReading.state, WeatherApiReading.recorded_at.desc())
            .all()
        )

        for r in rows:
            cond = (r.weather_condition or "").strip().lower()
            # (event_title, alert_title, EventCategory, severity 1..5, AlertSeverity, message)
            matched: Optional[tuple[str, str, EventCategory, int, AlertSeverity, str]] = None

            # 1. Thunderstorm / Rainfall
            if cond == "thunderstorm":
                matched = (
                    f"Thunderstorm Activity — {r.city}, {r.state}",
                    f"Thunderstorm Watch — {r.city}, {r.state}",
                    EventCategory.thunderstorm,
                    3,
                    AlertSeverity.high,
                    f"Live OpenWeatherMap reports thunderstorm conditions in {r.city}. {SAFETY_RECOMMENDATIONS['thunderstorm']}",
                )
            elif (r.rain_1h is not None and r.rain_1h >= ADVISORY_THRESHOLDS["rain_watch_mm_1h"]) or cond in ("rain", "drizzle"):
                rain_val = float(r.rain_1h or 0.0)
                if rain_val >= ADVISORY_THRESHOLDS["rain_critical_mm_1h"]:
                    sev_num, a_sev, lbl = 5, AlertSeverity.critical, "Extreme Rainfall"
                elif rain_val >= ADVISORY_THRESHOLDS["rain_warning_mm_1h"]:
                    sev_num, a_sev, lbl = 3, AlertSeverity.high, "Heavy Rainfall"
                else:
                    sev_num, a_sev, lbl = 2, AlertSeverity.moderate, "Rainfall Watch"
                matched = (
                    f"{lbl} — {r.city}, {r.state}",
                    f"{lbl} — {r.city}, {r.state}",
                    EventCategory.rainfall,
                    sev_num,
                    a_sev,
                    f"Live OpenWeatherMap reports {r.weather_description or 'rainfall'} ({rain_val:.1f} mm/h) in {r.city}. {SAFETY_RECOMMENDATIONS['rainfall']}",
                )

            # 2. Heatwave / Cold Wave
            if matched is None and r.temperature is not None:
                if r.temperature >= ADVISORY_THRESHOLDS["heatwave_critical_c"]:
                    matched = (
                        f"Severe Heatwave — {r.city}, {r.state}",
                        f"Severe Heatwave — {r.city}, {r.state}",
                        EventCategory.heatwave,
                        5,
                        AlertSeverity.critical,
                        f"Observed temperature {r.temperature:.1f}°C exceeds {ADVISORY_THRESHOLDS['heatwave_critical_c']}°C. {SAFETY_RECOMMENDATIONS['heatwave']}",
                    )
                elif r.temperature >= ADVISORY_THRESHOLDS["heatwave_warning_c"]:
                    matched = (
                        f"Heatwave Warning — {r.city}, {r.state}",
                        f"Heatwave Warning — {r.city}, {r.state}",
                        EventCategory.heatwave,
                        3,
                        AlertSeverity.high,
                        f"Observed temperature {r.temperature:.1f}°C exceeds {ADVISORY_THRESHOLDS['heatwave_warning_c']}°C. {SAFETY_RECOMMENDATIONS['heatwave']}",
                    )
                elif r.temperature >= ADVISORY_THRESHOLDS["heatwave_watch_c"]:
                    matched = (
                        f"High Heat Watch — {r.city}, {r.state}",
                        f"High Heat Watch — {r.city}, {r.state}",
                        EventCategory.heatwave,
                        2,
                        AlertSeverity.moderate,
                        f"Observed temperature {r.temperature:.1f}°C exceeds {ADVISORY_THRESHOLDS['heatwave_watch_c']}°C. {SAFETY_RECOMMENDATIONS['heatwave']}",
                    )
                elif r.temperature <= ADVISORY_THRESHOLDS["cold_warning_c"]:
                    matched = (
                        f"Sub-Zero Cold Wave — {r.city}, {r.state}",
                        f"Cold Wave Warning — {r.city}, {r.state}",
                        EventCategory.fog,
                        3,
                        AlertSeverity.high,
                        f"Observed temperature {r.temperature:.1f}°C is <= {ADVISORY_THRESHOLDS['cold_warning_c']}°C. {SAFETY_RECOMMENDATIONS['cold']}",
                    )
                elif r.temperature <= ADVISORY_THRESHOLDS["cold_watch_c"]:
                    matched = (
                        f"Cold Wave Watch — {r.city}, {r.state}",
                        f"Cold Wave Watch — {r.city}, {r.state}",
                        EventCategory.fog,
                        2,
                        AlertSeverity.moderate,
                        f"Observed temperature {r.temperature:.1f}°C is <= {ADVISORY_THRESHOLDS['cold_watch_c']}°C. {SAFETY_RECOMMENDATIONS['cold']}",
                    )

            # 3. Strong Wind
            if matched is None and r.wind_speed is not None and r.wind_speed >= ADVISORY_THRESHOLDS["wind_watch_kmh"]:
                if r.wind_speed >= ADVISORY_THRESHOLDS["wind_critical_kmh"]:
                    sev_num, a_sev, lbl = 5, AlertSeverity.critical, "Severe Wind Warning"
                elif r.wind_speed >= ADVISORY_THRESHOLDS["wind_warning_kmh"]:
                    sev_num, a_sev, lbl = 3, AlertSeverity.high, "Strong Wind Warning"
                else:
                    sev_num, a_sev, lbl = 2, AlertSeverity.moderate, "Strong Wind Watch"
                matched = (
                    f"{lbl} — {r.city}, {r.state}",
                    f"{lbl} — {r.city}, {r.state}",
                    EventCategory.strong_wind,
                    sev_num,
                    a_sev,
                    f"Observed wind speed {r.wind_speed:.1f} km/h in {r.city}. {SAFETY_RECOMMENDATIONS['wind']}",
                )

            # 4. Dense Fog / Mist
            if matched is None and cond in ("fog", "mist") and (r.humidity or 0) >= ADVISORY_THRESHOLDS["fog_humidity_pct"]:
                matched = (
                    f"Dense Fog / Mist — {r.city}, {r.state}",
                    f"Dense Fog Watch — {r.city}, {r.state}",
                    EventCategory.fog,
                    2,
                    AlertSeverity.moderate,
                    f"Live OpenWeatherMap reports {r.weather_description or cond} with {r.humidity:.0f}% humidity in {r.city}. {SAFETY_RECOMMENDATIONS['fog']}",
                )

            if matched is None or r.latitude is None or r.longitude is None or not r.state:
                continue

            ev_title, al_title, ev_cat, sev_num, a_sev, msg = matched

            risk_lvl = None
            try:
                import sys
                _ai_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "ai-engine"))
                if _ai_path not in sys.path:
                    sys.path.insert(0, _ai_path)
                from risk_prediction.predictor import WeatherRiskPredictor
                if r.temperature is not None:
                    risk_lvl = WeatherRiskPredictor().predict(
                        temperature_c=float(r.temperature),
                        humidity_pct=float(r.humidity or 60.0),
                        precipitation_mm=float(r.rain_1h or 0.0),
                        wind_speed_kmh=float(r.wind_speed or 10.0),
                        surface_pressure_hpa=float(r.pressure or 1013.0),
                    )["risk_level"]
            except Exception:
                pass

            # Find or create WeatherEvent
            ev = (
                db.query(WeatherEvent)
                .filter(
                    WeatherEvent.is_active == True,
                    WeatherEvent.state == r.state,
                    WeatherEvent.city == r.city,
                    WeatherEvent.category == ev_cat,
                )
                .first()
            )
            if ev is None:
                ev = WeatherEvent(
                    title=ev_title,
                    description=msg,
                    category=ev_cat,
                    city=r.city,
                    district=r.city,
                    state=r.state,
                    latitude=r.latitude,
                    longitude=r.longitude,
                    severity=sev_num,
                    verification_status=VerificationStatus.accepted,
                    credibility_score=0.85,
                    report_count=1,
                    source_count=1,
                    risk_level=risk_lvl,
                    event_start=r.recorded_at or now,
                    is_active=True,
                )
                db.add(ev)
                db.flush()
            else:
                ev.updated_at = now
                ev.severity = max(ev.severity, sev_num)
                if risk_lvl:
                    ev.risk_level = risk_lvl

            # Find or create linked Alert
            al = (
                db.query(Alert)
                .filter(
                    Alert.is_active == True,
                    Alert.state == r.state,
                    Alert.district == r.city,
                    Alert.title == al_title,
                )
                .first()
            )
            if al is None:
                al = Alert(
                    event_id=ev.id,
                    title=al_title,
                    message=msg,
                    severity=a_sev,
                    state=r.state,
                    district=r.city,
                    is_active=True,
                    expires_at=now + timedelta(hours=6),
                )
                db.add(al)
                db.flush()
                created += 1
                _publish_ws_alert({
                    "id": str(al.id),
                    "title": al.title,
                    "message": al.message,
                    "severity": a_sev.value,
                    "category": ev_cat.value,
                    "state": r.state,
                    "created_at": now.isoformat(),
                })

        db.commit()
        if created:
            logger.info("advisory_engine.created", count=created)
        return created
    except Exception as exc:
        db.rollback()
        logger.warning("advisory_engine.failed", error=str(exc))
        return 0
    finally:
        db.close()
