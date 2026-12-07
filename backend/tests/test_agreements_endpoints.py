"""Agreement endpoints with the repository layer and auth mocked — no Supabase."""

import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app

client = TestClient(app)

USER_ID = str(uuid.uuid4())
NOW = "2026-12-02T14:30:00+00:00"


@pytest.fixture
def authed():
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def client_no_raise():
    return TestClient(app, raise_server_exceptions=False)


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def _job_id():
    return str(uuid.uuid4())


def _agreement_id():
    return str(uuid.uuid4())


def _version_row(
    agreement_id, version_number=1, is_locked=False, job_title="Event crew for a wedding"
):
    return {
        "id": str(uuid.uuid4()),
        "agreement_id": agreement_id,
        "version_number": version_number,
        "job_title": job_title,
        "job_description": "Setup, usher, and cleanup",
        "hiring_party": "Encik Faiz (Faiz Events)",
        "worker_name": "Aina",
        "work_date": "2026-12-13",
        "start_time": "08:00",
        "end_time": "18:00",
        "working_duration": "10 hours",
        "work_location": "Dewan Seri Kembangan",
        "responsibilities": "Wear black shirt",
        "payment_amount": "120.00",
        "payment_unit": "day",
        "currency": "MYR",
        "payment_method": "bank_transfer",
        "payment_deadline": None,
        "additional_terms": "bayar lepas event",
        "benefits": None,
        "source_quotes": {},
        "uncertain_fields": [],
        "is_locked": is_locked,
        "created_at": NOW,
    }


def _agreement_row(agreement_id, status="draft", version=None):
    row = {
        "id": agreement_id,
        "user_id": USER_ID,
        "submission_id": _job_id(),
        "status": status,
        "current_version_id": version["id"] if version else None,
        "latest_confirmed_version_id": None,
        "created_at": NOW,
        "updated_at": NOW,
    }
    if version is not None:
        row["current_version"] = version
    return row


def _fields_payload():
    return {
        "job_title": "Event crew for a wedding",
        "job_description": "Setup, usher, and cleanup",
        "hiring_party": "Encik Faiz (Faiz Events)",
        "worker_name": "Aina",
        "work_date": "2026-12-13",
        "payment_amount": "120.00",
        "payment_unit": "day",
        "currency": "MYR",
        "payment_method": "bank_transfer",
    }


# --- POST /agreements --------------------------------------------------------


def test_create_agreement_happy_path(authed):
    job_id, agreement_id = _job_id(), _agreement_id()
    version = _version_row(agreement_id)
    with (
        patch("app.api.agreements.jobs_repo") as mock_jobs,
        patch("app.api.agreements.agreements_repo") as mock_agreements,
    ):
        mock_jobs.get_submission_for_user.return_value = {"id": job_id, "user_id": USER_ID}
        mock_agreements.create_agreement.return_value = _agreement_row(agreement_id)
        mock_agreements.create_version.return_value = version
        mock_agreements.update_agreement.return_value = _agreement_row(
            agreement_id, version=version
        )
        r = client.post(
            "/api/v1/agreements",
            json={"job_id": job_id, "fields": _fields_payload()},
            headers=_auth_header(),
        )

    assert r.status_code == 200
    body = r.json()
    assert body["agreement_id"] == agreement_id
    assert body["version"] == 1
    assert body["status"] == "draft"
    assert body["fields"]["job_title"] == "Event crew for a wedding"
    assert body["missing_fields"] == ["payment_deadline"]
    # The submission ownership was verified.
    assert str(mock_jobs.get_submission_for_user.call_args.args[1]) == USER_ID
    # v1 was created and set as the current version.
    assert mock_agreements.create_version.call_args.kwargs["version_number"] == 1
    assert mock_agreements.update_agreement.call_args.kwargs["updates"] == {
        "current_version_id": version["id"]
    }


def test_create_agreement_unknown_job_404(authed):
    with (
        patch("app.api.agreements.jobs_repo") as mock_jobs,
        patch("app.api.agreements.agreements_repo") as mock_agreements,
    ):
        mock_jobs.get_submission_for_user.return_value = None
        r = client.post(
            "/api/v1/agreements",
            json={"job_id": _job_id(), "fields": _fields_payload()},
            headers=_auth_header(),
        )
    assert r.status_code == 404
    assert r.json() == {"detail": "Job not found."}
    mock_agreements.create_agreement.assert_not_called()


def test_create_agreement_another_users_job_404(authed):
    with patch("app.api.agreements.jobs_repo") as mock_jobs:
        # Repository returns None when the job exists but belongs to someone else.
        mock_jobs.get_submission_for_user.return_value = None
        r = client.post(
            "/api/v1/agreements",
            json={"job_id": _job_id(), "fields": _fields_payload()},
            headers=_auth_header(),
        )
    assert r.status_code == 404
    assert r.json() == {"detail": "Job not found."}


def test_create_agreement_no_auth_401():
    app.dependency_overrides.pop(get_current_user, None)
    r = client.post("/api/v1/agreements", json={"job_id": _job_id(), "fields": _fields_payload()})
    assert r.status_code == 401


def test_create_agreement_version_failure_deletes_orphan(authed, client_no_raise):
    job_id, agreement_id = _job_id(), _agreement_id()
    with (
        patch("app.api.agreements.jobs_repo") as mock_jobs,
        patch("app.api.agreements.agreements_repo") as mock_agreements,
    ):
        mock_jobs.get_submission_for_user.return_value = {"id": job_id, "user_id": USER_ID}
        mock_agreements.create_agreement.return_value = _agreement_row(agreement_id)
        mock_agreements.create_version.side_effect = Exception("insert failed")
        r = client_no_raise.post(
            "/api/v1/agreements",
            json={"job_id": job_id, "fields": _fields_payload()},
            headers=_auth_header(),
        )

    assert r.status_code == 500
    assert r.json() == {"detail": "Could not create the agreement version."}
    # The orphan agreement row was rolled back.
    mock_agreements.delete_agreement.assert_called_once()
    args = mock_agreements.delete_agreement.call_args.args
    assert str(args[0]) == agreement_id
    assert str(args[1]) == USER_ID


# --- GET /agreements ---------------------------------------------------------


def test_list_agreements(authed):
    rows = [
        {
            "id": _agreement_id(),
            "job_title": "Event crew for a wedding",
            "hiring_party": "Encik Faiz (Faiz Events)",
            "status": "draft",
            "updated_at": NOW,
        },
        {
            "id": _agreement_id(),
            "job_title": "Photographer needed",
            "hiring_party": "Sara Weddings",
            "status": "awaiting_confirmation",
            "updated_at": NOW,
        },
    ]
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.list_agreements_with_titles.return_value = rows
        r = client.get("/api/v1/agreements", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    assert len(body) == 2
    assert body[0]["job_title"] == "Event crew for a wedding"
    assert body[0]["status"] == "draft"
    assert set(body[0].keys()) == {"id", "job_title", "hiring_party", "status", "updated_at"}
    assert str(mock_agreements.list_agreements_with_titles.call_args.args[0]) == USER_ID


def test_list_agreements_empty(authed):
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.list_agreements_with_titles.return_value = []
        r = client.get("/api/v1/agreements", headers=_auth_header())
    assert r.status_code == 200
    assert r.json() == []


def test_list_agreements_no_auth_401():
    r = client.get("/api/v1/agreements")
    assert r.status_code == 401


# --- GET /agreements/{id} ----------------------------------------------------


def test_get_agreement_happy_path(authed):
    agreement_id = _agreement_id()
    version = _version_row(agreement_id)
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_with_version.return_value = _agreement_row(
            agreement_id, version=version
        )
        r = client.get(f"/api/v1/agreements/{agreement_id}", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    assert body["agreement_id"] == agreement_id
    assert body["version"] == 1
    assert body["fields"]["hiring_party"] == "Encik Faiz (Faiz Events)"
    assert str(mock_agreements.get_agreement_with_version.call_args.args[1]) == USER_ID


def test_get_agreement_missing_404(authed):
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_with_version.return_value = None
        r = client.get(f"/api/v1/agreements/{_agreement_id()}", headers=_auth_header())
    assert r.status_code == 404
    assert r.json() == {"detail": "Agreement not found."}


def test_get_agreement_another_users_404(authed):
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_with_version.return_value = None
        r = client.get(f"/api/v1/agreements/{_agreement_id()}", headers=_auth_header())
    assert r.status_code == 404
    assert r.json() == {"detail": "Agreement not found."}


# --- PATCH /agreements/{id}/draft --------------------------------------------


def test_update_draft_happy_path(authed):
    agreement_id = _agreement_id()
    version = _version_row(agreement_id)
    updated = _version_row(agreement_id, job_title="Senior event crew")
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_with_version.side_effect = [
            _agreement_row(agreement_id, version=version),
            _agreement_row(agreement_id, version=updated),
        ]
        mock_agreements.update_version_fields.return_value = updated
        r = client.patch(
            f"/api/v1/agreements/{agreement_id}/draft",
            json={"fields": {**_fields_payload(), "job_title": "Senior event crew"}},
            headers=_auth_header(),
        )

    assert r.status_code == 200
    assert r.json()["fields"]["job_title"] == "Senior event crew"
    # New signature: (version_id, agreement_id, fields=...) — no user_id.
    call = mock_agreements.update_version_fields.call_args
    assert str(call.args[0]) == version["id"]
    assert str(call.args[1]) == agreement_id
    assert call.kwargs["fields"]["job_title"] == "Senior event crew"


def test_update_draft_rejected_when_not_draft(authed):
    agreement_id = _agreement_id()
    version = _version_row(agreement_id)
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_with_version.return_value = _agreement_row(
            agreement_id, status="awaiting_confirmation", version=version
        )
        r = client.patch(
            f"/api/v1/agreements/{agreement_id}/draft",
            json={"fields": _fields_payload()},
            headers=_auth_header(),
        )
    assert r.status_code == 409
    assert r.json() == {"detail": "Agreement is no longer a draft."}
    mock_agreements.update_version_fields.assert_not_called()


def test_update_draft_rejected_when_locked(authed):
    agreement_id = _agreement_id()
    version = _version_row(agreement_id, is_locked=True)
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_with_version.return_value = _agreement_row(
            agreement_id, version=version
        )
        r = client.patch(
            f"/api/v1/agreements/{agreement_id}/draft",
            json={"fields": _fields_payload()},
            headers=_auth_header(),
        )
    assert r.status_code == 409
    assert r.json() == {"detail": "Agreement is no longer a draft."}
    mock_agreements.update_version_fields.assert_not_called()


def test_update_draft_missing_404(authed):
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_with_version.return_value = None
        r = client.patch(
            f"/api/v1/agreements/{_agreement_id()}/draft",
            json={"fields": _fields_payload()},
            headers=_auth_header(),
        )
    assert r.status_code == 404


def test_update_draft_no_auth_401():
    r = client.patch(
        f"/api/v1/agreements/{_agreement_id()}/draft", json={"fields": _fields_payload()}
    )
    assert r.status_code == 401


# --- GET /agreements/{id}/versions -------------------------------------------


def test_list_versions_newest_first(authed):
    agreement_id = _agreement_id()
    v1 = _version_row(agreement_id, version_number=1)
    v2 = _version_row(agreement_id, version_number=2)
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        # Repository returns them oldest first (by version_number asc).
        mock_agreements.list_versions_for_agreement.return_value = [v1, v2]
        r = client.get(f"/api/v1/agreements/{agreement_id}/versions", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    assert [v["version_number"] for v in body] == [2, 1]
    assert set(body[0].keys()) == {"id", "version_number", "is_locked", "created_at"}


def test_list_versions_missing_agreement_404(authed):
    with patch("app.api.agreements.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = None
        r = client.get(f"/api/v1/agreements/{_agreement_id()}/versions", headers=_auth_header())
    assert r.status_code == 404
    assert r.json() == {"detail": "Agreement not found."}
    mock_agreements.list_versions_for_agreement.assert_not_called()


def test_list_versions_no_auth_401():
    r = client.get(f"/api/v1/agreements/{_agreement_id()}/versions")
    assert r.status_code == 401
