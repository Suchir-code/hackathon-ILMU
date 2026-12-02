"""Clarification template tests: right fields, both languages, no invented
values, and the endpoint's ownership check."""

import uuid
from datetime import date
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app
from app.schemas.job import JobFields, PaymentMethod, PaymentUnit
from app.services.clarification import build_clarification

client = TestClient(app)

USER_ID = str(uuid.uuid4())


@pytest.fixture
def authed():
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


def _fields(**overrides) -> JobFields:
    base = dict(
        job_title="Event crew",
        job_description="Setup and cleanup",
        hiring_party="Faiz Events",
        work_date=date(2026, 12, 13),
        payment_amount=Decimal("120"),
        payment_unit=PaymentUnit.day,
        payment_method=PaymentMethod.bank_transfer,
    )
    base.update(overrides)
    return JobFields(**base)


def test_bm_lists_missing_fields():
    fields = _fields()  # payment_deadline missing
    message = build_clarification(fields, "ms")
    assert "Tarikh akhir bayaran" in message
    assert "- Tarikh akhir bayaran:" in message


def test_en_lists_missing_fields():
    message = build_clarification(_fields(), "en")
    assert "- Payment deadline:" in message


def test_multiple_missing_fields_all_listed():
    # job_title, work_date, payment_amount all null
    fields = JobFields(
        job_description="x", hiring_party="y", payment_unit="day", payment_method="cash"
    )
    message_en = build_clarification(fields, "en")
    for label in ("- Job title:", "- Work date:", "- Payment amount (RM):"):
        assert label in message_en


def test_complete_job_yields_no_question_list():
    fields = _fields(payment_deadline=date(2026, 12, 20))
    message = build_clarification(fields, "en")
    assert "- Payment deadline:" not in message
    # Still a polite message, just no open items.
    assert "thank you" in message.lower()


def test_no_invented_values():
    """The template may only contain field labels and fixed phrases — never
    a plausible value for any missing field."""
    fields = _fields()  # payment_deadline missing
    message = build_clarification(fields, "ms")
    # No dates, amounts, or times appear beyond the fixed labels.
    for invented in ("2026", "RM", "120", "12-20", "tarikh ini"):
        assert invented not in message, invented


def test_language_phrases_differ():
    ms = build_clarification(_fields(), "ms")
    en = build_clarification(_fields(), "en")
    assert ms != en
    assert "Terima kasih" in ms
    assert "Thank you" in en


def test_label_lookup_falls_back_to_raw_name_for_unlabelled_field():
    # compute_missing_fields rejects unknown field names, but the label map
    # lookup itself is defensive: an unlabelled name prints as itself rather
    # than crashing the template.
    from app.services.clarification import _labels_for

    assert _labels_for(["mystery_field"], "en") == ["mystery_field"]


def test_validates_required_list_matches_labels():
    from app.core.config import get_settings

    # Every configurable required field must have a label in both languages,
    # or the template would print raw field names in production.
    from app.services.clarification import FIELD_LABELS

    for name in get_settings().required_fields:
        assert name in FIELD_LABELS, f"no label for required field {name}"


# --- Endpoint ----------------------------------------------------------------


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def test_clarification_endpoint_happy_path(authed):
    fields = _fields()
    submission = {
        "id": str(uuid.uuid4()),
        "user_id": USER_ID,
        "source_type": "text",
        "normalised_text": "text",
        "extracted_fields": fields.model_dump(mode="json"),
        "processing_status": "extracted",
        "created_at": "2026-12-03T10:00:00+00:00",
    }
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = submission
        r = client.post(
            f"/api/v1/jobs/{submission['id']}/clarification",
            headers=_auth_header(),
            json={"language": "en"},
        )

    assert r.status_code == 200
    body = r.json()
    assert body["language"] == "en"
    assert "- Payment deadline:" in body["message"]
    assert body["missing_fields"] == ["payment_deadline"]
    assert str(mock_jobs.get_submission_for_user.call_args.args[1]) == USER_ID


def test_clarification_defaults_to_ms(authed):
    submission = {
        "id": str(uuid.uuid4()),
        "user_id": USER_ID,
        "extracted_fields": _fields().model_dump(mode="json"),
    }
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = submission
        r = client.post(
            f"/api/v1/jobs/{submission['id']}/clarification",
            headers=_auth_header(),
            json={},
        )
    assert r.status_code == 200
    assert r.json()["language"] == "ms"


def test_clarification_invalid_language_422(authed):
    r = client.post(
        f"/api/v1/jobs/{uuid.uuid4()}/clarification",
        headers=_auth_header(),
        json={"language": "fr"},
    )
    assert r.status_code == 422


def test_clarification_another_users_job_404(authed):
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = None
        r = client.post(
            f"/api/v1/jobs/{uuid.uuid4()}/clarification",
            headers=_auth_header(),
            json={"language": "ms"},
        )
    assert r.status_code == 404
    assert r.json() == {"detail": "Job not found."}


def test_clarification_no_auth_401():
    r = client.post(f"/api/v1/jobs/{uuid.uuid4()}/clarification", json={"language": "ms"})
    assert r.status_code == 401
