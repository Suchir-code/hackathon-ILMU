"""User profile shapes for GET/PATCH /api/v1/me."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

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
    # WhatsApp number, normalised to digits-only with the 60 country code.
    whatsapp_phone: Optional[str] = Field(default=None, max_length=20)


class UpdateProfileRequest(UserProfile):
    """PATCH /me — all fields optional; only these fields are accepted,
    unknown fields are ignored (extra="ignore"). whatsapp_phone is
    normalised (+60.../60.../01... -> digits-only with country code)."""

    model_config = ConfigDict(extra="ignore")

    @field_validator("whatsapp_phone", mode="before")
    @classmethod
    def _normalise_whatsapp_phone(cls, v):
        if v is None or v == "":
            return v
        from app.services.phone import normalise_phone

        return normalise_phone(v)


# The profile accepts the Schedule categories plus "other" (which never
# routes to gig_workers_act — it's not in the Act 872 Schedule).
assert set(ALLOWED_SERVICE_CATEGORIES) == set(ServiceCategory.__args__), (
    "service categories must match legal_routing's allowed list"
)
