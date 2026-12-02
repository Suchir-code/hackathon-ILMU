"""Request/response shapes for agreement management (SRS 9.2)."""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.job import JobCard, JobFields


class CreateAgreementRequest(BaseModel):
    job_id: UUID
    fields: JobFields


class AgreementSummary(BaseModel):
    """One row in GET /agreements — enough for a list view."""

    id: UUID
    job_title: Optional[str] = None
    hiring_party: Optional[str] = None
    status: str
    updated_at: datetime


class AgreementVersionSummary(BaseModel):
    """One row in GET /agreements/{id}/versions."""

    id: UUID
    version_number: int
    is_locked: bool
    created_at: datetime


class UpdateDraftRequest(BaseModel):
    """PATCH /agreements/{id}/draft — the worker's reviewed fields."""

    fields: JobFields = Field(..., description="Full replacement of the draft's fields")
