"""Public synchronous entry points for editable worker message suggestions."""

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, ValidationError

from ai_engine.exceptions import InvalidInputError, ProviderResponseError
from ai_engine.message_schemas import (
    GeneratedMessage,
    MessageGenerationRequest,
    infer_negotiation_topics,
    message_quality_issues,
)
from ai_engine.providers import get_provider
from ai_engine.schemas import JobFields


def _job_fields(value: JobFields | BaseModel | Mapping[str, object]) -> JobFields:
    """Normalize backend or package job fields without duplicating the schema."""
    if isinstance(value, JobFields):
        return value
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="python", exclude_unset=True)
    try:
        return JobFields.model_validate(value)
    except (ValidationError, TypeError, ValueError):
        raise InvalidInputError("Job fields do not match the AI engine schema.") from None


def _generate(request: MessageGenerationRequest, *, require_real: bool) -> str:
    provider = get_provider(require_real=require_real)
    try:
        message = GeneratedMessage(message=provider.generate_message(request)).message
    except ValidationError:
        raise ProviderResponseError("AI provider returned an invalid message.") from None
    issues = message_quality_issues(request, message)
    if "unauthorized_acceptance" in issues:
        raise ProviderResponseError(
            "AI provider message implied unauthorized acceptance.",
            failure_stage="message_quality_validation",
            validation_codes=("unauthorized_acceptance",),
        )
    if issues:
        raise ProviderResponseError(
            "AI provider response failed message quality checks.",
            failure_stage="message_quality_validation",
            validation_codes=tuple(issues),
        )
    return message


def _message_context_fields(value: JobFields | BaseModel | Mapping[str, object]) -> JobFields:
    """Drop identity and provenance data that message generation does not need."""
    fields = _job_fields(value)
    return JobFields.model_validate(
        fields.model_dump(
            exclude_unset=True,
            exclude_none=True,
            exclude={"worker_name", "hiring_party", "source_quotes", "uncertain_fields"},
        )
    )


def _negotiation_context_fields(
    value: JobFields | BaseModel | Mapping[str, object], intention: str
) -> JobFields:
    """Keep only confirmed terms directly relevant to the worker's stated goal."""
    fields = _message_context_fields(value)
    topics = infer_negotiation_topics(intention) if isinstance(intention, str) else set()
    selected: set[str] = set()
    duty_intent = "responsibilities" in topics
    if "payment_amount" in topics or "payment_unit" in topics or duty_intent:
        selected.update({"payment_amount", "payment_unit", "currency"})
    if "payment_deadline" in topics:
        selected.add("payment_deadline")
    if "work_location" in topics:
        selected.add("work_location")
    if topics & {"start_time", "end_time", "working_duration"}:
        selected.update({"working_duration", "start_time", "end_time"})
    if duty_intent:
        selected.update({"responsibilities", "additional_terms", "benefits"})

    payload = fields.model_dump(mode="python", exclude_none=True, exclude_unset=True)
    keep = selected
    return JobFields.model_validate({key: item for key, item in payload.items() if key in keep})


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
        original_fields = _job_fields(fields)
        requested_fields = list(dict.fromkeys([*missing_fields, *original_fields.uncertain_fields]))
        # Clarification depends on the backend's explicit unresolved-field list,
        # not on unrelated agreement details or provisional field values.
        context_fields = JobFields()
        request = MessageGenerationRequest(
            kind="clarification",
            language=language,
            fields=context_fields,
            missing_fields=requested_fields,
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
    kept distinct from relevant confirmed fields and are never treated as accepted.
    """
    kind = "change_clarification" if proposed_terms is not None else "negotiation"
    try:
        request = MessageGenerationRequest(
            kind=kind,
            language=language,
            fields=_negotiation_context_fields(fields, intention),
            intention=intention,
            proposed_terms=(
                _message_context_fields(proposed_terms) if proposed_terms is not None else None
            ),
        )
    except (ValidationError, TypeError, ValueError):
        raise InvalidInputError("Invalid negotiation message request.") from None
    return _generate(request, require_real=require_real)


__all__ = ["generate_clarification", "generate_negotiation_message"]
