"""Public synchronous entry points for editable worker message suggestions."""

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, ValidationError

from ai_engine.exceptions import InvalidInputError, ProviderResponseError
from ai_engine.message_schemas import GeneratedMessage, MessageGenerationRequest
from ai_engine.providers import get_provider
from ai_engine.schemas import JobFields


def _job_fields(value: JobFields | BaseModel | Mapping[str, object]) -> JobFields:
    """Normalize backend or package job fields without duplicating the schema."""
    if isinstance(value, JobFields):
        return value
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="python")
    try:
        return JobFields.model_validate(value)
    except (ValidationError, TypeError, ValueError):
        raise InvalidInputError("Job fields do not match the AI engine schema.") from None


def _generate(request: MessageGenerationRequest, *, require_real: bool) -> str:
    provider = get_provider(require_real=require_real)
    try:
        return GeneratedMessage(message=provider.generate_message(request)).message
    except ValidationError:
        raise ProviderResponseError("AI provider returned an invalid message.") from None


def _message_context_fields(value: JobFields | BaseModel | Mapping[str, object]) -> JobFields:
    """Drop identity and provenance data that message generation does not need."""
    fields = _job_fields(value)
    return JobFields.model_validate(
        fields.model_dump(
            exclude={"worker_name", "hiring_party", "source_quotes", "uncertain_fields"}
        )
    )


def generate_clarification(
    fields: JobFields | BaseModel | Mapping[str, object],
    missing_fields: Sequence[str],
    language: Literal["ms", "en", "manglish"] = "ms",
    *,
    require_real: bool = False,
) -> str:
    """Generate an editable clarification message using backend-computed gaps.

    The AI package does not compute missing fields; callers must pass the
    current backend result. Returns only the validated message string.
    """
    if isinstance(missing_fields, (str, bytes)) or not isinstance(missing_fields, Sequence):
        raise InvalidInputError("missing_fields must be a sequence of field names.")
    try:
        request = MessageGenerationRequest(
            kind="clarification",
            language=language,
            fields=_message_context_fields(fields),
            missing_fields=list(missing_fields),
        )
    except (ValidationError, TypeError, ValueError):
        raise InvalidInputError("Invalid clarification message request.") from None
    return _generate(request, require_real=require_real)


def generate_negotiation_message(
    fields: JobFields | BaseModel | Mapping[str, object],
    intention: str,
    language: Literal["ms", "en", "manglish"] = "ms",
    *,
    proposed_terms: JobFields | BaseModel | Mapping[str, object] | None = None,
    require_real: bool = False,
) -> str:
    """Generate an editable negotiation or proposed-change clarification.

    The intention must come from the worker. When supplied, proposed terms are
    kept distinct from the confirmed fields and are never treated as accepted.
    """
    kind = "change_clarification" if proposed_terms is not None else "negotiation"
    try:
        request = MessageGenerationRequest(
            kind=kind,
            language=language,
            fields=_message_context_fields(fields),
            intention=intention,
            proposed_terms=(
                _message_context_fields(proposed_terms) if proposed_terms is not None else None
            ),
        )
    except (ValidationError, TypeError, ValueError):
        raise InvalidInputError("Invalid negotiation message request.") from None
    return _generate(request, require_real=require_real)


__all__ = ["generate_clarification", "generate_negotiation_message"]
