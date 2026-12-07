"""Confirmation flow endpoints (SRS 9.2, 9.3, FR-025 to FR-029).

Two surfaces:
  * Authenticated: the worker generates a confirmation link, or records their
    own acknowledgement of the hiring party (user_submitted).
  * Public: the hiring party opens the link and acknowledges or requests a
    correction. Rate-limited; returns a limited field set only.

Nothing here asserts legal enforceability or a verified hiring-party
identity: a confirmation records that a link was acknowledged.
"""

import logging
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.auth import get_current_user
from app.repositories import agreements as agreements_repo
from app.repositories import confirmations as confirmations_repo
from app.schemas.confirmations import (
    AcknowledgementRequest,
    AcknowledgementResponse,
    ConfirmActionRequest,
    ConfirmActionResponse,
    ConfirmationLinkResponse,
    ConfirmView,
)
from app.schemas.job import AgreementStatus
from app.services.agreement_status import validate_transition
from app.services.confirmation import (
    build_confirm_url,
    enforce_confirm_rate_limit,
    generate_confirmation_token,
    hash_token,
    token_expiry,
)

logger = logging.getLogger("dahjanji.confirmations")

INVALID_LINK_DETAIL = "This link is invalid or has expired."
RATE_LIMIT_DETAIL = "Too many requests. Try again in a minute."

# Fields the public confirm page may show. Anything else (worker identity,
# user ids, agreement ids) stays private.
PUBLIC_VIEW_FIELDS = [
    "job_title",
    "job_description",
    "hiring_party",
    "work_date",
    "start_time",
    "end_time",
    "work_location",
    "responsibilities",
    "payment_amount",
    "payment_unit",
    "currency",
    "payment_method",
    "payment_deadline",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _valid_token_record(token: str) -> dict:
    """Resolve a public token to its pending, unexpired confirmation record.

    Raises 404 for unknown, used, or expired tokens — same answer for all
    three so link state cannot be probed. Rate-limited by the caller.
    """
    record = confirmations_repo.get_active_by_token_hash(hash_token(token))
    if record is None:
        raise HTTPException(status_code=404, detail=INVALID_LINK_DETAIL)
    return record


router = APIRouter(tags=["confirmation"])


# --- Worker-side (auth) ------------------------------------------------------


@router.post("/agreements/{agreement_id}/confirmation", response_model=ConfirmationLinkResponse)
def create_confirmation_link(agreement_id: UUID, user_id: str = Depends(get_current_user)):
    uid = UUID(user_id)
    agreement = agreements_repo.get_agreement_for_user(agreement_id, uid)
    if agreement is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")

    current_status = AgreementStatus(agreement["status"])
    if current_status not in (AgreementStatus.draft, AgreementStatus.revision_pending):
        raise HTTPException(
            status_code=409, detail="Agreement is not awaiting a confirmation link."
        )

    current_version_id = agreement.get("current_version_id")
    if current_version_id is None:
        raise HTTPException(status_code=409, detail="Agreement has no current version.")

    token = generate_confirmation_token()
    record = confirmations_repo.create_confirmation(
        agreement_version_id=UUID(current_version_id),
        confirmation_method="platform_link",
        confirmation_status="pending",
        confirmation_token_hash=hash_token(token),
        token_expires_at=token_expiry(),
    )

    validate_transition(current_status, AgreementStatus.awaiting_confirmation)
    agreements_repo.update_agreement(
        agreement_id, uid, updates={"status": AgreementStatus.awaiting_confirmation.value}
    )

    logger.info(
        "confirmation_link_created agreement_id=%s version_id=%s record_id=%s",
        agreement_id,
        current_version_id,
        record["id"],
    )
    # confirm_url is the only place the raw token ever appears.
    return ConfirmationLinkResponse(
        confirm_url=build_confirm_url(token),
        expires_at=record["token_expires_at"],
    )


@router.post("/agreements/{agreement_id}/acknowledgements", response_model=AcknowledgementResponse)
def record_acknowledgement(
    agreement_id: UUID, body: AcknowledgementRequest, user_id: str = Depends(get_current_user)
):
    uid = UUID(user_id)
    agreement = agreements_repo.get_agreement_for_user(agreement_id, uid)
    if agreement is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")
    if not body.has_content():
        raise HTTPException(status_code=422, detail="Provide text or an evidence reference.")

    current_status = AgreementStatus(agreement["status"])
    if current_status not in (
        AgreementStatus.awaiting_confirmation,
        AgreementStatus.confirmation_recorded,
    ):
        raise HTTPException(status_code=409, detail="Agreement is not in a confirmable state.")

    current_version_id = agreement.get("current_version_id")
    if current_version_id is None:
        raise HTTPException(status_code=409, detail="Agreement has no current version.")

    evidence = body.evidence_reference or (body.text.strip() if body.text else None)
    record = confirmations_repo.create_confirmation(
        agreement_version_id=UUID(current_version_id),
        confirmation_method="user_submitted",
        confirmation_status="confirmed",
        confirmed_at=_now_iso(),
        evidence_reference=evidence,
    )

    target = AgreementStatus.acknowledgement_submitted
    validate_transition(current_status, target)
    agreements_repo.update_agreement(agreement_id, uid, updates={"status": target.value})

    logger.info(
        "acknowledgement_recorded agreement_id=%s record_id=%s method=user_submitted",
        agreement_id,
        record["id"],
    )
    return AcknowledgementResponse(
        confirmation_method="user_submitted",
        agreement_id=agreement_id,
        status=target.value,
        created_at=record.get("created_at"),
    )


# --- Public (hiring party, rate-limited) -------------------------------------


@router.get("/confirm/{token}")
def get_confirm_view(token: str, request: Request):
    enforce_confirm_rate_limit(request)
    record = _valid_token_record(token)
    version = confirmations_repo.get_version_by_id_public(UUID(record["agreement_version_id"]))
    if version is None:
        raise HTTPException(status_code=404, detail=INVALID_LINK_DETAIL)
    return ConfirmView(
        **{name: version.get(name) for name in PUBLIC_VIEW_FIELDS},
        version_number=version.get("version_number", 1),
    )


@router.post("/confirm/{token}", response_model=ConfirmActionResponse)
def submit_confirm_action(token: str, body: ConfirmActionRequest, request: Request):
    enforce_confirm_rate_limit(request)
    record = _valid_token_record(token)
    version_id = UUID(record["agreement_version_id"])
    agreement_row = agreements_repo.get_agreement_by_version_id(version_id)
    if agreement_row is None:
        raise HTTPException(status_code=404, detail=INVALID_LINK_DETAIL)

    if agreement_row["status"] != AgreementStatus.awaiting_confirmation.value:
        raise HTTPException(status_code=409, detail="This link has already been acted on.")

    if body.action == "acknowledge":
        now = _now_iso()
        confirmations_repo.mark_used(
            UUID(record["id"]), confirmation_status="confirmed", confirmed_at=now
        )
        agreements_repo.lock_version(version_id)
        agreements_repo.update_agreement_fields(
            UUID(agreement_row["id"]),
            updates={
                "status": AgreementStatus.confirmation_recorded.value,
                "latest_confirmed_version_id": str(version_id),
            },
        )
        logger.info(
            "confirmation_recorded agreement_id=%s version_id=%s method=platform_link",
            agreement_row["id"],
            version_id,
        )
        return ConfirmActionResponse(result="confirmed")

    # request_correction
    confirmations_repo.mark_correction_requested(UUID(record["id"]), note=body.note)
    agreements_repo.update_agreement_fields(
        UUID(agreement_row["id"]),
        updates={"status": AgreementStatus.revision_pending.value},
    )
    logger.info(
        "correction_requested agreement_id=%s version_id=%s method=platform_link",
        agreement_row["id"],
        version_id,
    )
    return ConfirmActionResponse(result="correction_requested")
