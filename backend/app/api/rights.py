"""Legal rights routing endpoint. Rule-based, no AI."""
from typing import Optional

from fastapi import APIRouter, Query

from app.services.legal_routing import VALID_WORKER_TYPES, legal_routing

router = APIRouter(prefix="/rights", tags=["rights"])


@router.get("")
def get_rights(
    is_citizen_pr: Optional[bool] = Query(default=None),
    worker_type: Optional[str] = Query(default=None, pattern="^(per_job|part_time_employee)$"),
) -> dict:
    result = legal_routing(is_citizen_pr, worker_type)
    return result.model_dump()
