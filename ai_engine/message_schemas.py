"""Validated inputs and outputs for worker-facing message generation."""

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
