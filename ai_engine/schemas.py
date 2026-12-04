"""Validated AI data shapes compatible with the backend JobFields contract."""

from datetime import date, time
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class PaymentUnit(str, Enum):
    """Unit used to describe compensation."""

    hour = "hour"
    day = "day"
    week = "week"
    month = "month"
    job = "job"


class PaymentMethod(str, Enum):
    """Payment channel in the backend API contract."""

    bank_transfer = "bank_transfer"
    cash = "cash"
    ewallet = "ewallet"
    other = "other"


class JobFields(BaseModel):
    """Extractor result matching ``backend/app/schemas/models.py`` JobFields."""

    model_config = ConfigDict(extra="forbid")

    job_title: str | None = None
    job_description: str | None = None
    hiring_party: str | None = None
    worker_name: str | None = None
    work_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    working_duration: str | None = None
    work_location: str | None = None
    responsibilities: str | None = None
    payment_amount: Decimal | None = None
    payment_unit: PaymentUnit | None = None
    currency: str = "MYR"
    payment_method: PaymentMethod | None = None
    payment_deadline: date | None = None
    additional_terms: str | None = None
    benefits: str | None = None
    source_quotes: dict[str, str] = Field(default_factory=dict)
    uncertain_fields: list[str] = Field(default_factory=list)

    def as_backend_payload(self) -> dict[str, object]:
        """Serialize using the backend contract's exact wire representations.

        The backend contract serializes money with two decimal places and times
        as ``HH:MM``. Dates and enums use Pydantic's JSON-compatible forms.
        """
        payload = self.model_dump(mode="json")
        if self.payment_amount is not None:
            payload["payment_amount"] = f"{self.payment_amount:.2f}"
        for name in ("start_time", "end_time"):
            value = getattr(self, name)
            payload[name] = value.strftime("%H:%M") if value is not None else None
        return payload
