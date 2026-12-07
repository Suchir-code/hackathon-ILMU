"""Environment-based configuration for the AI engine."""

from functools import lru_cache
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AISettings(BaseSettings):
    """Settings use the ``AI_ENGINE_`` prefix and never print secret values."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="AI_ENGINE_",
        extra="ignore",
        case_sensitive=False,
    )

    provider: str = "mock"
    base_url: str = "https://api.ilmu.ai/v1"
    model: str = "ilmu-mini-v3.3"
    # Keep an operation within the backend adapter's 20-second join timeout,
    # with a small margin for returning and validating the response.
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=18)
    max_retries: int = Field(default=2, ge=0, le=3)
    ilmu_api_key: SecretStr | None = None

    @field_validator("provider")
    @classmethod
    def supported_provider(cls, value: str) -> str:
        """Reject unknown provider names instead of silently selecting a fallback."""
        normalized = value.strip().lower()
        if normalized not in {"mock", "ilmu"}:
            raise ValueError("AI_ENGINE_PROVIDER must be 'mock' or 'ilmu'.")
        return normalized

    @field_validator("base_url", "model")
    @classmethod
    def non_empty_provider_setting(cls, value: str) -> str:
        """Reject blank endpoint/model settings before making a request."""
        if not value.strip():
            raise ValueError("Provider endpoint and model must not be empty.")
        return value

    @field_validator("base_url")
    @classmethod
    def require_secure_endpoint(cls, value: str) -> str:
        """Require HTTPS so API credentials are not sent in clear text."""
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("AI_ENGINE_BASE_URL must be an absolute HTTPS URL.")
        return value.rstrip("/")


@lru_cache
def get_settings() -> AISettings:
    """Return cached engine settings loaded from environment or local ``.env``."""
    return AISettings()
