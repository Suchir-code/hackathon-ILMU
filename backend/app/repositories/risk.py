"""risk_assessments repository.

Reads filter by the owner through the submission — the backend uses the
service_role key, so RLS does not protect us."""

from typing import Optional
from uuid import UUID

from app.core.db import get_supabase

TABLE = "risk_assessments"


def create_assessment(
    submission_id: UUID,
    assessment_status: str,
    risk_indicators: list[dict],
    explanation: Optional[str] = None,
) -> dict:
    payload = {
        "submission_id": str(submission_id),
        "assessment_status": assessment_status,
        "risk_indicators": risk_indicators,
        "explanation": explanation,
    }
    response = get_supabase().table(TABLE).insert(payload).execute()
    return response.data[0]


def get_assessment_for_submission(submission_id: UUID, user_id: UUID) -> Optional[dict]:
    response = (
        get_supabase()
        .table(TABLE)
        .select("*, job_submissions!inner(user_id)")
        .eq("submission_id", str(submission_id))
        .eq("job_submissions.user_id", str(user_id))
        .limit(1)
        .execute()
    )
    rows = response.data or []
    if rows:
        row = dict(rows[0])
        row.pop("job_submissions", None)
    return row if rows else None
