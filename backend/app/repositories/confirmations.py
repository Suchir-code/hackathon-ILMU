"""confirmation_records repository.

Reads filter by the owner through the version -> agreement chain — the
backend uses the service_role key, so RLS does not protect us."""

from typing import Optional
from uuid import UUID

from app.core.db import get_supabase

TABLE = "confirmation_records"


def create_confirmation(
    agreement_version_id: UUID,
    confirmation_method: str,
    confirmation_status: str = "pending",
    confirmation_token_hash: Optional[str] = None,
    token_expires_at: Optional[str] = None,
    evidence_reference: Optional[str] = None,
) -> dict:
    payload = {
        "agreement_version_id": str(agreement_version_id),
        "confirmation_method": confirmation_method,
        "confirmation_status": confirmation_status,
    }
    if confirmation_token_hash is not None:
        payload["confirmation_token_hash"] = confirmation_token_hash
    if token_expires_at is not None:
        payload["token_expires_at"] = token_expires_at
    if evidence_reference is not None:
        payload["evidence_reference"] = evidence_reference
    response = get_supabase().table(TABLE).insert(payload).execute()
    return response.data[0]


def get_by_token_hash(token_hash: str) -> Optional[dict]:
    """Fetch a confirmation record by token hash. Used by the public confirm
    page (no authenticated user), so no user filter applies here — the token
    itself is the capability."""
    response = (
        get_supabase()
        .table(TABLE)
        .select("*")
        .eq("confirmation_token_hash", token_hash)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def get_confirmation_for_user(confirmation_id: UUID, user_id: UUID) -> Optional[dict]:
    # agreement_versions -> agreements must name the FK: three FKs connect the
    # two tables, so a bare embed is ambiguous (PGRST201).
    response = (
        get_supabase()
        .table(TABLE)
        .select(
            "*, agreement_versions!confirmation_records_agreement_version_id_fkey!inner("
            "agreements!agreement_versions_agreement_id_fkey!inner(user_id))"
        )
        .eq("id", str(confirmation_id))
        .eq("agreement_versions.agreements.user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if rows:
        row = dict(rows[0])
        row.pop("agreement_versions", None)
    return row if rows else None


def mark_confirmed(
    confirmation_id: UUID, confirmed_at: str, confirmation_status: str = "confirmed"
) -> Optional[dict]:
    response = (
        get_supabase()
        .table(TABLE)
        .update({"confirmation_status": confirmation_status, "confirmed_at": confirmed_at})
        .eq("id", str(confirmation_id))
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None


def mark_correction_requested(confirmation_id: UUID, note: Optional[str] = None) -> Optional[dict]:
    """Record the hiring party's correction request; the note is kept as the
    evidence reference for the revision flow."""
    updates = {"confirmation_status": "correction_requested"}
    if note:
        updates["evidence_reference"] = note
    response = get_supabase().table(TABLE).update(updates).eq("id", str(confirmation_id)).execute()
    rows = response.data or []
    return rows[0] if rows else None


def get_active_by_token_hash(token_hash: str) -> Optional[dict]:
    """Look up a pending confirmation by token hash.

    Returns None when the token is unknown, already used, or expired — the
    caller treats all three the same way so link state cannot be probed.
    """
    response = (
        get_supabase()
        .table(TABLE)
        .select("*")
        .eq("confirmation_token_hash", token_hash)
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if not rows:
        return None
    row = rows[0]
    if row.get("confirmation_status") != "pending":
        return None
    expires = row.get("token_expires_at")
    if expires is not None:
        import datetime as dt

        try:
            expiry_dt = dt.datetime.fromisoformat(str(expires).replace("Z", "+00:00"))
        except ValueError:
            return None
        if expiry_dt.tzinfo is None:
            expiry_dt = expiry_dt.replace(tzinfo=dt.timezone.utc)
        if expiry_dt <= dt.datetime.now(dt.timezone.utc):
            return None
    return row


def mark_used(
    confirmation_id: UUID, confirmation_status: str, confirmed_at: Optional[str] = None
) -> Optional[dict]:
    """Consume the token: a used link can never be looked up again."""
    updates: dict = {"confirmation_status": confirmation_status}
    if confirmed_at:
        updates["confirmed_at"] = confirmed_at
    response = get_supabase().table(TABLE).update(updates).eq("id", str(confirmation_id)).execute()
    rows = response.data or []
    return rows[0] if rows else None


# --- Public confirm-page lookups ---------------------------------------------
# These run without an authenticated user. They are keyed by the version the
# token points at (the token hash is the capability) and deliberately select
# limited column sets: never worker identity, user ids, or agreement ids.


def get_version_by_id_public(version_id: UUID) -> Optional[dict]:
    """Public view fields for the version a token points at."""
    response = (
        get_supabase()
        .table("agreement_versions")
        .select(
            "version_number, job_title, job_description, hiring_party, work_date, "
            "start_time, end_time, work_location, responsibilities, payment_amount, "
            "payment_unit, payment_method, payment_deadline"
        )
        .eq("id", str(version_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None
