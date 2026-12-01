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

    # Fields the backend checks before an agreement is complete. This list is a
    # product decision about what the app asks the worker to fill in; it is not
    # a statement about any law's mandatory terms.
    required_fields: list[str] = [
        "job_title",
        "job_description",
        "hiring_party",
        "worker_name",
        "work_date",
        "start_time",
        "end_time",
        "work_location",
        "payment_amount",
        "payment_unit",
        "payment_method",
    ]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
