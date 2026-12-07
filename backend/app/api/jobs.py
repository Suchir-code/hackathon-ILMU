"""Job analysis endpoints (SRS 9.1, FR-006, FR-007, FR-010, FR-011 to FR-019).

/jobs/analyse (text) and /jobs/upload (image/audio) both run
services/job_pipeline.py — one pipeline, three entry points (WhatsApp ingest
is the third).
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import Field

from app.core.auth import get_current_user
from app.repositories import jobs as jobs_repo
from app.repositories import risk as risk_repo
from app.schemas.job import JobFields, RiskAssessment, compute_missing_fields
from app.schemas.jobs import AnalyseJobRequest, AnalyseJobResponse, ClarificationRequest
from app.services.clarification import build_message
from app.services.job_pipeline import analyse_and_store

logger = logging.getLogger("dahjanji.jobs")

router = APIRouter(prefix="/jobs", tags=["jobs"])

# Upload limits (FR-007 / FR-010). The adapters enforce their own internal
# caps too; these are the API-level contract.
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_AUDIO_BYTES = 10 * 1024 * 1024
IMAGE_MIME_TYPES = {"image/png", "image/jpeg", "image/webp"}
AUDIO_MIME_TYPES = {"audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav"}

COULD_NOT_READ_DETAIL = "Could not read the file. Please paste the text instead."


class UploadResponse(AnalyseJobResponse):
    """Same shape as the analyse response, plus the adapter's warnings."""

    warnings: list[str] = Field(default_factory=list)


def _response(payload: dict, response_model=AnalyseJobResponse):
    return response_model(
        job_id=UUID(payload["job_id"]),
        fields=payload["fields"],
        missing_fields=payload["missing_fields"],
        risk_assessment=payload["risk_assessment"],
    )


@router.post("/analyse", response_model=AnalyseJobResponse)
def analyse_job(
    body: AnalyseJobRequest, user_id: str = Depends(get_current_user)
) -> AnalyseJobResponse:
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Text must not be empty.")

    payload = analyse_and_store(
        user_id=UUID(user_id),
        text=text,
        source_type=body.source_type,
    )
    return _response(payload)


@router.post("/upload", response_model=UploadResponse)
async def upload_job_file(
    file: UploadFile, user_id: str = Depends(get_current_user)
) -> UploadResponse:
    """Multipart image/audio upload (FR-007, FR-010): convert to text via the
    integrations adapters, then run the standard pipeline. The raw file is
    never stored; only the masked, converted text is."""
    from integrations.common import IntegrationError

    declared_mime = (file.content_type or "").split(";")[0].strip().lower()
    is_image = declared_mime in IMAGE_MIME_TYPES
    is_audio = declared_mime in AUDIO_MIME_TYPES
    if not (is_image or is_audio):
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Images (PNG, JPEG, WebP) and audio "
            "(OGG, MP3, M4A, WAV) are accepted.",
        )
    max_bytes = MAX_IMAGE_BYTES if is_image else MAX_AUDIO_BYTES
    # Read one byte over the cap so the size check works without loading
    # huge files into memory.
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File is too large (max {max_bytes // (1024 * 1024)} MB).",
        )

    try:
        if is_image:
            from integrations.image import extract_text_from_image

            converted = extract_text_from_image(data)
        else:
            from integrations.speech import transcribe_audio

            converted = transcribe_audio(data, filename=file.filename or "", mime=declared_mime)
    except IntegrationError:
        # Provider not configured or failed: nothing is saved (the conversion
        # happens before the pipeline touches the repositories).
        logger.warning("upload_conversion_failed mime=%s", declared_mime)
        raise HTTPException(status_code=503, detail=COULD_NOT_READ_DETAIL) from None

    if not converted.normalised_text.strip():
        raise HTTPException(status_code=503, detail=COULD_NOT_READ_DETAIL)

    payload = analyse_and_store(
        user_id=UUID(user_id),
        text=converted.normalised_text,
        source_type="image" if is_image else "audio",
        masked=None,  # pipeline masks before storing/extracting
    )
    response = _response(payload, UploadResponse)
    response.warnings = converted.warnings
    return response


@router.get("/{job_id}", response_model=AnalyseJobResponse)
def get_job(job_id: UUID, user_id: str = Depends(get_current_user)) -> AnalyseJobResponse:
    submission = jobs_repo.get_submission_for_user(job_id, UUID(user_id))
    if submission is None:
        # Missing or owned by someone else: same answer, so ids can't be probed.
        raise HTTPException(status_code=404, detail="Job not found.")

    fields = JobFields.model_validate(submission.get("extracted_fields") or {})
    risk_row = risk_repo.get_assessment_for_submission(job_id, UUID(user_id))
    if risk_row:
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
    # Clarification falls back to the deterministic template when the AI is
    # unavailable; negotiation has no template and raises 503 instead.
    message = build_message(fields, body.language, mode=body.mode)
    logger.info(
        "clarification_generated job_id=%s user_id=%s language=%s mode=%s",
        job_id,
        user_id,
        body.language,
        body.mode,
    )
    return {
        "job_id": str(job_id),
        "language": body.language,
        "mode": body.mode,
        "message": message,
        # Read-only copy of what the message asks about, so the frontend can
        # render the field list without parsing the message.
        "missing_fields": compute_missing_fields(fields),
    }
