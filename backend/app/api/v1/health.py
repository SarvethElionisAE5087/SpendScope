"""Readiness check. Liveness stays at GET /health, outside /api/v1."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import check_database, get_db
from app.core.errors import ServiceUnavailableError
from app.schemas.health import ReadinessResponse

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/ready")
def readiness(db: Annotated[Session, Depends(get_db)]) -> ReadinessResponse:
    """Ready when the database answers. Used by deployment health checks."""
    try:
        check_database(db)
    except SQLAlchemyError as exc:
        # Log only the error type: driver messages can include host and user names.
        logger.warning("Database unreachable", extra={"error_type": type(exc).__name__})
        raise ServiceUnavailableError("The database is not reachable.") from exc
    return ReadinessResponse(status="ready", database="ok")
