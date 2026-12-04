"""Provider-independent AI interface."""

from abc import ABC, abstractmethod

from ai_engine.exceptions import ProviderRequestError
from ai_engine.message_schemas import MessageGenerationRequest
from ai_engine.schemas import JobFields


class AIProvider(ABC):
    """Interface that provider adapters implement without owning app data."""

    @abstractmethod
    def extract_job_information(self, text: str, today: str | None = None) -> JobFields:
        """Return schema-validated job fields for supplied source text."""

    def extract_proposed_changes(
        self, confirmed: JobFields, text: str, today: str | None = None
    ) -> JobFields:
        """Return only proposed changed fields, resolved against confirmed terms."""
        del confirmed, text, today
        raise ProviderRequestError("This provider does not support change extraction.")

    def generate_message(self, request: MessageGenerationRequest) -> str:
        """Generate a validated editable worker-facing message suggestion."""
        del request
        raise ProviderRequestError("This provider does not support message generation.")
