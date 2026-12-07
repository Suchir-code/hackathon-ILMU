"""Required-field checks: the configurable list in core/config.py."""

from datetime import date, time
from decimal import Decimal

from app.schemas.job import JobFields, PaymentMethod, PaymentUnit, compute_missing_fields


def test_empty_fields_reports_all_missing():
    missing = compute_missing_fields(JobFields())
    # Compare against a snapshot of the current configured list.
    from app.core.config import get_settings

    assert missing == get_settings().required_fields
    # optional fields that must NOT be in the default required list
    for optional in (
        "start_time",
        "end_time",
        "work_location",
        "worker_name",
        "responsibilities",
        "benefits",
    ):
        assert optional not in missing


def test_blank_string_counts_as_missing():
    assert "job_title" in compute_missing_fields(JobFields(job_title="   "))


def test_custom_required_list_is_respected():
    fields = JobFields(job_title="Crew", worker_name="Aina")
    missing = compute_missing_fields(fields, required=["job_title", "worker_name"])
    assert missing == []


def test_custom_required_list_reports_missing():
    missing = compute_missing_fields(JobFields(), required=["job_title", "payment_amount"])
    assert missing == ["job_title", "payment_amount"]


def test_unknown_required_field_raises():
    import pytest

    with pytest.raises(ValueError):
        compute_missing_fields(JobFields(), required=["not_a_real_field"])


def test_mock_fields_have_expected_missing():
    from app.services.extract import mock_extract

    # The mock leaves payment_deadline null; it is in the required list, and
    # start_time / end_time / work_location are optional so they never appear.
    missing = compute_missing_fields(mock_extract(""))
    assert missing == ["payment_deadline"]
    for optional in ("start_time", "end_time", "work_location"):
        assert optional not in missing


def test_money_field_is_decimal_not_float():
    fields = JobFields(payment_amount=Decimal("120.50"))
    assert isinstance(fields.payment_amount, Decimal)
    assert fields.payment_amount == Decimal("120.50")


def test_full_job_fields_roundtrip():
    fields = JobFields(
        job_title="Event crew",
        job_description="Setup and cleanup",
        hiring_party="Faiz Events",
        worker_name="Aina",
        work_date=date(2026, 12, 13),
        start_time=time(8, 0),
        end_time=time(18, 0),
        working_duration="10 hours",
        work_location="Dewan Seri Kembangan",
        responsibilities="Wear black shirt",
        payment_amount=Decimal("120"),
        payment_unit=PaymentUnit.day,
        currency="MYR",
        payment_method=PaymentMethod.bank_transfer,
        payment_deadline=date(2026, 12, 20),
        additional_terms="bayar lepas event",
        benefits="Lunch provided",
    )
    assert (
        compute_missing_fields(
            fields,
            required=[
                "job_title",
                "job_description",
                "hiring_party",
                "worker_name",
                "work_date",
                "start_time",
                "end_time",
                "work_location",
                "responsibilities",
                "payment_amount",
                "payment_unit",
                "currency",
                "payment_method",
                "payment_deadline",
                "additional_terms",
                "benefits",
            ],
        )
        == []
    )
