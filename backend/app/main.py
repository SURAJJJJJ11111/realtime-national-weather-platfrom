import asyncio
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from contextlib import asynccontextmanager
import structlog

from app.core.config import settings
from app.core.logging import setup_logging
from app.api.v1.router import api_router
from app.api.v1.endpoints.ws import start_redis_ws_subscriber

setup_logging()
logger = structlog.get_logger()


def expire_stale_events() -> int:
    """Deactivate WeatherEvents and Alerts that received no new evidence within ALERT_EXPIRY_HOURS."""
    from app.database.session import SessionLocal
    from app.models.weather_event import WeatherEvent
    from app.models.alert import Alert

    cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.ALERT_EXPIRY_HOURS)
    db = SessionLocal()
    try:
        expired_events = (
            db.query(WeatherEvent)
            .filter(WeatherEvent.is_active == True, WeatherEvent.updated_at < cutoff)
            .update({"is_active": False, "event_end": datetime.now(timezone.utc)}, synchronize_session=False)
        )
        expired_alerts = (
            db.query(Alert)
            .filter(Alert.is_active == True, Alert.expires_at != None, Alert.expires_at < datetime.now(timezone.utc))
            .update({"is_active": False}, synchronize_session=False)
        )
        db.commit()
        if expired_events or expired_alerts:
            logger.info("Expired stale records", events=expired_events, alerts=expired_alerts)
        return expired_events
    except Exception as exc:
        db.rollback()
        logger.warning("Event expiry job failed", error=str(exc))
        return 0
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Starting National Weather Intelligence Platform",
        version=settings.PROJECT_VERSION,
        environment=settings.APP_ENV,
    )
    ws_task = asyncio.create_task(start_redis_ws_subscriber(settings.REDIS_URL))

    scheduler = None
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler()
        scheduler.add_job(expire_stale_events, "interval", minutes=15, id="expire_stale_events")
        scheduler.start()
    except Exception as exc:
        logger.warning("Could not start APScheduler", error=str(exc))

    yield

    ws_task.cancel()
    try:
        await ws_task
    except asyncio.CancelledError:
        pass
    if scheduler is not None:
        scheduler.shutdown(wait=False)
    logger.info("Shutting down NWIP backend")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.PROJECT_VERSION,
    description=(
        "National Weather Intelligence Platform — SIH26069. "
        "Collects, processes, verifies, and displays weather events across India."
    ),
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url=f"{settings.API_V1_PREFIX}/docs",
    redoc_url=f"{settings.API_V1_PREFIX}/redoc",
    lifespan=lifespan,
)

# ── Middleware ──────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ─────────────────────────────────────────────────────────────────
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["root"])
def root():
    return {
        "platform": settings.PROJECT_NAME,
        "version": settings.PROJECT_VERSION,
        "docs": f"{settings.API_V1_PREFIX}/docs",
        "health": f"{settings.API_V1_PREFIX}/health",
    }
