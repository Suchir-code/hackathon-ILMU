"""Supabase client for the backend.

Uses the service_role key, which bypasses Row Level Security.
Only the backend may use it. Always check the user's ownership in our own code.
"""

from functools import lru_cache

from supabase import Client, create_client

from app.core.config import get_settings


@lru_cache
def get_supabase() -> Client:
    s = get_settings()
    if not s.supabase_url or not s.supabase_service_role_key:
        raise RuntimeError(
            "SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY missing. Check your .env file."
        )
    return create_client(s.supabase_url, s.supabase_service_role_key)


def check_supabase_connection() -> bool:
    """Cheap connectivity check used by GET /api/v1/ready.

    Uses the auth admin API instead of querying a table, so readiness does not
    depend on migrations having been applied.
    """
    try:
        get_supabase().auth.admin.list_users(page=1, per_page=1)
    except Exception:
        return False
    return True
