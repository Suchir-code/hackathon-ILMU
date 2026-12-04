"""Shared contract and helpers for external-service adapters (SRS 4.9, NFR-006)."""

import logging
import time
from collections.abc import Callable
from typing import Literal, TypeVar

import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger("dahjanji.integrations")

T = TypeVar("T")


class NormalisedInput(BaseModel):
    """Output of every adapter; the agreed hand-off format to backend/AI."""

    source_type: Literal["text", "image", "audio"]
    normalised_text: str
    confidence: float | None = Field(default=None, ge=0, le=1)
    warnings: list[str] = []
    provider: str = ""


class IntegrationError(Exception):
    """Controlled failure from an external service (never leaks secrets)."""

    def __init__(self, message: str, *, retryable: bool = False):
        super().__init__(message)
        self.message = message
        self.retryable = retryable


def with_retries(
    fn: Callable[[], T],
    *,
    attempts: int = 3,
    base_delay: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Run fn, retrying only retryable IntegrationErrors with exponential backoff."""
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except IntegrationError as exc:
            if not exc.retryable or attempt == attempts:
                raise
            logger.warning("retrying attempt=%s reason=%s", attempt, exc.message)
            sleep(base_delay * 2 ** (attempt - 1))
    raise AssertionError("unreachable")


def check_response(resp: httpx.Response, service: str) -> httpx.Response:
    """Map HTTP failures to IntegrationError. 429 and 5xx are retryable."""
    if resp.status_code < 400:
        return resp
    retryable = resp.status_code == 429 or resp.status_code >= 500
    raise IntegrationError(f"{service} returned HTTP {resp.status_code}", retryable=retryable)


def http_call(fn: Callable[[], httpx.Response], service: str) -> httpx.Response:
    """Execute an httpx call, turning timeouts and network errors into IntegrationError."""
    try:
        return check_response(fn(), service)
    except (httpx.TimeoutException, httpx.TransportError) as exc:
        raise IntegrationError(
            f"{service} unreachable: {type(exc).__name__}", retryable=True
        ) from exc
