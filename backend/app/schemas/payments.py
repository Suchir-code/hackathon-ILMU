"""Payments shapes (SRS 9.4, FR-039 to FR-042, E2E-017).

Money is Decimal / numeric(12,2), serialized as "120.00". payment_status is
always computed deterministically from the amounts and the deadline — never
set directly."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_serializer
from pydantic.json_schema import WithJsonSchema

from app.schemas.job import PaymentUnit

MoneyField = Annotated[
    Optional[Decimal],
    WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}]}),
]


def _serialize_money(value: Optional[Decimal]) -> Optional[str]:
    return None if value is None else f"{value:.2f}"


def compute_payment_status(
    expected: Decimal, received: Decimal, payment_deadline, today: str
) -> str:
    """Deterministic status:

    paid            received >= expected
    partially_paid  0 < received < expected
    overdue         not fully paid AND deadline < today (Asia/Kuala_Lumpur)
    pending         otherwise
    """
    if received >= expected:
        return "paid"
    if received > 0:
        if payment_deadline is not None and str(payment_deadline) < today:
            return "overdue"
        return "partially_paid"
    if payment_deadline is not None and str(payment_deadline) < today:
        return "overdue"
    return "pending"


class PaymentRecord(BaseModel):
    agreement_id: UUID
    expected_amount: MoneyField = None
    payment_unit: Optional[PaymentUnit] = None  # so the UI can say "per day/hour"
    received_amount: MoneyField = None
    outstanding_amount: MoneyField = None
    payment_deadline: Optional[str] = None
    payment_status: str
    last_updated_at: Optional[datetime] = None

    @field_serializer("expected_amount", "received_amount", "outstanding_amount")
    def _money(self, value: Optional[Decimal]) -> Optional[str]:
        return _serialize_money(value)


class RecordPaymentRequest(BaseModel):
    """POST /agreements/{id}/payments — the worker confirms money received
    (FR-042). A screenshot alone never marks payment as received."""

    amount_received: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    note: Optional[str] = Field(default=None, max_length=500)


class OutstandingPayment(BaseModel):
    agreement_id: UUID
    job_title: Optional[str] = None
    expected_amount: MoneyField = None
    received_amount: MoneyField = None
    outstanding_amount: MoneyField = None
    payment_deadline: Optional[str] = None
    payment_status: str

    @field_serializer("expected_amount", "received_amount", "outstanding_amount")
    def _money(self, value: Optional[Decimal]) -> Optional[str]:
        return _serialize_money(value)
