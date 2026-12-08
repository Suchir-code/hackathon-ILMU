"""Job analysis endpoints with the repository layer and auth mocked — no Supabase."""

import uuid
from datetime import date, time
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app
from app.schemas.job import JobFields, PaymentMethod, PaymentUnit

client = TestClient(app)

USER_ID = str(uuid.uuid4())

NORMAL_TEXT = (
    "Hi Aina, Sabtu 13 Dis ada wedding kat Dewan Seri Kembangan. Crew 8am-6pm, "
    "RM120 sehari, bayar lepas event via bank transfer. Pakai baju hitam."
)
SCAM_TEXT = "Kerja mudah! Hantar deposit RM50 dan OTP anda untuk mula. Detail: bit.ly/abc123"

MOCK_FIELDS = JobFields(
    job_title="Event crew for a wedding",
    job_description="Setup, usher, and cleanup",
    hiring_party="Encik Faiz (Faiz Events)",
    worker_name="Aina",
    work_date=date(2026, 12, 13),
    start_time=time(8, 0),
    end_time=time(18, 0),
    work_location="Dewan Seri Kembangan",
    payment_amount=Decimal("120"),
    payment_unit=PaymentUnit.day,
    payment_method=PaymentMethod.bank_transfer,
)


@pytest.fixture
def authed():
    """Override the auth dependency so no real Supabase call is made."""
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def client_no_raise():
    """TestClient that lets the 500 handler run instead of re-raising."""
    return TestClient(app, raise_server_exceptions=False)


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def _mock_repo_submission(submission_id=None):
    return {
        "id": submission_id or str(uuid.uuid4()),
        "user_id": USER_ID,
        "source_type": "text",
        "normalised_text": NORMAL_TEXT,
        "extracted_fields": MOCK_FIELDS.model_dump(mode="json"),
        "processing_status": "extracted",
        "created_at": "2026-12-02T14:30:00+00:00",
    }


def test_analyse_happy_path(authed):
    with (
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo") as mock_risk,
    ):
        mock_jobs.create_submission.return_value = _mock_repo_submission()
        mock_risk.create_assessment.return_value = {"id": str(uuid.uuid4())}
        r = client.post(
            "/api/v1/jobs/analyse",
            json={"text": NORMAL_TEXT, "source_type": "text"},
            headers=_auth_header(),
        )

    assert r.status_code == 200
    body = r.json()
    assert body["job_id"]
    assert body["fields"]["job_title"] == "Event crew for a wedding"
    assert body["missing_fields"] == ["payment_deadline"]
    assert body["risk_assessment"]["assessment_status"] == "no_warning_signs_identified"
    assert body["risk_assessment"]["indicators"] == []
    # Only the user's own submission row is created, with masked text.
    saved = mock_jobs.create_submission.call_args.kwargs
    assert str(saved["user_id"]) == USER_ID
    assert saved["source_type"] == "text"


def test_analyse_masks_text_before_save_and_extraction(authed):
    text_with_ic = f"IC saya 990101-14-5678, bank 1234 5678 9012. {NORMAL_TEXT}"
    with (
        patch("app.services.job_pipeline.extract_job_information") as mock_extract,
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo"),
    ):
        mock_extract.return_value = MOCK_FIELDS
        mock_jobs.create_submission.return_value = _mock_repo_submission()
        r = client.post("/api/v1/jobs/analyse", json={"text": text_with_ic}, headers=_auth_header())

    assert r.status_code == 200
    # The extractor only ever sees masked text.
    (extracted_arg,) = mock_extract.call_args.args
    assert "990101" not in extracted_arg
    assert "[IC]" in extracted_arg
    assert "[BANK]" in extracted_arg
    # Only masked text is stored.
    saved = mock_jobs.create_submission.call_args.kwargs
    assert "[IC]" in saved["normalised_text"]
    assert "990101" not in saved["normalised_text"]


def test_analyse_empty_text_422(authed):
    r = client.post("/api/v1/jobs/analyse", json={"text": ""}, headers=_auth_header())
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_analyse_whitespace_only_text_422(authed):
    r = client.post("/api/v1/jobs/analyse", json={"text": "   "}, headers=_auth_header())
    assert r.status_code == 422


def test_analyse_too_long_text_422(authed):
    r = client.post("/api/v1/jobs/analyse", json={"text": "x" * 10_001}, headers=_auth_header())
    assert r.status_code == 422


def test_analyse_no_auth_401():
    app.dependency_overrides.pop(get_current_user, None)
    with patch("app.services.job_pipeline.jobs_repo") as mock_jobs:
        r = client.post("/api/v1/jobs/analyse", json={"text": NORMAL_TEXT})
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated."}
    mock_jobs.create_submission.assert_not_called()


def test_analyse_scam_text_flags_indicators(authed):
    with (
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo") as mock_risk,
    ):
        mock_jobs.create_submission.return_value = _mock_repo_submission()
        r = client.post("/api/v1/jobs/analyse", json={"text": SCAM_TEXT}, headers=_auth_header())

    assert r.status_code == 200
    indicators = r.json()["risk_assessment"]["indicators"]
    types = {i["type"] for i in indicators}
    assert "upfront_payment_request" in types
    assert "otp_or_bank_login_request" in types
    assert "suspicious_link" in types
    assert r.json()["risk_assessment"]["assessment_status"] == "warning_signs_detected"
    # The scam assessment was persisted.
    assert (
        mock_risk.create_assessment.call_args.kwargs["assessment_status"]
        == "warning_signs_detected"
    )


def test_analyse_ai_failure_saves_nothing(authed, client_no_raise):
    with (
        patch("app.services.job_pipeline.extract_job_information") as mock_extract,
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo") as mock_risk,
    ):
        mock_extract.side_effect = NotImplementedError("AI down")
        r = client_no_raise.post(
            "/api/v1/jobs/analyse", json={"text": NORMAL_TEXT}, headers=_auth_header()
        )

    assert r.status_code == 500
    assert r.json() == {"detail": "Internal server error."}
    mock_jobs.create_submission.assert_not_called()
    mock_risk.create_assessment.assert_not_called()


def test_get_job_happy_path(authed):
    submission_id = str(uuid.uuid4())
    with patch("app.api.jobs.jobs_repo") as mock_jobs, patch("app.api.jobs.risk_repo") as mock_risk:
        mock_jobs.get_submission_for_user.return_value = _mock_repo_submission(submission_id)
        mock_risk.get_assessment_for_submission.return_value = {
            "assessment_status": "no_warning_signs_identified",
            "risk_indicators": [],
        }
        r = client.get(f"/api/v1/jobs/{submission_id}", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    assert body["job_id"] == submission_id
    assert body["fields"]["job_title"] == "Event crew for a wedding"
    assert body["risk_assessment"]["assessment_status"] == "no_warning_signs_identified"
    # The user filter was applied in the repository call.
    assert str(mock_jobs.get_submission_for_user.call_args.args[1]) == USER_ID


def test_get_job_missing_404(authed):
    # GET /jobs/{id} uses the endpoint's own repo import, not the pipeline's.
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = None
        r = client.get(f"/api/v1/jobs/{uuid.uuid4()}", headers=_auth_header())
    assert r.status_code == 404
    assert r.json() == {"detail": "Job not found."}


def test_get_job_another_users_job_404(authed):
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        # Repository returns None when the row exists but belongs to someone else.
        mock_jobs.get_submission_for_user.return_value = None
        r = client.get(f"/api/v1/jobs/{uuid.uuid4()}", headers=_auth_header())
    assert r.status_code == 404
    assert r.json() == {"detail": "Job not found."}


def test_get_job_no_auth_401():
    app.dependency_overrides.pop(get_current_user, None)
    with patch("app.services.job_pipeline.jobs_repo"):
        r = client.get(f"/api/v1/jobs/{uuid.uuid4()}")
    assert r.status_code == 401


def test_analyse_passes_today_to_extractor(authed):
    """The endpoint passes Asia/Kuala_Lumpur today into the extractor."""
    from app.schemas.job import JobFields

    with (
        patch("app.services.job_pipeline.extract_job_information") as mock_extract,
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo"),
    ):
        mock_extract.return_value = JobFields(job_title="Crew")
        mock_jobs.create_submission.return_value = _mock_repo_submission()
        r = client.post("/api/v1/jobs/analyse", json={"text": "some job"}, headers=_auth_header())

    assert r.status_code == 200
    assert mock_extract.call_args.kwargs.get("today") is not None
    assert len(mock_extract.call_args.kwargs["today"]) == 10  # YYYY-MM-DD


def test_analyse_ai_503_saves_nothing(authed):
    """ProviderError from the adapter -> 503, and no repository call."""
    from fastapi import HTTPException

    with (
        patch("app.services.job_pipeline.extract_job_information") as mock_extract,
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo") as mock_risk,
    ):
        mock_extract.side_effect = HTTPException(
            status_code=503, detail="AI service is unavailable. Please try again."
        )
        r = client.post(
            "/api/v1/jobs/analyse",
            json={"text": "Ada kerja untuk awak minggu depan"},  # nothing code can read
            headers=_auth_header(),
        )

    assert r.status_code == 503
    assert r.json() == {"detail": "AI service is unavailable. Please try again."}
    mock_jobs.create_submission.assert_not_called()
    mock_risk.create_assessment.assert_not_called()


def test_analyse_short_non_job_text_says_too_short(authed):
    """'Nanti I bayar' is not a job offer: say so (422), don't blame the AI."""
    from fastapi import HTTPException

    from app.services.job_pipeline import TOO_SHORT_DETAIL

    for text, ai_status in (("Nanti I bayar", 503), ("ok boss", 502), ("hello", 503)):
        with (
            patch("app.services.job_pipeline.extract_job_information") as mock_extract,
            patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
            patch("app.services.job_pipeline.risk_repo"),
        ):
            mock_extract.side_effect = HTTPException(status_code=ai_status, detail="x")
            mock_jobs.find_same_text_extraction.return_value = None
            r = client.post("/api/v1/jobs/analyse", json={"text": text}, headers=_auth_header())
        assert r.status_code == 422, text
        assert r.json() == {"detail": TOO_SHORT_DETAIL}
        mock_jobs.create_submission.assert_not_called()


def test_analyse_short_text_with_pay_is_still_read(authed):
    """A short text our code can read is kept, not rejected as too short."""
    from fastapi import HTTPException

    with (
        patch("app.services.job_pipeline.extract_job_information") as mock_extract,
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo"),
    ):
        mock_extract.side_effect = HTTPException(status_code=503, detail="x")
        mock_jobs.find_same_text_extraction.return_value = None
        mock_jobs.create_submission.return_value = {"id": str(uuid.uuid4())}
        r = client.post("/api/v1/jobs/analyse", json={"text": "Jaga booth RM80"},
                        headers=_auth_header())  # fmt: skip
    assert r.status_code == 200
    assert r.json()["fields"]["payment_amount"] == "80.00"


def test_analyse_ai_503_still_shows_scam_warnings(authed):
    """Our own warning checks do not need the AI, so they still reach the user."""
    from fastapi import HTTPException

    with (
        patch("app.services.job_pipeline.extract_job_information") as mock_extract,
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo"),
    ):
        mock_extract.side_effect = HTTPException(status_code=503, detail="AI down")
        mock_jobs.create_submission.return_value = _mock_repo_submission()
        r = client.post(
            "/api/v1/jobs/analyse",
            json={"text": "Bayar deposit RM50 dulu dan hantar gambar IC"},
            headers=_auth_header(),
        )

    assert r.status_code == 200
    body = r.json()
    assert body["fields"]["payment_amount"] is None
    assert body["risk_assessment"]["indicators"]
    assert mock_jobs.create_submission.call_args.kwargs["processing_status"] == "failed"


def test_analyse_ai_422_is_not_swallowed(authed):
    from fastapi import HTTPException

    with (
        patch("app.services.job_pipeline.extract_job_information") as mock_extract,
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
    ):
        mock_jobs.find_same_text_extraction.return_value = None
        mock_extract.side_effect = HTTPException(status_code=422, detail="Bad input")
        r = client.post(
            "/api/v1/jobs/analyse",
            json={"text": "Bayar deposit RM50 dulu"},
            headers=_auth_header(),
        )

    assert r.status_code == 422


def test_analyse_ai_503_still_returns_clearly_stated_details(authed):
    from fastapi import HTTPException

    with (
        patch("app.services.job_pipeline.extract_job_information") as mock_extract,
        patch("app.services.job_pipeline.jobs_repo") as mock_jobs,
        patch("app.services.job_pipeline.risk_repo"),
    ):
        mock_extract.side_effect = HTTPException(status_code=503, detail="AI down")
        mock_jobs.create_submission.return_value = _mock_repo_submission()
        r = client.post(
            "/api/v1/jobs/analyse",
            json={"text": "Jaga booth 10 pagi sampai 6 petang, upah RM120 sehari, bayar cash"},
            headers=_auth_header(),
        )

    assert r.status_code == 200
    fields = r.json()["fields"]
    assert (fields["payment_amount"], fields["payment_unit"]) == ("120.00", "day")
    assert (fields["start_time"], fields["end_time"]) == ("10:00", "18:00")
    assert fields["payment_method"] == "cash"
    assert fields["job_title"] == "Jaga booth"  # read by our own rules
    assert fields["hiring_party"] is None  # nothing guessed
