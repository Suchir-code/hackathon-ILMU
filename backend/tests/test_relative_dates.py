"""Clear relative dates are worked out by code, not trusted to the AI."""

from datetime import date
from unittest.mock import patch

from app.schemas.job import JobFields
from app.services import ai_adapter
from app.services.clarification import build_clarification
from app.services.relative_dates import resolve

TUESDAY = date(2026, 12, 8)


def test_this_weekday_means_the_coming_one():
    assert resolve("Jumaat ni boleh jaga booth?", TUESDAY) == date(2026, 12, 11)
    assert resolve("Sabtu ini", TUESDAY) == date(2026, 12, 12)
    assert resolve("this Monday", TUESDAY) == date(2026, 12, 14)
    assert resolve("Selasa ni", TUESDAY) == TUESDAY


def test_esok_lusa_and_today():
    assert resolve("esok pagi", TUESDAY) == date(2026, 12, 9)
    assert resolve("lusa", TUESDAY) == date(2026, 12, 10)
    assert resolve("hari ni", TUESDAY) == TUESDAY


def test_unclear_text_is_left_to_the_ai():
    assert resolve("minggu depan", TUESDAY) is None
    assert resolve("next Friday", TUESDAY) is None
    assert resolve("esok atau Sabtu ni", TUESDAY) is None
    assert resolve("upah RM85", TUESDAY) is None


def test_wrong_ai_date_is_corrected(monkeypatch):
    class _Provider:
        def extract_job_information(self, text, today=None):
            return {"work_date": "2026-12-05", "source_quotes": {"work_date": "Jumaat ni"}}

    monkeypatch.setattr(ai_adapter.get_settings(), "use_mock_ai", False)
    with (
        patch.object(ai_adapter, "get_provider", return_value=_Provider()),
        patch.object(ai_adapter, "_call_ai_engine", side_effect=lambda fn: fn()),
    ):
        result = ai_adapter.extract("Jumaat ni boleh jaga booth kat Ipoh? Upah RM85.", "2026-12-08")
    assert result.work_date == date(2026, 12, 11)


def test_clarification_with_nothing_missing_still_reads_well():
    fields = JobFields(
        job_title="Jaga booth",
        job_description="Jaga booth",
        hiring_party="Encik Faiz",
        work_date=TUESDAY,
        payment_amount="120",
        payment_unit="day",
        payment_method="cash",
        payment_deadline=TUESDAY,
    )
    message = build_clarification(fields, "ms")
    assert "lengkap" in message
    assert ":" not in message.splitlines()[-1]
