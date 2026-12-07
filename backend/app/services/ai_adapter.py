"""Adapter between the backend and the teammate's ai_engine package.

The backend never imports ai_engine at module import time — that would crash
whenever the package isn't installed (mock mode, CI, frontend-only checkouts).
All access is lazy, through get_provider() / extract().

Provider selection, in order:
  1. USE_MOCK_AI=true  -> the backend's own mock (no ai_engine at all)
  2. ai_engine.providers.get_provider(require_real=True)  -> the only real path.
     The factory reads AI_ENGINE_PROVIDER; with require_real=True a
     mis-configured mock provider raises ProviderConfigurationError instead
     of silently returning mock data — we fail closed when real AI was asked
     for. If ai_engine.providers has no callable get_provider, we raise
     AIEngineNotInstalled (no MockAIProvider fallback).

Switching providers is a config change (AI_ENGINE_PROVIDER + key), not a
code change.

Error mapping (extract):
  InvalidInputError            -> 422
  ProviderError (incl. ProviderConfigurationError) / timeout
                               -> 503 {"detail": "AI service is unavailable. Please try again."}
  output that fails validation -> 502 {"detail": "AI returned an invalid response."}
"""

import logging
import re
import threading
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.core.config import get_settings
from app.schemas.job import JobFields

logger = logging.getLogger("dahjanji.ai")

PROVIDER_TIMEOUT_SECONDS = 20

SERVICE_UNAVAILABLE_DETAIL = "AI service is unavailable. Please try again."
INVALID_RESPONSE_DETAIL = "AI returned an invalid response."


class AIEngineNotInstalled(RuntimeError):
    """Raised when USE_MOCK_AI is false but ai_engine is not installed."""


def today_kuala_lumpur() -> str:
    """Current date in Asia/Kuala_Lumpur as YYYY-MM-DD — the reference date
    the AI uses to resolve relative phrases like 'Sabtu ni'."""
    return datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).date().isoformat()


def get_provider():
    """Build the extraction provider. See the module docstring for the order."""
    settings = get_settings()
    if settings.use_mock_ai:
        return None  # the backend mock is used directly by extract()
    try:
        import ai_engine.providers as ai_providers
    except ImportError as exc:
        raise AIEngineNotInstalled(
            "USE_MOCK_AI is false but the ai_engine package is not installed. "
            "Install it (pip install -e .. from backend/) or set USE_MOCK_AI=true."
        ) from exc
    factory = getattr(ai_providers, "get_provider", None)
    if not callable(factory):
        raise AIEngineNotInstalled(
            "The installed ai_engine package has no get_provider() factory "
            "(too old a version?). Install the ai_engine package that "
            "provides ai_engine.providers.get_provider, or set USE_MOCK_AI=true."
        )
    # require_real=True: a mock provider must fail closed here instead of
    # silently returning mock data when real AI was configured.
    return factory(require_real=True)  # reads AI_ENGINE_PROVIDER


def _ai_errors() -> tuple[type, ...]:
    """ai_engine's exception classes, imported lazily; () when unavailable."""
    try:
        from ai_engine.exceptions import InvalidInputError, ProviderError

        return (InvalidInputError, ProviderError)
    except ImportError:
        return ()


def _run_with_timeout(provider, text: str, today: Optional[str]):
    """Call provider.extract_job_information in a worker thread with a hard
    join timeout. A provider thread that hangs cannot be interrupted in
    Python — we return control to the request (as a timeout) and let the
    thread finish or die on its own.
    """
    outcome: dict = {}

    def _call():
        try:
            outcome["result"] = provider.extract_job_information(text, today)
        except BaseException as exc:  # re-raised by the caller below
            outcome["error"] = exc

    worker = threading.Thread(target=_call, daemon=True)
    worker.start()
    worker.join(PROVIDER_TIMEOUT_SECONDS)
    if worker.is_alive():
        return TimeoutError()
    if "error" in outcome:
        return outcome["error"]
    return outcome.get("result")


def _map_ai_error(exc: Exception) -> HTTPException:
    try:
        from ai_engine.exceptions import InvalidInputError
    except ImportError:
        return HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL)
    if isinstance(exc, InvalidInputError):
        return HTTPException(status_code=422, detail=str(exc) or "Invalid input for AI extraction.")
    # Log the type and any upstream HTTP status only, never the message itself.
    status = re.search(r"HTTP (\d{3})", str(exc))
    logger.warning(
        "ai_provider_error type=%s upstream_status=%s",
        type(exc).__name__,
        status.group(1) if status else "none",
    )
    return HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL)


def extract(text: str, today: Optional[str] = None) -> JobFields:
    """Run extraction and map ai_engine failures to HTTP-shaped errors."""
    settings = get_settings()
    if settings.use_mock_ai:
        # Imported here to avoid the extract <-> adapter circular import.
        from app.services.extract import mock_extract

        return mock_extract(text)

    try:
        provider = get_provider()
    except AIEngineNotInstalled:
        logger.error("ai_engine not installed; set USE_MOCK_AI=true or install ai_engine")
        raise HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL) from None
    except Exception as exc:
        # The factory itself failed (e.g. ProviderConfigurationError when a
        # mock provider is configured but real AI was required). Log the
        # error type only — never the message, which could echo a key.
        if isinstance(exc, _ai_errors()):
            raise _map_ai_error(exc) from None
        logger.warning("ai_provider_error type=%s", type(exc).__name__)
        raise HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL) from None
    result = _run_with_timeout(provider, text, today)

    if isinstance(result, TimeoutError):
        logger.warning("ai_timeout after %ss", PROVIDER_TIMEOUT_SECONDS)
        raise HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL) from None
    if isinstance(result, BaseException):
        if isinstance(result, _ai_errors()):
            raise _map_ai_error(result) from None
        logger.warning("ai_provider_error type=%s", type(result).__name__)
        raise HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL) from None

    payload = getattr(result, "as_backend_payload", None)
    if callable(payload):
        result = payload()
    if not isinstance(result, dict):
        logger.warning("ai_invalid_response type=%s", type(result).__name__)
        raise HTTPException(status_code=502, detail=INVALID_RESPONSE_DETAIL)
    try:
        return JobFields.model_validate(result)
    except Exception:
        logger.warning("ai_invalid_payload")
        raise HTTPException(status_code=502, detail=INVALID_RESPONSE_DETAIL) from None
