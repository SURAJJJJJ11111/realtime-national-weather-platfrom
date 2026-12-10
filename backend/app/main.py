import asyncio
import hmac
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import structlog

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.rate_limit import limiter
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


def purge_consolidated_reports() -> int:
    """Retention job: remove raw WeatherReports consolidated into events after REPORT_RETENTION_DAYS."""
    from app.database.session import SessionLocal
    from app.models.weather_report import WeatherReport

    cutoff = datetime.now(timezone.utc) - timedelta(days=settings.REPORT_RETENTION_DAYS)
    db = SessionLocal()
    try:
        deleted = (
            db.query(WeatherReport)
            .filter(
                WeatherReport.is_processed == True,
                WeatherReport.event_id != None,
                WeatherReport.created_at < cutoff,
            )
            .delete(synchronize_session=False)
        )
        db.commit()
        if deleted:
            logger.info("Purged consolidated raw reports", count=deleted)
        return deleted
    except Exception as exc:
        db.rollback()
        logger.warning("Retention job failed", error=str(exc))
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
        from app.services.live_weather_poller import (
            poll_openweathermap_all_india,
            generate_simulated_station_readings,
        )
        scheduler = BackgroundScheduler()
        scheduler.add_job(expire_stale_events, "interval", minutes=15, id="expire_stale_events")
        scheduler.add_job(purge_consolidated_reports, "interval", hours=24, id="purge_consolidated_reports")
        scheduler.add_job(poll_openweathermap_all_india, "interval", minutes=1, id="poll_openweathermap_all_india")
        from app.services.advisory_engine import evaluate_platform_advisories
        scheduler.add_job(evaluate_platform_advisories, "interval", minutes=2, id="evaluate_platform_advisories")
        scheduler.add_job(
            evaluate_platform_advisories,
            "date",
            run_date=datetime.now(timezone.utc) + timedelta(seconds=12),
            id="initial_advisory_eval",
        )
        scheduler.add_job(generate_simulated_station_readings, "interval", minutes=2, id="generate_simulated_station_readings")
        # Run initial simulated backfill & live OWM poll shortly after startup without blocking uvicorn
        scheduler.add_job(
            lambda: generate_simulated_station_readings(backfill_if_empty=True),
            "date",
            run_date=datetime.now(timezone.utc) + timedelta(seconds=3),
            id="initial_sim_backfill",
        )
        scheduler.add_job(
            poll_openweathermap_all_india,
            "date",
            run_date=datetime.now(timezone.utc) + timedelta(seconds=5),
            id="initial_owm_poll",
        )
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

# ── Rate limiter state & handler ────────────────────────────────────────────
app.state.limiter = limiter
try:
    from slowapi import _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
except ImportError:
    pass


# ── CSRF Protection Middleware ──────────────────────────────────────────────
@app.middleware("http")
async def csrf_protect_middleware(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        has_cookie_auth = bool(request.cookies.get("nwip_token"))
        has_bearer_auth = request.headers.get("Authorization", "").startswith("Bearer ")
        path = request.url.path
        if has_cookie_auth and not has_bearer_auth and not path.endswith(("/auth/login", "/auth/register")):
            csrf_cookie = request.cookies.get("nwip_csrf", "")
            csrf_header = request.headers.get("X-CSRF-Token", "")
            if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
                return JSONResponse(status_code=403, content={"detail": "CSRF token missing or invalid"})
    return await call_next(request)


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
