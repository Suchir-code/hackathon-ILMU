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
    response = get_supabase().table(TABLE).select("*").eq("confirmation_token_hash", token_hash).limit(1).execute()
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


def mark_confirmed(confirmation_id: UUID, confirmed_at: str, confirmation_status: str = "confirmed") -> Optional[dict]:
    response = (
        get_supabase()
        .table(TABLE)
        .update({"confirmation_status": confirmation_status, "confirmed_at": confirmed_at})
        .eq("id", str(confirmation_id))
        .execute()
    )
    rows = response.data or []
    return rows[0] if rows else None
