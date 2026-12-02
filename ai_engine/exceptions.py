"""Controlled errors surfaced by the AI engine."""


class AIEngineError(Exception):
    """Base class for expected AI engine failures."""


class InvalidInputError(AIEngineError, ValueError):
    """Raised when a caller supplies unusable input."""


class ProviderError(AIEngineError):
    """Raised when a configured AI provider cannot complete its operation."""
