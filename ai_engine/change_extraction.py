"""Contextual extraction of proposed agreement amendments.

The result is a partial ``JobFields`` object for the backend's existing
deterministic comparator. Omitted and ambiguous fields remain unset.
"""

import re
from collections.abc import Mapping
from datetime import date, time
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel

from ai_engine.change_schemas import ProposedChange, ProposedChangeExtraction
from ai_engine.exceptions import InvalidInputError, ProviderResponseError
from ai_engine.schemas import JobFields

_DURATION_PATTERN = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(hours?|hrs?|h|jam|minutes?|mins?|m)", re.IGNORECASE
)


def apply_proposed_changes(
    confirmed: JobFields, extraction: ProposedChangeExtraction, source_text: str
) -> JobFields:
    """Resolve supported operations to absolute values for backend comparison."""
    # JobFields defines currency as a non-null MYR default. Preserve the
    # confirmed value so an omitted currency cannot look like an amendment.
    values: dict[str, object] = {"currency": confirmed.currency}
    quotes: dict[str, str] = {}
    uncertain = list(extraction.ambiguous_fields)

    proposed_payment_unit = next(
        (
            _validated_field_value("payment_unit", change.value)
            for change in extraction.changes
            if change.field == "payment_unit" and change.operation == "set" and change.value
        ),
        confirmed.payment_unit,
    )
    proposed_currency = next(
        (
            _validated_field_value("currency", change.value)
            for change in extraction.changes
            if change.field == "currency" and change.operation == "set" and change.value
        ),
        confirmed.currency,
    )
    has_relative_payment = any(
        change.field == "payment_amount" and change.operation in {"increase", "decrease"}
        for change in extraction.changes
    )
    related_ambiguities = set(extraction.ambiguous_fields) & {"payment_unit", "currency"}
    payment_context_changed = (
        proposed_payment_unit != confirmed.payment_unit or proposed_currency != confirmed.currency
    )
    skip_payment_context = set()
    if has_relative_payment and (payment_context_changed or related_ambiguities):
        uncertain.append("payment_amount")
        uncertain.extend(related_ambiguities)
        skip_payment_context.add("payment_amount")
        changed_context_fields = {
            change.field
            for change in extraction.changes
            if change.field in {"payment_unit", "currency"}
        }
        uncertain.extend(changed_context_fields)
        skip_payment_context.update(changed_context_fields)

    for change in extraction.changes:
        if not _evidence_is_present(change.evidence, source_text):
            raise ProviderResponseError("Proposed change evidence was not found in the message.")
        if change.field in skip_payment_context:
            continue
        try:
            result = _apply_one(confirmed, change)
        except (InvalidOperation, ValueError, TypeError):
            # If the prior value is missing or cannot be safely interpreted,
            # leave this proposed field unresolved instead of guessing.
            uncertain.append(change.field)
            continue
        if result is None:
            uncertain.append(change.field)
            continue
        values[change.field] = result
        quotes[change.field] = change.evidence.strip()

    duration_change = next(
        (
            change
            for change in extraction.changes
            if change.field == "working_duration"
            and change.operation in {"set", "increase", "decrease"}
        ),
        None,
    )
    if duration_change is not None and "working_duration" in values:
        try:
            duration_minutes = _duration_to_minutes(str(values["working_duration"]))
        except ValueError:
            duration_minutes = None
        if duration_minutes is not None and confirmed.start_time is not None:
            end_minutes = confirmed.start_time.hour * 60 + confirmed.start_time.minute
            end_minutes += duration_minutes
            if end_minutes >= 24 * 60 or "end_time" in uncertain:
                values.pop("working_duration", None)
                quotes.pop("working_duration", None)
                values.pop("end_time", None)
                quotes.pop("end_time", None)
                uncertain.extend(("working_duration", "end_time"))
            else:
                derived_end = time(end_minutes // 60, end_minutes % 60)
                if values.get("end_time", derived_end) != derived_end:
                    values.pop("working_duration", None)
                    quotes.pop("working_duration", None)
                    values.pop("end_time", None)
                    quotes.pop("end_time", None)
                    uncertain.extend(("working_duration", "end_time"))
                else:
                    values["end_time"] = derived_end
                    quotes.setdefault("end_time", quotes["working_duration"])

    return JobFields.model_validate(
        {
            **values,
            "source_quotes": quotes,
            "uncertain_fields": list(dict.fromkeys(uncertain)),
        }
    )


def _apply_one(confirmed: JobFields, change: ProposedChange) -> object | None:
    old_value = getattr(confirmed, change.field)

    if change.operation == "set":
        if change.value is None or not change.value.strip():
            return None
        value = _validated_field_value(change.field, change.value)
        if change.field == "payment_amount" and not _money_has_supported_precision(value):
            return None
        return value

    if change.operation == "append":
        addition = (change.value or "").strip()
        if not addition:
            return None
        previous = (old_value or "").strip() if isinstance(old_value, str) else ""
        if not previous:
            return _validated_field_value(change.field, addition)
        if addition.casefold() in previous.casefold():
            return previous
        separator = " " if previous.endswith(":") else "; "
        return _validated_field_value(change.field, f"{previous}{separator}{addition}")

    if change.operation in {"increase", "decrease"}:
        if change.field == "payment_amount":
            if old_value is None:
                return None
            previous_amount = Decimal(str(old_value))
            assert change.amount is not None
            proposed = (
                previous_amount + change.amount
                if change.operation == "increase"
                else previous_amount - change.amount
            )
            if proposed < 0:
                return None
            result = _validated_field_value(change.field, str(proposed))
            return result if _money_has_supported_precision(result) else None

        if change.field == "working_duration":
            try:
                previous_minutes = _duration_to_minutes(str(old_value))
            except ValueError:
                if confirmed.start_time is None or confirmed.end_time is None:
                    return None
                start = confirmed.start_time.hour * 60 + confirmed.start_time.minute
                end = confirmed.end_time.hour * 60 + confirmed.end_time.minute
                if end <= start:
                    return None
                previous_minutes = end - start
            assert change.amount is not None and change.unit is not None
            amount_minutes = change.amount * (60 if change.unit == "hours" else 1)
            if amount_minutes != amount_minutes.to_integral_value():
                return None
            delta_minutes = int(amount_minutes)
            proposed_minutes = (
                previous_minutes + delta_minutes
                if change.operation == "increase"
                else previous_minutes - delta_minutes
            )
            if proposed_minutes < 0:
                return None
            return _validated_field_value(change.field, _minutes_to_duration(proposed_minutes))

    return None


def _validated_field_value(field: str, value: object) -> object:
    try:
        parsed = JobFields.model_validate({field: value})
    except Exception:
        raise ProviderResponseError("Proposed change value failed JobFields validation.") from None
    result = getattr(parsed, field)
    return result


def _money_has_supported_precision(value: object) -> bool:
    if not isinstance(value, Decimal):
        return False
    try:
        return value.is_finite() and value == value.quantize(Decimal("0.01"))
    except InvalidOperation:
        return False


def _duration_to_minutes(value: str) -> int:
    matches = list(_DURATION_PATTERN.finditer(value))
    remainder = _DURATION_PATTERN.sub("", value).strip(" ,+and")
    if not matches or remainder:
        raise ValueError("Existing working duration is not a supported hour/minute value.")
    minutes = sum(
        (
            Decimal(match.group(1).replace(",", "."))
            * (60 if match.group(2).casefold().startswith(("h", "j")) else 1)
            for match in matches
        ),
        Decimal(0),
    )
    if minutes != minutes.to_integral_value():
        raise ValueError("Duration does not resolve to whole minutes.")
    return int(minutes)


def _minutes_to_duration(total_minutes: int) -> str:
    hours, minutes = divmod(total_minutes, 60)
    if minutes == 0:
        return f"{hours} {'hour' if hours == 1 else 'hours'}"
    if hours == 0:
        return f"{minutes} minutes"
    return f"{hours} {'hour' if hours == 1 else 'hours'} {minutes} minutes"


def _evidence_is_present(evidence: str, source_text: str) -> bool:
    def compact(value: str) -> str:
        return " ".join(value.casefold().split())

    return bool(compact(evidence)) and compact(evidence) in compact(source_text)


def validate_change_request(
    confirmed: JobFields | BaseModel | Mapping[str, object], text: str, today: str | None
) -> JobFields:
    """Validate and normalize backend or AI JobFields before provider invocation."""
    if isinstance(confirmed, JobFields):
        normalized = confirmed
    elif isinstance(confirmed, BaseModel):
        try:
            normalized = JobFields.model_validate(confirmed.model_dump(mode="python"))
        except Exception:
            raise InvalidInputError("confirmed does not match the JobFields contract.") from None
    elif isinstance(confirmed, Mapping):
        try:
            normalized = JobFields.model_validate(confirmed)
        except Exception:
            raise InvalidInputError("confirmed does not match the JobFields contract.") from None
    else:
        raise InvalidInputError("confirmed must match the JobFields contract.")
    if not isinstance(text, str) or not text.strip():
        raise InvalidInputError("Change message must be a non-empty string.")
    if len(text) > 10_000:
        raise InvalidInputError("Change message must not exceed 10000 characters.")
    if today is not None:
        if not isinstance(today, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", today):
            raise InvalidInputError("today must use YYYY-MM-DD format.")
        try:
            date.fromisoformat(today)
        except ValueError:
            raise InvalidInputError("today must use YYYY-MM-DD format.") from None
    return normalized
