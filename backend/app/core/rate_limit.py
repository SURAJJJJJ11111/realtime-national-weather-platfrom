"""
Redis-backed rate limiting (per user + per IP) using slowapi.
Falls back to in-memory storage when Redis is unavailable (e.g. unit tests).
"""
import logging
from fastapi import Request
from app.core.config import settings
from app.core.security import decode_token

logger = logging.getLogger(__name__)


def _user_and_ip_key(request: Request) -> str:
    """Rate-limit key combining authenticated user_id (if present) and client IP."""
    ip = request.client.host if request.client else "unknown"
    token = None
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
    if not token:
        token = request.cookies.get("nwip_token")

    if token:
        try:
            td = decode_token(token)
            return f"user:{td.user_id}:ip:{ip}"
        except Exception:
            pass
    return f"anon:ip:{ip}"


def _build_limiter():
    try:
        from slowapi import Limiter
        storage_uri = settings.REDIS_URL
        try:
            import redis
            r = redis.from_url(storage_uri, socket_connect_timeout=0.5)
            r.ping()
        except Exception:
            storage_uri = "memory://"
        return Limiter(key_func=_user_and_ip_key, storage_uri=storage_uri)
    except ImportError:
        logger.warning("slowapi not installed — using no-op limiter.")

        class _NoopLimiter:
            def limit(self, *_args, **_kwargs):
                def decorator(fn):
                    return fn
                return decorator

        return _NoopLimiter()


limiter = _build_limiter()
