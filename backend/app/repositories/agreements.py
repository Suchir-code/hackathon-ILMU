"""agreements + agreement_versions + agreement_changes repositories.

All reads filter by user_id via the agreements table — the backend uses the
service_role key, so RLS does not protect us."""

from typing import Optional
from uuid import UUID

from app.core.db import get_supabase

AGREEMENTS = "agreements"
VERSIONS = "agreement_versions"
CHANGES = "agreement_changes"


def create_agreement(
    user_id: UUID, submission_id: Optional[UUID] = None, status: str = "draft"
) -> dict:
    payload: dict = {"user_id": str(user_id), "status": status}
    if submission_id is not None:
        payload["submission_id"] = str(submission_id)
    response = get_supabase().table(AGREEMENTS).insert(payload).execute()
    return response.data[0]


def delete_agreement(agreement_id: UUID, user_id: UUID) -> bool:
    """Delete an agreement owned by user_id. Used to roll back a failed
    agreement+version insert. Returns True when a row was removed."""
    response = (
        get_supabase()
        .table(AGREEMENTS)
        .delete()
        .eq("id", str(agreement_id))
        .eq("user_id", str(user_id))
        .execute()
    )
    return bool(response.data)


def _embedded_version(raw) -> Optional[dict]:
    """PostgREST embeds a many-to-one relation as a single object (or null),
    not a list — but be defensive: accept dict, list, or null either way."""
    if raw is None:
        return None
    if isinstance(raw, list):
        return raw[0] if raw else None
    return raw


def get_agreement_with_version(agreement_id: UUID, user_id: UUID) -> Optional[dict]:
    """Fetch an agreement plus its current version's fields in one query.

    Returns {agreement columns..., "current_version": {...}} or None.
    """
    response = (
        get_supabase()
        .table(AGREEMENTS)
        .select("*, agreement_versions!agreements_current_version_id_fkey(*)")
        .eq("id", str(agreement_id))
        .eq("user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if not rows:
        return None
    row = dict(rows[0])
    row["current_version"] = _embedded_version(row.pop("agreement_versions", None))
    return row


def list_agreements_with_titles(user_id: UUID, limit: int = 100) -> list[dict]:
    """List agreements newest first, joining the current version for the
    job title / hiring party shown in the list view."""
    response = (
        get_supabase()
        .table(AGREEMENTS)
        .select(
            "id, status, updated_at, "
            "agreement_versions!agreements_current_version_id_fkey(job_title, hiring_party)"
        )
        .eq("user_id", str(user_id))
        .order("updated_at", desc=True)
        .limit(limit)
        .execute()
    )
    rows = response.data or []
    summaries = []
    for row in rows:
        row = dict(row)
        version = _embedded_version(row.pop("agreement_versions", None)) or {}
        summaries.append(
            {
                "id": row["id"],
                "status": row["status"],
                "updated_at": row["updated_at"],
                "job_title": version.get("job_title"),
                "hiring_party": version.get("hiring_party"),
            }
        )
    return summaries


def lock_version(version_id: UUID) -> Optional[dict]:
    """Set is_locked on a version row. Once locked, the DB trigger blocks
    updates; this is what makes a confirmed version immutable history."""
    response = (
        get_supabase()
        .table(VERSIONS)
        .update({"is_locked": True})
        .eq("id", str(version_id))
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def get_agreement_by_version_id(version_id: UUID) -> Optional[dict]:
    """Resolve the agreement a version belongs to, via the version's
    agreement_id FK. Used by the public confirm action, where there is no
    authenticated user to filter by — the token hash is the capability."""
    version = (
        get_supabase()
        .table(VERSIONS)
        .select("agreement_id")
        .eq("id", str(version_id))
        .limit(1)
        .execute()
    )
    rows = version.data or []
    if not rows:
        return None
    agreement_id = rows[0]["agreement_id"]
    agreement = (
        get_supabase().table(AGREEMENTS).select("*").eq("id", str(agreement_id)).limit(1).execute()
    )
    arows = agreement.data or []
    return arows[0] if arows else None


def update_agreement_fields(agreement_id: UUID, updates: dict) -> Optional[dict]:
    """Update agreement columns by id alone (no user filter).

    Only for the public confirm action path, where the token hash is the
    capability and the agreement id was resolved server-side from it.
    """
    response = (
        get_supabase().table(AGREEMENTS).update(updates).eq("id", str(agreement_id)).execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def update_version_fields(version_id: UUID, agreement_id: UUID, fields: dict) -> Optional[dict]:
    """Update a version's JobFields columns, scoped to its agreement.

    The caller has already verified the agreement belongs to the requesting
    user; the agreement_id filter here keeps the update inside that
    agreement. Returns the updated row or None. The DB trigger blocks this
    outright when the row is locked.
    """
    response = (
        get_supabase()
        .table(VERSIONS)
        .update(fields)
        .eq("id", str(version_id))
        .eq("agreement_id", str(agreement_id))
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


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


def create_version(
    agreement_id: UUID, version_number: int, fields: dict, is_locked: bool = False
) -> dict:
    payload = {
        "agreement_id": str(agreement_id),
        "version_number": version_number,
        **fields,
        "is_locked": is_locked,
    }
    response = get_supabase().table(VERSIONS).insert(payload).execute()
    return response.data[0]


def get_version_for_user(version_id: UUID, user_id: UUID) -> Optional[dict]:
    # agreement_versions <-> agreements has three FKs (agreement_id,
    # current_version_id, latest_confirmed_version_id), so the embed must name
    # the FK explicitly or PostgREST rejects it as ambiguous (PGRST201).
    response = (
        get_supabase()
        .table(VERSIONS)
        .select("*, agreements!agreement_versions_agreement_id_fkey!inner(user_id)")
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
    # Explicit FK for the same PGRST201 reason as get_version_for_user.
    response = (
        get_supabase()
        .table(VERSIONS)
        .select("*, agreements!agreement_versions_agreement_id_fkey!inner(user_id)")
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


# --- Change detection / revisions ---------------------------------------------


def get_change_for_user(change_id: UUID, agreement_id: UUID, user_id: UUID) -> Optional[dict]:
    """Fetch one agreement_changes row, scoped to the user's agreement.

    Two plain lookups (change, then agreement) rather than an embedded join:
    the filter stays explicit and there is no embed shape to get wrong.
    """
    response = (
        get_supabase()
        .table(CHANGES)
        .select("*")
        .eq("id", str(change_id))
        .eq("agreement_id", str(agreement_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if not rows:
        return None
    # Ownership: the agreement (already scoped by agreement_id) must be the
    # caller's.
    agreement = get_agreement_for_user(agreement_id, user_id)
    if agreement is None:
        return None
    return rows[0]


def update_change(change_id: UUID, updates: dict) -> Optional[dict]:
    """Update an agreement_changes row by id. The caller verified ownership
    and agreement scope through get_change_for_user."""
    response = get_supabase().table(CHANGES).update(updates).eq("id", str(change_id)).execute()
    rows = response.data or []
    return rows[0] if rows else None


def count_pending_changes(agreement_id: UUID) -> int:
    """Pending changes remaining for an agreement (drives the reject flow's
    decision to restore the confirmed status)."""
    response = (
        get_supabase()
        .table(CHANGES)
        .select("id", count="exact")
        .eq("agreement_id", str(agreement_id))
        .eq("review_status", "pending")
        .execute()
    )
    return response.count or 0


def get_version_by_id(version_id: UUID) -> Optional[dict]:
    """Fetch a version row by id (service-side; ownership verified by caller)."""
    response = (
        get_supabase().table(VERSIONS).select("*").eq("id", str(version_id)).limit(1).execute()
    )
    rows = response.data or []
    return rows[0] if rows else None
