"""Extraction entry point.

USE_MOCK_AI=true  -> returns a fixed sample so backend and frontend can work before the AI is ready.
USE_MOCK_AI=false -> calls the AI teammate's real extractor. Plug it in below.
"""
from datetime import date, time
from decimal import Decimal

from app.core.config import get_settings
from app.schemas.models import JobFields, PaymentMethod, PaymentUnit


def mock_extract(text: str) -> JobFields:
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


def extract_job_information(text: str) -> JobFields:
    if get_settings().use_mock_ai:
        return mock_extract(text)
    # TODO (3 Dec): call the AI teammate's function here, then validate:
    # raw = ai_extract(text)            # returns a dict / JSON
    # return JobFields.model_validate(raw)
    raise NotImplementedError("Real AI extractor not connected yet. Set USE_MOCK_AI=true.")
