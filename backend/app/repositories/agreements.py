"""agreements + agreement_versions + agreement_changes repositories.

All reads filter by user_id via the agreements table — the backend uses the
service_role key, so RLS does not protect us."""
from typing import Optional
from uuid import UUID

from app.core.db import get_supabase

AGREEMENTS = "agreements"
VERSIONS = "agreement_versions"
CHANGES = "agreement_changes"


def create_agreement(user_id: UUID, submission_id: Optional[UUID] = None, status: str = "draft") -> dict:
    payload: dict = {"user_id": str(user_id), "status": status}
    if submission_id is not None:
        payload["submission_id"] = str(submission_id)
    response = get_supabase().table(AGREEMENTS).insert(payload).execute()
    return response.data[0]


def get_agreement_for_user(agreement_id: UUID, user_id: UUID) -> Optional[dict]:
    response = (
        get_supabase()
        .table(AGREEMENTS)
        .select("*")
        .eq("id", str(agreement_id))
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def list_agreements_for_user(user_id: UUID, limit: int = 50) -> list[dict]:
    response = (
        get_supabase()
        .table(AGREEMENTS)
        .select("*")
        .eq("user_id", str(user_id))
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return response.data or []


def update_agreement(agreement_id: UUID, user_id: UUID, updates: dict) -> Optional[dict]:
    """Update an agreement owned by user_id. Returns the updated row or None."""
    response = (
        get_supabase()
        .table(AGREEMENTS)
        .update(updates)
        .eq("id", str(agreement_id))
        .eq("user_id", str(user_id))
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def create_version(agreement_id: UUID, version_number: int, fields: dict, is_locked: bool = False) -> dict:
    payload = {"agreement_id": str(agreement_id), "version_number": version_number, **fields, "is_locked": is_locked}
    response = get_supabase().table(VERSIONS).insert(payload).execute()
    return response.data[0]


def get_version_for_user(version_id: UUID, user_id: UUID) -> Optional[dict]:
    response = (
        get_supabase()
        .table(VERSIONS)
        .select("*, agreements!inner(user_id)")
        .eq("id", str(version_id))
        .eq("agreements.user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if rows:
        row = dict(rows[0])
        row.pop("agreements", None)  # joined filter table, not part of the row
    return row if rows else None


def list_versions_for_agreement(agreement_id: UUID, user_id: UUID) -> list[dict]:
    response = (
        get_supabase()
        .table(VERSIONS)
        .select("*, agreements!inner(user_id)")
        .eq("agreement_id", str(agreement_id))
        .eq("agreements.user_id", str(user_id))
        .order("version_number")
        .execute()
    )
    rows = response.data or []
    for row in rows:
        row.pop("agreements", None)
    return rows


def create_change(
    agreement_id: UUID,
    original_version_id: UUID,
    changed_fields: dict,
    explanation: Optional[str] = None,
) -> dict:
    payload = {
        "agreement_id": str(agreement_id),
        "original_version_id": str(original_version_id),
        "changed_fields": changed_fields,
        "explanation": explanation,
    }
    response = get_supabase().table(CHANGES).insert(payload).execute()
    return response.data[0]


def list_changes_for_agreement(agreement_id: UUID, user_id: UUID) -> list[dict]:
    response = (
        get_supabase()
        .table(CHANGES)
        .select("*, agreements!inner(user_id)")
        .eq("agreement_id", str(agreement_id))
        .eq("agreements.user_id", str(user_id))
        .order("created_at", desc=True)
        .execute()
    )
    rows = response.data or []
    for row in rows:
        row.pop("agreements", None)
    return rows
