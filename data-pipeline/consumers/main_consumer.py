"""
Main Kafka consumer — Phase 3.

Subscribes to:
  weather.citizen  → citizen reports from the public submission form
  weather.api      → readings from the weather API producer
  weather.sensor   → IoT / MQTT sensor payloads forwarded by the MQTT bridge

For each message:
  1. Deserialise JSON
  2. Validate required fields
  3. Normalise units and timestamps
  4. Run AI event classifier (text descriptions only)
  5. Run credibility verifier
  6. Persist to PostgreSQL (WeatherReport or WeatherApiReading or SensorReading)
  7. Create / update WeatherEvent when credibility ≥ ACCEPT_THRESHOLD
  8. Publish verified events to weather.verified topic
  9. Never let one bad message stop the pipeline — log and continue

Usage:
    python main_consumer.py

Requires:
    DATABASE_URL  — PostgreSQL connection string
    KAFKA_BOOTSTRAP_SERVERS — e.g. localhost:9092
"""
import sys
import os
import json
import logging
import signal
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

# ── Path setup ────────────────────────────────────────────────────────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
_PIPELINE_ROOT = os.path.dirname(_HERE)
_PROJECT_ROOT = os.path.dirname(_PIPELINE_ROOT)
_BACKEND_PATH = os.path.join(_PROJECT_ROOT, "backend")
_AI_ENGINE_PATH = os.path.join(_PROJECT_ROOT, "ai-engine")

for path in [_PIPELINE_ROOT, _BACKEND_PATH, _AI_ENGINE_PATH]:
    if path not in sys.path:
        sys.path.insert(0, path)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("main_consumer")

# ── Config from env ───────────────────────────────────────────────────────────
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://nwip_user:nwip_pass@localhost:5432/nwip_db",
)
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379")
ACCEPT_THRESHOLD = float(os.getenv("VERIFIER_ACCEPT_THRESHOLD", "0.65"))
SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.85"))
ALERT_EXPIRY_HOURS = int(os.getenv("ALERT_EXPIRY_HOURS", "6"))
GROUP_ID = "nwip-main-consumer"

TOPICS = ["weather.citizen", "weather.api", "weather.sensor"]

_redis_client = None


def _get_redis():
    global _redis_client
    if _redis_client is None:
        try:
            import redis
            _redis_client = redis.from_url(REDIS_URL, decode_responses=True)
        except Exception as e:
            logger.warning("Redis client init failed: %s", e)
            return None
    return _redis_client


def _publish_ws(channel: str, payload: dict) -> None:
    """Publish event or alert payload to Redis pub/sub for FastAPI WebSocket fanout."""
    client = _get_redis()
    if client is None:
        return
    try:
        client.publish(channel, json.dumps(payload, default=str))
    except Exception as e:
        logger.warning("Failed to publish to Redis channel %s: %s", channel, e)

# ── DB setup ──────────────────────────────────────────────────────────────────
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_session():
    return SessionLocal()


# ── AI modules ────────────────────────────────────────────────────────────────
def _load_classifier():
    try:
        from classification.classifier import WeatherClassifier
        clf = WeatherClassifier()
        logger.info("Classifier loaded (version: %s)", clf.version)
        return clf
    except Exception as e:
        logger.warning("Could not load classifier: %s — will skip classification.", e)
        return None


def _load_verifier():
    try:
        from verification.verifier import compute_credibility
        logger.info("Credibility verifier ready.")
        return compute_credibility
    except Exception as e:
        logger.warning("Could not load verifier: %s — will skip verification.", e)
        return None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_timestamp(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    for fmt in (
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%d %H:%M:%S",
    ):
        try:
            dt = datetime.strptime(value, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    return None


def _safe_float(value) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _validate_india_coords(lat: Optional[float], lon: Optional[float]) -> bool:
    if lat is None or lon is None:
        return False
    return 8.0 <= lat <= 37.6 and 68.1 <= lon <= 97.4


# ── Message handlers ──────────────────────────────────────────────────────────

def _lookup_cross_source_context(session, lat: Optional[float], lon: Optional[float], city: Optional[str], dt: datetime) -> dict:
    """Query nearest station reading, API reading, daily min/max, and climatology for verification."""
    ctx = {
        "station_temp": None,
        "api_temp": None,
        "api_humidity": None,
        "daily_temp_min": None,
        "daily_temp_max": None,
        "climatology_mean": None,
        "climatology_std": None,
        "nasa_climatology_mean": None,
        "nasa_climatology_std": None,
        "nasa_daily_temp_min": None,
        "nasa_daily_temp_max": None,
    }
    window_start = dt - timedelta(hours=2)
    window_end = dt + timedelta(hours=2)

    if lat is not None and lon is not None:
        try:
            from app.models.station import Station, SensorReading
            station = (
                session.query(Station)
                .filter(Station.latitude.between(lat - 1.0, lat + 1.0), Station.longitude.between(lon - 1.0, lon + 1.0))
                .first()
            )
            if station:
                sr = (
                    session.query(SensorReading)
                    .filter(
                        SensorReading.station_id == station.id,
                        SensorReading.recorded_at.between(window_start, window_end),
                        SensorReading.temperature != None,
                    )
                    .order_by(SensorReading.recorded_at.desc())
                    .first()
                )
                if sr:
                    ctx["station_temp"] = sr.temperature
        except Exception as e:
            logger.debug("Station cross-source lookup skipped: %s", e)

        try:
            from app.models.weather_api_reading import WeatherApiReading
            api_rec = (
                session.query(WeatherApiReading)
                .filter(
                    WeatherApiReading.latitude.between(lat - 1.0, lat + 1.0),
                    WeatherApiReading.longitude.between(lon - 1.0, lon + 1.0),
                    WeatherApiReading.recorded_at.between(window_start, window_end),
                )
                .order_by(WeatherApiReading.recorded_at.desc())
                .first()
            )
            if api_rec:
                ctx["api_temp"] = api_rec.temperature
                ctx["api_humidity"] = api_rec.humidity

            day_start = dt - timedelta(hours=24)
            day_temps = [
                r[0]
                for r in session.query(WeatherApiReading.temperature)
                .filter(
                    WeatherApiReading.latitude.between(lat - 1.0, lat + 1.0),
                    WeatherApiReading.longitude.between(lon - 1.0, lon + 1.0),
                    WeatherApiReading.recorded_at >= day_start,
                    WeatherApiReading.temperature != None,
                )
                .all()
            ]
            if day_temps:
                ctx["daily_temp_min"] = min(day_temps)
                ctx["daily_temp_max"] = max(day_temps)
        except Exception as e:
            logger.debug("API cross-source lookup skipped: %s", e)

    try:
        from verification.climatology import get_city_doy_climatology, get_nasa_city_doy_climatology
        clim = get_city_doy_climatology(city, dt)
        if clim:
            ctx["climatology_mean"] = clim.get("mean")
            ctx["climatology_std"] = clim.get("std")
            if ctx["daily_temp_min"] is None:
                ctx["daily_temp_min"] = clim.get("min")
            if ctx["daily_temp_max"] is None:
                ctx["daily_temp_max"] = clim.get("max")
        nasa_clim = get_nasa_city_doy_climatology(city, dt)
        if nasa_clim:
            ctx["nasa_climatology_mean"] = nasa_clim.get("mean")
            ctx["nasa_climatology_std"] = nasa_clim.get("std")
            ctx["nasa_daily_temp_min"] = nasa_clim.get("min")
            ctx["nasa_daily_temp_max"] = nasa_clim.get("max")
    except Exception as e:
        logger.debug("Climatology lookup skipped: %s", e)

    return ctx


def _run_pgvector_dedup(session, report, description: str, lat: Optional[float], lon: Optional[float], report_time: datetime, category) -> None:
    """Embed report, query nearest neighbors via pgvector HNSW, run check_duplicate(), and record DuplicateMatch."""
    try:
        from deduplication.deduplicator import embed, check_duplicate
        from app.models.duplicate_match import DuplicateMatch
        from sqlalchemy import text
    except Exception as e:
        logger.warning("Deduplication module unavailable: %s", e)
        return

    try:
        emb = embed(description)
        report.embedding = emb.tolist()
        session.flush()

        emb_literal = "[" + ",".join(f"{x:.6f}" for x in emb.tolist()) + "]"
        rows = session.execute(
            text(
                """
                SELECT id, event_id, description, latitude, longitude, category::text,
                       COALESCE(reported_at, created_at) AS ref_time
                FROM weather_reports
                WHERE id != :rid AND embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:emb AS vector)
                LIMIT 10
                """
            ),
            {"rid": str(report.id), "emb": emb_literal},
        ).fetchall()

        cat_str = category.value if category is not None else None
        for row in rows:
            cand_id, cand_event_id, cand_desc, cand_lat, cand_lon, cand_cat, cand_time = row
            dup = check_duplicate(
                text_a=description,
                text_b=cand_desc or "",
                lat_a=lat,
                lon_a=lon,
                lat_b=cand_lat,
                lon_b=cand_lon,
                time_a=report_time,
                time_b=cand_time,
                category_a=cat_str,
                category_b=cand_cat,
                similarity_threshold=SIMILARITY_THRESHOLD,
                emb_a=emb,
            )
            if dup.is_candidate_duplicate and dup.merge_recommended:
                dm = DuplicateMatch(
                    report_a_id=cand_id,
                    report_b_id=report.id,
                    similarity_score=dup.similarity_score,
                    geographic_distance_km=dup.geographic_distance_km,
                    time_delta_minutes=round(dup.time_delta_hours * 60, 2) if dup.time_delta_hours is not None else None,
                    is_duplicate=True,
                    merge_recommended=True,
                    merged_into_event_id=cand_event_id,
                    merge_status="merged" if cand_event_id else "pending",
                    matched_category=(cat_str == cand_cat) if (cat_str and cand_cat) else True,
                    evidence_summary=dup.evidence_summary,
                )
                session.add(dm)
                report.is_duplicate = True
                report.duplicate_of_id = cand_id
                if cand_event_id:
                    report.event_id = cand_event_id
                logger.info("Duplicate match recorded: %s <-> %s (sim=%.3f)", report.id, cand_id, dup.similarity_score)
                break
    except Exception as e:
        logger.warning("Duplicate check failed: %s", e)


def _create_alert_and_publish(session, event_id, title: str, message: str, severity_val: str, state: Optional[str], district: Optional[str]) -> None:
    from app.models.alert import Alert, AlertSeverity
    now = datetime.now(timezone.utc)
    alert = Alert(
        event_id=event_id,
        title=title[:300],
        message=message,
        severity=AlertSeverity(severity_val),
        state=state,
        district=district,
        is_active=True,
        expires_at=now + timedelta(hours=ALERT_EXPIRY_HOURS),
    )
    session.add(alert)
    session.flush()
    _publish_ws(
        "nwip:alerts",
        {
            "id": str(alert.id),
            "event_id": str(event_id) if event_id else None,
            "title": alert.title,
            "message": alert.message,
            "severity": severity_val,
            "state": state,
            "district": district,
            "created_at": now.isoformat(),
        },
    )


def handle_citizen_report(payload: dict, classifier, verifier, session) -> bool:
    """Process a citizen report message from weather.citizen topic."""
    from app.models.weather_report import WeatherReport, SourceType
    from app.models.weather_event import WeatherEvent, EventCategory, VerificationStatus

    description = payload.get("description", "")
    title = payload.get("title", "Citizen weather report")
    state = payload.get("state", "")
    lat = _safe_float(payload.get("latitude"))
    lon = _safe_float(payload.get("longitude"))

    if not description or not title:
        logger.warning("Citizen report missing title/description — skipping.")
        return False

    # 1. Classify
    category = None
    classification_confidence = None
    if classifier and description:
        try:
            clf_result = classifier.predict(description)
            cat_name = clf_result.get("category", "")
            classification_confidence = clf_result.get("confidence", None)
            # Map string to enum
            cat_map = {
                "Rainfall": EventCategory.rainfall,
                "Thunderstorm": EventCategory.thunderstorm,
                "Flood": EventCategory.flood,
                "Heatwave": EventCategory.heatwave,
                "Fog": EventCategory.fog,
                "DustStorm": EventCategory.dust_storm,
                "StrongWind": EventCategory.strong_wind,
            }
            category = cat_map.get(cat_name)
        except Exception as e:
            logger.warning("Classification failed for citizen report: %s", e)

    # 2. Verify credibility (with cross-source + climatology context and DB-tuned weights)
    report_time = _parse_timestamp(payload.get("reported_at")) or datetime.now(timezone.utc)
    credibility_score = 0.5
    verification_outcome = "pending_review"
    accept_thresh = ACCEPT_THRESHOLD
    if verifier:
        try:
            from verification.verifier import load_verifier_weights_from_db
            weights, thresholds = load_verifier_weights_from_db(session)
            accept_thresh = thresholds.get("accepted", ACCEPT_THRESHOLD)
            ctx = _lookup_cross_source_context(session, lat, lon, payload.get("city"), report_time)
            v_result = verifier(
                description=description,
                reporter_reliability=0.5,  # new reporter default
                declared_lat=lat,
                declared_lon=lon,
                state=state,
                reported_temp=_safe_float(payload.get("temperature")),
                api_temp=ctx["api_temp"],
                api_humidity=ctx["api_humidity"],
                station_temp=ctx["station_temp"],
                climatology_mean=ctx["climatology_mean"],
                climatology_std=ctx["climatology_std"],
                daily_temp_min=ctx["daily_temp_min"],
                daily_temp_max=ctx["daily_temp_max"],
                custom_weights=weights,
                custom_thresholds=thresholds,
                nasa_climatology_mean=ctx["nasa_climatology_mean"],
                nasa_climatology_std=ctx["nasa_climatology_std"],
                nasa_daily_temp_min=ctx["nasa_daily_temp_min"],
                nasa_daily_temp_max=ctx["nasa_daily_temp_max"],
            )
            credibility_score = v_result.credibility_score
            verification_outcome = v_result.outcome
        except Exception as e:
            logger.warning("Verification failed: %s", e)

    # 3. Map outcome to VerificationStatus
    status_map = {
        "accepted": VerificationStatus.accepted,
        "pending_review": VerificationStatus.pending,
        "flagged": VerificationStatus.flagged,
    }
    v_status = status_map.get(verification_outcome, VerificationStatus.pending)

    # 4. Persist report (never delete originals)
    report = WeatherReport(
        title=title,
        description=description,
        category=category,
        state=state,
        district=payload.get("district"),
        city=payload.get("city"),
        latitude=lat,
        longitude=lon,
        source_type=SourceType.citizen,
        reported_at=report_time,
        verification_status=v_status,
        credibility_score=credibility_score,
        classification_confidence=classification_confidence,
        is_processed=True,
    )
    session.add(report)
    session.flush()

    # 4b. Semantic duplicate detection via pgvector HNSW + check_duplicate()
    _run_pgvector_dedup(session, report, description, lat, lon, report_time, category)

    # 5. If credibility >= accept threshold, create/update WeatherEvent & broadcast
    event = None
    if credibility_score >= accept_thresh and category and lat and lon and _validate_india_coords(lat, lon):
        event = _upsert_event(
            session=session,
            report=report,
            category=category,
            title=title,
            description=description,
            state=state,
            district=payload.get("district"),
            city=payload.get("city"),
            lat=lat,
            lon=lon,
            credibility_score=credibility_score,
            classification_confidence=classification_confidence,
        )

    session.commit()
    if event is not None:
        _publish_ws(
            "nwip:events",
            {
                "id": str(event.id),
                "title": event.title,
                "category": event.category.value if hasattr(event.category, "value") else str(event.category),
                "state": event.state,
                "city": event.city,
                "latitude": round(event.latitude, 2),
                "longitude": round(event.longitude, 2),
                "severity": event.severity,
                "credibility_score": event.credibility_score,
                "report_count": event.report_count,
                "source_count": event.source_count,
            },
        )
    logger.info(
        "Citizen report saved. credibility=%.3f outcome=%s category=%s",
        credibility_score, verification_outcome, category,
    )
    return True


def handle_api_reading(payload: dict, session) -> bool:
    """Process a weather API reading from weather.api topic."""
    from app.models.weather_api_reading import WeatherApiReading

    city = payload.get("city") or payload.get("location_name") or "Unknown"
    lat = _safe_float(payload.get("latitude"))
    lon = _safe_float(payload.get("longitude"))

    if not lat or not lon:
        logger.warning("API reading missing coordinates — skipping.")
        return False

    reading = WeatherApiReading(
        provider=payload.get("provider") or payload.get("source_name") or "openweathermap",
        city=city,
        state=payload.get("state"),
        latitude=lat,
        longitude=lon,
        temperature=_safe_float(payload.get("temperature")),
        feels_like=_safe_float(payload.get("feels_like")),
        humidity=_safe_float(payload.get("humidity")),
        pressure=_safe_float(payload.get("pressure")),
        wind_speed=_safe_float(payload.get("wind_speed")),
        wind_direction=_safe_float(payload.get("wind_direction")),
        rain_1h=_safe_float(payload.get("rain_1h") if payload.get("rain_1h") is not None else payload.get("precipitation")),
        weather_condition=payload.get("weather_condition"),
        weather_description=payload.get("weather_description"),
        icon_code=payload.get("icon_code"),
        recorded_at=_parse_timestamp(payload.get("recorded_at") or payload.get("timestamp")) or datetime.now(timezone.utc),
        fetched_at=_parse_timestamp(payload.get("fetched_at")) or datetime.now(timezone.utc),
    )
    session.add(reading)
    session.commit()
    logger.info("API reading saved: %s (provider=%s)", city, reading.provider)
    return True


def handle_sensor_reading(payload: dict, session) -> bool:
    """Process an IoT sensor reading from weather.sensor topic."""
    from app.models.station import Station, SensorReading

    station_id = payload.get("station_id")
    if not station_id:
        logger.warning("Sensor reading missing station_id — skipping.")
        return False

    temp = _safe_float(payload.get("temperature"))
    humidity = _safe_float(payload.get("humidity"))
    pressure = _safe_float(payload.get("pressure"))
    wind_speed = _safe_float(payload.get("wind_speed"))
    rain_mm = _safe_float(payload.get("rain_mm"))

    reading = SensorReading(
        station_id=station_id,
        temperature=temp,
        humidity=humidity,
        pressure=pressure,
        wind_speed=wind_speed,
        rain=bool(payload.get("rain", False)),
        rain_mm=rain_mm,
        recorded_at=_parse_timestamp(payload.get("timestamp")) or datetime.now(timezone.utc),
    )
    session.add(reading)

    # Alert policy (b): real (non-simulated) sensor crossing a hard threshold triggers critical alert
    station = session.query(Station).filter(Station.id == station_id).first()
    if station is not None and not station.is_simulated:
        station.last_seen = reading.recorded_at
        breaches = []
        if temp is not None and (temp > 50.0 or temp < -10.0):
            breaches.append(f"extreme temperature {temp:.1f}°C")
        if wind_speed is not None and wind_speed > 150.0:
            breaches.append(f"extreme wind {wind_speed:.1f} km/h")
        if rain_mm is not None and rain_mm > 50.0:
            breaches.append(f"extreme rainfall {rain_mm:.1f} mm/h")

        if breaches:
            _create_alert_and_publish(
                session=session,
                event_id=None,
                title=f"Critical Sensor Alert: {station.name} ({station.id})",
                message=f"Real station {station.id} ({station.city or station.state}) crossed hard threshold: {', '.join(breaches)}.",
                severity_val="critical",
                state=station.state,
                district=station.district,
            )

    session.commit()
    logger.info("Sensor reading saved: station=%s", station_id)
    return True


def _upsert_event(
    session,
    report,
    category,
    title: str,
    description: str,
    state: str,
    district: Optional[str],
    city: Optional[str],
    lat: float,
    lon: float,
    credibility_score: float,
    classification_confidence: Optional[float],
):
    """Create a new WeatherEvent or increment report_count on an existing nearby event."""
    from app.models.weather_event import WeatherEvent, VerificationStatus
    from app.models.weather_report import WeatherReport
    from app.models.alert import Alert, AlertSeverity

    LAT_TOL = 1.0
    LON_TOL = 1.0
    existing = (
        session.query(WeatherEvent)
        .filter(
            WeatherEvent.category == category,
            WeatherEvent.state == state,
            WeatherEvent.is_active == True,
            WeatherEvent.latitude.between(lat - LAT_TOL, lat + LAT_TOL),
            WeatherEvent.longitude.between(lon - LON_TOL, lon + LON_TOL),
        )
        .order_by(WeatherEvent.created_at.desc())
        .first()
    )

    if existing:
        existing.report_count += 1
        existing.credibility_score = max(existing.credibility_score, credibility_score)
        existing.updated_at = datetime.now(timezone.utc)
        report.event_id = existing.id
        event = existing
        logger.info("Updated existing event %s (report_count=%d)", existing.id, existing.report_count)
    else:
        event = WeatherEvent(
            title=title[:300],
            description=description[:1000] if description else None,
            category=category,
            state=state,
            district=district,
            city=city,
            latitude=lat,
            longitude=lon,
            severity=1,
            verification_status=VerificationStatus.accepted,
            credibility_score=credibility_score,
            classification_confidence=classification_confidence,
            report_count=1,
            source_count=1,
            event_start=datetime.now(timezone.utc),
            is_active=True,
        )
        session.add(event)
        session.flush()
        report.event_id = event.id
        logger.info("Created new WeatherEvent %s — %s in %s", event.id, category.value, state)

    # Alert policy (a): critical alert only if >= 2 independent source types (iot / api / citizen) confirm
    distinct_sources = {
        r[0].value if hasattr(r[0], "value") else str(r[0])
        for r in session.query(WeatherReport.source_type)
        .filter(WeatherReport.event_id == event.id)
        .distinct()
        .all()
    }
    # Also check if a recent real (non-simulated) sensor or API reading corroborates nearby
    ctx = _lookup_cross_source_context(session, lat, lon, city, datetime.now(timezone.utc))
    if ctx["api_temp"] is not None:
        distinct_sources.add("api")
    if ctx["station_temp"] is not None:
        distinct_sources.add("iot")

    event.source_count = len(distinct_sources)
    if event.source_count >= 2:
        has_critical = (
            session.query(Alert)
            .filter(Alert.event_id == event.id, Alert.severity == AlertSeverity.critical, Alert.is_active == True)
            .first()
        )
        if not has_critical:
            _create_alert_and_publish(
                session=session,
                event_id=event.id,
                title=f"Critical Weather Alert: {event.title}",
                message=(
                    f"Confirmed by {event.source_count} independent source types "
                    f"({', '.join(sorted(distinct_sources))}) in {state}."
                ),
                severity_val="critical",
                state=state,
                district=district,
            )

    return event


# ── Main consumer loop ────────────────────────────────────────────────────────

def run():
    import importlib.util
    _spec = importlib.util.spec_from_file_location(
        "nwip_kafka_consumer",
        os.path.join(_PIPELINE_ROOT, "kafka", "consumer.py"),
    )
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    NWIPConsumer = _mod.NWIPConsumer

    logger.info("Loading AI modules...")
    classifier = _load_classifier()
    verifier = _load_verifier()

    def _handle_message(topic: str, payload: dict) -> bool:
        session = get_session()
        try:
            if topic == "weather.citizen":
                return handle_citizen_report(payload, classifier, verifier, session)
            elif topic == "weather.api":
                return handle_api_reading(payload, session)
            elif topic == "weather.sensor":
                return handle_sensor_reading(payload, session)
            else:
                logger.debug("Unhandled topic: %s", topic)
                return True
        except Exception as e:
            logger.error("Error processing message from %s: %s", topic, e, exc_info=True)
            session.rollback()
            return False
        finally:
            session.close()

    logger.info("Connecting to Kafka at %s, topics: %s", KAFKA_SERVERS, TOPICS)
    consumer = NWIPConsumer(
        topics=TOPICS,
        group_id=GROUP_ID,
        bootstrap_servers=KAFKA_SERVERS,
        handler=_handle_message,
    )

    logger.info("Consumer started. Waiting for messages...")
    consumer.run()
    logger.info("Consumer stopped.")


if __name__ == "__main__":
    run()
