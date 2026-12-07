"""Credential-free, deterministic provider for local integration work."""

from datetime import date, time
from decimal import Decimal

from ai_engine.change_extraction import validate_change_request
from ai_engine.exceptions import InvalidInputError
from ai_engine.message_schemas import MessageGenerationRequest
from ai_engine.providers.base import AIProvider
from ai_engine.schemas import JobFields, PaymentMethod, PaymentUnit


class MockAIProvider(AIProvider):
    """Return a stable contract-shaped sample; this is not a real extractor."""

    def extract_job_information(self, text: str, today: str | None = None) -> JobFields:
        """Validate basic input and return the same sample for every valid request."""
        del today  # Relative-date interpretation is outside this foundation phase.
        if not isinstance(text, str) or not text.strip():
            raise InvalidInputError("Job text must be a non-empty string.")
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
            source_quotes={
                "payment_amount": "RM120 sehari",
                "additional_terms": "bayar lepas event",
            },
            uncertain_fields=["payment_deadline"],
        )

    def extract_proposed_changes(
        self, confirmed: JobFields, text: str, today: str | None = None
    ) -> JobFields:
        """Validate inputs and return no changes; the mock does no interpretation."""
        validate_change_request(confirmed, text, today)
        return JobFields(currency=confirmed.currency)

    def generate_message(self, request: MessageGenerationRequest) -> str:
        """Return a deterministic, input-aware offline message suggestion."""
        request = MessageGenerationRequest.model_validate(request)
        if request.kind == "clarification":
            labels = ", ".join(
                _field_label(field, request.language) for field in request.missing_fields
            )
            if request.language == "en":
                return f"Hello, could you please confirm: {labels}? Thank you."
            if request.language == "manglish":
                return f"Hi bos, boleh confirm {labels} ya? Thanks."
            return f"Hai bos, boleh sahkan {labels} ya? Terima kasih."
        if request.kind == "change_clarification":
            if request.language == "en":
                return "Could we clarify the proposed changes before treating them as agreed?"
            if request.language == "manglish":
                return "Hi bos, boleh clarify proposed changes ni dulu sebelum kita confirm?"
            return "Bos, boleh kita jelaskan perubahan yang dicadangkan ini sebelum mengesahkannya?"
        if request.language == "en":
            return f"Hello, could we discuss this request: {request.intention}? Thank you."
        if request.language == "manglish":
            return f"Hi bos, boleh kita discuss permintaan ni: {request.intention}? Thanks."
        return f"Bos, boleh kita bincangkan permintaan ini: {request.intention}? Terima kasih."


def _field_label(field: str, language: str) -> str:
    labels = {
        "start_time": {"en": "start time", "ms": "waktu mula", "manglish": "start time"},
        "end_time": {"en": "end time", "ms": "waktu tamat", "manglish": "end time"},
        "payment_deadline": {
            "en": "payment deadline",
            "ms": "tarikh bayaran",
            "manglish": "payment deadline",
        },
        "work_location": {"en": "work location", "ms": "lokasi kerja", "manglish": "work location"},
    }
    return labels.get(field, {}).get(language, field.replace("_", " "))
