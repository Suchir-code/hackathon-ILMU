"""Central error handling and structured logging.

Every error response uses the same {"detail": ...} shape, including validation
errors that FastAPI would otherwise return as {"detail": [...]}.
"""

import json
import logging
import re
import sys
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("dahjanji")

# The confirmation token is a capability: it must never reach the logs. Paths
# like /api/v1/confirm/<token> are redacted before any logging.
_TOKEN_SEGMENT = re.compile(r"(/confirm/)([^/?#]+)")


def redact_path(path: str) -> str:
    """Return the request path with the confirmation-token segment masked.

    redact_path("/api/v1/confirm/abc123") -> "/api/v1/confirm/[token]"
    """
    return _TOKEN_SEGMENT.sub(r"\1[token]", path)


def request_path(request: Request) -> str:
    """The request path, redacted. Use this instead of request.url.path in
    any log call."""
    return redact_path(request.url.path)


class AppError(Exception):
    """Raise for expected, user-facing failures (e.g. agreement not found)."""

    def __init__(self, detail: str, status_code: int = 400):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _detail_response(status_code: int, detail: Any) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": detail})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "app_error path=%s status=%s detail=%s",
            request_path(request),
            exc.status_code,
            exc.detail,
        )
        return _detail_response(exc.status_code, exc.detail)

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        logger.warning("http_error path=%s status=%s", request_path(request), exc.status_code)
        return _detail_response(exc.status_code, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Collapse Pydantic's list-of-objects into one readable message so the
        # body stays {"detail": string} like every other error.
        parts = []
        for err in exc.errors():
            loc = ".".join(str(p) for p in err.get("loc", []) if p != "body")
            parts.append(f"{loc}: {err.get('msg')}" if loc else str(err.get("msg")))
        detail = "; ".join(parts) or "Invalid request body."
        logger.warning("validation_error path=%s detail=%s", request_path(request), detail)
        return _detail_response(422, detail)

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error path=%s", request_path(request), exc_info=exc)
        return _detail_response(500, "Internal server error.")


class JsonFormatter(logging.Formatter):
    """One JSON object per log line, so logs are greppable and machine-parsable."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # Quiet the noisiest third-party loggers so our own lines stay readable.
    for name in ("uvicorn.access",):
        logging.getLogger(name).setLevel(logging.WARNING)
