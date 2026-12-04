"""Confirmation tokens and rate limiting for the public confirm endpoints.

The raw token exists only in the link sent to the hiring party and in the
one-time confirm_url response. The database stores a SHA-256 hash; logs never
see either form.
"""

import datetime as dt
import hashlib
import secrets
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import get_settings

TOKEN_TTL_DAYS = 7
RATE_LIMIT_REQUESTS = 20
RATE_LIMIT_WINDOW_SECONDS = 60


def generate_confirmation_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_expiry() -> str:
    expires = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=TOKEN_TTL_DAYS)
    return expires.isoformat()


def build_confirm_url(token: str) -> str:
    return f"{get_settings().frontend_base_url.rstrip('/')}/confirm/{token}"


class RateLimiter:
    """Sliding-window per-key counter. Single-process only — fine for now;
    swap for Redis if we ever run multiple backend instances."""

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> bool:
        """Record a hit and return True if the request is within the limit."""
        now = time.monotonic()
        window = self._hits[key]
        while window and window[0] <= now - self.window_seconds:
            window.popleft()
        if len(window) >= self.max_requests:
            return False
        window.append(now)
        return True


_confirm_rate_limiter = RateLimiter(RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS)


def client_ip(request: Request) -> str:
    """The caller's IP for rate limiting.

    X-Forwarded-For is a list: "client, proxy1, proxy2, ...". The client
    controls every entry EXCEPT the ones appended by trusted proxies on our
    side, so the *last* entry is the one our hosting proxy (e.g. Render)
    actually observed — the first entry is trivially spoofable and would let
    an attacker reset their own limit. Falls back to the socket peer when
    no proxy header is present (local dev, direct access).
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        entries = [e.strip() for e in forwarded.split(",") if e.strip()]
        if entries:
            return entries[-1]
    return request.client.host if request.client else "unknown"


def enforce_confirm_rate_limit(request: Request) -> None:
    if not _confirm_rate_limiter.check(client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many requests. Try again in a minute.")


def reset_rate_limiter() -> None:
    """Test helper."""
    _confirm_rate_limiter._hits.clear()
