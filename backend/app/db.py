"""Supabase client for the backend.

Uses the service_role key, which bypasses Row Level Security.
Only the backend may use it. Always check the user's ownership in our own code.
"""
from functools import lru_cache

from supabase import Client, create_client

from app.config import get_settings


@lru_cache
def get_supabase() -> Client:
    s = get_settings()
    if not s.supabase_url or not s.supabase_service_role_key:
        raise RuntimeError("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY missing. Check your .env file.")
    return create_client(s.supabase_url, s.supabase_service_role_key)
