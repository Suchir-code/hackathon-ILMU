"""Controlled errors surfaced by the AI engine."""


class AIEngineError(Exception):
    """Base class for expected AI engine failures."""


class InvalidInputError(AIEngineError, ValueError):
    """Raised when a caller supplies unusable input."""


class ProviderError(AIEngineError):
    """Raised when a configured AI provider cannot complete its operation."""


class ProviderConfigurationError(ProviderError):
    """Raised when a selected provider is missing required configuration."""


class AuthenticationError(ProviderError):
    """Raised when provider credentials are rejected."""


class RateLimitError(ProviderError):
    """Raised when the provider continues to rate-limit after bounded retries."""


class ProviderTimeoutError(ProviderError):
    """Raised when a provider request exceeds its configured timeout."""


class ProviderResponseError(ProviderError):
    """Raised when provider output cannot be parsed or validated."""


class ProviderRequestError(ProviderError):
    """Raised for non-retryable request, billing, or provider failures."""
