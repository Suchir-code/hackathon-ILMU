"""Wire-format tests: money and time serialization on JobFields."""

from datetime import date, time
from decimal import Decimal

from pydantic import TypeAdapter

from app.schemas.job import JobFields


def test_money_serializes_with_two_decimals():
    for value, expected in [
        (Decimal("120"), "120.00"),
        (Decimal("120.5"), "120.50"),
        (Decimal("120.00"), "120.00"),
        (Decimal("0"), "0.00"),
        (Decimal("1234567890.12"), "1234567890.12"),
    ]:
        fields = JobFields(payment_amount=value)
        assert fields.model_dump()["payment_amount"] == expected
        assert fields.model_dump_json().count(f'"payment_amount":"{expected}"') == 1


def test_money_none_serializes_as_null():
    fields = JobFields(payment_amount=None)
    assert fields.model_dump()["payment_amount"] is None


def test_money_schema_declares_string_not_number():
    prop = JobFields.model_json_schema()["properties"]["payment_amount"]
    assert prop == {
        "anyOf": [{"type": "string"}, {"type": "null"}],
        "default": None,
        "title": "Payment Amount",
    }


def test_times_serialize_hhmm_without_seconds():
    fields = JobFields(start_time=time(8, 0), end_time=time(18, 30))
    dumped = fields.model_dump()
    assert dumped["start_time"] == "08:00"
    assert dumped["end_time"] == "18:30"


def test_times_none_serialize_as_null():
    fields = JobFields()
    dumped = fields.model_dump()
    assert dumped["start_time"] is None
    assert dumped["end_time"] is None


def test_times_roundtrip_through_string():
    # The wire format "HH:MM" must parse back into the model.
    fields = TypeAdapter(JobFields).validate_json(
        '{"start_time": "08:00", "end_time": "18:30", "payment_amount": "120.00"}'
    )
    assert fields.start_time == time(8, 0)
    assert fields.end_time == time(18, 30)
    assert fields.payment_amount == Decimal("120.00")


def test_dates_still_serialize_iso():
    fields = JobFields(work_date=date(2026, 12, 13))
    assert fields.model_dump(mode="json")["work_date"] == "2026-12-13"
