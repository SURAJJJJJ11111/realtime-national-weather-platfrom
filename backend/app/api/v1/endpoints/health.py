from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database.session import get_db
from datetime import datetime, timezone

router = APIRouter()


@router.get("", summary="System health check")
def health_check(db: Session = Depends(get_db)):
    db_ok = False
    db_version = None
    try:
        result = db.execute(text("SELECT version()"))
        db_version = result.scalar()
        db_ok = True
    except Exception as e:
        db_version = str(e)

    return {
        "status": "healthy" if db_ok else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "National Weather Intelligence Platform",
        "version": "1.0.0",
        "database": {
            "connected": db_ok,
            "version": db_version,
        },
    }
