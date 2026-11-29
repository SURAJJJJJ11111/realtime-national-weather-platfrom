"""
Seed script — creates demo data for local development and capstone demonstrations.
Run after migrations: python scripts/seed.py

IMPORTANT: All seeded data is clearly marked synthetic/demo.
Never present this as genuine real-world observations.
"""
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
import random

# Allow running from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.database.session import SessionLocal, engine
from app.database.session import Base
import app.models  # registers all models  # noqa: F401
from app.models.user import User, UserRole
from app.models.station import Station, SensorReading
from app.models.weather_event import WeatherEvent, EventCategory, VerificationStatus
from app.models.weather_report import WeatherReport, SourceType
from app.models.alert import Alert, AlertSeverity
from app.core.security import hash_password


DEMO_STATIONS = [
    {"id": "PB001", "name": "Ludhiana Station", "city": "Ludhiana", "district": "Ludhiana",
     "state": "Punjab", "latitude": 30.9, "longitude": 75.85},
    {"id": "MH001", "name": "Mumbai Colaba", "city": "Mumbai", "district": "Mumbai",
     "state": "Maharashtra", "latitude": 18.9, "longitude": 72.82},
    {"id": "DL001", "name": "Delhi IGI", "city": "New Delhi", "district": "New Delhi",
     "state": "Delhi", "latitude": 28.56, "longitude": 77.1},
    {"id": "RJ001", "name": "Jaipur Station", "city": "Jaipur", "district": "Jaipur",
     "state": "Rajasthan", "latitude": 26.91, "longitude": 75.79},
    {"id": "TN001", "name": "Chennai Marina", "city": "Chennai", "district": "Chennai",
     "state": "Tamil Nadu", "latitude": 13.06, "longitude": 80.28},
]

DEMO_EVENTS = [
    {
        "title": "[DEMO] Heavy Rainfall — Ludhiana",
        "description": "Sustained heavy rainfall reported across Ludhiana district with waterlogging in low-lying areas.",
        "category": EventCategory.rainfall, "state": "Punjab", "city": "Ludhiana",
        "district": "Ludhiana", "latitude": 30.9, "longitude": 75.85,
        "severity": 3, "verification_status": VerificationStatus.accepted, "credibility_score": 0.87,
    },
    {
        "title": "[DEMO] Severe Heatwave — Jaipur",
        "description": "Extreme heat conditions with temperatures exceeding 45°C in Jaipur. IMD alert issued.",
        "category": EventCategory.heatwave, "state": "Rajasthan", "city": "Jaipur",
        "district": "Jaipur", "latitude": 26.91, "longitude": 75.79,
        "severity": 5, "verification_status": VerificationStatus.accepted, "credibility_score": 0.92,
    },
    {
        "title": "[DEMO] Dense Fog — Delhi NCR",
        "description": "Dense fog advisory for Delhi and surrounding NCR region. Visibility below 50m.",
        "category": EventCategory.fog, "state": "Delhi", "city": "New Delhi",
        "district": "New Delhi", "latitude": 28.56, "longitude": 77.1,
        "severity": 2, "verification_status": VerificationStatus.accepted, "credibility_score": 0.78,
    },
    {
        "title": "[DEMO] Thunderstorm — Mumbai",
        "description": "Thunderstorm with lightning reported over Mumbai coastal areas. High waves warning.",
        "category": EventCategory.thunderstorm, "state": "Maharashtra", "city": "Mumbai",
        "district": "Mumbai", "latitude": 18.9, "longitude": 72.82,
        "severity": 4, "verification_status": VerificationStatus.accepted, "credibility_score": 0.83,
    },
    {
        "title": "[DEMO] Flash Flood — Chennai",
        "description": "Flash flooding in low-lying areas of Chennai following 24-hour heavy rainfall.",
        "category": EventCategory.flood, "state": "Tamil Nadu", "city": "Chennai",
        "district": "Chennai", "latitude": 13.06, "longitude": 80.28,
        "severity": 4, "verification_status": VerificationStatus.pending, "credibility_score": 0.61,
    },
]


def seed():
    db = SessionLocal()
    try:
        print("🌱 Seeding NWIP demo data...")

        # ── Admin user ───────────────────────────────────────────────────────
        if not db.query(User).filter(User.email == "admin@nwip.dev").first():
            admin = User(
                email="admin@nwip.dev",
                username="admin",
                hashed_password=hash_password("Admin@12345"),
                full_name="NWIP Administrator",
                role=UserRole.administrator,
                is_active=True,
                is_verified=True,
            )
            db.add(admin)
            print("  ✓ Admin user: admin@nwip.dev / Admin@12345")

        # ── Moderator user ───────────────────────────────────────────────────
        if not db.query(User).filter(User.email == "mod@nwip.dev").first():
            mod = User(
                email="mod@nwip.dev",
                username="moderator1",
                hashed_password=hash_password("Mod@12345"),
                full_name="Demo Moderator",
                role=UserRole.moderator,
                is_active=True,
                is_verified=True,
            )
            db.add(mod)
            print("  ✓ Moderator user: mod@nwip.dev / Mod@12345")

        # ── IoT stations ─────────────────────────────────────────────────────
        for s in DEMO_STATIONS:
            if not db.query(Station).filter(Station.id == s["id"]).first():
                station = Station(
                    id=s["id"],
                    name=s["name"],
                    city=s["city"],
                    district=s["district"],
                    state=s["state"],
                    latitude=s["latitude"],
                    longitude=s["longitude"],
                    status="active",
                    is_simulated=True,
                    last_seen=datetime.now(timezone.utc),
                )
                db.add(station)
        print(f"  ✓ {len(DEMO_STATIONS)} simulated IoT stations")

        # ── Weather events ───────────────────────────────────────────────────
        event_ids = []
        for ev in DEMO_EVENTS:
            event = WeatherEvent(
                title=ev["title"],
                description=ev["description"],
                category=ev["category"],
                state=ev["state"],
                city=ev["city"],
                district=ev["district"],
                latitude=ev["latitude"],
                longitude=ev["longitude"],
                severity=ev["severity"],
                verification_status=ev["verification_status"],
                credibility_score=ev["credibility_score"],
                report_count=random.randint(1, 8),
                source_count=random.randint(1, 3),
                created_at=datetime.now(timezone.utc) - timedelta(hours=random.randint(1, 48)),
            )
            db.add(event)
            db.flush()
            event_ids.append(event.id)
        print(f"  ✓ {len(DEMO_EVENTS)} demo weather events")

        # ── Active alert ─────────────────────────────────────────────────────
        alert = Alert(
            event_id=event_ids[1],  # heatwave
            title="[DEMO] Heatwave Alert — Rajasthan",
            message="Extreme heat wave conditions expected in Jaipur and surrounding districts over next 48 hours.",
            severity=AlertSeverity.high,
            state="Rajasthan",
            district="Jaipur",
            is_active=True,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=48),
        )
        db.add(alert)
        print("  ✓ 1 demo alert")

        db.commit()
        print("\n✅ Seed complete. All demo data is synthetic and labeled [DEMO].")
        print("   Admin:     admin@nwip.dev / Admin@12345")
        print("   Moderator: mod@nwip.dev   / Mod@12345")

    except Exception as e:
        db.rollback()
        print(f"\n❌ Seed failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
