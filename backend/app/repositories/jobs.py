"""job_submissions repository. All reads filter by user_id — the backend uses
the service_role key, so RLS does not protect us."""

from typing import Optional
from uuid import UUID

from app.core.db import get_supabase

TABLE = "job_submissions"


def create_submission(
    user_id: UUID,
    source_type: str,
    normalised_text: str,
    extracted_fields: Optional[dict] = None,
    processing_status: str = "extracted",
) -> dict:
    """Insert a job submission row and return it as a dict."""
    payload = {
        "user_id": str(user_id),
        "source_type": source_type,
        "normalised_text": normalised_text,
        "extracted_fields": extracted_fields,
        "processing_status": processing_status,
    }
    response = get_supabase().table(TABLE).insert(payload).execute()
    return response.data[0]


def get_submission_for_user(submission_id: UUID, user_id: UUID) -> Optional[dict]:
    """Fetch one submission, only if it belongs to the given user."""
    response = (
        get_supabase()
        .table(TABLE)
        .select("*")
        .eq("id", str(submission_id))
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def find_same_text_extraction(user_id: UUID, normalised_text: str) -> Optional[dict]:
    """The user's latest successful extraction of exactly this text, if any."""
    response = (
        get_supabase()
        .table(TABLE)
        .select("extracted_fields, created_at")
        .eq("user_id", str(user_id))
        .eq("normalised_text", normalised_text)
        .eq("processing_status", "extracted")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def list_submissions_for_user(user_id: UUID, limit: int = 50) -> list[dict]:
    response = (
        get_supabase()
        .table(TABLE)
        .select("*")
        .eq("user_id", str(user_id))
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return response.data or []
