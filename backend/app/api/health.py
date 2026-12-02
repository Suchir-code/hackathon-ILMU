"""Health and readiness probes."""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.db import check_supabase_connection

logger = logging.getLogger("dahjanji.health")

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/ready")
def ready() -> JSONResponse:
    if check_supabase_connection():
        return JSONResponse(status_code=200, content={"status": "ready"})
    logger.error("readiness_check failed: Supabase connection unavailable")
    return JSONResponse(status_code=503, content={"detail": "Supabase connection unavailable."})
