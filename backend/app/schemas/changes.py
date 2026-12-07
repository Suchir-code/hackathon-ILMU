"""Request/response shapes for change detection and revisions (SRS 9.2)."""

from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AnalyseChangesRequest(BaseModel):
    """POST /agreements/{id}/changes/analyse — the new message from the
    hiring party that may revise the agreed terms."""

    text: str = Field(min_length=1, max_length=10_000)


class ChangeItem(BaseModel):
    """One detected difference. old is null when the field wasn't in the
    confirmed version (new information, not a revision)."""

    field: str
    type: str
    old: Optional[Any] = None
    new: Any
    explanation_bm: str
    explanation_en: str
    hours_delta: Optional[float] = None


class AnalyseChangesResponse(BaseModel):
    change_id: Optional[UUID] = None  # null when nothing changed (nothing saved)
    changes: list[ChangeItem] = Field(default_factory=list)
    message: str


class RevisionDecisionRequest(BaseModel):
    """POST /agreements/{id}/revisions — the worker's decision on one
    detected change."""

    change_id: UUID
    decision: Literal["accept", "reject"]


class RevisionDecisionResponse(BaseModel):
    decision: Literal["accept", "reject"]
    review_status: str
    version: Optional[int] = None  # set on accept: the new version number
    status: str  # agreement status after the decision
    message: str


class ChangeRecord(BaseModel):
    """GET /agreements/{id}/changes — one stored agreement_changes row."""

    id: UUID
    changed_fields: list[dict]
    review_status: str
    proposed_version_id: Optional[UUID] = None
    created_at: Optional[str] = None
