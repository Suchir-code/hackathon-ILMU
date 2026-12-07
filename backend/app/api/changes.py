"""Agreement change detection and revisions (SRS 9.2, FR-032 to FR-038,
E2E-007 to E2E-011).

POST /agreements/{id}/changes/analyse: the AI (ai_engine's
extract_proposed_changes) understands WHICH fields the message proposes and
resolves relative edits ("tambah 1 jam") to absolute values; the backend's
deterministic comparator then decides what actually changed, by how much,
and how it's classified. Only fields the message actually states participate
— omitted or repeated terms are never changes (E2E-009).

POST /agreements/{id}/revisions: the worker accepts or rejects one detected
change. Accept creates version N+1 (latest confirmed + accepted new values,
unlocked — it needs a fresh confirmation link); reject records the decision
and, when no pending changes remain, restores the previously confirmed state.

GET /agreements/{id}/changes: the change list, newest first.
"""

import logging
from datetime import date, time
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.repositories import agreements as agreements_repo
from app.schemas.changes import (
    AnalyseChangesRequest,
    AnalyseChangesResponse,
    ChangeRecord,
    RevisionDecisionRequest,
    RevisionDecisionResponse,
)
from app.schemas.job import AgreementStatus, JobFields
from app.services.agreement_status import InvalidTransition, validate_transition
from app.services.ai_adapter import extract_proposed_changes, today_kuala_lumpur
from app.services.change_detection import detect_changes
from app.services.masking import mask_sensitive
from app.services.simple_fields import may_change_terms

logger = logging.getLogger("dahjanji.changes")

router = APIRouter(prefix="/agreements", tags=["changes"])

NO_CONFIRMED_VERSION_DETAIL = "No confirmed version to compare against."

# Columns on agreement_versions that mirror JobFields (same list as
# api/agreements.py — kept in sync deliberately).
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

_NO_CHANGES_MESSAGE = "No changes to the agreed terms were found."


def _version_to_fields(version: dict) -> JobFields:
    return JobFields.model_validate({name: version.get(name) for name in VERSION_FIELD_COLUMNS})


def _fields_to_columns(fields: JobFields) -> dict:
    dumped = fields.model_dump(mode="json")
    return {name: dumped[name] for name in VERSION_FIELD_COLUMNS}


def _coerce_wire(name: str, value):
    """DB jsonb values arrive as strings; coerce back to model types."""
    if value is None:
        return None
    if name == "payment_amount":
        return Decimal(str(value))
    if name in ("start_time", "end_time") and isinstance(value, str):
        return time.fromisoformat(value)
    if name == "work_date" and isinstance(value, str):
        return date.fromisoformat(value)
    if name == "payment_deadline" and isinstance(value, str):
        return date.fromisoformat(value)
    return value


def _change_wire_to_fields(fields: JobFields, changes: list[dict]) -> dict:
    """Apply accepted change values (wire format) onto the fields dict."""
    result = {name: getattr(fields, name) for name in VERSION_FIELD_COLUMNS}
    for change in changes:
        name = change["field"]
        if name in result:
            result[name] = _coerce_wire(name, change["new"])
    return result


@router.post("/{agreement_id}/changes/analyse", response_model=AnalyseChangesResponse)
def analyse_changes(
    agreement_id: UUID, body: AnalyseChangesRequest, user_id: str = Depends(get_current_user)
) -> AnalyseChangesResponse:
    uid = UUID(user_id)
    agreement = agreements_repo.get_agreement_for_user(agreement_id, uid)
    if agreement is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")

    confirmed_version_id = agreement.get("latest_confirmed_version_id")
    if confirmed_version_id is None:
        raise HTTPException(status_code=409, detail=NO_CONFIRMED_VERSION_DETAIL)

    confirmed_version = agreements_repo.get_version_by_id(UUID(confirmed_version_id))
    if confirmed_version is None:
        raise HTTPException(status_code=409, detail=NO_CONFIRMED_VERSION_DETAIL)
    confirmed_fields = _version_to_fields(confirmed_version)

    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Text must not be empty.")
    masked = mask_sensitive(text)
    if not may_change_terms(masked):
        logger.info("ai_call_skipped reason=no_term_words agreement_id=%s", agreement_id)
        return AnalyseChangesResponse(change_id=None, changes=[], message=_NO_CHANGES_MESSAGE)
    # The AI understands WHICH fields the message proposes (ai_engine
    # resolves relative edits like "tambah 1 jam" to absolute values first);
    # the deterministic comparison below remains the single source of truth
    # for what actually changed, by how much, and how it's classified.
    # AI failure raises here, before any repository call — nothing is saved.
    proposed_fields = extract_proposed_changes(confirmed_fields, masked, today=today_kuala_lumpur())

    changes = detect_changes(confirmed_fields, proposed_fields)
    if not changes:
        logger.info("changes_analysed agreement_id=%s changes=0", agreement_id)
        return AnalyseChangesResponse(change_id=None, changes=[], message=_NO_CHANGES_MESSAGE)

    # Validate the status transition BEFORE saving anything. Already in
    # revision_pending? Stay there — a second pending change is fine. Any
    # other invalid transition -> 409 and nothing is saved.
    current_status = AgreementStatus(agreement["status"])
    if current_status != AgreementStatus.revision_pending:
        try:
            validate_transition(current_status, AgreementStatus.revision_pending)
        except InvalidTransition:
            status_name = agreement["status"]
            raise HTTPException(
                status_code=409,
                detail=f"Agreement in status '{status_name}' cannot move to revision_pending.",
            ) from None

    record = agreements_repo.create_change(
        agreement_id=agreement_id,
        original_version_id=UUID(confirmed_version_id),
        changed_fields=changes,
        explanation=None,
    )
    if current_status != AgreementStatus.revision_pending:
        agreements_repo.update_agreement(
            agreement_id, uid, updates={"status": AgreementStatus.revision_pending.value}
        )
    logger.info(
        "changes_analysed agreement_id=%s change_id=%s changes=%d status=%s",
        agreement_id,
        record["id"],
        len(changes),
        current_status.value,
    )
    return AnalyseChangesResponse(
        change_id=UUID(record["id"]),
        changes=changes,
        message=f"{len(changes)} change(s) detected. Review and accept or reject each one.",
    )


@router.post("/{agreement_id}/revisions", response_model=RevisionDecisionResponse)
def decide_revision(
    agreement_id: UUID, body: RevisionDecisionRequest, user_id: str = Depends(get_current_user)
) -> RevisionDecisionResponse:
    uid = UUID(user_id)
    agreement = agreements_repo.get_agreement_for_user(agreement_id, uid)
    if agreement is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")

    change = agreements_repo.get_change_for_user(body.change_id, agreement_id, uid)
    if change is None:
        raise HTTPException(status_code=404, detail="Change not found.")
    if change.get("review_status") != "pending":
        raise HTTPException(status_code=409, detail="This change was already reviewed.")

    current_status = AgreementStatus(agreement["status"])

    if body.decision == "accept":
        confirmed_version_id = agreement.get("latest_confirmed_version_id")
        if confirmed_version_id is None:
            raise HTTPException(status_code=409, detail=NO_CONFIRMED_VERSION_DETAIL)
        confirmed_version = agreements_repo.get_version_by_id(UUID(confirmed_version_id))
        if confirmed_version is None:
            raise HTTPException(status_code=409, detail=NO_CONFIRMED_VERSION_DETAIL)

        # Build on the CURRENT version when it is a previously accepted,
        # not-yet-confirmed revision (newer than the confirmed one and still
        # unlocked) — that way accepting two pending changes in a row keeps
        # both. Otherwise build on the latest confirmed version. The change's
        # comparison baseline (old values) always stays the confirmed version.
        base_version = confirmed_version
        current_version_id = agreement.get("current_version_id")
        if current_version_id and str(current_version_id) != str(confirmed_version_id):
            current_version = agreements_repo.get_version_by_id(UUID(current_version_id))
            if (
                current_version is not None
                and not current_version.get("is_locked")
                and (current_version.get("version_number") or 0)
                > (confirmed_version.get("version_number") or 0)
            ):
                base_version = current_version

        base_fields = _version_to_fields(base_version)

        # New version = base fields + the accepted new values, serialised
        # through the model so Decimals/dates/times are JSON-safe.
        merged = _change_wire_to_fields(base_fields, change.get("changed_fields") or [])
        merged_fields = JobFields.model_validate(merged)
        new_version_number = (base_version.get("version_number") or 0) + 1
        new_version = agreements_repo.create_version(
            agreement_id=agreement_id,
            version_number=new_version_number,
            fields=_fields_to_columns(merged_fields),
            is_locked=False,  # unlocked: it needs a fresh confirmation link
        )
        agreements_repo.update_change(
            UUID(change["id"]),
            updates={"review_status": "accepted", "proposed_version_id": new_version["id"]},
        )
        agreements_repo.update_agreement(
            agreement_id,
            uid,
            updates={"current_version_id": new_version["id"]},
        )
        logger.info(
            "revision_accepted agreement_id=%s change_id=%s version=%d",
            agreement_id,
            change["id"],
            new_version_number,
        )
        return RevisionDecisionResponse(
            decision="accept",
            review_status="accepted",
            version=new_version_number,
            status=current_status.value,
            message=(
                f"Version {new_version_number} created from the confirmed terms plus the "
                "accepted changes. It is unlocked and needs a fresh confirmation link."
            ),
        )

    # reject
    agreements_repo.update_change(UUID(change["id"]), updates={"review_status": "rejected"})
    pending = agreements_repo.count_pending_changes(agreement_id)
    if pending == 0 and current_status == AgreementStatus.revision_pending:
        # No other pending changes: return to the previously confirmed state.
        target = (
            AgreementStatus.confirmation_recorded
            if agreement.get("latest_confirmed_version_id")
            else AgreementStatus.awaiting_confirmation
        )
        try:
            validate_transition(current_status, target)
        except InvalidTransition:
            # Shouldn't happen (revision_pending -> both targets are allowed);
            # keep the status unchanged rather than crash.
            logger.warning(
                "reject_transition_blocked agreement_id=%s current=%s", agreement_id, current_status
            )
            final_status = current_status.value
            agreements_repo.update_change(UUID(change["id"]), updates={"review_status": "rejected"})
            return RevisionDecisionResponse(
                decision="reject",
                review_status="rejected",
                version=None,
                status=final_status,
                message="Change rejected. No terms were modified.",
            )
        agreements_repo.update_agreement(agreement_id, uid, updates={"status": target.value})
        final_status = target.value
    else:
        final_status = current_status.value
    logger.info("revision_rejected agreement_id=%s change_id=%s", agreement_id, change["id"])
    return RevisionDecisionResponse(
        decision="reject",
        review_status="rejected",
        version=None,
        status=final_status,
        message="Change rejected. No terms were modified.",
    )


@router.get("/{agreement_id}/changes", response_model=list[ChangeRecord])
def list_changes(
    agreement_id: UUID, user_id: str = Depends(get_current_user)
) -> list[ChangeRecord]:
    uid = UUID(user_id)
    agreement = agreements_repo.get_agreement_for_user(agreement_id, uid)
    if agreement is None:
        raise HTTPException(status_code=404, detail="Agreement not found.")
    rows = agreements_repo.list_changes_for_agreement(agreement_id, uid)
    return [
        ChangeRecord(
            id=UUID(row["id"]),
            changed_fields=row.get("changed_fields") or [],
            review_status=row.get("review_status", "pending"),
            proposed_version_id=UUID(row["proposed_version_id"])
            if row.get("proposed_version_id")
            else None,
            created_at=str(row["created_at"]) if row.get("created_at") else None,
        )
        for row in rows
    ]
