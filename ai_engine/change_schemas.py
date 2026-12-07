"""Validated internal response shapes for contextual amendment extraction."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ChangeField = Literal[
    "job_title",
    "job_description",
    "hiring_party",
    "worker_name",
    "work_date",
    "start_time",
    "end_time",
    "working_duration",
    "work_location",
    "responsibilities",
    "payment_amount",
    "payment_unit",
    "currency",
    "payment_method",
    "payment_deadline",
    "additional_terms",
    "benefits",
]


class ProposedChange(BaseModel):
    """One supported change operation with evidence from the new message."""

    model_config = ConfigDict(extra="forbid")

    field: ChangeField
    operation: Literal["set", "increase", "decrease", "append"]
    value: str | None
    amount: Decimal | None
    unit: Literal["hours", "minutes"] | None
    evidence: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_operation_arguments(self) -> "ProposedChange":
        if self.operation == "set":
            if self.value is None or self.amount is not None or self.unit is not None:
                raise ValueError("set requires value and does not accept amount or unit")
        elif self.operation in {"increase", "decrease"}:
            if (
                self.value is not None
                or self.amount is None
                or not self.amount.is_finite()
                or self.amount <= 0
            ):
                raise ValueError("relative changes require a positive amount and no value")
            if self.field == "working_duration":
                if self.unit not in {"hours", "minutes"}:
                    raise ValueError("working_duration adjustments require hours or minutes")
            elif self.field == "payment_amount":
                if self.unit is not None:
                    raise ValueError("payment adjustments use the confirmed payment unit")
            else:
                raise ValueError("relative operations are supported only for pay and duration")
        elif self.operation == "append":
            if self.field not in {"responsibilities", "additional_terms", "benefits"}:
                raise ValueError("append is supported only for free-text terms and needs value")
            if self.amount is not None or self.unit is not None:
                raise ValueError("append does not accept amount or unit")
        return self


class ProposedChangeExtraction(BaseModel):
    """Model output; ambiguous fields are deliberately excluded from changes."""

    model_config = ConfigDict(extra="forbid")

    changes: list[ProposedChange] = Field(max_length=17)
    ambiguous_fields: list[ChangeField] = Field(max_length=17)

    @model_validator(mode="after")
    def require_unique_field_decisions(self) -> "ProposedChangeExtraction":
        changed_fields = [change.field for change in self.changes]
        if len(changed_fields) != len(set(changed_fields)):
            raise ValueError("a field may have at most one proposed operation")
        if len(self.ambiguous_fields) != len(set(self.ambiguous_fields)):
            raise ValueError("ambiguous_fields must not contain duplicates")
        if set(changed_fields) & set(self.ambiguous_fields):
            raise ValueError("a field cannot be both changed and ambiguous")
        return self
