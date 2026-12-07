"""App settings, loaded from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

CORE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    frontend_base_url: str = "http://localhost:5173"
    use_mock_ai: bool = True
    # Send names and street addresses to the AI as stand-ins (pseudonymise.py).
    # Set MASK_NAMES_FOR_AI=false in the host to switch it off.
    mask_names_for_ai: bool = True
    # Skip the AI when our own rule-based reader finds the title, place, pay
    # and date or time (own_extractor.py). Off unless OWN_EXTRACTOR_FIRST=true.
    own_extractor_first: bool = False

    # Fields the backend checks before an agreement is complete. This list is a
    # product decision about what the app asks the worker to fill in; it is not
    # a statement about any law's mandatory terms.
    required_fields: list[str] = [
        "job_title",
        "job_description",
        "hiring_party",
        "work_date",
        "payment_amount",
        "payment_unit",
        "payment_method",
        "payment_deadline",
    ]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
