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

    def __init__(
        self,
        message: str,
        *,
        failure_stage: str | None = None,
        validation_codes: tuple[str, ...] = (),
        initial_validation_codes: tuple[str, ...] = (),
        repair_validation_codes: tuple[str, ...] = (),
        detected_topics: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.failure_stage = failure_stage
        self.validation_codes = validation_codes
        self.initial_validation_codes = initial_validation_codes
        self.repair_validation_codes = repair_validation_codes
        self.detected_topics = detected_topics


class ProviderRequestError(ProviderError):
    """Raised for non-retryable request, billing, or provider failures."""
