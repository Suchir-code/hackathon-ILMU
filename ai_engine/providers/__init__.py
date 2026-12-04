"""Provider implementations and selection entry point for the AI engine."""

from ai_engine.config import AISettings, get_settings
from ai_engine.exceptions import ProviderConfigurationError
from ai_engine.providers.base import AIProvider
from ai_engine.providers.ilmu import IlmuProvider
from ai_engine.providers.mock import MockAIProvider


def get_provider(
    settings: AISettings | None = None, *, require_real: bool = False
) -> AIProvider:
    """Return the configured provider through the backend's public entry point.

    ``require_real`` lets integrations that explicitly disable mock mode fail
    closed if the AI package is still configured to use its development mock.
    Provider selection remains centralized in :func:`create_provider`.
    """
    # Import lazily because ai_engine.factory imports provider implementations.
    from ai_engine.factory import create_provider

    selected = settings or get_settings()
    if require_real and selected.provider == "mock":
        raise ProviderConfigurationError(
            "Real AI inference was requested, but AI_ENGINE_PROVIDER is 'mock'."
        )
    return create_provider(selected)

__all__ = ["AIProvider", "IlmuProvider", "MockAIProvider", "get_provider"]
