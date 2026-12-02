"""User profile shapes for GET/PATCH /api/v1/me."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.services.legal_routing import ALLOWED_SERVICE_CATEGORIES

ServiceCategory = Literal[
    "acting",
    "film_production",
    "music",
    "aesthetic",
    "translation",
    "journalism",
    "prenatal_postnatal_care",
    "elderly_palliative_rehab_care",
    "photography_videography",
    "other",
]

WorkRegion = Literal["peninsular_labuan", "sabah", "sarawak"]


class UserProfile(BaseModel):
    """Exactly the profile fields — nothing else leaks (no email, no ids)."""

    display_name: Optional[str] = Field(default=None, max_length=100)
    preferred_language: Optional[Literal["ms", "en"]] = None
    is_citizen_pr: Optional[bool] = None
    worker_type: Optional[Literal["per_job", "part_time_employee"]] = None
    via_platform: Optional[bool] = None
    service_category: Optional[ServiceCategory] = None
    work_region: Optional[WorkRegion] = None


class UpdateProfileRequest(UserProfile):
    """PATCH /me — all fields optional; only these fields are accepted,
    unknown fields are ignored (extra="ignore")."""

    model_config = ConfigDict(extra="ignore")


# The profile accepts the Schedule categories plus "other" (which never
# routes to gig_workers_act — it's not in the Act 872 Schedule).
assert set(ALLOWED_SERVICE_CATEGORIES) == set(ServiceCategory.__args__), (
    "service categories must match legal_routing's allowed list"
)
