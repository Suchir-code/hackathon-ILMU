"""Environment-based configuration for the AI engine."""

from functools import lru_cache

from pydantic import Field, SecretStr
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
    request_timeout_seconds: float = Field(default=30.0, gt=0)
    ilmu_api_key: SecretStr | None = None


@lru_cache
def get_settings() -> AISettings:
    """Return cached engine settings loaded from environment or local ``.env``."""
    return AISettings()
