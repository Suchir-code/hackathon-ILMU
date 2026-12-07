"""Request/response shapes for job analysis (SRS 9.1)."""

from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.job import JobFields, RiskAssessment


class AnalyseJobRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)
    source_type: str = "text"


class ClarificationRequest(BaseModel):
    """POST /jobs/{id}/clarification — generate a message asking the hiring
    party for the missing details (clarification) or negotiating better
    terms (negotiation, FR-021)."""

    language: Literal["ms", "en"] = "ms"
    mode: Literal["clarification", "negotiation"] = "clarification"


class AnalyseJobResponse(BaseModel):
    job_id: UUID
    fields: JobFields
    missing_fields: list[str]
    risk_assessment: RiskAssessment


class JobDetailResponse(BaseModel):
    """GET /jobs/{id} — same shape as the analyse response."""

    job_id: UUID
    fields: JobFields
    missing_fields: list[str]
    risk_assessment: RiskAssessment
    created_at: Optional[str] = None
