"""Adapter between the backend and the teammate's ai_engine package.

The backend never imports ai_engine at module import time — that would crash
whenever the package isn't installed (mock mode, CI, frontend-only checkouts).
All access is lazy, through get_provider() / extract() /
extract_proposed_changes() / generate_message().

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

Error mapping (every function):
  InvalidInputError            -> 422
  ProviderError (incl. ProviderConfigurationError) / timeout
                               -> 503 {"detail": "AI service is unavailable. Please try again."}
  output that fails validation -> 502 {"detail": "AI returned an invalid response."}

Mock mode (USE_MOCK_AI=true) keeps the pre-ai_engine behaviour exactly:
extraction returns the fixed sample, change extraction returns an empty
proposal (no changes), and message generation never runs (callers fall back
to their deterministic templates).
"""

import logging
import re
import threading
from datetime import date, datetime
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.core.config import get_settings
from app.schemas.job import JobFields
from app.services import own_extractor, relative_dates, simple_fields
from app.services.masking import mask_contacts
from app.services.pseudonymise import Pseudonymiser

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


def _run_with_timeout(fn, *args, **kwargs):
    """Call fn(*args, **kwargs) in a worker thread with a hard join timeout.
    A provider thread that hangs cannot be interrupted in Python — we return
    control to the request (as a timeout) and let the thread finish or die
    on its own.
    """
    outcome: dict = {}

    def _call():
        try:
            outcome["result"] = fn(*args, **kwargs)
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
    logger.warning(
        "ai_provider_error type=%s upstream_status=%s",
        type(exc).__name__,
        _upstream_status_of(exc),
    )
    # failure_stage and validation_codes are fixed labels set by ai_engine.
    if getattr(exc, "failure_stage", None):
        logger.warning(
            "ai_rejected_reply stage=%s codes=%s",
            exc.failure_stage,
            ",".join(getattr(exc, "validation_codes", None) or ()) or "none",
        )
    return HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL)


def _call_ai_engine(fn, *args, **kwargs):
    """Shared plumbing for every real-mode ai_engine call: provider
    resolution (fail closed), the 20s timeout wrapper, and the error
    mapping. Never returns a partial result — either the validated value or
    an HTTPException. Logs only error class names, never messages or text.
    """
    try:
        # Fail-closed check only: the fn closures resolve the provider
        # themselves (inside the timeout wrapper), which is where factory
        # errors surface for the top-level ai_engine functions.
        get_provider()
    except AIEngineNotInstalled:
        logger.error("ai_engine not installed; set USE_MOCK_AI=true or install ai_engine")
        raise HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL) from None
    except Exception as exc:
        # The factory itself failed (e.g. ProviderConfigurationError when a
        # mock provider is configured but real AI was required). Log the
        # error type + upstream status only — never the message, which could
        # echo a key.
        if isinstance(exc, _ai_errors()):
            raise _map_ai_error(exc) from None
        logger.warning(
            "ai_provider_error type=%s upstream_status=%s",
            type(exc).__name__,
            _upstream_status_of(exc),
        )
        raise HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL) from None

    result = _run_with_timeout(fn, *args, **kwargs)

    if isinstance(result, TimeoutError):
        logger.warning("ai_timeout after %ss", PROVIDER_TIMEOUT_SECONDS)
        raise HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL) from None
    if isinstance(result, BaseException):
        if isinstance(result, _ai_errors()):
            raise _map_ai_error(result) from None
        logger.warning(
            "ai_provider_error type=%s upstream_status=%s",
            type(result).__name__,
            _upstream_status_of(result),
        )
        raise HTTPException(status_code=503, detail=SERVICE_UNAVAILABLE_DETAIL) from None
    return result


def _upstream_status_of(exc: BaseException) -> str:
    """Extract an upstream HTTP status for logging; class name + status only."""
    status = re.search(r"HTTP (\d{3})", str(exc))
    return status.group(1) if status else "none"


def _validate_job_fields_payload(result) -> JobFields:
    """Convert an ai_engine JobFields (or payload dict) into the backend's
    own model; anything else is a 502."""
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


def extract(text: str, today: Optional[str] = None) -> JobFields:
    """Run extraction and map ai_engine failures to HTTP-shaped errors."""
    settings = get_settings()
    if settings.use_mock_ai:
        # Imported here to avoid the extract <-> adapter circular import.
        from app.services.extract import mock_extract

        return mock_extract(text)

    text = mask_contacts(text)  # the AI does not need contact details
    clear = simple_fields.read(text)
    own = own_extractor.read(text, date.fromisoformat(today) if today else None)
    if settings.own_extractor_first and own_extractor.is_complete(own):
        # Our own reader found everything that matters: no paid AI call.
        logger.info("ai_call_skipped reason=own_extractor")
        return JobFields.model_validate(own)
    stand_ins = _stand_ins()
    if stand_ins:
        text = stand_ins.mask_text(text)

    def _call():
        provider = get_provider()
        return provider.extract_job_information(text, today)

    result = _validate_job_fields_payload(_call_ai_engine(_call))
    result = stand_ins.restore_fields(result) if stand_ins else result
    result = _check_work_date(_apply_clear_values(result, clear), text, today)
    result = _fill_blanks(result, own)
    if result.payment_deadline is None and result.work_date and simple_fields.pays_same_day(text):
        result = result.model_copy(update={"payment_deadline": result.work_date})
    return result


_FILLABLE = (
    "job_title",
    "work_location",
    "hiring_party",
    "worker_name",
    "work_date",
    "working_duration",
    "benefits",
    "responsibilities",
)


def _fill_blanks(fields: JobFields, own: dict) -> JobFields:
    """Use our own reader's values where the AI gave none (never replaces the AI's)."""
    updates = {n: own[n] for n in _FILLABLE if own.get(n) and getattr(fields, n) is None}
    if not updates:
        return fields
    quotes = {**fields.source_quotes}
    quotes.update({n: own["source_quotes"][n] for n in updates if n in own["source_quotes"]})
    return fields.model_copy(update={**updates, "source_quotes": quotes})


_CLEAR_FIELDS = ("payment_amount", "payment_unit", "start_time", "end_time", "payment_method")


def _apply_clear_values(fields: JobFields, clear: dict) -> JobFields:
    """Prefer what fixed code read clearly (simple_fields.py) over the AI."""
    updates = {name: clear[name] for name in _CLEAR_FIELDS if name in clear}
    if not updates:
        return fields
    current = fields.model_dump()
    changed = [n for n, v in updates.items() if current[n] is not None and current[n] != v]
    if changed:
        logger.warning("ai_value_replaced fields=%s", ",".join(changed))
    quotes = {**current["source_quotes"]}
    for name in updates:
        if name in clear.get("source_quotes", {}):
            quotes[name] = clear["source_quotes"][name]
    return JobFields.model_validate({**current, **updates, "source_quotes": quotes})


def _check_work_date(fields: JobFields, text: str, today: Optional[str]) -> JobFields:
    """Correct the AI's date for clear phrases like 'Jumaat ni' (relative_dates.py)."""
    if fields.work_date is None or not today:
        return fields
    quote = fields.source_quotes.get("work_date") or ""
    correct = relative_dates.resolve(quote, date.fromisoformat(today)) or relative_dates.resolve(
        text, date.fromisoformat(today)
    )
    if correct is None or correct == fields.work_date:
        return fields
    logger.warning("work_date_corrected")
    return fields.model_copy(update={"work_date": correct})


def extract_proposed_changes(
    confirmed: JobFields, text: str, today: Optional[str] = None
) -> JobFields:
    """Contextual amendment extraction: the AI understands WHICH fields the
    message proposes (relative operations already resolved to absolute
    values by ai_engine); the backend's deterministic comparator still does
    all comparison, classification and money math.

    Mock mode: an empty proposal (no changes) — same behaviour as before,
    so unrelated/repeated messages yield "no changes" without a key.
    """
    settings = get_settings()
    if settings.use_mock_ai:
        # The backend's pre-ai_engine approximation: run full extraction on
        # the message and let detect_changes' filled-only rule drop unset
        # fields. The fixed mock returns the same fields every time, so
        # repeated/unrelated text gives no changes.
        from app.services.extract import mock_extract

        return mock_extract(text)

    text = mask_contacts(text)  # the AI does not need contact details
    duration_was_unset = confirmed.working_duration is None
    stand_ins = _stand_ins()
    if stand_ins:
        confirmed = stand_ins.mask_fields(confirmed)
        text = stand_ins.mask_text(text)

    def _call():
        import ai_engine

        return ai_engine.extract_proposed_changes(confirmed, text, today, require_real=True)

    result = _validate_job_fields_payload(_call_ai_engine(_call))
    result = stand_ins.restore_fields(result) if stand_ins else result
    if duration_was_unset and result.working_duration and not simple_fields.mentions_duration(text):
        # The AI worked a duration out from new times; that is not a change
        # the message proposed, and the hours change already shows it.
        result = result.model_copy(update={"working_duration": None})
    return result


def _stand_ins() -> Optional[Pseudonymiser]:
    """A fresh name/address swapper for one AI call, or None when switched off."""
    return Pseudonymiser() if get_settings().mask_names_for_ai else None


_MESSAGE_MAX_LENGTH = 2000


def generate_message(
    fields: JobFields,
    missing_fields: list[str],
    language: str,
    mode: str = "clarification",
    intention: Optional[str] = None,
) -> str:
    """Generate an editable clarification or negotiation message.

    clarification: ai_engine.generate_clarification(fields, missing_fields,
        language). negotiation: ai_engine.generate_negotiation_message(
        fields, intention, language) — the intention is built by the caller
        from the job's own fields, never invented here.

    Mock mode: raises _MockModeUnsupported so the caller can use its
    deterministic template (this function has no mock equivalent).
    """
    settings = get_settings()
    if settings.use_mock_ai:
        raise _MockModeUnsupported()

    stand_ins = _stand_ins()
    if stand_ins:
        fields = stand_ins.mask_fields(fields)
        if intention:
            intention = stand_ins.mask_text(intention)

    def _call():
        import ai_engine

        if mode == "negotiation":
            return ai_engine.generate_negotiation_message(
                fields, intention or "", language, require_real=True
            )
        # Ask only about missing_fields: the extractor often lists empty optional
        # fields as uncertain, and the model would ask about all of them.
        asked = fields.model_copy(update={"uncertain_fields": []})
        return ai_engine.generate_clarification(asked, missing_fields, language, require_real=True)

    result = _call_ai_engine(_call)
    # Validate the output: non-empty string, sensible length, no JSON or
    # markdown wrapper (the AI contract is plain text).
    if not isinstance(result, str):
        logger.warning("ai_invalid_response type=%s", type(result).__name__)
        raise HTTPException(status_code=502, detail=INVALID_RESPONSE_DETAIL)
    message = result.strip()
    if not message or len(message) > _MESSAGE_MAX_LENGTH:
        logger.warning("ai_invalid_message_length")
        raise HTTPException(status_code=502, detail=INVALID_RESPONSE_DETAIL)
    stripped = message.strip("` \n\t")
    if stripped.startswith("{") or stripped.startswith("["):
        logger.warning("ai_invalid_message_wrapper")
        raise HTTPException(status_code=502, detail=INVALID_RESPONSE_DETAIL)
    return stand_ins.restore(message) if stand_ins else message


class _MockModeUnsupported(Exception):
    """Internal: raised in mock mode so callers fall back to templates."""
