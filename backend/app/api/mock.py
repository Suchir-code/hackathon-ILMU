"""Temporary endpoint so the frontend can build the job card UI today.
Remove once POST /inputs and GET /agreements/{id} are live.
"""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter

from app.schemas.models import (
    AgreementStatus,
    AssessmentStatus,
    JobCard,
    RiskAssessment,
    compute_missing_fields,
)
from app.services.extract import mock_extract

router = APIRouter(prefix="/mock", tags=["mock"])


@router.get("/job-card", response_model=JobCard)
def sample_job_card() -> JobCard:
    fields = mock_extract("")
    return JobCard(
        agreement_id=uuid4(),
        version=1,
        status=AgreementStatus.draft,
        fields=fields,
        missing_fields=compute_missing_fields(fields),
        risk_assessment=RiskAssessment(
            assessment_status=AssessmentStatus.no_warning_signs_identified,
            indicators=[],
        ),
        confirm_url=None,
        created_at=datetime.now(timezone.utc),
    )
