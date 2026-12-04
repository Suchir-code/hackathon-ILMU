"""Small configuration-based provider factory."""

from ai_engine.config import AISettings, get_settings
from ai_engine.exceptions import ProviderConfigurationError
from ai_engine.providers.base import AIProvider
from ai_engine.providers.ilmu import IlmuProvider
from ai_engine.providers.mock import MockAIProvider


def create_provider(settings: AISettings | None = None) -> AIProvider:
    """Create the configured provider; never silently fall back to mock."""
    selected = settings or get_settings()
    if selected.provider == "mock":
        return MockAIProvider()
    if selected.provider == "ilmu":
        return IlmuProvider(selected)
    raise ProviderConfigurationError(f"Unsupported AI provider: {selected.provider}.")
