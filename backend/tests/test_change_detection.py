"""Change detection unit tests: classification, filled-only comparison,
deterministic normalisation, and bilingual explanations."""

from datetime import date, time
from decimal import Decimal

from app.schemas.job import JobFields, PaymentMethod, PaymentUnit
from app.services.change_detection import detect_changes, hours_for_display


def _confirmed() -> JobFields:
    return JobFields(
        job_title="Event crew",
        job_description="Setup and cleanup",
        hiring_party="Faiz Events",
        work_date=date(2026, 12, 13),
        start_time=time(6, 0),
        end_time=time(12, 0),  # 6 hours
        payment_amount=Decimal("150.00"),
        payment_unit=PaymentUnit.day,
        payment_method=PaymentMethod.bank_transfer,
        payment_deadline=date(2026, 12, 20),
        work_location="Dewan A",
    )


def _types(changes):
    return [c["type"] for c in changes]


def test_payment_decrease_with_difference():
    changes = detect_changes(_confirmed(), JobFields(payment_amount=Decimal("120")))
    payment = [c for c in changes if c["field"] == "payment_amount"]
    assert len(payment) == 1
    change = payment[0]
    assert change["type"] == "payment_decrease"
    assert change["old"] == "150.00"
    assert change["new"] == "120.00"
    assert "-RM30.00" in change["explanation_bm"]
    assert "RM150.00" in change["explanation_bm"] and "RM120.00" in change["explanation_bm"]
    assert "Payment decreased from RM150.00 to RM120.00 (-RM30.00)" == change["explanation_en"]


def test_payment_increase():
    changes = detect_changes(_confirmed(), JobFields(payment_amount=Decimal("200")))
    change = [c for c in changes if c["field"] == "payment_amount"][0]
    assert change["type"] == "payment_increase"
    assert "+RM50.00" in change["explanation_en"]


def test_working_hours_increase_detected_with_total():
    # 6 -> 9 hours: end_time moves from 12:00 to 15:00.
    changes = detect_changes(_confirmed(), JobFields(start_time=time(6, 0), end_time=time(15, 0)))
    hour_changes = [c for c in changes if c["field"] in ("start_time", "end_time")]
    assert len(hour_changes) == 1  # only end_time differs
    change = hour_changes[0]
    assert change["type"] == "working_hours_change"
    assert change["hours_delta"] == 9.0
    assert "9.00" in change["explanation_bm"]
    assert "9.00 hours" in change["explanation_en"]


def test_working_hours_shorter_detected():
    changes = detect_changes(_confirmed(), JobFields(end_time=time(9, 0)))  # 6 -> 3 hours
    change = [c for c in changes if c["field"] == "end_time"][0]
    assert change["type"] == "working_hours_change"
    assert change["hours_delta"] == 3.0


def test_unrelated_message_no_change():
    # A message about something entirely different: only fields the new
    # extraction filled participate, and none of them differ.
    changes = detect_changes(_confirmed(), JobFields(job_title="Event crew"))
    assert changes == []


def test_repeated_identical_terms_no_change():
    confirmed = _confirmed()
    repeated = JobFields(
        payment_amount=Decimal("150"),
        start_time=time(6, 0),
        end_time=time(12, 0),
        work_location="dewan a",  # case + trim differences only
        payment_deadline=date(2026, 12, 20),
    )
    assert detect_changes(confirmed, repeated) == []


def test_omitted_fields_never_count_as_change():
    # Everything null in the new extraction: nothing to compare, no changes.
    assert detect_changes(_confirmed(), JobFields()) == []


def test_new_information_reported_with_null_old():
    changes = detect_changes(_confirmed(), JobFields(benefits="Lunch provided"))
    change = [c for c in changes if c["field"] == "benefits"][0]
    assert change["type"] == "other_change"
    assert change["old"] is None
    assert change["new"] == "Lunch provided"


def test_location_change():
    changes = detect_changes(_confirmed(), JobFields(work_location="Dewan B"))
    change = [c for c in changes if c["field"] == "work_location"][0]
    assert change["type"] == "location_change"
    assert change["old"] == "Dewan A"
    assert change["new"] == "Dewan B"


def test_payment_deadline_change():
    changes = detect_changes(_confirmed(), JobFields(payment_deadline=date(2026, 12, 25)))
    change = [c for c in changes if c["field"] == "payment_deadline"][0]
    assert change["type"] == "payment_deadline_change"
    assert change["old"] == "2026-12-20"
    assert change["new"] == "2026-12-25"


def test_responsibilities_change():
    changes = detect_changes(_confirmed(), JobFields(responsibilities="Also handle sound"))
    change = [c for c in changes if c["field"] == "responsibilities"][0]
    assert change["type"] == "responsibilities_added"


def test_string_comparison_case_insensitive():
    # Same string, different case/whitespace -> not a change.
    assert detect_changes(_confirmed(), JobFields(job_title="  EVENT CREW ")) == []


def test_explanations_never_invent_values():
    changes = detect_changes(_confirmed(), JobFields(payment_amount=Decimal("120")))
    text = " ".join(c["explanation_bm"] + c["explanation_en"] for c in changes)
    # Only the actual values and the difference may appear.
    for invented in ("RM121", "RM119", "2027", "bonus"):
        assert invented not in text


def test_multiple_changes_detected_together():
    changes = detect_changes(
        _confirmed(),
        JobFields(
            payment_amount=Decimal("120"),
            end_time=time(15, 0),
            work_location="Dewan B",
        ),
    )
    assert set(_types(changes)) == {"payment_decrease", "working_hours_change", "location_change"}


def test_hours_for_display():
    assert hours_for_display(JobFields(start_time=time(8, 0), end_time=time(18, 30))) == 10.5
    assert hours_for_display(JobFields(start_time=time(8, 0))) is None
    assert hours_for_display(JobFields()) is None
