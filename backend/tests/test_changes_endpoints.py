"""Change detection / revision endpoints with repositories and auth mocked
— fully offline."""

import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app
from app.schemas.job import JobFields

client = TestClient(app)

USER_ID = str(uuid.uuid4())
NOW = "2026-12-03T12:00:00+00:00"


@pytest.fixture
def authed():
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def _version_row(agreement_id, version_number=1, is_locked=True, payment_amount="150.00"):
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
        "payment_amount": payment_amount,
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


def _change_row(agreement_id, changes, review_status="pending"):
    return {
        "id": str(uuid.uuid4()),
        "agreement_id": agreement_id,
        "original_version_id": str(uuid.uuid4()),
        "proposed_version_id": None,
        "changed_fields": changes,
        "explanation": None,
        "review_status": review_status,
        "created_at": NOW,
    }


# Extraction used for the "new message": lower payment (RM120) — the mock
# extractor returns fixed fields, so these tests patch extract_job_information.
def _new_fields(payment="120.00"):
    return JobFields.model_validate(
        {
            "job_title": "Event crew",
            "job_description": "Setup and cleanup",
            "hiring_party": "Faiz Events",
            "work_date": "2026-12-13",
            "start_time": "06:00",
            "end_time": "12:00",
            "payment_amount": payment,
            "payment_unit": "day",
            "payment_method": "bank_transfer",
            "payment_deadline": "2026-12-20",
        }
    )


def _identical_fields():
    return _new_fields(payment="150.00")


# --- POST /agreements/{id}/changes/analyse -----------------------------------


def test_analyse_change_detects_payment_decrease(authed):
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id)
    with (
        patch("app.api.changes.agreements_repo") as mock_agreements,
        patch("app.api.changes.extract_proposed_changes") as mock_extract,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_version=confirmed
        )
        mock_agreements.get_version_by_id.return_value = confirmed
        mock_extract.return_value = _new_fields("120.00")
        mock_agreements.create_change.return_value = _change_row(
            agreement_id, [{"field": "payment_amount", "type": "payment_decrease"}]
        )
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": "Okay, tapi bayaran jadi RM120 sehari"},
        )

    assert r.status_code == 200
    body = r.json()
    assert body["change_id"]
    payment = [c for c in body["changes"] if c["field"] == "payment_amount"]
    assert payment[0]["type"] == "payment_decrease"
    assert payment[0]["old"] == "150.00"
    assert payment[0]["new"] == "120.00"
    assert "-RM30.00" in payment[0]["explanation_en"]
    # The change was persisted and status moved to revision_pending.
    saved = mock_agreements.create_change.call_args.kwargs
    assert str(saved["agreement_id"]) == agreement_id
    assert mock_agreements.update_agreement.call_args.kwargs["updates"] == {
        "status": "revision_pending"
    }


def test_analyse_change_masks_text_before_extraction(authed):
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id)
    text_with_ic = "IC saya 990101-14-5678. Bayaran jadi RM120 sehari."
    with (
        patch("app.api.changes.agreements_repo") as mock_agreements,
        patch("app.api.changes.extract_proposed_changes") as mock_extract,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_version=confirmed
        )
        mock_agreements.get_version_by_id.return_value = confirmed
        mock_extract.return_value = _new_fields("120.00")
        mock_agreements.create_change.return_value = _change_row(agreement_id, [])
        client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": text_with_ic},
        )
    # New signature: extract_proposed_changes(confirmed, masked, today=...)
    confirmed_arg, extracted_arg = mock_extract.call_args.args
    assert "990101" not in extracted_arg
    assert "[IC]" in extracted_arg
    assert confirmed_arg.job_title == "Event crew"  # baseline from our DB
    assert mock_extract.call_args.kwargs.get("today")  # reference date passed


def test_analyse_no_change_saves_nothing(authed):
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id)
    with (
        patch("app.api.changes.agreements_repo") as mock_agreements,
        patch("app.api.changes.extract_proposed_changes") as mock_extract,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_version=confirmed
        )
        mock_agreements.get_version_by_id.return_value = confirmed
        mock_extract.return_value = _identical_fields()  # same terms repeated
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": "Terma sama macam sebelum ni"},
        )

    assert r.status_code == 200
    body = r.json()
    assert body["changes"] == []
    assert body["change_id"] is None
    assert body["message"] == "No changes to the agreed terms were found."
    mock_agreements.create_change.assert_not_called()
    mock_agreements.update_agreement.assert_not_called()


def test_analyse_no_confirmed_version_409(authed):
    agreement_id = str(uuid.uuid4())
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": "new terms"},
        )
    assert r.status_code == 409
    assert r.json() == {"detail": "No confirmed version to compare against."}


def test_analyse_missing_agreement_404(authed):
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = None
        r = client.post(
            f"/api/v1/agreements/{uuid.uuid4()}/changes/analyse",
            headers=_auth_header(),
            json={"text": "new terms"},
        )
    assert r.status_code == 404


def test_analyse_cross_user_404(authed):
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = None  # other user
        r = client.post(
            f"/api/v1/agreements/{uuid.uuid4()}/changes/analyse",
            headers=_auth_header(),
            json={"text": "new terms"},
        )
    assert r.status_code == 404


def test_analyse_no_auth_401():
    r = client.post(
        f"/api/v1/agreements/{uuid.uuid4()}/changes/analyse", json={"text": "new terms"}
    )
    assert r.status_code == 401


# --- POST /agreements/{id}/revisions ------------------------------------------


def test_accept_creates_next_version(authed):
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id, version_number=2, payment_amount="150.00")
    change = _change_row(
        agreement_id,
        [
            {
                "field": "payment_amount",
                "type": "payment_decrease",
                "old": "150.00",
                "new": "120.00",
            }
        ],
    )
    new_version = {
        **confirmed,
        "id": str(uuid.uuid4()),
        "version_number": 3,
        "payment_amount": "120.00",
    }
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, status="revision_pending", confirmed_version=confirmed
        )
        mock_agreements.get_change_for_user.return_value = change
        mock_agreements.get_version_by_id.return_value = confirmed
        mock_agreements.create_version.return_value = new_version
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": change["id"], "decision": "accept"},
        )

    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "accept"
    assert body["version"] == 3
    # v3 = confirmed + accepted values, unlocked.
    create_kwargs = mock_agreements.create_version.call_args.kwargs
    assert create_kwargs["version_number"] == 3
    assert create_kwargs["fields"]["payment_amount"] == "120.00"  # JSON-safe string
    assert create_kwargs["is_locked"] is False
    # Change marked accepted with its proposed version.
    update = mock_agreements.update_change.call_args.kwargs["updates"]
    assert update["review_status"] == "accepted"
    assert update["proposed_version_id"] == new_version["id"]
    # current_version_id points at the new version.
    assert mock_agreements.update_agreement.call_args.kwargs["updates"] == {
        "current_version_id": new_version["id"]
    }
    # The confirmed version itself is never touched.
    mock_agreements.lock_version.assert_not_called()


def test_reject_changes_nothing_and_restores_status(authed):
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id)
    change = _change_row(
        agreement_id, [{"field": "payment_amount", "old": "150.00", "new": "120.00"}]
    )
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, status="revision_pending", confirmed_version=confirmed
        )
        mock_agreements.get_change_for_user.return_value = change
        mock_agreements.count_pending_changes.return_value = 0
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": change["id"], "decision": "reject"},
        )

    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "reject"
    assert body["status"] == "confirmation_recorded"  # restored
    # No version created; change marked rejected.
    mock_agreements.create_version.assert_not_called()
    assert mock_agreements.update_change.call_args.kwargs["updates"] == {
        "review_status": "rejected"
    }


def test_reject_with_other_pending_changes_keeps_revision_pending(authed):
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id)
    change = _change_row(agreement_id, [{"field": "work_location", "old": "A", "new": "B"}])
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, status="revision_pending", confirmed_version=confirmed
        )
        mock_agreements.get_change_for_user.return_value = change
        mock_agreements.count_pending_changes.return_value = 1  # another pending
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": change["id"], "decision": "reject"},
        )
    assert r.status_code == 200
    assert r.json()["status"] == "revision_pending"
    mock_agreements.update_agreement.assert_not_called()


def test_decision_on_already_reviewed_change_409(authed):
    agreement_id = str(uuid.uuid4())
    change = _change_row(agreement_id, [], review_status="accepted")
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_agreements.get_change_for_user.return_value = change
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": change["id"], "decision": "accept"},
        )
    assert r.status_code == 409


def test_decision_missing_change_404(authed):
    agreement_id = str(uuid.uuid4())
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_agreements.get_change_for_user.return_value = None
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": str(uuid.uuid4()), "decision": "accept"},
        )
    assert r.status_code == 404
    assert r.json() == {"detail": "Change not found."}


def test_revision_cross_user_404(authed):
    agreement_id = str(uuid.uuid4())
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = None
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": str(uuid.uuid4()), "decision": "accept"},
        )
    assert r.status_code == 404


def test_revision_invalid_decision_422(authed):
    r = client.post(
        f"/api/v1/agreements/{uuid.uuid4()}/revisions",
        headers=_auth_header(),
        json={"change_id": str(uuid.uuid4()), "decision": "maybe"},
    )
    assert r.status_code == 422


# --- GET /agreements/{id}/changes ---------------------------------------------


def test_list_changes_newest_first(authed):
    agreement_id = str(uuid.uuid4())
    rows = [
        _change_row(agreement_id, [], "rejected"),
        _change_row(agreement_id, [], "pending"),
    ]
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_agreements.list_changes_for_agreement.return_value = rows
        r = client.get(f"/api/v1/agreements/{agreement_id}/changes", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    assert len(body) == 2
    assert body[0]["review_status"] == "rejected"
    assert set(body[0].keys()) == {
        "id",
        "changed_fields",
        "review_status",
        "proposed_version_id",
        "created_at",
    }


def test_list_changes_missing_agreement_404(authed):
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = None
        r = client.get(f"/api/v1/agreements/{uuid.uuid4()}/changes", headers=_auth_header())
    assert r.status_code == 404


# --- Multiple pending changes / stacked revisions ------------------------------


def test_second_change_while_revision_pending_succeeds(authed):
    """Already revision_pending: keep the status, still save the new pending
    change — no transition needed."""
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id)
    with (
        patch("app.api.changes.agreements_repo") as mock_agreements,
        patch("app.api.changes.extract_proposed_changes") as mock_extract,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, status="revision_pending", confirmed_version=confirmed
        )
        mock_agreements.get_version_by_id.return_value = confirmed
        mock_extract.return_value = _new_fields("120.00")
        mock_agreements.create_change.return_value = _change_row(
            agreement_id, [{"field": "payment_amount", "old": "150.00", "new": "120.00"}]
        )
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": "Bayaran jadi RM120 sehari"},
        )

    assert r.status_code == 200
    assert r.json()["change_id"]
    # The change WAS saved...
    mock_agreements.create_change.assert_called_once()
    # ...but no status update (already revision_pending).
    mock_agreements.update_agreement.assert_not_called()


def test_invalid_status_saves_nothing(authed):
    """cancelled agreements can't move to revision_pending: 409, nothing saved."""
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id)
    with (
        patch("app.api.changes.agreements_repo") as mock_agreements,
        patch("app.api.changes.extract_proposed_changes") as mock_extract,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, status="cancelled", confirmed_version=confirmed
        )
        mock_agreements.get_version_by_id.return_value = confirmed
        mock_extract.return_value = _new_fields("120.00")
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/changes/analyse",
            headers=_auth_header(),
            json={"text": "Bayaran jadi RM120 sehari"},
        )

    assert r.status_code == 409
    assert "cannot move to revision_pending" in r.json()["detail"]
    mock_agreements.create_change.assert_not_called()
    mock_agreements.update_agreement.assert_not_called()


def test_accept_two_pending_changes_stacks_both(authed):
    """Accept payment change, then hours change: the final version contains
    BOTH, built on the intermediate accepted version; v1 stays locked."""
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id, version_number=1, is_locked=True)

    payment_change = _change_row(
        agreement_id,
        [{"field": "payment_amount", "type": "payment_decrease", "old": "150.00", "new": "120.00"}],
    )
    hours_change = _change_row(
        agreement_id,
        [
            {
                "field": "end_time",
                "type": "working_hours_change",
                "old": "12:00",
                "new": "15:00",
            }
        ],
    )
    v2 = {
        **confirmed,
        "id": str(uuid.uuid4()),
        "version_number": 2,
        "is_locked": False,  # accepted, not yet confirmed
        "payment_amount": "120.00",
    }
    v3 = {
        **confirmed,
        "id": str(uuid.uuid4()),
        "version_number": 3,
        "is_locked": False,
        "payment_amount": "120.00",
        "end_time": "15:00",
    }

    with patch("app.api.changes.agreements_repo") as mock_agreements:
        # --- first accept: current_version_id == confirmed -> build on v1
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, status="revision_pending", confirmed_version=confirmed
        )
        # current_version_id is still the confirmed version for accept #1.
        mock_agreements.get_agreement_for_user.return_value["current_version_id"] = confirmed["id"]
        mock_agreements.get_change_for_user.return_value = payment_change
        mock_agreements.get_version_by_id.side_effect = lambda vid: (
            confirmed if str(vid) == str(confirmed["id"]) else None
        )
        mock_agreements.create_version.return_value = v2
        r1 = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": payment_change["id"], "decision": "accept"},
        )
        assert r1.status_code == 200
        first_kwargs = mock_agreements.create_version.call_args.kwargs
        assert first_kwargs["version_number"] == 2
        assert first_kwargs["fields"]["payment_amount"] == "120.00"
        assert first_kwargs["fields"]["end_time"] == "12:00"  # hours not yet applied

        # --- second accept: current_version_id now v2 (newer, unlocked)
        agreement_after = dict(mock_agreements.get_agreement_for_user.return_value)
        agreement_after["current_version_id"] = v2["id"]
        mock_agreements.get_agreement_for_user.return_value = agreement_after
        mock_agreements.get_change_for_user.return_value = hours_change
        mock_agreements.get_version_by_id.side_effect = lambda vid: (
            confirmed if str(vid) == str(confirmed["id"]) else v2
        )
        mock_agreements.create_version.return_value = v3
        r2 = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": hours_change["id"], "decision": "accept"},
        )
        assert r2.status_code == 200
        second_kwargs = mock_agreements.create_version.call_args.kwargs
        assert second_kwargs["version_number"] == 3
        # BOTH changes present: payment from v2, hours from the new change.
        assert second_kwargs["fields"]["payment_amount"] == "120.00"
        assert second_kwargs["fields"]["end_time"] == "15:00"
        assert second_kwargs["is_locked"] is False
        # The confirmed v1 was never the create target and never re-locked.
        calls = [c.kwargs["version_number"] for c in mock_agreements.create_version.call_args_list]
        assert calls == [2, 3]
        mock_agreements.lock_version.assert_not_called()


def test_accept_builds_on_confirmed_when_current_is_locked(authed):
    """If the current version is LOCKED (a confirmed one), build on it —
    never on something that shouldn't be modified."""
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id, version_number=1, is_locked=True)
    change = _change_row(
        agreement_id, [{"field": "payment_amount", "old": "150.00", "new": "120.00"}]
    )
    v2 = {**confirmed, "id": str(uuid.uuid4()), "version_number": 2}
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        agreement = _agreement_row(
            agreement_id, status="revision_pending", confirmed_version=confirmed
        )
        agreement["current_version_id"] = confirmed["id"]  # current == confirmed
        mock_agreements.get_agreement_for_user.return_value = agreement
        mock_agreements.get_change_for_user.return_value = change
        mock_agreements.get_version_by_id.return_value = confirmed
        mock_agreements.create_version.return_value = v2
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": change["id"], "decision": "accept"},
        )
    assert r.status_code == 200
    assert mock_agreements.create_version.call_args.kwargs["version_number"] == 2


def test_accept_builds_on_confirmed_when_current_is_confirmed(authed):
    """current == confirmed (locked): build directly on it."""
    agreement_id = str(uuid.uuid4())
    confirmed = _version_row(agreement_id, version_number=1, is_locked=True)
    change = _change_row(
        agreement_id, [{"field": "payment_amount", "old": "150.00", "new": "120.00"}]
    )
    v2 = {**confirmed, "id": str(uuid.uuid4()), "version_number": 2}
    with patch("app.api.changes.agreements_repo") as mock_agreements:
        agreement = _agreement_row(
            agreement_id, status="revision_pending", confirmed_version=confirmed
        )
        agreement["current_version_id"] = confirmed["id"]
        mock_agreements.get_agreement_for_user.return_value = agreement
        mock_agreements.get_change_for_user.return_value = change
        mock_agreements.get_version_by_id.return_value = confirmed
        mock_agreements.create_version.return_value = v2
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/revisions",
            headers=_auth_header(),
            json={"change_id": change["id"], "decision": "accept"},
        )
    assert r.status_code == 200
    assert mock_agreements.create_version.call_args.kwargs["version_number"] == 2
