"""Provider-independent AI interface."""

from abc import ABC, abstractmethod

from ai_engine.schemas import JobFields


class AIProvider(ABC):
    """Interface that provider adapters implement without owning app data."""

    @abstractmethod
    def extract_job_information(self, text: str, today: str | None = None) -> JobFields:
        """Return schema-validated job fields for supplied source text."""
