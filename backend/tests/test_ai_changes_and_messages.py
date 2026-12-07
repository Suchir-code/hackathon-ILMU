"""AI-powered change analysis and clarification tests — fully offline using
the fake ai_engine (sys.modules) harness. No Supabase, no real AI calls."""

import sys
import uuid
from datetime import date, time
from decimal import Decimal
from types import ModuleType
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app
from app.schemas.job import JobFields

client = TestClient(app)

USER_ID = str(uuid.uuid4())
NOW = "2026-12-07T12:00:00+00:00"


@pytest.fixture
def authed():
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


# --- Fake ai_engine harness ---------------------------------------------------


# ai_engine's real exception hierarchy (mirrored for the fakes).
class FakeAIEngineError(Exception):
    pass


class FakeInvalidInputError(FakeAIEngineError, ValueError):
    pass


class FakeProviderError(FakeAIEngineError):
    pass


class FakeProviderConfigurationError(FakeProviderError):
    pass


class _FakeAiJobFields(JobFields):
    """Mimics ai_engine's JobFields contract: as_backend_payload()."""

    def as_backend_payload(self):
        return self.model_dump(mode="json")


def _install_fake_ai_engine(monkeypatch, *, extract_fn=None, generate_fn=None, factory_raises=None):
    """Install a fake ai_engine with the top-level entry points the adapter
    uses: extract_proposed_changes, generate_clarification,
    generate_negotiation_message, plus providers.get_provider and
    exceptions. Returns dicts recording calls."""
    calls = {"extract": [], "clarification": [], "negotiation": []}

    ai_engine_mod = ModuleType("ai_engine")

    def fake_extract(confirmed, text, today=None, *, require_real=False):
        calls["extract"].append(
            {"confirmed": confirmed, "text": text, "today": today, "require_real": require_real}
        )
        if extract_fn is not None:
            result = extract_fn(confirmed, text, today)
            return result if isinstance(result, str) else _FakeAiJobFields(**result.model_dump())
        return _FakeAiJobFields()

    def fake_generate_clarification(fields, missing_fields, language="ms", *, require_real=False):
        calls["clarification"].append(
            {
                "fields": fields,
                "missing": list(missing_fields),
                "language": language,
                "require_real": require_real,
            }
        )
        if generate_fn is not None:
            return generate_fn(kind="clarification")
        return "AI clarification message"

    def fake_generate_negotiation(
        fields, intention, language="ms", *, require_real=False, proposed_terms=None
    ):
        calls["negotiation"].append(
            {
                "fields": fields,
                "intention": intention,
                "language": language,
                "require_real": require_real,
            }
        )
        if generate_fn is not None:
            return generate_fn(kind="negotiation")
        return "AI negotiation message"

    ai_engine_mod.extract_proposed_changes = fake_extract
    ai_engine_mod.generate_clarification = fake_generate_clarification
    ai_engine_mod.generate_negotiation_message = fake_generate_negotiation

    providers_mod = ModuleType("ai_engine.providers")

    def fake_get_provider(*_args, **_kwargs):
        if factory_raises is not None:
            raise factory_raises()
        return object()

    providers_mod.get_provider = fake_get_provider

    exceptions_mod = ModuleType("ai_engine.exceptions")
    exceptions_mod.InvalidInputError = FakeInvalidInputError
    exceptions_mod.ProviderError = FakeProviderError
    exceptions_mod.ProviderConfigurationError = FakeProviderConfigurationError

    for name, mod in [
        ("ai_engine", ai_engine_mod),
        ("ai_engine.providers", providers_mod),
        ("ai_engine.exceptions", exceptions_mod),
    ]:
        monkeypatch.setitem(sys.modules, name, mod)

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "use_mock_ai", False, raising=False)
    return calls


def _real_mode(monkeypatch):
    """USE_MOCK_AI=false without any ai_engine installed."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "use_mock_ai", False, raising=False)
    monkeypatch.setitem(sys.modules, "ai_engine", None)


# --- Change analysis (adapter level) -------------------------------------------


def _confirmed_fields():
    return JobFields(
        job_title="Event crew",
        payment_amount=Decimal("150.00"),
        payment_unit="day",
        start_time=time(6, 0),
        end_time=time(12, 0),
        work_location="Dewan A",
        payment_deadline=date(2026, 12, 20),
    )


def test_extract_proposed_changes_passes_confirmed_text_and_today(monkeypatch):
    calls = _install_fake_ai_engine(monkeypatch)
    from app.services.ai_adapter import extract_proposed_changes

    result = extract_proposed_changes(_confirmed_fields(), "masked text", today="2026-12-07")
    call = calls["extract"][0]
    assert call["confirmed"].payment_amount == Decimal("150.00")
    assert call["text"] == "masked text"
    assert call["today"] == "2026-12-07"
    assert call["require_real"] is True  # fail closed
    assert isinstance(result, JobFields)


def test_extract_proposed_changes_timeout_503(monkeypatch):
    import threading

    def slow_extract(confirmed, text, today=None):
        threading.Event().wait(5)
        return JobFields()

    _install_fake_ai_engine(monkeypatch, extract_fn=slow_extract)
    from app.services import ai_adapter

    with (
        patch.object(ai_adapter, "PROVIDER_TIMEOUT_SECONDS", 0.2),
        pytest.raises(HTTPException) as exc_info,
    ):
        ai_adapter.extract_proposed_changes(_confirmed_fields(), "text")
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "AI service is unavailable. Please try again."


def test_extract_proposed_changes_invalid_output_502(monkeypatch):
    _install_fake_ai_engine(monkeypatch, extract_fn=lambda c, t, today: "not job fields")
    from app.services.ai_adapter import extract_proposed_changes

    with pytest.raises(HTTPException) as exc_info:
        extract_proposed_changes(_confirmed_fields(), "text")
    assert exc_info.value.status_code == 502
    assert exc_info.value.detail == "AI returned an invalid response."


def test_extract_proposed_changes_not_installed_503(monkeypatch):
    _real_mode(monkeypatch)
    from app.services.ai_adapter import extract_proposed_changes

    with pytest.raises(HTTPException) as exc_info:
        extract_proposed_changes(_confirmed_fields(), "text")
    assert exc_info.value.status_code == 503


def test_extract_proposed_changes_require_real_failure_503(monkeypatch):
    _install_fake_ai_engine(monkeypatch, factory_raises=FakeProviderConfigurationError)
    # The factory raises during provider resolution inside the wrapper.
    from app.services import ai_adapter

    with patch.object(
        ai_adapter, "get_provider", side_effect=FakeProviderConfigurationError("mock configured")
    ):
        with pytest.raises(HTTPException) as exc_info:
            ai_adapter.extract_proposed_changes(_confirmed_fields(), "text")
    assert exc_info.value.status_code == 503


def test_extract_proposed_changes_invalid_input_422(monkeypatch):
    def bad_input(confirmed, text, today=None):
        raise FakeInvalidInputError("text too long")

    _install_fake_ai_engine(monkeypatch, extract_fn=bad_input)
    from app.services.ai_adapter import extract_proposed_changes

    with pytest.raises(HTTPException) as exc_info:
        extract_proposed_changes(_confirmed_fields(), "text")
    assert exc_info.value.status_code == 422


# --- Change analysis (endpoint level, deterministic comparison kept) -----------


def _agreement_row(agreement_id, status="confirmation_recorded", confirmed_version=None):
    return {
        "id": agreement_id,
        "user_id": USER_ID,
        "submission_id": str(uuid.uuid4()),
        "status": status,
        "current_version_id": (confirmed_version or {}).get("id"),
        "latest_confirmed_version_id": (confirmed_version or {}).get("id"),
        "created_at": NOW,
        "updated_at": NOW,
    }


def _version_row(agreement_id, version_number=1, is_locked=True):
    return {
        "id": str(uuid.uuid4()),
        "agreement_id": agreement_id,
        "version_number": version_number,
        "job_title": "Event crew",
        "job_description": "Setup and cleanup",
        "hiring_party": "Faiz Events",
        "worker_name": "Aina",
        "work_date": "2026-12-13",
        "start_time": "06:00",
        "end_time": "12:00",
        "working_duration": "6 hours",
        "work_location": "Dewan A",
        "responsibilities": None,
        "payment_amount": "150.00",
        "payment_unit": "day",
        "currency": "MYR",
        "payment_method": "bank_transfer",
        "payment_deadline": "2026-12-20",
        "additional_terms": None,
        "benefits": None,
        "source_quotes": {},
        "uncertain_fields": [],
        "is_locked": is_locked,
        "created_at": NOW,
    }


def _run_analyse(monkeypatch, agreement_id, version, ai_fields):
    calls = _install_fake_ai_engine(monkeypatch, extract_fn=lambda c, t, today: ai_fields)
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_version=version
        )
        mock_agreements.get_version_by_id.return_value = version
        mock_agreements.create_change.return_value = {
            "id": str(uuid.uuid4()),
            "agreement_id": agreement_id,
            "review_status": "pending",
            "created_at": NOW,
        }
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": "bayaran jadi RM120 sehari"},
        )
    return r, calls, mock_agreements


def test_payment_decrease_detected_from_ai_proposal(authed, monkeypatch):
    """RM150 -> RM120: the AI proposes the new value; OUR comparator
    classifies payment_decrease and computes -RM30.00."""
    agreement_id = str(uuid.uuid4())
    version = _version_row(agreement_id)
    ai_fields = JobFields(payment_amount=Decimal("120.00"))
    r, calls, _ = _run_analyse(monkeypatch, agreement_id, version, ai_fields)

    assert r.status_code == 200
    payment = [c for c in r.json()["changes"] if c["field"] == "payment_amount"]
    assert payment[0]["type"] == "payment_decrease"
    assert payment[0]["old"] == "150.00"
    assert payment[0]["new"] == "120.00"
    assert "-RM30.00" in payment[0]["explanation_en"]
    # The AI received the confirmed baseline and today.
    assert calls["extract"][0]["confirmed"].payment_amount == Decimal("150.00")


def test_hours_increase_detected_from_ai_proposal(authed, monkeypatch):
    """6 -> 9 hours: AI proposes end_time 15:00; our comparator computes
    hours_delta 9.0."""
    agreement_id = str(uuid.uuid4())
    version = _version_row(agreement_id)
    ai_fields = JobFields(start_time=time(6, 0), end_time=time(15, 0))
    r, _, _ = _run_analyse(monkeypatch, agreement_id, version, ai_fields)

    assert r.status_code == 200
    hour_changes = [c for c in r.json()["changes"] if c["field"] in ("start_time", "end_time")]
    assert len(hour_changes) == 1
    assert hour_changes[0]["type"] == "working_hours_change"
    assert hour_changes[0]["hours_delta"] == 9.0


def test_unrelated_message_no_changes(authed, monkeypatch):
    """The AI proposes nothing (empty JobFields) -> no changes, nothing saved."""
    agreement_id = str(uuid.uuid4())
    version = _version_row(agreement_id)
    r, calls, mock_agreements = _run_analyse(monkeypatch, agreement_id, version, JobFields())
    assert r.status_code == 200
    assert r.json()["changes"] == []
    assert r.json()["change_id"] is None
    mock_agreements.create_change.assert_not_called()


def test_repeated_identical_terms_no_changes(authed, monkeypatch):
    """The AI proposes the SAME values the confirmed version has -> the
    deterministic comparator reports no change."""
    agreement_id = str(uuid.uuid4())
    version = _version_row(agreement_id)
    ai_fields = JobFields(payment_amount=Decimal("150.00"), end_time=time(12, 0))
    r, _, mock_agreements = _run_analyse(monkeypatch, agreement_id, version, ai_fields)
    assert r.status_code == 200
    assert r.json()["changes"] == []
    mock_agreements.create_change.assert_not_called()


def test_ai_failure_503_saves_nothing(authed, monkeypatch):
    import threading

    def slow_extract(confirmed, text, today=None):
        threading.Event().wait(5)

    agreement_id = str(uuid.uuid4())
    version = _version_row(agreement_id)
    _install_fake_ai_engine(monkeypatch, extract_fn=slow_extract)
    from app.services import ai_adapter

    with (
        patch.object(ai_adapter, "PROVIDER_TIMEOUT_SECONDS", 0.2),
        patch("app.api.changes.agreements_repo") as mock_agreements,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_version=version
        )
        mock_agreements.get_version_by_id.return_value = version
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": "bayaran jadi RM120"},
        )
    assert r.status_code == 503
    assert r.json() == {"detail": "AI service is unavailable. Please try again."}
    mock_agreements.create_change.assert_not_called()
    mock_agreements.update_agreement.assert_not_called()


def test_ai_invalid_output_502_saves_nothing(authed, monkeypatch):
    agreement_id = str(uuid.uuid4())
    version = _version_row(agreement_id)
    _install_fake_ai_engine(monkeypatch, extract_fn=lambda c, t, today: "garbage")
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_version=version
        )
        mock_agreements.get_version_by_id.return_value = version
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": "bayaran jadi RM120"},
        )
    assert r.status_code == 502
    assert r.json() == {"detail": "AI returned an invalid response."}
    mock_agreements.create_change.assert_not_called()


# --- Clarification / negotiation ------------------------------------------------


def _submission_row(fields):
    return {
        "id": str(uuid.uuid4()),
        "user_id": USER_ID,
        "source_type": "text",
        "normalised_text": "text",
        "extracted_fields": fields.model_dump(mode="json"),
        "processing_status": "extracted",
        "created_at": NOW,
    }


def test_clarification_ai_success(authed, monkeypatch):
    calls = _install_fake_ai_engine(monkeypatch)
    fields = JobFields(job_title="Crew", payment_amount=None)
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = _submission_row(fields)
        r = client.post(
            f"/api/v1/jobs/{uuid.uuid4()}/clarification",
            headers=_auth_header(),
            json={"language": "en"},
        )
    assert r.status_code == 200
    body = r.json()
    assert body["message"] == "AI clarification message"
    assert body["mode"] == "clarification"  # default
    # The AI got the missing fields we computed.
    assert "payment_amount" in calls["clarification"][0]["missing"]
    assert calls["clarification"][0]["language"] == "en"


def test_clarification_ai_failure_falls_back_to_template(authed, monkeypatch):
    def failing_generate(kind):
        raise FakeProviderError("provider down")

    _install_fake_ai_engine(monkeypatch, generate_fn=failing_generate)
    fields = JobFields(job_title="Crew", payment_amount=None)
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = _submission_row(fields)
        r = client.post(
            f"/api/v1/jobs/{uuid.uuid4()}/clarification",
            headers=_auth_header(),
            json={"language": "en"},
        )
    assert r.status_code == 200  # still 200 with the template
    assert "- Payment amount (RM):" in r.json()["message"]


def test_negotiation_ai_success(authed, monkeypatch):
    calls = _install_fake_ai_engine(monkeypatch)
    fields = JobFields(job_title="Crew", payment_amount=Decimal("120.00"), payment_unit="day")
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = _submission_row(fields)
        r = client.post(
            f"/api/v1/jobs/{uuid.uuid4()}/clarification",
            headers=_auth_header(),
            json={"language": "en", "mode": "negotiation"},
        )
    assert r.status_code == 200
    assert r.json()["message"] == "AI negotiation message"
    assert r.json()["mode"] == "negotiation"
    # The intention was built from the job's OWN fields, never invented.
    intention = calls["negotiation"][0]["intention"]
    assert "RM120.00" in intention
    assert "day" in intention


def test_negotiation_ai_failure_503(authed, monkeypatch):
    def failing_generate(kind):
        raise FakeProviderError("provider down")

    _install_fake_ai_engine(monkeypatch, generate_fn=failing_generate)
    fields = JobFields(job_title="Crew", payment_amount=Decimal("120.00"))
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = _submission_row(fields)
        r = client.post(
            f"/api/v1/jobs/{uuid.uuid4()}/clarification",
            headers=_auth_header(),
            json={"language": "en", "mode": "negotiation"},
        )
    assert r.status_code == 503
    assert r.json() == {"detail": "AI service is unavailable. Please try again."}


def test_negotiation_mock_mode_503(authed):
    """Mock mode has no negotiation template: 503 by design."""
    fields = JobFields(job_title="Crew", payment_amount=Decimal("120.00"))
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = _submission_row(fields)
        r = client.post(
            f"/api/v1/jobs/{uuid.uuid4()}/clarification",
            headers=_auth_header(),
            json={"language": "en", "mode": "negotiation"},
        )
    assert r.status_code == 503


def test_clarification_mock_mode_uses_template(authed):
    """Mock mode keeps today's template behavior exactly."""
    fields = JobFields(job_title="Crew", payment_amount=None)
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = _submission_row(fields)
        r = client.post(
            f"/api/v1/jobs/{uuid.uuid4()}/clarification",
            headers=_auth_header(),
            json={"language": "en"},
        )
    assert r.status_code == 200
    assert "- Payment amount (RM):" in r.json()["message"]


def test_clarification_invalid_mode_422(authed):
    r = client.post(
        f"/api/v1/jobs/{uuid.uuid4()}/clarification",
        headers=_auth_header(),
        json={"language": "en", "mode": "spam"},
    )
    assert r.status_code == 422


def test_clarification_cross_user_404(authed):
    with patch("app.api.jobs.jobs_repo") as mock_jobs:
        mock_jobs.get_submission_for_user.return_value = None
        r = client.post(
            f"/api/v1/jobs/{uuid.uuid4()}/clarification",
            headers=_auth_header(),
            json={"language": "en", "mode": "negotiation"},
        )
    assert r.status_code == 404


def test_generated_message_rejects_json_wrapper(monkeypatch):
    _install_fake_ai_engine(monkeypatch, generate_fn=lambda kind: '{"message": "hi"}')
    from app.services.ai_adapter import generate_message

    with pytest.raises(HTTPException) as exc_info:
        generate_message(JobFields(), ["payment_amount"], "en")
    assert exc_info.value.status_code == 502


def test_generated_message_rejects_empty(monkeypatch):
    _install_fake_ai_engine(monkeypatch, generate_fn=lambda kind: "   ")
    from app.services.ai_adapter import generate_message

    with pytest.raises(HTTPException) as exc_info:
        generate_message(JobFields(), ["payment_amount"], "en")
    assert exc_info.value.status_code == 502


def test_no_invented_values_in_negotiation_intention():
    """The intention only references fields the job actually states."""
    from app.services.clarification import _negotiation_intention

    fields = JobFields(payment_amount=Decimal("120.00"), payment_unit="day")
    intention = _negotiation_intention(fields, "en")
    assert "RM120.00" in intention
    # No invented date/location when unset.
    assert "work date" not in intention
    assert "location" not in intention
