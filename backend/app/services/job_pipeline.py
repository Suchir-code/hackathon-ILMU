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
import re
from datetime import date, datetime
from typing import Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.repositories import jobs as jobs_repo
from app.repositories import risk as risk_repo
from app.schemas.job import JobFields, RiskAssessment, compute_missing_fields
from app.services import own_extractor
from app.services.ai_adapter import today_kuala_lumpur
from app.services.extract import extract_job_information
from app.services.masking import mask_contacts, mask_sensitive
from app.services.risk import assess_risk

logger = logging.getLogger("dahjanji.pipeline")

VALID_SOURCE_TYPES = ("text", "image", "audio", "whatsapp")

# A short text with nothing readable (e.g. "ok boss", "Nanti I bayar") is not a
# job offer. Say so plainly instead of blaming the AI.
SHORT_TEXT_WORDS = 6
TOO_SHORT_DETAIL = (
    "Mesej ini terlalu pendek untuk dibaca sebagai tawaran kerja. Tampal mesej penuh "
    "daripada majikan, contohnya kerja, tarikh dan bayaran. (This message is too short "
    "to read as a job offer. Paste the full message from the hirer.)"
)


def _is_short(text: str) -> bool:
    return len(re.findall(r"\w+", text)) < SHORT_TEXT_WORDS


def _extract_with_today(text: str) -> JobFields:
    """The pipeline's default extractor: passes the KL reference date so the
    AI can resolve relative phrases like 'Sabtu ni'."""
    return extract_job_information(text, today=today_kuala_lumpur())


def _reuse_same_text(user_id: UUID, masked: str) -> Optional[JobFields]:
    """Earlier extraction of the identical text by this user today, so the AI
    is not paid twice. Same day only: "Jumaat ni" means a different date
    tomorrow."""
    row = jobs_repo.find_same_text_extraction(user_id, masked)
    if not isinstance(row, dict) or not row.get("extracted_fields") or not row.get("created_at"):
        return None
    created = datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00"))
    if created.astimezone(ZoneInfo("Asia/Kuala_Lumpur")).date().isoformat() != (
        today_kuala_lumpur()
    ):
        return None
    try:
        return JobFields.model_validate(row["extracted_fields"])
    except ValueError:
        return None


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
        reused = None if extract_fn else _reuse_same_text(user_id, masked)
        if reused is not None:
            logger.info("ai_call_skipped reason=same_text")
        fields: JobFields = reused or extractor(masked)
        risk: RiskAssessment = assess_risk(masked)
    except HTTPException as exc:
        # Our warning-sign checks do not need the AI. If they fire, a scam
        # warning matters more than the missing details, so still show it.
        risk = assess_risk(masked)
        today = date.fromisoformat(today_kuala_lumpur())
        clear = own_extractor.read(mask_contacts(masked), today)
        nothing_readable = not (risk.indicators or clear)
        if exc.status_code in (502, 503) and nothing_readable and _is_short(masked):
            logger.info("analyse_rejected reason=too_short")
            raise HTTPException(status_code=422, detail=TOO_SHORT_DETAIL) from None
        if exc.status_code not in (502, 503) or nothing_readable:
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
