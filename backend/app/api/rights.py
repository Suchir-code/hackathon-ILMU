"""Legal rights routing endpoint. Rule-based, no AI.

Query params override the saved profile (when authed); omitted params fall
back to the profile, or to null when unauthenticated. Stays public: a
missing or invalid token simply means no profile fallback.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.repositories import users as users_repo
from app.services.auth_bridge import optional_current_user
from app.services.legal_routing import SCHEDULE_CATEGORIES, route_worker

router = APIRouter(prefix="/rights", tags=["rights"])


@router.get("")
def get_rights(
    user_id: Optional[str] = Depends(optional_current_user),
    is_citizen_pr: Optional[bool] = Query(default=None),
    worker_type: Optional[str] = Query(default=None, pattern="^(per_job|part_time_employee)$"),
    via_platform: Optional[bool] = Query(default=None),
    service_category: Optional[str] = Query(default=None),
    work_region: Optional[str] = Query(default=None, pattern="^(peninsular_labuan|sabah|sarawak)$"),
) -> dict:
    # Start from the saved profile (authed) or all-null (public).
    profile: dict = {
        "is_citizen_pr": None,
        "worker_type": None,
        "via_platform": None,
        "service_category": None,
        "work_region": None,
    }
    if user_id is not None:
        row = users_repo.get_user_by_id(user_id)
        if row:
            profile.update(
                {
                    "is_citizen_pr": row.get("is_citizen_pr"),
                    "worker_type": row.get("worker_type"),
                    "via_platform": row.get("via_platform"),
                    "service_category": row.get("service_category"),
                    "work_region": row.get("work_region"),
                }
            )

    # Explicit query params override the profile values.
    if is_citizen_pr is not None:
        profile["is_citizen_pr"] = is_citizen_pr
    if worker_type is not None:
        profile["worker_type"] = worker_type
    if via_platform is not None:
        profile["via_platform"] = via_platform
    if service_category is not None:
        # Unknown category -> treated as unanswered, not an error.
        profile["service_category"] = (
            service_category if service_category in SCHEDULE_CATEGORIES else None
        )
    if work_region is not None:
        profile["work_region"] = work_region

    result = route_worker(**profile)
    return result.model_dump()
