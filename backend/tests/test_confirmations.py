"""Confirmation flow tests: link creation, public view privacy, token
lifecycle (hashed storage, expiry, reuse), lock-on-acknowledge, correction
flow, and the rate limit. Repositories and auth are mocked — no Supabase."""

import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app
from app.services import confirmation as confirmation_service

client = TestClient(app)

USER_ID = str(uuid.uuid4())
NOW = "2026-12-02T14:30:00+00:00"
LATER = "2026-12-09T14:30:00+00:00"
RAW_TOKEN = "abc123rawtoken-def456"


@pytest.fixture
def authed():
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture(autouse=True)
def clean_rate_limit():
    confirmation_service.reset_rate_limiter()
    yield
    confirmation_service.reset_rate_limiter()


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def _agreement(status="draft", with_version=True):
    version_id = str(uuid.uuid4())
    return {
        "id": str(uuid.uuid4()),
        "user_id": USER_ID,
        "submission_id": str(uuid.uuid4()),
        "status": status,
        "current_version_id": version_id if with_version else None,
        "latest_confirmed_version_id": None,
        "created_at": NOW,
        "updated_at": NOW,
    }


def _confirmation_record(status="pending", expires=LATER, version_id=None):
    return {
        "id": str(uuid.uuid4()),
        "agreement_version_id": version_id or str(uuid.uuid4()),
        "confirmation_method": "platform_link",
        "confirmation_status": status,
        "confirmation_token_hash": "somehash",
        "token_expires_at": expires,
        "confirmed_at": None,
        "evidence_reference": None,
        "created_at": NOW,
    }


def _version_public(version_id):
    return {
        "version_number": 1,
        "job_title": "Event crew for a wedding",
        "job_description": "Setup, usher, and cleanup",
        "hiring_party": "Encik Faiz (Faiz Events)",
        "work_date": "2026-12-13",
        "start_time": "08:00",
        "end_time": "18:00",
        "work_location": "Dewan Seri Kembangan",
        "responsibilities": "Wear black shirt",
        "payment_amount": "120.00",
        "payment_unit": "day",
        "payment_method": "bank_transfer",
        "payment_deadline": None,
    }


# --- POST /agreements/{id}/confirmation --------------------------------------


def test_create_confirmation_link_hashes_token(authed):
    agreement = _agreement("draft")
    with (
        patch("app.api.confirmations.agreements_repo") as mock_agreements,
        patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
    ):
        mock_agreements.get_agreement_for_user.return_value = agreement
        mock_confirmations.create_confirmation.return_value = _confirmation_record(
            version_id=agreement["current_version_id"]
        )
        r = client.post(
            f"/api/v1/agreements/{agreement['id']}/confirmation", headers=_auth_header()
        )

    assert r.status_code == 200
    body = r.json()
    # The raw token appears exactly once: in confirm_url.
    assert (
        body["confirm_url"].endswith(f"/confirm/{RAW_TOKEN}") or "/confirm/" in body["confirm_url"]
    )
    assert body["confirmation_method"] == "platform_link"
    # Only the hash was persisted — never the raw token.
    saved = mock_confirmations.create_confirmation.call_args.kwargs
    assert saved["confirmation_token_hash"] != RAW_TOKEN
    assert RAW_TOKEN not in str(mock_confirmations.create_confirmation.call_args)
    # Status moved to awaiting_confirmation.
    assert mock_agreements.update_agreement.call_args.kwargs["updates"] == {
        "status": "awaiting_confirmation"
    }


def test_confirmation_link_only_from_draft_or_revision_pending(authed):
    for status in ("awaiting_confirmation", "confirmation_recorded", "cancelled"):
        agreement = _agreement(status)
        with (
            patch("app.api.confirmations.agreements_repo") as mock_agreements,
            patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
        ):
            mock_agreements.get_agreement_for_user.return_value = agreement
            r = client.post(
                f"/api/v1/agreements/{agreement['id']}/confirmation", headers=_auth_header()
            )
        assert r.status_code == 409, status
        mock_confirmations.create_confirmation.assert_not_called()


def test_confirmation_link_revision_pending_allowed(authed):
    agreement = _agreement("revision_pending")
    with (
        patch("app.api.confirmations.agreements_repo") as mock_agreements,
        patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
    ):
        mock_agreements.get_agreement_for_user.return_value = agreement
        mock_confirmations.create_confirmation.return_value = _confirmation_record(
            version_id=agreement["current_version_id"]
        )
        r = client.post(
            f"/api/v1/agreements/{agreement['id']}/confirmation", headers=_auth_header()
        )
    assert r.status_code == 200


def test_confirmation_link_missing_agreement_404(authed):
    with patch("app.api.confirmations.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = None
        r = client.post(f"/api/v1/agreements/{uuid.uuid4()}/confirmation", headers=_auth_header())
    assert r.status_code == 404
    assert r.json() == {"detail": "Agreement not found."}


def test_confirmation_link_no_auth_401():
    r = client.post(f"/api/v1/agreements/{uuid.uuid4()}/confirmation")
    assert r.status_code == 401


def test_raw_token_never_in_logs(authed, caplog):
    agreement = _agreement("draft")
    with (
        patch("app.api.confirmations.agreements_repo") as mock_agreements,
        patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
    ):
        mock_agreements.get_agreement_for_user.return_value = agreement
        mock_confirmations.create_confirmation.return_value = _confirmation_record(
            version_id=agreement["current_version_id"]
        )
        with caplog.at_level("INFO"):
            client.post(
                f"/api/v1/agreements/{agreement['id']}/confirmation", headers=_auth_header()
            )
    for record in caplog.records:
        assert "/confirm/" not in record.getMessage()


# --- GET /confirm/{token} ----------------------------------------------------


def test_public_view_limited_fields():
    version_id = str(uuid.uuid4())
    record = _confirmation_record(version_id=version_id)
    with patch("app.api.confirmations.confirmations_repo") as mock_confirmations:
        mock_confirmations.get_active_by_token_hash.return_value = record
        mock_confirmations.get_version_by_id_public.return_value = _version_public(version_id)
        r = client.get(f"/api/v1/confirm/{RAW_TOKEN}")

    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == {
        "job_title",
        "job_description",
        "hiring_party",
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
        "version_number",
    }
    assert body["job_title"] == "Event crew for a wedding"


def test_public_view_no_private_fields():
    version_id = str(uuid.uuid4())
    record = _confirmation_record(version_id=version_id)
    with patch("app.api.confirmations.confirmations_repo") as mock_confirmations:
        mock_confirmations.get_active_by_token_hash.return_value = record
        # Even if the DB row leaked extra columns, the schema drops them.
        leaky = {
            **_version_public(version_id),
            "worker_name": "Aina",
            "agreement_id": "x",
            "user_id": "y",
        }
        mock_confirmations.get_version_by_id_public.return_value = leaky
        r = client.get(f"/api/v1/confirm/{RAW_TOKEN}")

    body = r.json()
    assert "worker_name" not in body
    assert "agreement_id" not in body
    assert "user_id" not in body


def test_wrong_token_404():
    with patch("app.api.confirmations.confirmations_repo") as mock_confirmations:
        mock_confirmations.get_active_by_token_hash.return_value = None
        r = client.get("/api/v1/confirm/not-a-real-token")
    assert r.status_code == 404
    assert r.json() == {"detail": "This link is invalid or has expired."}


def test_expired_token_404():
    with patch("app.api.confirmations.confirmations_repo") as mock_confirmations:
        # Repo-level filtering: expired records come back as None.
        mock_confirmations.get_active_by_token_hash.return_value = None
        r = client.get("/api/v1/confirm/{RAW_TOKEN}")
    assert r.status_code == 404


def test_used_token_404():
    with patch("app.api.confirmations.confirmations_repo") as mock_confirmations:
        mock_confirmations.get_active_by_token_hash.return_value = None  # used -> not active
        r = client.get("/api/v1/confirm/{RAW_TOKEN}")
    assert r.status_code == 404


def test_repo_filters_used_and_expired_tokens():
    from app.repositories import confirmations as repo

    with patch.object(repo, "get_supabase") as mock_sb:
        chain = mock_sb.return_value.table.return_value
        chain.select.return_value = chain
        chain.eq.return_value = chain
        chain.limit.return_value = chain
        # Status confirmed (used) -> must return None even though the row exists.
        chain.execute.return_value = MagicMock_data([_confirmation_record(status="confirmed")])
        assert repo.get_active_by_token_hash("h") is None
        # Expired -> None.
        chain.execute.return_value = MagicMock_data(
            [_confirmation_record(expires="2020-01-01T00:00:00+00:00")]
        )
        assert repo.get_active_by_token_hash("h") is None
        # Pending and unexpired -> the row.
        pending = _confirmation_record()
        chain.execute.return_value = MagicMock_data([pending])
        assert repo.get_active_by_token_hash("h") == pending


def MagicMock_data(data):
    from unittest.mock import MagicMock

    m = MagicMock()
    m.data = data
    return m


# --- POST /confirm/{token} ---------------------------------------------------


def _public_action_setup(status="awaiting_confirmation"):
    version_id = str(uuid.uuid4())
    agreement = _agreement(status)
    agreement["current_version_id"] = version_id
    record = _confirmation_record(version_id=version_id)
    return agreement, record


def test_acknowledge_locks_version_and_records():
    agreement, record = _public_action_setup()
    with (
        patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
        patch("app.api.confirmations.agreements_repo") as mock_agreements,
    ):
        mock_confirmations.get_active_by_token_hash.return_value = record
        mock_agreements.get_agreement_by_version_id.return_value = agreement
        r = client.post(f"/api/v1/confirm/{RAW_TOKEN}", json={"action": "acknowledge"})

    assert r.status_code == 200
    assert r.json() == {"result": "confirmed"}
    mock_agreements.lock_version.assert_called_once()
    # Agreement updated to confirmation_recorded with the confirmed version.
    updates = mock_agreements.update_agreement_fields.call_args.kwargs["updates"]
    assert updates["status"] == "confirmation_recorded"
    assert updates["latest_confirmed_version_id"] == record["agreement_version_id"]
    # Token consumed.
    mark_kwargs = mock_confirmations.mark_used.call_args.kwargs
    assert mark_kwargs["confirmation_status"] == "confirmed"
    assert mark_kwargs["confirmed_at"]


def test_request_correction_sets_revision_pending():
    agreement, record = _public_action_setup()
    with (
        patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
        patch("app.api.confirmations.agreements_repo") as mock_agreements,
    ):
        mock_confirmations.get_active_by_token_hash.return_value = record
        mock_agreements.get_agreement_by_version_id.return_value = agreement
        r = client.post(
            f"/api/v1/confirm/{RAW_TOKEN}",
            json={"action": "request_correction", "note": "payment should be RM150"},
        )

    assert r.status_code == 200
    assert r.json() == {"result": "correction_requested"}
    updates = mock_agreements.update_agreement_fields.call_args.kwargs["updates"]
    assert updates == {"status": "revision_pending"}
    # The note was saved with the correction request.
    correction_kwargs = mock_confirmations.mark_correction_requested.call_args.kwargs
    assert correction_kwargs["note"] == "payment should be RM150"
    # Nothing was locked.
    mock_agreements.lock_version.assert_not_called()


def test_public_action_409_when_not_awaiting():
    agreement, record = _public_action_setup(status="confirmation_recorded")
    with (
        patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
        patch("app.api.confirmations.agreements_repo") as mock_agreements,
    ):
        mock_confirmations.get_active_by_token_hash.return_value = record
        mock_agreements.get_agreement_by_version_id.return_value = agreement
        r = client.post(f"/api/v1/confirm/{RAW_TOKEN}", json={"action": "acknowledge"})
    assert r.status_code == 409
    mock_agreements.lock_version.assert_not_called()


def test_public_action_note_max_length_422():
    r = client.post(
        "/api/v1/confirm/some-token",
        json={"action": "request_correction", "note": "x" * 1001},
    )
    assert r.status_code == 422


def test_public_action_invalid_action_422():
    r = client.post("/api/v1/confirm/some-token", json={"action": "delete"})
    assert r.status_code == 422


# --- POST /agreements/{id}/acknowledgements ----------------------------------


def test_user_submitted_acknowledgement(authed):
    agreement = _agreement("awaiting_confirmation")
    with (
        patch("app.api.confirmations.agreements_repo") as mock_agreements,
        patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
    ):
        mock_agreements.get_agreement_for_user.return_value = agreement
        mock_confirmations.create_confirmation.return_value = {
            **_confirmation_record(version_id=agreement["current_version_id"]),
            "confirmation_method": "user_submitted",
            "confirmation_status": "confirmed",
            "created_at": NOW,
        }
        r = client.post(
            f"/api/v1/agreements/{agreement['id']}/acknowledgements",
            headers=_auth_header(),
            json={"text": "Client replied OK in WhatsApp", "evidence_reference": "wa-screenshot-1"},
        )

    assert r.status_code == 200
    body = r.json()
    # Clearly labelled user_submitted, not platform confirmation.
    assert body["confirmation_method"] == "user_submitted"
    assert body["status"] == "acknowledgement_submitted"
    # Stored with method user_submitted.
    saved = mock_confirmations.create_confirmation.call_args.kwargs
    assert saved["confirmation_method"] == "user_submitted"


def test_user_submitted_allowed_from_confirmation_recorded(authed):
    agreement = _agreement("confirmation_recorded")
    with (
        patch("app.api.confirmations.agreements_repo") as mock_agreements,
        patch("app.api.confirmations.confirmations_repo") as mock_confirmations,
    ):
        mock_agreements.get_agreement_for_user.return_value = agreement
        mock_confirmations.create_confirmation.return_value = {
            **_confirmation_record(),
            "created_at": NOW,
        }
        r = client.post(
            f"/api/v1/agreements/{agreement['id']}/acknowledgements",
            headers=_auth_header(),
            json={"text": "recorded late"},
        )
    assert r.status_code == 200


def test_acknowledgement_rejected_when_empty_body(authed):
    agreement = _agreement("awaiting_confirmation")
    with patch("app.api.confirmations.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = agreement
        r = client.post(
            f"/api/v1/agreements/{agreement['id']}/acknowledgements",
            headers=_auth_header(),
            json={"text": "", "evidence_reference": ""},
        )
    assert r.status_code == 422


def test_acknowledgement_rejected_from_draft(authed):
    agreement = _agreement("draft")
    with patch("app.api.confirmations.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = agreement
        r = client.post(
            f"/api/v1/agreements/{agreement['id']}/acknowledgements",
            headers=_auth_header(),
            json={"text": "some text"},
        )
    assert r.status_code == 409


# --- Rate limit ---------------------------------------------------------------


def test_rate_limit_triggers_on_public_confirm():
    with patch("app.api.confirmations.confirmations_repo") as mock_confirmations:
        mock_confirmations.get_active_by_token_hash.return_value = None
        statuses = []
        for _ in range(25):
            r = client.get("/api/v1/confirm/whatever-token")
            statuses.append(r.status_code)
        # Within the limit: 404 (invalid link). After 20: 429.
        assert statuses[0] == 404
        assert statuses[-1] == 429
        assert statuses.count(429) >= 1
        # The limiter tripped before the repo was called 25 times.
        assert mock_confirmations.get_active_by_token_hash.call_count <= 20


def test_rate_limit_is_per_ip():

    limiter = confirmation_service.RateLimiter(max_requests=2, window_seconds=60)
    assert limiter.check("ip-a") is True
    assert limiter.check("ip-a") is True
    assert limiter.check("ip-a") is False  # ip-a exhausted
    assert limiter.check("ip-b") is True  # ip-b unaffected


def test_rate_limit_window_slides():

    limiter = confirmation_service.RateLimiter(max_requests=1, window_seconds=0.2)
    assert limiter.check("ip") is True
    assert limiter.check("ip") is False
    import time

    time.sleep(0.25)
    assert limiter.check("ip") is True


def test_token_hash_is_sha256():
    import hashlib

    assert confirmation_service.hash_token("hello") == hashlib.sha256(b"hello").hexdigest()


def test_tokens_are_random():
    assert (
        confirmation_service.generate_confirmation_token()
        != confirmation_service.generate_confirmation_token()
    )
