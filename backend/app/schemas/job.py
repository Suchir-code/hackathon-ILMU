"""Shared data shapes. These match docs/api-contract.md. Change both together."""
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Annotated, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_serializer
from pydantic.json_schema import WithJsonSchema

from app.core.config import get_settings


def _serialize_money(value: Optional[Decimal]) -> Optional[str]:
    return None if value is None else f"{value:.2f}"


def _serialize_hhmm(value: Optional[time]) -> Optional[str]:
    return None if value is None else value.strftime("%H:%M")


MoneyField = Annotated[
    Optional[Decimal],
    # The wire format is a string ("120.00"); JSON Schema must agree with the
    # field_serializer below, or consumers would validate numbers.
    WithJsonSchema({"anyOf": [{"type": "string"}, {"type": "null"}]}),
]
TimeField = Annotated[
    Optional[time],
    WithJsonSchema({"anyOf": [{"type": "string", "pattern": "HH:MM"}, {"type": "null"}]}),
]


class PaymentUnit(str, Enum):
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
    draft = "draft"                          # extracted, worker still reviewing
    awaiting_confirmation = "awaiting_confirmation"      # link sent to the hiring party
    confirmation_recorded = "confirmation_recorded"    # hiring party confirmed, version locked
    acknowledgement_submitted = "acknowledgement_submitted"  # worker acknowledged the record
    revision_pending = "revision_pending"    # a change was detected, waiting on revision
    cancelled = "cancelled"


class AssessmentStatus(str, Enum):
    warning_signs_detected = "warning_signs_detected"
    more_information_required = "more_information_required"
    no_warning_signs_identified = "no_warning_signs_identified"


class RiskIndicator(BaseModel):
    """One rule-based warning sign: what fired, why, and the quote behind it."""

    type: str
    explanation: str
    evidence: Optional[str] = None


class RiskAssessment(BaseModel):
    """Rule-based risk summary that replaces the old scam_flags list."""

    assessment_status: AssessmentStatus = AssessmentStatus.no_warning_signs_identified
    indicators: list[RiskIndicator] = Field(default_factory=list)


class JobFields(BaseModel):
    """What the extractor returns: extract_job_information(text) -> JobFields.

    Rule: if something is not in the text, return null. Never guess.
    Money fields are Decimal, never float, to avoid rounding surprises.
    On the wire: money as "120.00" (2 decimals), times as "HH:MM".
    """
    job_title: Optional[str] = None
    job_description: Optional[str] = None
    hiring_party: Optional[str] = None          # person or company giving the job
    worker_name: Optional[str] = None
    work_date: Optional[date] = None            # "YYYY-MM-DD"
    start_time: TimeField = None                # "HH:MM"
    end_time: TimeField = None                  # "HH:MM"
    working_duration: Optional[str] = None      # free text, e.g. "8 hours"
    work_location: Optional[str] = None
    responsibilities: Optional[str] = None      # what the worker must do / bring
    payment_amount: MoneyField = None           # string with 2 decimals, e.g. "120.00"
    payment_unit: Optional[PaymentUnit] = None
    currency: str = "MYR"
    payment_method: Optional[PaymentMethod] = None
    payment_deadline: Optional[date] = None     # "YYYY-MM-DD"
    additional_terms: Optional[str] = None      # original wording, e.g. "bayar lepas event"
    benefits: Optional[str] = None              # meals, transport, insurance, etc.
    source_quotes: dict[str, str] = Field(default_factory=dict)  # field name -> short quote from the chat
    uncertain_fields: list[str] = Field(default_factory=list)    # fields the extractor is unsure about

    @field_serializer("payment_amount")
    def _serialize_payment_amount(self, value: Optional[Decimal]) -> Optional[str]:
        return _serialize_money(value)

    @field_serializer("start_time", "end_time")
    def _serialize_times(self, value: Optional[time]) -> Optional[str]:
        return _serialize_hhmm(value)


def compute_missing_fields(fields: JobFields, required: Optional[list[str]] = None) -> list[str]:
    """Return the required field names that are null or blank.

    The required list is a configurable product setting (core/config.py); it is
    not derived from any law.
    """
    if required is None:
        required = get_settings().required_fields
    missing = []
    for name in required:
        if not hasattr(fields, name):
            raise ValueError(f"Unknown required field: {name}")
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
    risk_assessment: RiskAssessment = Field(default_factory=RiskAssessment)
    confirm_url: Optional[str] = None
    created_at: datetime
    confirmed_at: Optional[datetime] = None
