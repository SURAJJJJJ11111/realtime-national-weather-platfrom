"""
Admin reports endpoint — moderation queue, approve/reject, audit log.
Requires moderator or administrator role.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database.session import get_db
from app.models.weather_report import WeatherReport
from app.models.weather_event import WeatherEvent
from app.models.audit_log import AuditLog
from app.models.station import Station
from app.core.security import require_moderator, require_admin
from app.models.user import User
import structlog

router = APIRouter()
logger = structlog.get_logger()


@router.get("/reports/pending", summary="Reports awaiting moderation [moderator+]")
def pending_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    total = db.query(WeatherReport).filter(
        WeatherReport.verification_status == "pending"
    ).count()
    items = (
        db.query(WeatherReport)
        .filter(WeatherReport.verification_status == "pending")
        .order_by(desc(WeatherReport.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [
            {
                "id": str(r.id),
                "title": r.title,
                "description": r.description[:200],
                "state": r.state,
                "category": r.category,
                "credibility_score": r.credibility_score,
                "source_type": r.source_type,
                "created_at": r.created_at.isoformat(),
            }
            for r in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.patch("/reports/{report_id}/review", summary="Approve or reject a report [moderator+]")
def review_report(
    report_id: uuid.UUID,
    action: str = Query(..., description="accept | reject | flag"),
    note: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    if action not in ("accept", "reject", "flag"):
        raise HTTPException(status_code=422, detail="Action must be accept, reject, or flag")

    report = db.query(WeatherReport).filter(WeatherReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    status_map = {"accept": "accepted", "reject": "rejected", "flag": "flagged"}
    report.verification_status = status_map[action]
    report.updated_at = datetime.now(timezone.utc)

    # Audit log
    log = AuditLog(
        actor_id=current_user.id,
        actor_role=current_user.role.value,
        action=f"report.{action}",
        target_type="weather_report",
        target_id=str(report_id),
        detail={"note": note, "new_status": status_map[action]},
    )
    db.add(log)
    db.commit()

    logger.info(
        "admin.report_reviewed",
        report_id=str(report_id),
        action=action,
        reviewer=str(current_user.id),
    )
    return {"report_id": str(report_id), "new_status": status_map[action], "action": action}


@router.patch("/events/{event_id}/review", summary="Approve or reject a high-severity event [moderator+]")
def review_event(
    event_id: uuid.UUID,
    action: str = Query(..., description="accept | reject | flag"),
    note: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    if action not in ("accept", "reject", "flag"):
        raise HTTPException(status_code=422, detail="Action must be accept, reject, or flag")

    event = db.query(WeatherEvent).filter(WeatherEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Weather event not found")

    status_map = {"accept": "accepted", "reject": "rejected", "flag": "flagged"}
    event.verification_status = status_map[action]
    event.updated_at = datetime.now(timezone.utc)

    log = AuditLog(
        actor_id=current_user.id,
        actor_role=current_user.role.value,
        action=f"event.{action}",
        target_type="weather_event",
        target_id=str(event_id),
        detail={"note": note, "new_status": status_map[action], "severity": event.severity},
    )
    db.add(log)
    db.commit()

    logger.info("admin.event_reviewed", event_id=str(event_id), action=action, reviewer=str(current_user.id))
    return {"event_id": str(event_id), "new_status": status_map[action], "action": action}


@router.get("/stations/health", summary="Station health overview [moderator+]")
def stations_health(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_moderator),
):
    stations = db.query(Station).order_by(desc(Station.last_seen)).all()
    now = datetime.now(timezone.utc)
    result = []
    for s in stations:
        last_seen_minutes = None
        if s.last_seen:
            last_seen_minutes = int((now - s.last_seen).total_seconds() / 60)
        result.append({
            "id": s.id,
            "name": s.name,
            "state": s.state,
            "city": s.city,
            "status": s.status,
            "is_simulated": s.is_simulated,
            "last_seen": s.last_seen.isoformat() if s.last_seen else None,
            "last_seen_minutes_ago": last_seen_minutes,
            "is_stale": last_seen_minutes is not None and last_seen_minutes > 30,
        })
    return {"stations": result, "total": len(result)}


@router.get("/audit-logs", summary="Admin audit log [admin only]")
def audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    total = db.query(AuditLog).count()
    items = (
        db.query(AuditLog)
        .order_by(desc(AuditLog.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [
            {
                "id": str(l.id),
                "actor_id": str(l.actor_id) if l.actor_id else None,
                "actor_role": l.actor_role,
                "action": l.action,
                "target_type": l.target_type,
                "target_id": l.target_id,
                "detail": l.detail,
                "created_at": l.created_at.isoformat(),
            }
            for l in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
