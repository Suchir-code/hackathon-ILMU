"""users repository. Reads by id; updates are always scoped by id (the id
comes from the verified auth token, so the row is inherently the caller's)."""

from typing import Optional

from app.core.db import get_supabase

TABLE = "users"

PROFILE_FIELDS = [
    "display_name",
    "preferred_language",
    "is_citizen_pr",
    "worker_type",
    "via_platform",
    "service_category",
    "work_region",
    "whatsapp_phone",
]


def get_user_by_id(user_id: str) -> Optional[dict]:
    response = get_supabase().table(TABLE).select("*").eq("id", str(user_id)).limit(1).execute()
    rows = response.data or []
    return rows[0] if rows else None


def get_user_by_whatsapp_phone(phone: str) -> Optional[dict]:
    """Look up a user by their normalised WhatsApp number (webhook ingest)."""
    response = (
        get_supabase().table(TABLE).select("*").eq("whatsapp_phone", phone).limit(1).execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def update_user_profile(user_id: str, updates: dict) -> Optional[dict]:
    response = get_supabase().table(TABLE).update(updates).eq("id", str(user_id)).execute()
    rows = response.data or []
    return rows[0] if rows else None
