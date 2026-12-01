"""Rule-based legal routing. No AI, no guessing.

Routes a worker profile to one of three buckets and returns the matching rights
summary from core/legal_rights.yaml (only verified entries). Every response
carries the same disclaimer: general information, not legal advice.
"""
import logging
from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel

from app.core.config import CORE_DIR

logger = logging.getLogger("dahjanji.legal_routing")

DISCLAIMER = "General information, not legal advice."

LEGAL_RIGHTS_PATH = Path(CORE_DIR) / "legal_rights.yaml"

VALID_WORKER_TYPES = ("per_job", "part_time_employee")


class LegalRights(BaseModel):
    law: str
    title: str
    summary: str
    source_name: str
    source_url: str
    verified: bool = False


class LegalRoutingResult(BaseModel):
    routing: str                      # "gig_workers_act" | "employment_act" | "general"
    rights: LegalRights
    disclaimer: str = DISCLAIMER


@lru_cache
def _load_rights_config() -> dict[str, dict]:
    with LEGAL_RIGHTS_PATH.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def route_law(is_citizen_pr: Optional[bool], worker_type: Optional[str]) -> str:
    """Apply the routing rules in order:

    1. part_time_employee -> employment_act (any nationality)
    2. citizen/PR + per_job -> gig_workers_act
    3. anything else -> general
    """
    if worker_type == "part_time_employee":
        return "employment_act"
    if worker_type == "per_job" and is_citizen_pr is True:
        return "gig_workers_act"
    return "general"


def _rights_for(routing: str) -> LegalRights:
    raw = _load_rights_config().get(routing)
    if raw is None:
        raise RuntimeError(f"No legal rights entry found for routing '{routing}'.")
    return LegalRights.model_validate(raw)


def legal_routing(is_citizen_pr: Optional[bool], worker_type: Optional[str]) -> LegalRoutingResult:
    routing = route_law(is_citizen_pr, worker_type)
    rights = _rights_for(routing)
    if not rights.verified:
        logger.info("legal_routing returned unverified entry routing=%s", routing)
    return LegalRoutingResult(routing=routing, rights=rights)
