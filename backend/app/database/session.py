from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

_engine = None
_SessionLocal = sessionmaker(autocommit=False, autoflush=False)
Base = declarative_base()


def get_engine():
    """Lazily create the SQLAlchemy engine on first database access."""
    global _engine
    if _engine is None:
        _engine = create_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
        )
    return _engine


def SessionLocal():
    """Create a new database session bound to the lazy engine."""
    return _SessionLocal(bind=get_engine())


def __getattr__(name: str):
    if name == "engine":
        return get_engine()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
