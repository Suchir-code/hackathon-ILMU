"""Phone numbers and emails are hidden from the AI provider."""

from unittest.mock import patch

from app.services import ai_adapter
from app.services.masking import mask_contacts


def test_phones_and_emails_are_hidden():
    for phone in ("012-345 6789", "+60123456789", "0123456789"):
        assert mask_contacts(f"call {phone} ya") == "call [PHONE] ya"
    assert mask_contacts("email ali.b@mail.com.my please") == "email [EMAIL] please"


def test_pay_dates_and_times_are_left_alone():
    text = "Upah RM1200 pada 2026-12-13, 10:00 sampai 18:00, [IC] [BANK]"
    assert mask_contacts(text) == text


def test_extraction_sends_masked_text_to_the_ai(monkeypatch):
    seen = {}

    class _Provider:
        def extract_job_information(self, text, today=None):
            seen["text"] = text
            return {}

    monkeypatch.setattr(ai_adapter.get_settings(), "use_mock_ai", False)
    with (
        patch.object(ai_adapter, "get_provider", return_value=_Provider()),
        patch.object(ai_adapter, "_call_ai_engine", side_effect=lambda fn: fn()),
        patch.object(ai_adapter, "_validate_job_fields_payload", side_effect=lambda r: r),
    ):
        ai_adapter.extract("Jaga booth RM85, call 012-345 6789 or ali@mail.com")

    assert seen["text"] == "Jaga booth RM85, call [PHONE] or [EMAIL]"
