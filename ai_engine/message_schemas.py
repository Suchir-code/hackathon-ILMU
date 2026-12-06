"""Validated inputs and outputs for worker-facing message generation."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ai_engine.schemas import JobFields


class MessageGenerationRequest(BaseModel):
    """Context for a suggested clarification or negotiation message."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["clarification", "change_clarification", "negotiation"]
    language: Literal["ms", "en", "manglish"] = "ms"
    fields: JobFields
    missing_fields: list[str] = Field(default_factory=list, max_length=19)
    intention: str | None = Field(default=None, min_length=1, max_length=2000)
    proposed_terms: JobFields | None = None

    @field_validator("intention")
    @classmethod
    def validate_intention(cls, value: str | None) -> str | None:
        """Reject blank worker goals after whitespace normalization."""
        if value is not None and not value.strip():
            raise ValueError("intention must not be blank.")
        return value.strip() if value is not None else None

    @field_validator("missing_fields")
    @classmethod
    def validate_missing_fields(cls, value: list[str]) -> list[str]:
        """Reject unknown names, duplicates, and non-string values."""
        supported = set(JobFields.model_fields)
        if len(set(value)) != len(value) or any(name not in supported for name in value):
            raise ValueError("missing_fields must contain unique JobFields names.")
        return value

    @model_validator(mode="after")
    def validate_kind_context(self) -> "MessageGenerationRequest":
        """Require the minimal extra context for each message purpose."""
        if self.kind == "clarification" and not self.missing_fields:
            raise ValueError("Clarification requires at least one backend-supplied missing field.")
        if self.kind == "negotiation" and self.intention is None:
            raise ValueError("Negotiation requires a worker-specified intention.")
        if self.kind == "change_clarification" and self.proposed_terms is None:
            raise ValueError("Change clarification requires proposed terms.")
        return self


class GeneratedMessage(BaseModel):
    """Strict response structure returned by message-capable providers."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    message: str = Field(min_length=1, max_length=1200)


_TOPIC_CUES = {
    "payment_amount": ("payment amount", "pay rate", "rate", "higher payment", "higher pay"),
    "payment_unit": ("per day", "per hour", "per job", "whole job", "payment basis"),
    "payment_deadline": ("payment due", "payment deadline", "when payment", "bila bayaran"),
    "work_location": ("work location", "location", "lokasi", "dekat mana"),
    "start_time": ("start time", "start and end times", "when work starts", "kerja mula"),
    "end_time": ("end time", "finish time", "finish at", "habis pukul", "start and end times"),
    "working_duration": ("duration", "hours", "shift", "jadual", "tempoh kerja"),
    "responsibilities": ("responsibilities", "duties", "tanggungjawab", "skop kerja"),
}
_INTENTION_CUES = {
    "payment_amount": (
        "amount",
        "rate",
        "higher payment",
        "higher pay",
        "better pay",
        "original payment",
        "pay cut",
        "salary",
        "wage",
    ),
    "payment_unit": ("per day", "per hour", "per job", "whole job", "payment basis"),
    "payment_deadline": (
        "payment due",
        "pay earlier",
        "payment earlier",
        "earlier payment",
        "payment can be made earlier",
        "payment sooner",
        "pay sooner",
        "tarikh bayar",
        "bayaran lebih awal",
        "bayar lebih awal",
        "deadline",
        "payment date",
        "tarikh bayar",
        "bila bayar",
    ),
    "work_location": ("location", "where work", "lokasi", "tempat kerja"),
    "start_time": ("start time", "schedule", "shift", "jam", "pukul", "jadual"),
    "end_time": ("end time", "finish time", "schedule", "shift", "jam", "jadual"),
    "working_duration": ("duration", "schedule", "hours", "shift", "tempoh", "jam"),
    "responsibilities": (
        "responsibilities",
        "duties",
        "unpaid",
        "extra work",
        "tanggungjawab",
        "skop kerja",
    ),
}
_ACCEPTANCE_PATTERNS = (
    r"\bi accept\b",
    r"\bi agree to\b",
    r"\bi have accepted\b",
    r"\bi will take the offer\b",
    r"\bi commit to\b",
    r"\bsaya terima tawaran\b",
    r"\bsaya setuju\b",
    r"\bsaya bersetuju\b",
)
_BM_MARKERS = (
    "saya",
    "boleh",
    "untuk",
    "dengan",
    "kerja",
    "bayaran",
    "pembayaran",
    "bila",
    "sila",
    "tawaran",
    "yang",
    "ini",
    "anda",
    "adakah",
    "lokasi",
    "tanggungjawab",
    "minta",
    "harap",
    "mohon",
    "terima kasih",
    "tempoh",
    "pukul",
    "di mana",
    "kita",
    "kekalkan",
    "bayar",
    "boleh kita",
)
_EN_MARKERS = (
    "the",
    "is",
    "are",
    "can",
    "could",
    "please",
    "would",
    "you",
    "i",
    "we",
    "my",
    "our",
    "when",
    "where",
    "what",
    "for",
    "with",
    "and",
    "also",
    "to",
    "of",
    "this",
    "that",
    "do",
    "does",
    "will",
    "it",
    "your",
)
_MONEY_PATTERN = re.compile(
    r"\b(?P<currency>RM|MYR|SGD|USD|AUD|EUR)\s*(?P<amount>\d+(?:[.,]\d{1,2})?)"
    r"|\b(?P<amount_after>\d+(?:[.,]\d{1,2})?)\s*(?P<currency_after>RM|MYR|SGD|USD|AUD|EUR)\b",
    re.IGNORECASE,
)


def message_quality_issues(request: MessageGenerationRequest, message: str) -> list[str]:
    """Return deterministic, value-free worker-message constraint violations."""
    lowered = message.casefold()
    issues: list[str] = []

    if not re.search(r"\w", message) or len(message) > 1200:
        issues.append("unusable_message")
    if any(
        re.search(rf"\b{re.escape(name)}\b", lowered)
        for name in JobFields.model_fields
        if "_" in name
    ):
        issues.append("internal_field_identifier")

    allowed_topics = _request_topics(request)
    disallowed_topics = {
        topic
        for topic, cues in _TOPIC_CUES.items()
        if topic not in allowed_topics and any(cue in lowered for cue in cues)
    }
    if re.search(r"\b(?:rm|myr)\s*\d", lowered) and "payment_amount" not in allowed_topics:
        disallowed_topics.add("payment_amount")
    if disallowed_topics:
        issues.append("unrelated_topics:" + ",".join(sorted(disallowed_topics)))

    if _has_unauthorized_acceptance(message, request.intention or ""):
        issues.append("unauthorized_acceptance")

    if _has_unsupported_money_amount(request, message):
        issues.append("unsupported_money_amount")

    if _language_mismatch(request.language, message):
        issues.append("language_mismatch")
    return issues


def infer_negotiation_topics(intention: str) -> set[str]:
    """Map a worker's explicit intention to supported message topics."""
    lowered = intention.casefold()
    topics = {
        topic for topic, cues in _INTENTION_CUES.items() if any(cue in lowered for cue in cues)
    }
    if re.search(
        r"\b(?:payment|pay|bayaran|bayar)\b.{0,40}\b(?:earlier|sooner|lebih awal)\b", lowered
    ):
        topics.add("payment_deadline")
    if re.search(r"\b(?:rm|myr)\s*\d", lowered):
        topics.add("payment_amount")
    if re.search(r"\b(?:payment|pay|salary|wage|upah|bayaran|bayar)\b", lowered) and (
        "earlier" not in lowered and "sooner" not in lowered and "deadline" not in lowered
    ):
        topics.update({"payment_amount", "payment_unit"})
    return topics


def detected_message_topics(message: str) -> set[str]:
    """Return controlled topic labels found in generated text, without its values."""
    lowered = message.casefold()
    detected = {topic for topic, cues in _TOPIC_CUES.items() if any(cue in lowered for cue in cues)}
    if _MONEY_PATTERN.search(message):
        detected.add("payment_amount")
    return detected


def _request_topics(request: MessageGenerationRequest) -> set[str]:
    if request.kind == "clarification":
        return set(request.missing_fields)

    topics = infer_negotiation_topics(request.intention or "")
    context_fields = request.fields.model_dump(exclude_none=True, exclude_unset=True)
    field_topics = {
        "payment_amount": "payment_amount",
        "payment_unit": "payment_unit",
        "payment_deadline": "payment_deadline",
        "work_location": "work_location",
        "start_time": "start_time",
        "end_time": "end_time",
        "working_duration": "working_duration",
        "responsibilities": "responsibilities",
        "additional_terms": "responsibilities",
        "benefits": "responsibilities",
    }
    topics.update(field_topics[name] for name in context_fields if name in field_topics)
    if request.proposed_terms is not None:
        proposed_fields = request.proposed_terms.model_dump(exclude_none=True, exclude_unset=True)
        aliases = {
            "additional_terms": "responsibilities",
            "benefits": "responsibilities",
        }
        topics.update(aliases.get(name, name) for name in proposed_fields)
    return topics


def _has_unauthorized_acceptance(message: str, intention: str) -> bool:
    intent = intention.casefold()
    if re.search(
        r"\b(?:do not|don't|not|never|jangan|tak)\b.{0,30}\b(?:accept|agree|terima|setuju)",
        intent,
    ):
        return True
    authorized = re.search(
        r"\b(?:please accept(?: the offer)?|i want to accept(?: the offer)?|"
        r"i explicitly accept(?: the offer)?|i accept the offer|tell them i accept|"
        r"i want to take the offer|please take the offer)\b",
        intent,
    ) or re.search(r"\b(?:saya mahu terima tawaran|saya setuju menerima tawaran)\b", intent)
    return not authorized and any(
        re.search(pattern, message.casefold()) for pattern in _ACCEPTANCE_PATTERNS
    )


def _has_unsupported_money_amount(request: MessageGenerationRequest, message: str) -> bool:
    allowed = _money_tokens(request.intention or "")
    for fields in (request.fields, request.proposed_terms):
        if fields is None or fields.payment_amount is None:
            continue
        currency = "MYR" if fields.currency == "RM" else fields.currency
        allowed.add(_money_token(currency, f"{fields.payment_amount:.2f}"))
    return not _money_tokens(message).issubset(allowed)


def _money_tokens(text: str) -> set[tuple[str, str]]:
    tokens = set()
    for match in _MONEY_PATTERN.finditer(text):
        currency = match.group("currency") or match.group("currency_after") or ""
        amount = match.group("amount") or match.group("amount_after") or ""
        currency = "MYR" if currency.upper() == "RM" else currency.upper()
        tokens.add(_money_token(currency, amount))
    return tokens


def _money_token(currency: str, amount: str) -> tuple[str, str]:
    normalized = amount.replace(",", ".")
    if "." in normalized:
        normalized = normalized.rstrip("0").rstrip(".")
    return currency.upper(), normalized


def _language_mismatch(language: str, message: str) -> bool:
    if language == "manglish":
        return False
    tokens = set(re.findall(r"\b[\w']+\b", message.casefold()))
    bm_count = sum(1 for marker in _BM_MARKERS if marker in tokens or marker in message.casefold())
    en_count = sum(1 for marker in _EN_MARKERS if marker in tokens)
    if language == "en":
        return bm_count >= 2
    return en_count >= 3 and bm_count < 2
