"""Extraction entry point.

USE_MOCK_AI=true  -> returns a fixed sample so backend and frontend can work before the AI is ready.
USE_MOCK_AI=false -> calls the AI teammate's real extract(). Plug it in below.
"""
from datetime import date

from app.config import get_settings
from app.models import JobFields, PaymentMethod, RateUnit


def mock_extract(text: str) -> JobFields:
    return JobFields(
        client_name="Encik Faiz (Faiz Events)",
        service_description="Event crew for a wedding: setup, usher, cleanup",
        location="Dewan Seri Kembangan",
        start_date=date(2026, 12, 13),
        end_date=date(2026, 12, 13),
        work_hours="8am - 6pm",
        rate_amount=120.0,
        rate_unit=RateUnit.day,
        total_amount=120.0,
        payment_method=PaymentMethod.bank_transfer,
        payment_due_date=None,
        payment_terms_text="bayar lepas event",
        deliverables=[],
        obligations="Wear black shirt, arrive 7:45am",
        benefits=None,
        source_quotes={"rate_amount": "RM120 sehari", "payment_terms_text": "bayar lepas event"},
        uncertain_fields=["payment_due_date"],
    )


def extract(text: str) -> JobFields:
    if get_settings().use_mock_ai:
        return mock_extract(text)
    # TODO (3 Dec): call the AI teammate's function here, then validate:
    # raw = ai_extract(text)            # returns a dict / JSON
    # return JobFields.model_validate(raw)
    raise NotImplementedError("Real AI extractor not connected yet. Set USE_MOCK_AI=true.")
