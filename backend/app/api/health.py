
import logging

import redis
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db

router = APIRouter(prefix="/api/health", tags=["health"])
log = logging.getLogger(__name__)

cache = redis.Redis.from_url(
    settings.redis_url,
    socket_connect_timeout=2,
    socket_timeout=2,
)


# Basic health check for UptimeRobot
@router.api_route("", methods=["GET", "HEAD"])
def health():
    return {"status": "ok"}


# Detailed readiness check for database and Redis
@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    checks = {}

    for name, check in (
        ("database", lambda: db.execute(text("SELECT 1"))),
        ("redis", cache.ping),
    ):
        try:
            check()
            checks[name] = "ok"
        except Exception:
            log.exception("%s health check failed", name)
            checks[name] = "down"

    status = 200 if all(v == "ok" for v in checks.values()) else 503

    return JSONResponse(checks, status_code=status)
