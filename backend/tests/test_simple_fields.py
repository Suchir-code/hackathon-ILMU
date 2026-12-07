"""Simple details read by fixed code, and how they combine with the AI."""

from datetime import date, time
from decimal import Decimal
from unittest.mock import patch

import pytest

from app.services import ai_adapter
from app.services.simple_fields import read

TUESDAY = date(2026, 12, 8)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Upah RM120 sehari", {"payment_amount": Decimal("120.00"), "payment_unit": "day"}),
        ("RM9 per hour at our cafe", {"payment_amount": Decimal("9.00"), "payment_unit": "hour"}),
        ("Gaji RM1,800 sebulan", {"payment_amount": Decimal("1800.00"), "payment_unit": "month"}),
        ("Upah RM85.", {"payment_amount": Decimal("85.00")}),
        ("10 pagi sampai 6 petang", {"start_time": time(10), "end_time": time(18)}),
        ("10am-6pm", {"start_time": time(10), "end_time": time(18)}),
        ("10-6pm", {"start_time": time(10), "end_time": time(18)}),
        ("8 pagi sampai 5", {"start_time": time(8), "end_time": time(17)}),
        ("9:30 pagi - 5 petang", {"start_time": time(9, 30), "end_time": time(17)}),
        ("10.00-18.00", {"start_time": time(10), "end_time": time(18)}),
        ("6 petang sampai 11 malam", {"start_time": time(18), "end_time": time(23)}),
        ("bayar cash hari sama", {"payment_method": "cash"}),
        ("saya bank in lepas kerja", {"payment_method": "bank_transfer"}),
    ],
)
def test_reads_clear_details(text, expected):
    values = read(text)
    values.pop("source_quotes", None)
    assert values == expected


@pytest.mark.parametrize(
    "text",
    [
        "Bayar deposit RM50, gaji RM500 sehari",  # two amounts
        "Perlu 1-2 orang",  # not a time
        "Call 012-345 6789",  # a phone number
        "cash atau transfer",  # two methods
        "Tarikh 2026-12-11",  # a date, not hours
        "upah ikut jam",
        "Kena bayar deposit RM50 dulu",  # money asked from the worker
    ],
)
def test_leaves_anything_unclear_alone(text):
    values = read(text)
    assert "payment_amount" not in values or "deposit" not in text
    for name in ("start_time", "end_time", "payment_method"):
        assert name not in values, (text, name)
    if "deposit" in text:
        assert "payment_amount" not in values


def test_dates_need_the_reference_day():
    assert read("Jumaat ni", TUESDAY)["work_date"] == date(2026, 12, 11)
    assert "work_date" not in read("Jumaat ni")


def _extract(monkeypatch, ai_answer: dict, text: str):
    class _Provider:
        def extract_job_information(self, text, today=None):
            return ai_answer

    monkeypatch.setattr(ai_adapter.get_settings(), "use_mock_ai", False)
    with (
        patch.object(ai_adapter, "get_provider", return_value=_Provider()),
        patch.object(ai_adapter, "_call_ai_engine", side_effect=lambda fn: fn()),
    ):
        return ai_adapter.extract(text, "2026-12-08")


def test_code_corrects_and_fills_the_ai_answer(monkeypatch):
    result = _extract(
        monkeypatch,
        {"job_title": "Jaga booth", "payment_amount": "1200", "start_time": None},
        "Jaga booth 10am-6pm, upah RM120 sehari",
    )
    assert result.job_title == "Jaga booth"  # the AI still reads the rest
    assert result.payment_amount == Decimal("120.00")
    assert result.payment_unit.value == "day"
    assert (result.start_time, result.end_time) == (time(10), time(18))
    assert result.source_quotes["payment_amount"] == "RM120"


def test_ai_answer_is_kept_when_the_text_is_unclear(monkeypatch):
    result = _extract(
        monkeypatch,
        {"payment_amount": "120"},
        "Upah RM120, tambah RM20 kalau lewat",
    )
    assert result.payment_amount == Decimal("120.00")


@pytest.mark.parametrize(
    "text, amount, unit",
    [
        ("Upah RM120/hari", "120.00", "day"),
        ("RM90 per hari", "90.00", "day"),
        ("Bayaran 150 ringgit", "150.00", None),
    ],
)
def test_more_ways_of_writing_pay(text, amount, unit):
    values = read(text)
    assert values["payment_amount"] == Decimal(amount)
    assert values.get("payment_unit") == unit


def test_same_day_payment_sets_the_payment_date():
    values = read("Jumaat ni jaga booth, bayar cash hari sama", TUESDAY)
    assert values["payment_deadline"] == values["work_date"] == date(2026, 12, 11)
    assert "payment_deadline" not in read("bayar hari sama", TUESDAY)  # no work date known


def test_same_day_payment_fills_the_ai_answer(monkeypatch):
    result = _extract(
        monkeypatch,
        {"work_date": "2026-12-11", "source_quotes": {"work_date": "Jumaat ni"}},
        "Jumaat ni jaga booth, upah RM120, bayar hari yang sama",
    )
    assert result.payment_deadline == date(2026, 12, 11)


def _changes(monkeypatch, ai_answer: dict, text: str):
    import sys
    import types

    from app.schemas.job import JobFields

    monkeypatch.setattr(ai_adapter.get_settings(), "use_mock_ai", False)
    fake = types.ModuleType("ai_engine")
    fake.extract_proposed_changes = lambda *a, **k: ai_answer
    monkeypatch.setitem(sys.modules, "ai_engine", fake)
    with patch.object(ai_adapter, "_call_ai_engine", side_effect=lambda fn: fn()):
        confirmed = JobFields(start_time=time(10), end_time=time(18))
        return ai_adapter.extract_proposed_changes(confirmed, text, "2026-12-08")


def test_worked_out_duration_is_not_reported_as_a_change(monkeypatch):
    answer = {"start_time": "10:00", "end_time": "20:00", "working_duration": "10 hours"}
    result = _changes(monkeypatch, answer, "Kerja sampai 8 malam ya")
    assert result.end_time == time(20)
    assert result.working_duration is None


def test_stated_duration_is_kept(monkeypatch):
    answer = {"start_time": "10:00", "end_time": "18:00", "working_duration": "10 hours"}
    result = _changes(monkeypatch, answer, "Kerja jadi 10 jam")
    assert result.working_duration == "10 hours"
