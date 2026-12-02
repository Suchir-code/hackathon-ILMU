"""Payments endpoints (SRS 9.4, FR-039 to FR-042, E2E-017).

The payment record is created lazily on first GET from the latest confirmed
version (or the current version when nothing is confirmed). Status is always
computed, never stored as the source of truth: paid / partially_paid /
overdue (deadline < today, Asia/Kuala_Lumpur) / pending.
"""

import logging
from decimal import Decimal
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.repositories import agreements as agreements_repo
from app.repositories import payments as payments_repo
from app.schemas.payments import (
    OutstandingPayment,
    PaymentRecord,
    RecordPaymentRequest,
    compute_payment_status,
)
from app.services.ai_adapter import today_kuala_lumpur

logger = logging.getLogger("dahjanji.payments")

router = APIRouter(tags=["payments"])

AMOUNT_NOT_SET_DETAIL = "Payment amount is not set for this agreement."
MAX_RECEIVED_MULTIPLIER = 10  # received beyond 10x expected is almost surely an error


def _to_decimal(value) -> Optional[Decimal]:
    if value is None:
        return None
    return Decimal(str(value))


def _deadline_str(value) -> Optional[str]:
    if value is None:
        return None
    return str(value)[:10] if not isinstance(value, str) else value[:10]


def _record_response(agreement_id: UUID, row: dict) -> PaymentRecord:
    expected = _to_decimal(row.get("expected_amount")) or Decimal("0")
    received = _to_decimal(row.get("received_amount")) or Decimal("0")
    deadline = _deadline_str(row.get("payment_deadline"))
    status = compute_payment_status(expected, received, deadline, today_kuala_lumpur())
    return PaymentRecord(
        agreement_id=agreement_id,
        expected_amount=expected,
        payment_unit=row.get("payment_unit"),
        received_amount=received,
        outstanding_amount=expected - received,
        payment_deadline=deadline,
        payment_status=status,
        last_updated_at=row.get("last_updated_at"),
    )


def _ensure_payment_row(agreement: dict, agreement_id: UUID, user_id: UUID) -> Optional[dict]:
    """Fetch the payment row, creating it on first access from the agreed
    version's payment terms. Returns None when payment_amount is unset."""
    row = payments_repo.get_payment_for_agreement(agreement_id, user_id)
    if row is not None:
        return row

    # Source version: latest confirmed, else current.
    version_id = agreement.get("latest_confirmed_version_id") or agreement.get("current_version_id")
    if version_id is None:
        return None
    version = agreements_repo.get_version_by_id(UUID(version_id))
    if version is None:
        return None

    amount = _to_decimal(version.get("payment_amount"))
    if amount is None:
        return None

    deadline = _deadline_str(version.get("payment_deadline"))
    status = compute_payment_status(amount, Decimal("0"), deadline, today_kuala_lumpur())
    return payments_repo.create_payment(
        agreement_id=agreement_id,
        expected_amount=f"{amount:.2f}",
        payment_deadline=deadline,
        received_amount="0.00",
        payment_status=status,
    )


@router.get("/agreements/{agreement_id}/payments", response_model=PaymentRecord)
def get_payment(agreement_id: UUID, user_id: str = Depends(get_current_user)) -> PaymentRecord:
    uid = UUID(user_id)
    agreement = agreements_repo.get_agreement_for_user(agreement_id, uid)
    if agreement is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")

    row = _ensure_payment_row(agreement, agreement_id, uid)
    if row is None:
        # Either no version carries a payment_amount, or the row couldn't be built.
        raise HTTPException(status_code=409, detail=AMOUNT_NOT_SET_DETAIL)
    return _record_response(agreement_id, row)


@router.post("/agreements/{agreement_id}/payments", response_model=PaymentRecord)
def record_payment(
    agreement_id: UUID, body: RecordPaymentRequest, user_id: str = Depends(get_current_user)
) -> PaymentRecord:
    uid = UUID(user_id)
    agreement = agreements_repo.get_agreement_for_user(agreement_id, uid)
    if agreement is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")

    row = _ensure_payment_row(agreement, agreement_id, uid)
    if row is None:
        raise HTTPException(status_code=409, detail=AMOUNT_NOT_SET_DETAIL)

    expected = _to_decimal(row.get("expected_amount")) or Decimal("0")
    received = _to_decimal(row.get("received_amount")) or Decimal("0")
    new_total = received + body.amount_received
    if expected > 0 and new_total > expected * MAX_RECEIVED_MULTIPLIER:
        raise HTTPException(
            status_code=422,
            detail=f"Received amount would exceed {MAX_RECEIVED_MULTIPLIER}x the expected amount.",
        )

    deadline = _deadline_str(row.get("payment_deadline"))
    status = compute_payment_status(expected, new_total, deadline, today_kuala_lumpur())
    updated = payments_repo.update_payment(
        UUID(row["id"]),
        updates={
            "received_amount": f"{new_total:.2f}",
            "payment_status": status,
        },
    )
    row = updated or {**row, "received_amount": f"{new_total:.2f}", "payment_status": status}
    logger.info(
        "payment_recorded agreement_id=%s amount=%s received=%s status=%s",
        agreement_id,
        f"{body.amount_received:.2f}",
        f"{new_total:.2f}",
        status,
    )
    return _record_response(agreement_id, row)


@router.get("/payments/outstanding", response_model=list[OutstandingPayment])
def list_outstanding(user_id: str = Depends(get_current_user)) -> list[OutstandingPayment]:
    uid = UUID(user_id)
    rows = payments_repo.list_outstanding_payments(uid)
    today = today_kuala_lumpur()
    results = []
    for row in rows:
        expected = _to_decimal(row.get("expected_amount")) or Decimal("0")
        received = _to_decimal(row.get("received_amount")) or Decimal("0")
        outstanding = expected - received
        if outstanding <= 0:
            continue
        deadline = _deadline_str(row.get("payment_deadline"))
        status = compute_payment_status(expected, received, deadline, today)
        results.append(
            OutstandingPayment(
                agreement_id=UUID(str(row["agreement_id"])),
                job_title=row.get("job_title"),
                expected_amount=expected,
                received_amount=received,
                outstanding_amount=outstanding,
                payment_deadline=deadline,
                payment_status=status,
            )
        )
    # Overdue first, then by deadline (None last).
    results.sort(
        key=lambda r: (
            0 if r.payment_status == "overdue" else 1,
            r.payment_deadline or "9999-12-31",
        )
    )
    return results
