"""
Live OpenWeatherMap poller (all 724 Indian districts across 28 states + 8 UTs)
and simulated-station telemetry updater.

Free-tier rate-limit & quota protection:
  - Loads all 724 districts from backend/app/data/india_districts.json.
  - Uses a 60-minute freshness cache per district and caps each batch at
    45 API calls (safely below OpenWeatherMap's 60 calls/min and 1M calls/month).
  - Simulated station readings are ONLY generated for stations where is_simulated=True.
"""
from __future__ import annotations

import json
import os
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import requests
import structlog
from sqlalchemy import func

logger = structlog.get_logger()

_DISTRICTS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "india_districts.json",
)


def load_all_india_districts() -> list[dict[str, Any]]:
    if os.path.exists(_DISTRICTS_PATH):
        with open(_DISTRICTS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


ALL_INDIA_CITIES: list[dict[str, Any]] = load_all_india_districts()

_BASE_TEMP_BY_STATE = {
    "Rajasthan": 34.0,
    "Gujarat": 32.0,
    "Delhi": 26.0,
    "Punjab": 23.0,
    "Maharashtra": 29.0,
    "Tamil Nadu": 30.0,
}


MAX_CALLS_PER_MINUTE = 45       # Hard cap below OWM 60/min free-tier limit
MAX_CALLS_PER_24H = 25_000       # Hard cap (~750k/mo, safely below OWM 1M/mo limit)


def get_owm_quota_usage(db) -> dict[str, int]:
    """Return actual OWM API call counts in the last 60s and last 24h from DB."""
    from app.models.weather_api_reading import WeatherApiReading

    now = datetime.now(timezone.utc)
    calls_1m = (
        db.query(func.count(WeatherApiReading.id))
        .filter(
            WeatherApiReading.provider == "openweathermap",
            WeatherApiReading.fetched_at >= now - timedelta(seconds=60),
        )
        .scalar()
        or 0
    )
    calls_24h = (
        db.query(func.count(WeatherApiReading.id))
        .filter(
            WeatherApiReading.provider == "openweathermap",
            WeatherApiReading.fetched_at >= now - timedelta(hours=24),
        )
        .scalar()
        or 0
    )
    return {
        "calls_last_minute": int(calls_1m),
        "limit_per_minute": MAX_CALLS_PER_MINUTE,
        "calls_last_24h": int(calls_24h),
        "limit_per_24h": MAX_CALLS_PER_24H,
    }


def poll_openweathermap_all_india(
    batch_size: int = 45,
    stale_minutes: int = 60,
    state_filter: Optional[str] = None,
) -> int:
    """
    Fetch current weather for stale or unpopulated Indian districts from OpenWeatherMap
    within strict free-tier limits (<= 45 calls/min, <= 25,000 calls/24h, 60-min cache).
    """
    api_key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    if not api_key:
        logger.warning("live_poller.no_api_key", msg="OPENWEATHER_API_KEY not set; skipping live OWM poll")
        return 0

    districts = load_all_india_districts()
    if state_filter:
        sf = state_filter.strip().lower()
        districts = [d for d in districts if d["state"].lower() == sf]
    if not districts:
        return 0

    from app.database.session import SessionLocal
    from app.models.weather_api_reading import WeatherApiReading

    db = SessionLocal()
    stored = 0
    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(minutes=stale_minutes)

    try:
        quota = get_owm_quota_usage(db)
        rem_min = max(0, MAX_CALLS_PER_MINUTE - quota["calls_last_minute"])
        rem_24h = max(0, MAX_CALLS_PER_24H - quota["calls_last_24h"])
        allowed = min(batch_size, rem_min, rem_24h)
        if allowed <= 0:
            logger.info("live_poller.quota_guard_skip", **quota)
            return 0

        # Check last fetched_at per (city, state) to enforce cache TTL
        latest_rows = (
            db.query(
                WeatherApiReading.city,
                WeatherApiReading.state,
                func.max(WeatherApiReading.fetched_at).label("last_fetched"),
            )
            .filter(WeatherApiReading.provider == "openweathermap")
            .group_by(WeatherApiReading.city, WeatherApiReading.state)
            .all()
        )
        last_fetched_map: dict[tuple[str, str], datetime] = {}
        for row in latest_rows:
            if row.city and row.state and row.last_fetched:
                ts = row.last_fetched
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                last_fetched_map[(row.city.lower(), row.state.lower())] = ts

        # Prioritize unpopulated districts first, then oldest stale districts
        candidates: list[tuple[datetime, dict[str, Any]]] = []
        epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
        for d in districts:
            key = (d["city"].lower(), d["state"].lower())
            last_ts = last_fetched_map.get(key)
            if last_ts is None or last_ts < stale_cutoff:
                candidates.append((last_ts or epoch, d))

        if not candidates:
            return 0

        candidates.sort(key=lambda item: item[0])
        batch = [item[1] for item in candidates[:allowed]]

        for city_info in batch:
            try:
                resp = requests.get(
                    "https://api.openweathermap.org/data/2.5/weather",
                    params={
                        "lat": city_info["lat"],
                        "lon": city_info["lon"],
                        "appid": api_key,
                        "units": "metric",
                    },
                    timeout=8,
                )
                if resp.status_code == 429:
                    logger.warning("live_poller.rate_limited", city=city_info["city"])
                    break
                resp.raise_for_status()
                d = resp.json()
                rain_1h = float(d.get("rain", {}).get("1h", 0.0) or 0.0)
                rec_at = datetime.fromtimestamp(d["dt"], tz=timezone.utc)
                row = WeatherApiReading(
                    provider="openweathermap",
                    city=city_info["city"],
                    state=city_info["state"],
                    latitude=city_info["lat"],
                    longitude=city_info["lon"],
                    temperature=float(d["main"]["temp"]),
                    feels_like=float(d["main"]["feels_like"]),
                    humidity=float(d["main"]["humidity"]),
                    pressure=float(d["main"]["pressure"]),
                    wind_speed=round(float(d["wind"]["speed"]) * 3.6, 2),
                    wind_direction=float(d["wind"].get("deg")) if d["wind"].get("deg") is not None else None,
                    rain_1h=rain_1h,
                    weather_condition=d["weather"][0]["main"] if d.get("weather") else None,
                    weather_description=d["weather"][0]["description"] if d.get("weather") else None,
                    icon_code=d["weather"][0]["icon"] if d.get("weather") else None,
                    recorded_at=rec_at,
                    fetched_at=now,
                )
                db.add(row)
                stored += 1
            except Exception as exc:
                logger.warning("live_poller.city_failed", city=city_info["city"], error=str(exc))

        db.commit()
        logger.info(
            "live_poller.batch_complete",
            stored=stored,
            batch_size=len(batch),
            remaining_stale=max(0, len(candidates) - len(batch)),
        )
        return stored
    except Exception as exc:
        db.rollback()
        logger.error("live_poller.db_error", error=str(exc))
        return 0
    finally:
        db.close()


def generate_simulated_station_readings(backfill_if_empty: bool = False) -> int:
    """
    Insert a fresh synthetic sensor reading for every active station marked
    is_simulated=True. Never touches real hardware stations (is_simulated=False).
    """
    from app.database.session import SessionLocal
    from app.models.station import SensorReading, Station

    db = SessionLocal()
    inserted = 0
    now = datetime.now(timezone.utc)
    try:
        sim_stations = (
            db.query(Station)
            .filter(Station.is_simulated == True, Station.status == "active")
            .all()
        )
        for st in sim_stations:
            base_t = _BASE_TEMP_BY_STATE.get(st.state, 27.0)
            existing_count = (
                db.query(SensorReading)
                .filter(SensorReading.station_id == st.id)
                .count()
            )
            if backfill_if_empty and existing_count == 0:
                for step in range(12, 0, -1):
                    ts = now - timedelta(hours=step * 2)
                    t_val = round(base_t + random.uniform(-2.5, 3.5), 1)
                    db.add(
                        SensorReading(
                            station_id=st.id,
                            recorded_at=ts,
                            temperature=t_val,
                            humidity=round(random.uniform(45, 82), 1),
                            pressure=round(1012.0 + random.uniform(-5.0, 4.0), 1),
                            rain=random.random() < 0.2,
                            rain_mm=round(random.uniform(0.2, 4.0), 2) if random.random() < 0.2 else 0.0,
                            wind_speed=round(random.uniform(4.0, 22.0), 1),
                            wind_direction=float(random.randint(0, 359)),
                        )
                    )
                    inserted += 1

            t_val = round(base_t + random.uniform(-2.0, 3.5), 1)
            db.add(
                SensorReading(
                    station_id=st.id,
                    recorded_at=now,
                    temperature=t_val,
                    humidity=round(random.uniform(45, 82), 1),
                    pressure=round(1012.0 + random.uniform(-5.0, 4.0), 1),
                    rain=random.random() < 0.2,
                    rain_mm=round(random.uniform(0.2, 4.0), 2) if random.random() < 0.2 else 0.0,
                    wind_speed=round(random.uniform(4.0, 22.0), 1),
                    wind_direction=float(random.randint(0, 359)),
                )
            )
            st.last_seen = now
            inserted += 1

        db.commit()
        if inserted:
            logger.info("sim_stations.readings_generated", count=inserted, stations=len(sim_stations))
        return inserted
    except Exception as exc:
        db.rollback()
        logger.warning("sim_stations.generation_failed", error=str(exc))
        return 0
    finally:
        db.close()
