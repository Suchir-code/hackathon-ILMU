"""The one job-analysis pipeline (SRS 9.1), shared by /jobs/analyse,
/jobs/upload and the WhatsApp ingest.

Order is load-bearing:
  1. mask_sensitive() — only masked text is stored or extracted
  2. extract_job_information() — if the AI fails, nothing is saved, unless
     our own code can still read something: warning signs, or details stated
     clearly (pay, hours, date, payment method). Nothing is ever guessed.
  3. compute_missing_fields()
  4. assess_risk() on the masked text
  5. persist job_submissions + risk_assessments

source_type must be one of the job_submissions check values
(text/image/audio/whatsapp).
"""

import logging
from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import HTTPException

from app.repositories import jobs as jobs_repo
from app.repositories import risk as risk_repo
from app.schemas.job import JobFields, RiskAssessment, compute_missing_fields
from app.services import simple_fields
from app.services.ai_adapter import today_kuala_lumpur
from app.services.extract import extract_job_information
from app.services.masking import mask_contacts, mask_sensitive
from app.services.risk import assess_risk

logger = logging.getLogger("dahjanji.pipeline")

VALID_SOURCE_TYPES = ("text", "image", "audio", "whatsapp")


def _extract_with_today(text: str) -> JobFields:
    """The pipeline's default extractor: passes the KL reference date so the
    AI can resolve relative phrases like 'Sabtu ni'."""
    return extract_job_information(text, today=today_kuala_lumpur())


def analyse_and_store(
    user_id: UUID,
    text: str,
    source_type: str,
    masked: Optional[str] = None,
    extract_fn=None,
) -> dict:
    """Run the full pipeline and persist. Returns the response payload dict:
    {job_id, fields, missing_fields, risk_assessment}.

    `masked` lets callers that already masked (the upload/WhatsApp paths,
    where the raw file was converted to text) skip re-masking — the text
    passed must already be masked.

    `extract_fn` overrides the extractor (tests use this); by default the
    module's extract_job_information is used, so tests can also patch
    app.services.job_pipeline.extract_job_information.

    Raises HTTPException (422/503/502) from the AI adapter when extraction
    fails and our own code could read nothing; nothing is saved in that case.
    """
    if source_type not in VALID_SOURCE_TYPES:
        raise ValueError(f"Invalid source_type: {source_type}")
    if masked is None:
        masked = mask_sensitive(text)

    extractor = extract_fn or _extract_with_today
    processing_status = "extracted"
    try:
        fields: JobFields = extractor(masked)
        risk: RiskAssessment = assess_risk(masked)
    except HTTPException as exc:
        # Our warning-sign checks do not need the AI. If they fire, a scam
        # warning matters more than the missing details, so still show it.
        risk = assess_risk(masked)
        today = date.fromisoformat(today_kuala_lumpur())
        clear = simple_fields.read(mask_contacts(masked), today)
        if exc.status_code not in (502, 503) or not (risk.indicators or clear):
            raise
        logger.warning("job_saved_without_ai status=%s", exc.status_code)
        fields = JobFields.model_validate(clear)
        processing_status = "failed"
    missing = compute_missing_fields(fields)

    submission = jobs_repo.create_submission(
        user_id=user_id,
        source_type=source_type,
        normalised_text=masked,
        extracted_fields=fields.model_dump(mode="json"),
        processing_status=processing_status,
    )
    risk_repo.create_assessment(
        submission_id=UUID(submission["id"]),
        assessment_status=risk.assessment_status,
        risk_indicators=[i.model_dump() for i in risk.indicators],
    )

    logger.info(
        "job_analysed job_id=%s user_id=%s source=%s status=%s indicators=%d",
        submission["id"],
        user_id,
        source_type,
        risk.assessment_status.value,
        len(risk.indicators),
    )
    return {
        "job_id": submission["id"],
        "fields": fields,
        "missing_fields": missing,
        "risk_assessment": risk,
    }
