"""GET/PATCH /api/v1/me tests with the users repo mocked."""

import uuid
from contextlib import contextmanager
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app

client = TestClient(app)

USER_ID = str(uuid.uuid4())

# When the users_repo module is patched with a MagicMock, its constants become
# mocks too — restore the real list so the endpoints can iterate it.
PROFILE_FIELDS = [
    "display_name",
    "preferred_language",
    "is_citizen_pr",
    "worker_type",
    "via_platform",
    "service_category",
    "work_region",
    "whatsapp_phone",
]


@contextmanager
def _mock_users_repo():
    from unittest.mock import MagicMock

    mock = MagicMock()
    mock.PROFILE_FIELDS = PROFILE_FIELDS
    with patch("app.api.profile.users_repo", mock):
        yield mock


@pytest.fixture
def authed():
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def _profile_row(**overrides):
    row = {
        "id": USER_ID,
        "display_name": "Aina",
        "email": "aina@example.com",
        "preferred_language": "ms",
        "is_citizen_pr": True,
        "worker_type": "per_job",
        "via_platform": False,
        "service_category": None,
        "work_region": "peninsular_labuan",
        "whatsapp_phone": None,
        "created_at": "2026-12-01T10:00:00+00:00",
        "updated_at": "2026-12-03T10:00:00+00:00",
    }
    row.update(overrides)
    return row


def test_get_me(authed):
    with _mock_users_repo() as mock_users:
        mock_users.get_user_by_id.return_value = _profile_row()
        r = client.get("/api/v1/me", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    # Only the profile fields — no email, no ids.
    assert set(body.keys()) == {
        "display_name",
        "preferred_language",
        "is_citizen_pr",
        "worker_type",
        "via_platform",
        "service_category",
        "work_region",
        "whatsapp_phone",
    }
    assert body["display_name"] == "Aina"
    assert body["is_citizen_pr"] is True
    assert mock_users.get_user_by_id.call_args.args[0] == USER_ID


def test_patch_me_updates_fields(authed):
    with _mock_users_repo() as mock_users:
        mock_users.update_user_profile.return_value = _profile_row(
            via_platform=True, work_region="sabah"
        )
        r = client.patch(
            "/api/v1/me",
            headers=_auth_header(),
            json={"via_platform": True, "work_region": "sabah"},
        )

    assert r.status_code == 200
    assert r.json()["via_platform"] is True
    saved = mock_users.update_user_profile.call_args.args[1]
    assert saved == {"via_platform": True, "work_region": "sabah"}


def test_patch_me_ignores_unknown_fields(authed):
    with _mock_users_repo() as mock_users:
        mock_users.update_user_profile.return_value = _profile_row(display_name="New Name")
        r = client.patch(
            "/api/v1/me",
            headers=_auth_header(),
            json={"display_name": "New Name", "is_admin": True, "email": "hacker@x.com"},
        )

    assert r.status_code == 200
    # Only the known field reached the database.
    saved = mock_users.update_user_profile.call_args.args[1]
    assert saved == {"display_name": "New Name"}


@pytest.mark.parametrize(
    "field,value",
    [
        ("preferred_language", "fr"),
        ("worker_type", "full_time"),
        ("service_category", "event_crew"),
        ("work_region", "selangor"),
    ],
)
def test_patch_me_invalid_values_422(authed, field, value):
    r = client.patch("/api/v1/me", headers=_auth_header(), json={field: value})
    assert r.status_code == 422


def test_patch_me_display_name_max_length_422(authed):
    r = client.patch("/api/v1/me", headers=_auth_header(), json={"display_name": "x" * 101})
    assert r.status_code == 422


def test_patch_me_empty_body_422(authed):
    r = client.patch("/api/v1/me", headers=_auth_header(), json={})
    assert r.status_code == 422


def test_get_me_missing_profile_404(authed):
    with _mock_users_repo() as mock_users:
        mock_users.get_user_by_id.return_value = None
        r = client.get("/api/v1/me", headers=_auth_header())
    assert r.status_code == 404


def test_get_me_no_auth_401():
    r = client.get("/api/v1/me")
    assert r.status_code == 401


def test_patch_me_no_auth_401():
    r = client.patch("/api/v1/me", json={"display_name": "Aina"})
    assert r.status_code == 401


def test_all_service_categories_accepted(authed):
    categories = [
        "acting",
        "film_production",
        "music",
        "aesthetic",
        "translation",
        "journalism",
        "prenatal_postnatal_care",
        "elderly_palliative_rehab_care",
        "photography_videography",
        "other",
    ]
    for category in categories:
        with _mock_users_repo() as mock_users:
            mock_users.update_user_profile.return_value = _profile_row(service_category=category)
            r = client.patch(
                "/api/v1/me", headers=_auth_header(), json={"service_category": category}
            )
        assert r.status_code == 200, category
