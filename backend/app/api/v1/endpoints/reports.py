"""
Reports endpoint — citizen report submission and retrieval.
Phase 3 will wire this into the Kafka pipeline.
"""
import io
import math
import os
import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.config import settings
from app.core.rate_limit import limiter
from app.database.session import get_db
from app.models.weather_report import WeatherReport, SourceType
from app.schemas.report import ReportOut, ReportList
from app.core.security import get_current_user
from app.models.user import User
import structlog

router = APIRouter()
logger = structlog.get_logger()

ALLOWED_IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "/app/uploads")


def _strip_exif_and_save(raw_bytes: bytes, content_type: str) -> str:
    """Validate image, strip EXIF/GPS metadata, save to disk, and return relative URL."""
    ext = ALLOWED_IMAGE_TYPES.get(content_type)
    if not ext:
        raise HTTPException(status_code=422, detail="Unsupported image type. Allowed: JPEG, PNG, WebP.")

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded photo exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.",
        )

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{ext}"
    dest = os.path.join(UPLOAD_DIR, filename)

    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw_bytes)) as img:
            # Create a fresh image without EXIF / GPS / IPTC / XMP metadata
            clean = Image.new(img.mode, img.size)
            clean.putdata(list(img.getdata()))
            save_fmt = "JPEG" if ext == "jpg" else ext.upper()
            clean.save(dest, format=save_fmt)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid image file: {exc}")

    return f"/uploads/{filename}"


@router.post(
    "",
    response_model=ReportOut,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a citizen weather report",
)
@limiter.limit("10/minute")
async def submit_report(
    request: Request,
    title: str = Form(...),
    description: str = Form(...),
    state: str = Form(...),
    district: Optional[str] = Form(None),
    city: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    reported_at: Optional[str] = Form(None),
    photo: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    # Auth is optional — citizens can report anonymously
    current_user: Optional[User] = Depends(
        lambda: None  # replaced by optional auth in Phase 2 final wiring
    ),
):
    # Basic validation
    if len(title.strip()) < 5:
        raise HTTPException(status_code=422, detail="Title must be at least 5 characters")
    if len(description.strip()) < 10:
        raise HTTPException(status_code=422, detail="Description must be at least 10 characters")
    if latitude is not None and not (-90 <= latitude <= 90):
        raise HTTPException(status_code=422, detail="Invalid latitude")
    if longitude is not None and not (-180 <= longitude <= 180):
        raise HTTPException(status_code=422, detail="Invalid longitude")

    # Parse reported_at
    parsed_time = None
    if reported_at:
        try:
            parsed_time = datetime.fromisoformat(reported_at)
        except ValueError:
            pass

    # Validate and strip EXIF/GPS from uploaded photo if present
    photo_url = None
    if photo is not None and photo.filename:
        raw_bytes = await photo.read()
        photo_url = _strip_exif_and_save(raw_bytes, photo.content_type or "")

    report = WeatherReport(
        title=title.strip(),
        description=description.strip(),
        category=category,
        state=state,
        district=district,
        city=city,
        latitude=latitude,
        longitude=longitude,
        photo_url=photo_url,
        source_type=SourceType.citizen,
        reported_at=parsed_time or datetime.now(timezone.utc),
        verification_status="pending",
        is_processed=False,
    )

    db.add(report)
    db.commit()
    db.refresh(report)

    logger.info("report.submitted", report_id=str(report.id), state=state)

    # Phase 3: publish to Kafka weather.citizen topic here

    return report


@router.get(
    "",
    response_model=ReportList,
    summary="List weather reports with pagination and filters",
)
def list_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    state: Optional[str] = Query(None),
    source_type: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(WeatherReport)

    if state:
        query = query.filter(WeatherReport.state.ilike(f"%{state}%"))
    if source_type:
        query = query.filter(WeatherReport.source_type == source_type)
    if verification_status:
        query = query.filter(WeatherReport.verification_status == verification_status)

    total = query.count()
    pages = math.ceil(total / page_size) if total > 0 else 1
    items = query.order_by(desc(WeatherReport.created_at)).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    return ReportList(items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.get(
    "/{report_id}",
    response_model=ReportOut,
    summary="Get a single report by ID",
)
def get_report(report_id: uuid.UUID, db: Session = Depends(get_db)):
    report = db.query(WeatherReport).filter(WeatherReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return report
