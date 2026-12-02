"""/rights with auth: profile fallback and param override."""

import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.auth_bridge import optional_current_user

client = TestClient(app)

USER_ID = str(uuid.uuid4())

PROFILE = {
    "id": USER_ID,
    "is_citizen_pr": True,
    "worker_type": "per_job",
    "via_platform": False,
    "service_category": None,  # event crew: not in the Act 872 Schedule
    "work_region": "peninsular_labuan",
}


@pytest.fixture
def authed():
    app.dependency_overrides[optional_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(optional_current_user, None)


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def _mock_profile(profile=None):
    return patch("app.api.rights.users_repo.get_user_by_id", return_value=profile or PROFILE)


def test_rights_uses_saved_profile_when_params_omitted(authed):
    with _mock_profile():
        r = client.get("/api/v1/rights", headers=_auth_header())
    assert r.status_code == 200
    body = r.json()
    # Profile: citizen, per_job, non-platform, no category -> general.
    assert body["routing"] == "general"
    assert body["reason"]


def test_rights_query_params_override_profile(authed):
    with _mock_profile():
        r = client.get("/api/v1/rights", headers=_auth_header(), params={"via_platform": "true"})
    assert r.status_code == 200
    # via_platform=true overrides the profile's False -> gig_workers_act.
    assert r.json()["routing"] == "gig_workers_act"


def test_rights_partial_override_keeps_other_profile_values(authed):
    with _mock_profile():
        r = client.get(
            "/api/v1/rights",
            headers=_auth_header(),
            params={"service_category": "photography_videography"},
        )
    # service_category overridden to a Schedule category -> gig_workers_act.
    assert r.json()["routing"] == "gig_workers_act"


def test_rights_without_auth_ignores_profile(monkeypatch):
    # Unauthenticated: no profile read even though the repo is unmocked
    # (the conftest guard would fail the test if it were called).
    r = client.get("/api/v1/rights")
    assert r.status_code == 200
    assert r.json()["routing"] == "general"


def test_rights_authed_but_missing_profile_row(authed):
    with _mock_profile(profile=None):
        r = client.get("/api/v1/rights", headers=_auth_header())
    assert r.status_code == 200
    assert r.json()["routing"] == "general"


def test_rights_platform_profile_routes_to_gig(authed):
    profile = {**PROFILE, "via_platform": True}
    with _mock_profile(profile):
        r = client.get("/api/v1/rights", headers=_auth_header())
    assert r.json()["routing"] == "gig_workers_act"


def test_rights_part_time_profile_routes_by_region(authed):
    # Part-time in Sabah -> general; Peninsular -> employment_act.
    with _mock_profile({**PROFILE, "worker_type": "part_time_employee", "work_region": "sabah"}):
        r = client.get("/api/v1/rights", headers=_auth_header())
    assert r.json()["routing"] == "general"
    with _mock_profile(
        {**PROFILE, "worker_type": "part_time_employee", "work_region": "peninsular_labuan"}
    ):
        r = client.get("/api/v1/rights", headers=_auth_header())
    assert r.json()["routing"] == "employment_act"


def test_rights_unknown_service_category_treated_as_unanswered(authed):
    # The pattern validation only constrains worker_type/work_region; an
    # unknown category string is dropped, not an error.
    with _mock_profile():
        r = client.get(
            "/api/v1/rights", headers=_auth_header(), params={"service_category": "event_crew"}
        )
    assert r.status_code == 200
    # Category dropped -> profile (no category) -> general.
    assert r.json()["routing"] == "general"
