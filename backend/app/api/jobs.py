"""Job analysis endpoints (SRS 9.1, FR-006, FR-011 to FR-019)."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.repositories import jobs as jobs_repo
from app.repositories import risk as risk_repo
from app.schemas.job import JobFields, compute_missing_fields
from app.schemas.jobs import AnalyseJobRequest, AnalyseJobResponse, ClarificationRequest
from app.services.ai_adapter import today_kuala_lumpur
from app.services.clarification import build_clarification
from app.services.extract import extract_job_information
from app.services.masking import mask_sensitive
from app.services.risk import assess_risk

logger = logging.getLogger("dahjanji.jobs")

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/analyse", response_model=AnalyseJobResponse)
def analyse_job(
    body: AnalyseJobRequest, user_id: str = Depends(get_current_user)
) -> AnalyseJobResponse:
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Text must not be empty.")

    # Mask first: only masked text is stored or sent to the extractor.
    masked = mask_sensitive(text)

    # If the AI step fails, nothing is saved — extraction happens before any
    # repository call. `today` gives the AI a reference date for relative
    # phrases like "Sabtu ni" (Asia/Kuala_Lumpur, YYYY-MM-DD).
    fields = extract_job_information(masked, today=today_kuala_lumpur())
    missing = compute_missing_fields(fields)
    risk = assess_risk(masked)

    submission = jobs_repo.create_submission(
        user_id=UUID(user_id),
        source_type=body.source_type,
        normalised_text=masked,
        extracted_fields=fields.model_dump(mode="json"),
        processing_status="extracted",
    )
    risk_repo.create_assessment(
        submission_id=UUID(submission["id"]),
        assessment_status=risk.assessment_status,
        risk_indicators=[i.model_dump() for i in risk.indicators],
    )

    logger.info(
        "job_analysed job_id=%s user_id=%s status=%s indicators=%d",
        submission["id"],
        user_id,
        risk.assessment_status.value,
        len(risk.indicators),
    )
    return AnalyseJobResponse(
        job_id=UUID(submission["id"]),
        fields=fields,
        missing_fields=missing,
        risk_assessment=risk,
    )


@router.get("/{job_id}", response_model=AnalyseJobResponse)
def get_job(job_id: UUID, user_id: str = Depends(get_current_user)) -> AnalyseJobResponse:
    submission = jobs_repo.get_submission_for_user(job_id, UUID(user_id))
    if submission is None:
        # Missing or owned by someone else: same answer, so ids can't be probed.
        raise HTTPException(status_code=404, detail="Job not found.")

    fields = JobFields.model_validate(submission.get("extracted_fields") or {})
    risk_row = risk_repo.get_assessment_for_submission(job_id, UUID(user_id))
    if risk_row:
        from app.schemas.job import RiskAssessment

        risk = RiskAssessment(
            assessment_status=risk_row["assessment_status"],
            indicators=risk_row.get("risk_indicators") or [],
        )
    else:
        risk = RiskAssessment()

    return AnalyseJobResponse(
        job_id=job_id,
        fields=fields,
        missing_fields=compute_missing_fields(fields),
        risk_assessment=risk,
    )


@router.post("/{job_id}/clarification")
def clarify_job(
    job_id: UUID,
    body: ClarificationRequest,
    user_id: str = Depends(get_current_user),
) -> dict:
    submission = jobs_repo.get_submission_for_user(job_id, UUID(user_id))
    if submission is None:
        raise HTTPException(status_code=404, detail="Job not found.")

    fields = JobFields.model_validate(submission.get("extracted_fields") or {})
    message = build_clarification(fields, body.language)
    logger.info(
        "clarification_generated job_id=%s user_id=%s language=%s",
        job_id,
        user_id,
        body.language,
    )
    return {
        "job_id": str(job_id),
        "language": body.language,
        "message": message,
        # Read-only copy of what the message asks about, so the frontend can
        # render the field list without parsing the template.
        "missing_fields": compute_missing_fields(fields),
    }
