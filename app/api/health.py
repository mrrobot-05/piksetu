"""Health endpoint. Deliberately makes no network calls and spends no credits."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings, sie_configured
from app.db import get_db
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:  # pragma: no cover - degraded path is hard to trigger in tests
        # Log the detail server-side only; never leak a DSN or traceback to clients.
        logger.exception("Database health check failed")
        db_status = "error"

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        db=db_status,
        sie="configured" if sie_configured() else "missing",
        version=settings.app_version,
        time=datetime.now(timezone.utc),
    )
