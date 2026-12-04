"""Rule-based legal routing. No AI, no guessing.

Routes a worker profile to one of three buckets and returns the matching rights
items from core/legal_rights.yaml. Only verified items are served. Every
response carries the same disclaimer: general information, not legal advice.

Scope rules (Act 872 Gig Workers Act 2025 / Employment Act 1955):
  * Act 872 covers platform work, or non-platform work only when the service
    category is in its Schedule (Act 872 Schedule 1).
  * The Employment Act 1955 applies to Peninsular Malaysia and Labuan only —
    Sabah and Sarawak have their own labour ordinances.
  * Citizens/PR only for Act 872 gig-worker coverage.
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel

from app.core.config import CORE_DIR

DISCLAIMER = "General information, not legal advice."

LEGAL_RIGHTS_PATH = Path(CORE_DIR) / "legal_rights.yaml"

WORK_REGIONS = ("peninsular_labuan", "sabah", "sarawak")

# Act 872 Schedule service categories (non-platform work in scope). "other"
# is NOT in the Schedule — it exists only as a profile value for work that
# doesn't fit a listed category, and never routes to gig_workers_act.
SCHEDULE_CATEGORIES = (
    "acting",
    "film_production",
    "music",
    "aesthetic",
    "translation",
    "journalism",
    "prenatal_postnatal_care",
    "elderly_palliative_rehab_care",
    "photography_videography",
)

# Everything PATCH /me accepts for service_category: the Schedule plus "other".
ALLOWED_SERVICE_CATEGORIES = SCHEDULE_CATEGORIES + ("other",)


class LegalRights(BaseModel):
    law: str
    title: str
    summary: str
    source_name: str
    source_url: str
    verified: bool = False


class LegalRoutingResult(BaseModel):
    routing: str  # "gig_workers_act" | "employment_act" | "general"
    reason: str  # short plain-language explanation, no invented facts
    rights: list[LegalRights]  # only verified items
    disclaimer: str = DISCLAIMER


@lru_cache
def _load_rights_config() -> dict[str, list[dict]]:
    with LEGAL_RIGHTS_PATH.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def route_law(
    is_citizen_pr: Optional[bool],
    worker_type: Optional[str],
    via_platform: Optional[bool] = None,
    service_category: Optional[str] = None,
    work_region: Optional[str] = None,
) -> str:
    """Apply the routing rules in order:

    1. part_time_employee + peninsular_labuan -> employment_act
       (Employment Act 1955 covers Peninsular Malaysia and Labuan only)
    2. part_time_employee elsewhere (Sabah/Sarawak/unknown) -> general
    3. per_job + citizen/PR + (platform work OR a Schedule category)
       -> gig_workers_act
    4. everything else, including unknown/null answers -> general
    """
    if worker_type == "part_time_employee":
        if work_region == "peninsular_labuan":
            return "employment_act"
        return "general"
    if (
        worker_type == "per_job"
        and is_citizen_pr is True
        and (
            via_platform is True
            or (service_category is not None and service_category in SCHEDULE_CATEGORIES)
        )
    ):
        return "gig_workers_act"
    return "general"


def _reason_for(routing: str, profile: dict) -> str:
    """Short plain-language reason, built only from the routing outcome."""
    worker_type = profile.get("worker_type")
    is_citizen_pr = profile.get("is_citizen_pr")
    via_platform = profile.get("via_platform")
    service_category = profile.get("service_category")

    if routing == "employment_act":
        return (
            "Part-time employment in Peninsular Malaysia or Labuan falls under the "
            "Employment Act 1955."
        )
    if routing == "gig_workers_act":
        if via_platform is True:
            return "Platform work by a citizen or PR falls under the Gig Workers Act."
        return (
            "Non-platform work in an Act 872 Schedule category by a citizen or PR "
            "falls under the Gig Workers Act."
        )
    # general
    if worker_type == "part_time_employee":
        return (
            "The Employment Act 1955 does not cover Sabah and Sarawak; "
            "general information is shown instead."
        )
    if worker_type == "per_job":
        if is_citizen_pr is not True:
            return (
                "Act 872 gig-worker coverage applies to citizens and PRs only; "
                "general information is shown instead."
            )
        in_schedule = service_category is not None and service_category in SCHEDULE_CATEGORIES
        if via_platform is not True and not in_schedule:
            return (
                "Non-platform work outside the Act 872 Schedule is not covered by the "
                "Gig Workers Act, so general information is shown instead."
            )
    return "Not enough information to route to a specific law; general information is shown."


def _verified_rights_for(routing: str) -> list[LegalRights]:
    items = _load_rights_config().get(routing, [])
    return [LegalRights.model_validate(item) for item in items if item.get("verified") is True]


def route_worker(
    is_citizen_pr: Optional[bool],
    worker_type: Optional[str],
    via_platform: Optional[bool] = None,
    service_category: Optional[str] = None,
    work_region: Optional[str] = None,
) -> LegalRoutingResult:
    profile = {
        "is_citizen_pr": is_citizen_pr,
        "worker_type": worker_type,
        "via_platform": via_platform,
        "service_category": service_category,
        "work_region": work_region,
    }
    routing = route_law(
        is_citizen_pr,
        worker_type,
        via_platform=via_platform,
        service_category=service_category,
        work_region=work_region,
    )
    return LegalRoutingResult(
        routing=routing,
        reason=_reason_for(routing, profile),
        rights=_verified_rights_for(routing),
    )
