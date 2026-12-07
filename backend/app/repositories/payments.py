"""payments repository (SRS 9.4).

Reads filter by the owner through the agreement — the service key bypasses
RLS, so the user_id filter is the real protection."""

from typing import Optional
from uuid import UUID

from app.core.db import get_supabase

TABLE = "payments"
AGREEMENTS = "agreements"


def get_payment_for_agreement(agreement_id: UUID, user_id: UUID) -> Optional[dict]:
    # Embed agreements so the user_id filter applies (PGRST108 otherwise:
    # filtering on a table that isn't part of the select).
    response = (
        get_supabase()
        .table(TABLE)
        .select("*, agreements!payments_agreement_id_fkey!inner(user_id)")
        .eq("agreement_id", str(agreement_id))
        .eq("agreements.user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if rows:
        row = dict(rows[0])
        row.pop("agreements", None)  # joined filter table, not part of the row
        return row
    return None


def create_payment(
    agreement_id: UUID,
    expected_amount: str,
    payment_deadline: Optional[str] = None,
    received_amount: str = "0.00",
    payment_status: str = "pending",
) -> dict:
    payload = {
        "agreement_id": str(agreement_id),
        "expected_amount": expected_amount,
        "received_amount": received_amount,
        "payment_status": payment_status,
    }
    if payment_deadline is not None:
        payload["payment_deadline"] = payment_deadline
    response = get_supabase().table(TABLE).insert(payload).execute()
    return response.data[0]


def update_payment(payment_id: UUID, updates: dict) -> Optional[dict]:
    """Update a payments row by id. The caller verified ownership first."""
    response = get_supabase().table(TABLE).update(updates).eq("id", str(payment_id)).execute()
    rows = response.data or []
    return rows[0] if rows else None


def list_outstanding_payments(user_id: UUID) -> list[dict]:
    """The user's payment rows joined with the current version's job title,
    for agreements that are not fully paid. Ordering (overdue first, then by
    deadline) is applied by the caller after status computation."""
    response = (
        get_supabase()
        .table(TABLE)
        .select(
            "*, agreements!payments_agreement_id_fkey!inner("
            "id, user_id, "
            "agreement_versions!agreements_current_version_id_fkey(job_title)"
            ")"
        )
        .eq("agreements.user_id", str(user_id))
        .neq("payment_status", "paid")
        .order("payment_deadline", desc=False, nullsfirst=False)
        .execute()
    )
    rows = response.data or []
    results = []
    for row in rows:
        row = dict(row)
        agreement = row.pop("agreements", None) or {}
        version = (agreement.pop("agreement_versions", None) or {}) if agreement else {}
        if not isinstance(version, dict):
            version = {}
        results.append(
            {
                "agreement_id": agreement.get("id") or row.get("agreement_id"),
                "job_title": version.get("job_title"),
                "expected_amount": row.get("expected_amount"),
                "received_amount": row.get("received_amount"),
                "payment_deadline": row.get("payment_deadline"),
                "payment_status": row.get("payment_status"),
            }
        )
    return results
