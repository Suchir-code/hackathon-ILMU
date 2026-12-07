"""Request/response shapes for the confirmation flow (SRS 9.2, 9.3).

Privacy rule: the public confirm view deliberately exposes a fixed, limited
field set. No worker identity, no user ids, no agreement ids. Nothing here
asserts legal enforceability or a verified hiring-party identity — the
confirmation records that a link was acknowledged, nothing more.
"""

from datetime import datetime, time
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_serializer

from app.schemas.job import MoneyField, PaymentMethod, PaymentUnit


class ConfirmationLinkResponse(BaseModel):
    """POST /agreements/{id}/confirmation — the raw token appears exactly
    once, in confirm_url. It is not stored and not logged."""

    confirm_url: str
    expires_at: datetime
    confirmation_method: str = "platform_link"


class ConfirmView(BaseModel):
    """GET /confirm/{token} — what the hiring party sees before deciding.

    General information only; acknowledging the link is not a verified
    identity check and does not make the agreement legally enforceable.
    """

    job_title: Optional[str] = None
    job_description: Optional[str] = None
    hiring_party: Optional[str] = None
    work_date: Optional[str] = None
    start_time: Optional[time] = None  # serialized "HH:MM"
    end_time: Optional[time] = None  # serialized "HH:MM"
    work_location: Optional[str] = None
    responsibilities: Optional[str] = None
    payment_amount: MoneyField = None  # serialized with exactly 2 decimals
    payment_unit: Optional[PaymentUnit] = None
    currency: Optional[str] = None
    payment_method: Optional[PaymentMethod] = None
    payment_deadline: Optional[str] = None
    version_number: int

    @field_serializer("payment_amount")
    def _serialize_payment_amount(self, value: Optional[Decimal]) -> Optional[str]:
        return None if value is None else f"{value:.2f}"

    @field_serializer("start_time", "end_time")
    def _serialize_times(self, value: Optional[time]) -> Optional[str]:
        return None if value is None else value.strftime("%H:%M")


class ConfirmActionRequest(BaseModel):
    action: Literal["acknowledge", "request_correction"]
    note: Optional[str] = Field(default=None, max_length=1000)


class ConfirmActionResponse(BaseModel):
    result: Literal["confirmed", "correction_requested"]


class AcknowledgementRequest(BaseModel):
    """POST /agreements/{id}/acknowledgements — the WORKER's own record of the
    hiring party's acknowledgement (e.g. a screenshot reference). Distinct
    from platform_link confirmation; responses label it user_submitted."""

    text: Optional[str] = Field(default=None, max_length=2000)
    evidence_reference: Optional[str] = Field(default=None, max_length=500)

    def has_content(self) -> bool:
        return bool(
            (self.text and self.text.strip())
            or (self.evidence_reference and self.evidence_reference.strip())
        )


class AcknowledgementResponse(BaseModel):
    confirmation_method: str = "user_submitted"
    agreement_id: UUID
    status: str
    created_at: Optional[datetime] = None
