"""Extraction entry point.

Delegates to the ai_adapter, which picks the backend mock (USE_MOCK_AI=true)
or the teammate's ai_engine package. ai_engine's JobFields is converted
(as_backend_payload) and validated into the backend's own JobFields.
"""

from datetime import date, time
from decimal import Decimal
from typing import Optional

from app.schemas.job import JobFields, PaymentMethod, PaymentUnit
from app.services import ai_adapter


def mock_extract(text: str) -> JobFields:
    """The backend's fixed sample, used while the AI engine is not wired up."""
    return JobFields(
        job_title="Event crew for a wedding",
        job_description="Setup, usher, and cleanup for a wedding reception",
        hiring_party="Encik Faiz (Faiz Events)",
        worker_name="Aina",
        work_date=date(2026, 12, 13),
        start_time=time(8, 0),
        end_time=time(18, 0),
        working_duration="10 hours",
        work_location="Dewan Seri Kembangan",
        responsibilities="Wear black shirt, arrive 7:45am",
        payment_amount=Decimal("120"),
        payment_unit=PaymentUnit.day,
        currency="MYR",
        payment_method=PaymentMethod.bank_transfer,
        payment_deadline=None,
        additional_terms="bayar lepas event",
        benefits=None,
        source_quotes={"payment_amount": "RM120 sehari", "additional_terms": "bayar lepas event"},
        uncertain_fields=["payment_deadline"],
    )


def extract_job_information(text: str, today: Optional[str] = None) -> JobFields:
    return ai_adapter.extract(text, today)
