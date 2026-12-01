"""Shared data shapes. These match docs/API_CONTRACT.md. Change both together."""
from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class RateUnit(str, Enum):
    hour = "hour"
    day = "day"
    week = "week"
    month = "month"
    job = "job"  # fixed price for the whole job


class PaymentMethod(str, Enum):
    bank_transfer = "bank_transfer"
    cash = "cash"
    ewallet = "ewallet"
    other = "other"


class AgreementStatus(str, Enum):
    draft = "draft"                                # extracted, worker still reviewing
    pending_confirmation = "pending_confirmation"  # link sent to client
    confirmed = "confirmed"                        # client confirmed, version locked
    change_pending = "change_pending"              # a change was detected, waiting for worker
    completed = "completed"                        # job done and paid


class JobFields(BaseModel):
    """What the AI extractor returns: extract(text) -> JobFields.

    Rule: if something is not in the text, return null. Never guess.
    """
    client_name: Optional[str] = None
    worker_name: Optional[str] = None
    service_description: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[date] = None          # "YYYY-MM-DD"
    end_date: Optional[date] = None            # "YYYY-MM-DD"
    work_hours: Optional[str] = None           # free text, e.g. "9am-5pm, Sat & Sun"
    rate_amount: Optional[float] = None        # number in MYR, no "RM", e.g. 120.0
    rate_unit: Optional[RateUnit] = None
    total_amount: Optional[float] = None       # number in MYR, only if stated or obvious
    currency: str = "MYR"
    payment_method: Optional[PaymentMethod] = None
    payment_due_date: Optional[date] = None    # "YYYY-MM-DD"
    payment_terms_text: Optional[str] = None   # original wording, e.g. "bayar lepas event"
    deliverables: list[str] = Field(default_factory=list)
    obligations: Optional[str] = None          # what the worker must do / bring
    benefits: Optional[str] = None             # meals, transport, insurance, etc.
    revisions_allowed: Optional[int] = None
    cancellation_terms: Optional[str] = None
    source_quotes: dict[str, str] = Field(default_factory=dict)  # field name -> short quote from the chat
    uncertain_fields: list[str] = Field(default_factory=list)    # fields the AI is unsure about


# Required terms (based on the Gig Workers Act 2025 mandatory terms).
# The backend computes missing_fields from this list. The AI does not.
REQUIRED_FIELDS: list[str] = [
    "client_name",
    "service_description",
    "start_date",
    "rate_amount",
    "rate_unit",
    "payment_method",
    "payment_due_date",
    "benefits",
]


def compute_missing_fields(fields: JobFields) -> list[str]:
    missing = []
    for name in REQUIRED_FIELDS:
        value = getattr(fields, name)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(name)
    return missing


class JobCard(BaseModel):
    """What the backend returns to the frontend for one agreement."""
    agreement_id: UUID
    version: int
    status: AgreementStatus
    fields: JobFields
    missing_fields: list[str]
    scam_flags: list[str] = Field(default_factory=list)
    confirm_url: Optional[str] = None
    created_at: datetime
    confirmed_at: Optional[datetime] = None
