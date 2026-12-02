"""Optional auth: returns the user id when a valid token is present, None
otherwise — for endpoints that work both authed and public."""

import logging
from typing import Optional

from fastapi import Request

from app.core.db import get_supabase

logger = logging.getLogger("dahjanji.auth")


def optional_current_user(request: Request) -> Optional[str]:
    """Supabase JWT verification that never rejects: None for missing or
    invalid tokens. Tokens are never logged."""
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
