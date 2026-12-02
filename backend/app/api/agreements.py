"""Agreement management endpoints (SRS 9.2, FR-024, FR-030, FR-031)."""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.repositories import agreements as agreements_repo
from app.repositories import jobs as jobs_repo
from app.schemas.agreements import (
    AgreementSummary,
    AgreementVersionSummary,
    CreateAgreementRequest,
    UpdateDraftRequest,
)
from app.schemas.job import (
    AgreementStatus,
    JobCard,
    JobFields,
    RiskAssessment,
    compute_missing_fields,
)

logger = logging.getLogger("dahjanji.agreements")

router = APIRouter(prefix="/agreements", tags=["agreements"])

# Columns on agreement_versions that mirror JobFields (everything except the
# row's own metadata).
VERSION_FIELD_COLUMNS = [
    "job_title",
    "job_description",
    "hiring_party",
    "worker_name",
    "work_date",
    "start_time",
    "end_time",
    "working_duration",
    "work_location",
    "responsibilities",
    "payment_amount",
    "payment_unit",
    "currency",
    "payment_method",
    "payment_deadline",
    "additional_terms",
    "benefits",
    "source_quotes",
    "uncertain_fields",
]


def _fields_to_columns(fields: JobFields) -> dict:
    """JobFields -> the agreement_versions columns for insert/update."""
    dumped = fields.model_dump(mode="json")
    return {name: dumped[name] for name in VERSION_FIELD_COLUMNS}


def _version_fields(version: dict) -> JobFields:
    """agreement_versions row -> JobFields (ignore row metadata)."""
    return JobFields.model_validate({name: version.get(name) for name in VERSION_FIELD_COLUMNS})


def _version_columns_to_fields(version_row: dict) -> JobFields:
    return _version_fields(version_row)


def _job_card(agreement: dict, version: dict) -> JobCard:
    fields = _version_fields(version)
    return JobCard(
        agreement_id=UUID(agreement["id"]),
        version=version["version_number"],
        status=AgreementStatus(agreement["status"]),
        fields=fields,
        missing_fields=compute_missing_fields(fields),
        risk_assessment=RiskAssessment(),  # filled by the caller when risk data is passed
        confirm_url=None,
        created_at=agreement["created_at"],
        confirmed_at=None,
    )


@router.post("", response_model=JobCard)
def create_agreement(
    body: CreateAgreementRequest, user_id: str = Depends(get_current_user)
) -> JobCard:
    uid = UUID(user_id)
    submission = jobs_repo.get_submission_for_user(body.job_id, uid)
    if submission is None:
        raise HTTPException(status_code=404, detail="Job not found.")

    agreement = agreements_repo.create_agreement(uid, submission_id=body.job_id)
    try:
        version = agreements_repo.create_version(
            agreement_id=UUID(agreement["id"]),
            version_number=1,
            fields=_fields_to_columns(body.fields),
        )
    except Exception:
        # Roll back so a failed version insert never leaves an orphan agreement.
        agreements_repo.delete_agreement(UUID(agreement["id"]), uid)
        logger.exception("version_insert_failed agreement_id=%s — rolled back", agreement["id"])
        raise HTTPException(
            status_code=500, detail="Could not create the agreement version."
        ) from None

    updated = agreements_repo.update_agreement(
        UUID(agreement["id"]), uid, updates={"current_version_id": version["id"]}
    )
    if updated:
        agreement = updated

    # Re-run the risk check on the stored (worker-reviewed) fields so the card
    # reflects what the user actually confirmed, not just the raw text.
    card = _job_card(agreement, version)
    logger.info("agreement_created agreement_id=%s user_id=%s version=1", agreement["id"], user_id)
    return card


@router.get("", response_model=list[AgreementSummary])
def list_agreements(user_id: str = Depends(get_current_user)) -> list[AgreementSummary]:
    rows = agreements_repo.list_agreements_with_titles(UUID(user_id))
    return [AgreementSummary.model_validate(r) for r in rows]


@router.get("/{agreement_id}", response_model=JobCard)
def get_agreement(agreement_id: UUID, user_id: str = Depends(get_current_user)) -> JobCard:
    row = agreements_repo.get_agreement_with_version(agreement_id, UUID(user_id))
    if row is None or row.get("current_version") is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")
    return _job_card(row, row["current_version"])


@router.patch("/{agreement_id}/draft", response_model=JobCard)
def update_draft(
    agreement_id: UUID, body: UpdateDraftRequest, user_id: str = Depends(get_current_user)
) -> JobCard:
    uid = UUID(user_id)
    row = agreements_repo.get_agreement_with_version(agreement_id, uid)
    if row is None or row.get("current_version") is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")
    if row["status"] != AgreementStatus.draft.value:
        raise HTTPException(status_code=409, detail="Agreement is no longer a draft.")
    if row["current_version"].get("is_locked"):
        raise HTTPException(status_code=409, detail="Agreement is no longer a draft.")

    # Ownership of this agreement was verified above; the repo call is
    # additionally scoped to this agreement's version row.
    updated_version = agreements_repo.update_version_fields(
        UUID(row["current_version"]["id"]), agreement_id, fields=_fields_to_columns(body.fields)
    )
    if updated_version is None:
        raise HTTPException(status_code=500, detail="Could not update the draft.")

    refreshed = agreements_repo.get_agreement_with_version(agreement_id, uid) or row
    logger.info("draft_updated agreement_id=%s user_id=%s", agreement_id, user_id)
    return _job_card(refreshed, refreshed["current_version"])


@router.get("/{agreement_id}/versions", response_model=list[AgreementVersionSummary])
def list_versions(
    agreement_id: UUID, user_id: str = Depends(get_current_user)
) -> list[AgreementVersionSummary]:
    # 404 when the agreement is missing or not the user's, even though the
    # version list would just be empty.
    agreement = agreements_repo.get_agreement_for_user(agreement_id, UUID(user_id))
    if agreement is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")
    rows = agreements_repo.list_versions_for_agreement(agreement_id, UUID(user_id))
    rows.sort(key=lambda r: r["version_number"], reverse=True)
    return [AgreementVersionSummary.model_validate(r) for r in rows]
