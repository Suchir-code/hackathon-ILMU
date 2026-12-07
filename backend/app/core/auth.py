"""Supabase Auth dependency for protected endpoints."""

import logging
from typing import Optional

from fastapi import Depends, HTTPException, Request

from app.core.db import get_supabase
from app.core.errors import request_path

logger = logging.getLogger("dahjanji.auth")


def get_current_user(request: Request) -> str:
    """Verify the Supabase JWT and return the authenticated user id.

    Expects "Authorization: Bearer <token>". Raises 401 with the standard
    {"detail": ...} shape when the header is missing or the token is invalid.

    Tokens are never logged.
    """
    auth_header: Optional[str] = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    token = auth_header[len("Bearer ") :].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    try:
        response = get_supabase().auth.get_user(token)
    except Exception:
        logger.warning("auth_failed reason=supabase_error path=%s", request_path(request))
        raise HTTPException(status_code=401, detail="Not authenticated.") from None
    user = getattr(response, "user", None)
    user_id = getattr(user, "id", None)
    if response is None or user_id is None:
        logger.warning("auth_failed reason=invalid_token path=%s", request_path(request))
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return str(user_id)


# Convenience alias for endpoint signatures: CurrentUser = Depends(get_current_user)
CurrentUser = Depends(get_current_user)


def optional_current_user(request: Request) -> Optional[str]:
    """Supabase JWT verification that never rejects: returns the user id when
    a valid token is present, None for missing or invalid tokens. For
    endpoints that work both authed and public (e.g. /rights).

    Tokens are never logged.
    """
    auth_header: Optional[str] = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    token = auth_header[len("Bearer ") :].strip()
    if not token:
        return None
    try:
        response = get_supabase().auth.get_user(token)
    except Exception:
        return None
    user = getattr(response, "user", None)
    user_id = getattr(user, "id", None)
    return str(user_id) if user_id is not None else None
