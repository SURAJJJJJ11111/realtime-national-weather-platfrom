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
from datetime import datetime, timezone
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
ACCEPT_THRESHOLD = 0.65  # credibility ≥ this → create/update WeatherEvent
GROUP_ID = "nwip-main-consumer"

TOPICS = ["weather.citizen", "weather.api", "weather.sensor"]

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

    # 2. Verify credibility
    credibility_score = 0.5
    verification_outcome = "pending_review"
    if verifier:
        try:
            v_result = verifier(
                description=description,
                reporter_reliability=0.5,  # new reporter default
                declared_lat=lat,
                declared_lon=lon,
                state=state,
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

    # 4. Persist report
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
        reported_at=_parse_timestamp(payload.get("reported_at")),
        verification_status=v_status,
        credibility_score=credibility_score,
        classification_confidence=classification_confidence,
        is_processed=True,
    )
    session.add(report)
    session.flush()

    # 5. If credibility ≥ threshold, create/update a WeatherEvent
    if credibility_score >= ACCEPT_THRESHOLD and category and lat and lon and _validate_india_coords(lat, lon):
        _upsert_event(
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
    logger.info(
        "Citizen report saved. credibility=%.3f outcome=%s category=%s",
        credibility_score, verification_outcome, category,
    )
    return True


def handle_api_reading(payload: dict, session) -> bool:
    """Process a weather API reading from weather.api topic."""
    from app.models.weather_api_reading import WeatherApiReading

    location_name = payload.get("location_name", "Unknown")
    lat = _safe_float(payload.get("latitude"))
    lon = _safe_float(payload.get("longitude"))

    if not lat or not lon:
        logger.warning("API reading missing coordinates — skipping.")
        return False

    reading = WeatherApiReading(
        source_name=payload.get("source_name", "OpenWeatherMap"),
        location_name=location_name,
        country=payload.get("country", "IN"),
        latitude=lat,
        longitude=lon,
        temperature=_safe_float(payload.get("temperature")),
        feels_like=_safe_float(payload.get("feels_like")),
        humidity=_safe_float(payload.get("humidity")),
        pressure=_safe_float(payload.get("pressure")),
        wind_speed=_safe_float(payload.get("wind_speed")),
        wind_direction=_safe_float(payload.get("wind_direction")),
        precipitation=_safe_float(payload.get("precipitation")),
        weather_condition=payload.get("weather_condition"),
        weather_description=payload.get("weather_description"),
        is_simulated=payload.get("is_simulated", False),
        recorded_at=_parse_timestamp(payload.get("timestamp")) or datetime.now(timezone.utc),
    )
    session.add(reading)
    session.commit()
    logger.info("API reading saved: %s (simulated=%s)", location_name, reading.is_simulated)
    return True


def handle_sensor_reading(payload: dict, session) -> bool:
    """Process an IoT sensor reading from weather.sensor topic."""
    from app.models.station import SensorReading

    station_id = payload.get("station_id")
    if not station_id:
        logger.warning("Sensor reading missing station_id — skipping.")
        return False

    reading = SensorReading(
        station_id=station_id,
        temperature=_safe_float(payload.get("temperature")),
        humidity=_safe_float(payload.get("humidity")),
        pressure=_safe_float(payload.get("pressure")),
        wind_speed=_safe_float(payload.get("wind_speed")),
        rain=bool(payload.get("rain", False)),
        recorded_at=_parse_timestamp(payload.get("timestamp")) or datetime.now(timezone.utc),
    )
    session.add(reading)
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
) -> None:
    """Create a new WeatherEvent or increment report_count on an existing nearby event."""
    from app.models.weather_event import WeatherEvent, VerificationStatus
    from sqlalchemy import func

    # Look for a recent event within ~1° (~100 km) of same category
    # (simplified proximity check without PostGIS for portability)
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
        # Link report to event
        report.event_id = existing.id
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
