"""Database row models: one Pydantic model per table in migrations/001_initial_schema.sql.

These mirror the Postgres rows (snake_case columns, numeric(12,2) money as
Decimal, timestamptz as datetime) and are what repositories read/write.
Request/response shapes for the API stay in app/schemas/.
Change both files together.
"""

from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    text = "text"
    image = "image"
    audio = "audio"
    whatsapp = "whatsapp"


class ConfirmationMethod(str, Enum):
    platform_link = "platform_link"
    user_submitted = "user_submitted"


class ReviewStatus(str, Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"


class PaymentStatus(str, Enum):
    pending = "pending"
    partially_paid = "partially_paid"
    paid = "paid"
    overdue = "overdue"


class ProcessingStatus(str, Enum):
    received = "received"
    extracted = "extracted"
    failed = "failed"


class ConfirmationStatus(str, Enum):
    pending = "pending"
    confirmed = "confirmed"
    expired = "expired"


class UserRow(BaseModel):
    id: UUID
    display_name: str
    email: Optional[str] = None  # null for phone-only sign-ups; unique when present
    preferred_language: str = "ms"
    is_citizen_pr: Optional[bool] = None
    worker_type: Optional[str] = None  # 'per_job' | 'part_time_employee'
    created_at: datetime
    updated_at: datetime  # maintained by trg_users_set_updated_at


class JobSubmissionRow(BaseModel):
    id: UUID
    user_id: UUID
    source_type: SourceType
    normalised_text: Optional[str] = None  # masked text only
    extracted_fields: Optional[dict] = None  # extractor output (JobFields)
    processing_status: ProcessingStatus = ProcessingStatus.received
    created_at: datetime


class AgreementRow(BaseModel):
    id: UUID
    user_id: UUID
    submission_id: Optional[UUID] = None
    status: str = "draft"  # AgreementStatus value from app.schemas.job
    current_version_id: Optional[UUID] = None
    latest_confirmed_version_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime  # maintained by trg_agreements_set_updated_at


class AgreementVersionRow(BaseModel):
    """One snapshot of an agreement's JobFields.

    Money is numeric(12,2) in Postgres and Decimal here — never float.
    """

    id: UUID
    agreement_id: UUID
    version_number: int
    job_title: Optional[str] = None
    job_description: Optional[str] = None
    hiring_party: Optional[str] = None
    worker_name: Optional[str] = None
    work_date: Optional[date] = None
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    working_duration: Optional[str] = None
    work_location: Optional[str] = None
    responsibilities: Optional[str] = None
    payment_amount: Optional[Decimal] = None
    payment_unit: Optional[str] = None  # 'hour' | 'day' | 'week' | 'month' | 'job'
    currency: str = "MYR"
    payment_method: Optional[str] = None  # 'bank_transfer' | 'cash' | 'ewallet' | 'other'
    payment_deadline: Optional[date] = None
    additional_terms: Optional[str] = None
    benefits: Optional[str] = None
    source_quotes: dict[str, str] = Field(default_factory=dict)
    uncertain_fields: list[str] = Field(default_factory=list)
    is_locked: bool = False  # when true, UPDATE is blocked by the DB trigger
    created_at: datetime


class ConfirmationRecordRow(BaseModel):
    id: UUID
    agreement_version_id: UUID
    confirmation_method: ConfirmationMethod
    confirmation_status: ConfirmationStatus = ConfirmationStatus.pending
    confirmation_token_hash: Optional[str] = None  # hash only, never the raw token
    token_expires_at: Optional[datetime] = None
    evidence_reference: Optional[str] = None
    confirmed_at: Optional[datetime] = None
    created_at: datetime


class RiskAssessmentRow(BaseModel):
    id: UUID
    submission_id: UUID
    assessment_status: str  # AssessmentStatus value from app.schemas.job
    risk_indicators: list[dict] = Field(default_factory=list)  # [{type, explanation, evidence}]
    explanation: Optional[str] = None
    provider_metadata: dict = Field(default_factory=dict)
    created_at: datetime


class AgreementChangeRow(BaseModel):
    id: UUID
    agreement_id: UUID
    original_version_id: UUID
    # Null while pending: the proposal lives in changed_fields; the new version
    # row is created only after the worker accepts (FR-037).
    proposed_version_id: Optional[UUID] = None
    changed_fields: dict = Field(default_factory=dict)
    explanation: Optional[str] = None
    review_status: ReviewStatus = ReviewStatus.pending
    created_at: datetime


class PaymentRow(BaseModel):
    id: UUID
    agreement_id: UUID
    expected_amount: Decimal
    received_amount: Decimal = Decimal("0")
    payment_deadline: Optional[date] = None
    payment_status: PaymentStatus = PaymentStatus.pending
    last_updated_at: datetime
