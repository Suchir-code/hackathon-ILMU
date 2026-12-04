"""AI foundation package for Dah Janji."""

from typing import Mapping

from pydantic import BaseModel

from ai_engine.change_extraction import validate_change_request
from ai_engine.factory import create_provider
from ai_engine.providers import get_provider
from ai_engine.providers.mock import MockAIProvider
from ai_engine.schemas import JobFields


def extract_proposed_changes(
    confirmed: JobFields | BaseModel | Mapping[str, object],
    text: str,
    today: str | None = None,
    *,
    require_real: bool = False,
) -> JobFields:
    """Extract proposed amendments as partial absolute JobFields values.

    ``confirmed`` may be this package's JobFields, the backend's Pydantic
    JobFields, or a mapping matching the shared schema. Relative changes are
    resolved against that context before return.
    """
    normalized = validate_change_request(confirmed, text, today)
    provider = get_provider(require_real=require_real)
    return provider.extract_proposed_changes(normalized, text, today)


__all__ = [
    "JobFields",
    "MockAIProvider",
    "create_provider",
    "extract_proposed_changes",
    "get_provider",
]
