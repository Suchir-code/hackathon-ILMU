"""Payments endpoint tests with the repository layer mocked — fully offline.

Status computation cases (FR-039/FR-040):
  paid           received >= expected
  partially_paid 0 < received < expected
  overdue        not fully paid and deadline < today
  pending        otherwise
"""

import uuid
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app
from app.schemas.payments import compute_payment_status

client = TestClient(app)

USER_ID = str(uuid.uuid4())
NOW = "2026-12-03T12:00:00+00:00"
TODAY = "2026-12-03"


@pytest.fixture
def authed():
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def _agreement_row(
    agreement_id, status="confirmation_recorded", confirmed_id=None, current_id=None
):
    return {
        "id": agreement_id,
        "user_id": USER_ID,
        "submission_id": str(uuid.uuid4()),
        "status": status,
        "current_version_id": current_id,
        "latest_confirmed_version_id": confirmed_id,
        "created_at": NOW,
        "updated_at": NOW,
    }


def _version_row(payment_amount="120.00", payment_deadline="2026-12-20"):
    return {
        "id": str(uuid.uuid4()),
        "payment_amount": payment_amount,
        "payment_deadline": payment_deadline,
        "version_number": 1,
    }


def _payment_row(payment_id=None, expected="120.00", received="0.00", deadline="2026-12-20"):
    return {
        "id": payment_id or str(uuid.uuid4()),
        "agreement_id": str(uuid.uuid4()),
        "expected_amount": expected,
        "received_amount": received,
        "payment_deadline": deadline,
        "payment_status": "pending",
        "last_updated_at": NOW,
    }


# --- Status computation (pure) ------------------------------------------------


def test_status_paid():
    assert compute_payment_status(Decimal("120"), Decimal("120"), "2026-12-20", TODAY) == "paid"
    assert compute_payment_status(Decimal("120"), Decimal("150"), "2026-12-20", TODAY) == "paid"


def test_status_partially_paid():
    assert (
        compute_payment_status(Decimal("120"), Decimal("50"), "2026-12-20", TODAY)
        == "partially_paid"
    )
    assert compute_payment_status(Decimal("120"), Decimal("50"), "2026-11-01", TODAY) == "overdue"


def test_status_overdue():
    # Deadline passed and not fully paid — whether or not anything was received.
    assert compute_payment_status(Decimal("120"), Decimal("0"), "2026-12-01", TODAY) == "overdue"
    assert compute_payment_status(Decimal("120"), Decimal("50"), "2026-12-01", TODAY) == "overdue"


def test_status_pending():
    assert compute_payment_status(Decimal("120"), Decimal("0"), "2026-12-20", TODAY) == "pending"
    assert compute_payment_status(Decimal("120"), Decimal("0"), None, TODAY) == "pending"


# --- GET payments -------------------------------------------------------------


def test_get_payment_creates_from_confirmed_version(authed):
    agreement_id = str(uuid.uuid4())
    version = _version_row()
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_id=version["id"], current_id=version["id"]
        )
        mock_payments.get_payment_for_agreement.return_value = None  # first access
        mock_agreements.get_version_by_id.return_value = version
        mock_payments.create_payment.return_value = _payment_row(expected="120.00")
        r = client.get(f"/api/v1/agreements/{agreement_id}/payments", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    assert body["expected_amount"] == "120.00"
    assert body["received_amount"] == "0.00"
    assert body["outstanding_amount"] == "120.00"
    assert body["payment_status"] == "pending"
    assert body["payment_unit"] is None or isinstance(body["payment_unit"], str)
    # Created from the confirmed version's terms, JSON-safe.
    create_kwargs = mock_payments.create_payment.call_args.kwargs
    assert create_kwargs["expected_amount"] == "120.00"
    assert create_kwargs["received_amount"] == "0.00"


def test_get_payment_uses_existing_row(authed):
    agreement_id = str(uuid.uuid4())
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_payments.get_payment_for_agreement.return_value = _payment_row(
            expected="120.00", received="50.00"
        )
        r = client.get(f"/api/v1/agreements/{agreement_id}/payments", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    assert body["received_amount"] == "50.00"
    assert body["outstanding_amount"] == "70.00"
    assert body["payment_status"] == "partially_paid"
    # No duplicate row was created.
    mock_payments.create_payment.assert_not_called()


def test_get_payment_overdue(authed):
    agreement_id = str(uuid.uuid4())
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_payments.get_payment_for_agreement.return_value = _payment_row(
            received="50.00", deadline="2026-12-01"
        )
        r = client.get(f"/api/v1/agreements/{agreement_id}/payments", headers=_auth_header())
    assert r.json()["payment_status"] == "overdue"


def test_get_payment_null_amount_409(authed):
    agreement_id = str(uuid.uuid4())
    version = _version_row(payment_amount=None)
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_id=version["id"]
        )
        mock_payments.get_payment_for_agreement.return_value = None
        mock_agreements.get_version_by_id.return_value = version
        r = client.get(f"/api/v1/agreements/{agreement_id}/payments", headers=_auth_header())

    assert r.status_code == 409
    assert r.json() == {"detail": "Payment amount is not set for this agreement."}
    mock_payments.create_payment.assert_not_called()


def test_get_payment_cross_user_404(authed):
    with patch("app.api.payments.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = None
        r = client.get(f"/api/v1/agreements/{uuid.uuid4()}/payments", headers=_auth_header())
    assert r.status_code == 404
    assert r.json() == {"detail": "Agreement not found."}


def test_get_payment_no_auth_401():
    r = client.get(f"/api/v1/agreements/{uuid.uuid4()}/payments")
    assert r.status_code == 401


# --- POST payments ------------------------------------------------------------


def test_record_payment_partial(authed):
    agreement_id = str(uuid.uuid4())
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_payments.get_payment_for_agreement.return_value = _payment_row(
            expected="120.00", received="0.00"
        )
        mock_payments.update_payment.return_value = _payment_row(
            expected="120.00", received="50.00"
        )
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/payments",
            headers=_auth_header(),
            json={"amount_received": "50.00", "note": "deposit received"},
        )

    assert r.status_code == 200
    body = r.json()
    assert body["received_amount"] == "50.00"
    assert body["outstanding_amount"] == "70.00"
    assert body["payment_status"] == "partially_paid"
    updates = mock_payments.update_payment.call_args.kwargs["updates"]
    assert updates["received_amount"] == "50.00"
    assert updates["payment_status"] == "partially_paid"


def test_record_payment_full(authed):
    agreement_id = str(uuid.uuid4())
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_payments.get_payment_for_agreement.return_value = _payment_row(
            expected="120.00", received="50.00"
        )
        mock_payments.update_payment.return_value = _payment_row(
            expected="120.00", received="120.00"
        )
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/payments",
            headers=_auth_header(),
            json={"amount_received": "70.00"},
        )

    assert r.status_code == 200
    body = r.json()
    assert body["payment_status"] == "paid"
    assert body["outstanding_amount"] == "0.00"


def test_record_payment_10x_guard_422(authed):
    agreement_id = str(uuid.uuid4())
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_payments.get_payment_for_agreement.return_value = _payment_row(
            expected="120.00", received="0.00"
        )
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/payments",
            headers=_auth_header(),
            json={"amount_received": "1500.00"},  # > 10x 120
        )

    assert r.status_code == 422
    assert "10x" in r.json()["detail"]
    mock_payments.update_payment.assert_not_called()


def test_record_payment_amount_must_be_positive_422(authed):
    agreement_id = str(uuid.uuid4())
    r = client.post(
        f"/api/v1/agreements/{agreement_id}/payments",
        headers=_auth_header(),
        json={"amount_received": "0"},
    )
    assert r.status_code == 422


def test_record_payment_null_amount_409(authed):
    agreement_id = str(uuid.uuid4())
    version = _version_row(payment_amount=None)
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(
            agreement_id, confirmed_id=version["id"]
        )
        mock_payments.get_payment_for_agreement.return_value = None
        mock_agreements.get_version_by_id.return_value = version
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/payments",
            headers=_auth_header(),
            json={"amount_received": "50.00"},
        )
    assert r.status_code == 409


def test_record_payment_cross_user_404(authed):
    with patch("app.api.payments.agreements_repo") as mock_agreements:
        mock_agreements.get_agreement_for_user.return_value = None
        r = client.post(
            f"/api/v1/agreements/{uuid.uuid4()}/payments",
            headers=_auth_header(),
            json={"amount_received": "50.00"},
        )
    assert r.status_code == 404


def test_money_precision_two_decimals(authed):
    agreement_id = str(uuid.uuid4())
    with (
        patch("app.api.payments.agreements_repo") as mock_agreements,
        patch("app.api.payments.payments_repo") as mock_payments,
    ):
        mock_agreements.get_agreement_for_user.return_value = _agreement_row(agreement_id)
        mock_payments.get_payment_for_agreement.return_value = _payment_row(
            expected="120.00", received="33.30"
        )
        mock_payments.update_payment.return_value = _payment_row(
            expected="120.00", received="33.35"
        )
        r = client.post(
            f"/api/v1/agreements/{agreement_id}/payments",
            headers=_auth_header(),
            json={"amount_received": "0.05"},
        )
    assert r.status_code == 200
    # Money serialized with exactly 2 decimals.
    assert r.json()["expected_amount"] == "120.00"
    assert r.json()["received_amount"] == "33.35"
    assert r.json()["outstanding_amount"] == "86.65"


def test_record_payment_rejects_more_than_two_decimals(authed):
    """Amounts like 0.005 are rejected: numeric(12,2) precision."""
    agreement_id = str(uuid.uuid4())
    r = client.post(
        f"/api/v1/agreements/{agreement_id}/payments",
        headers=_auth_header(),
        json={"amount_received": "0.005"},
    )
    assert r.status_code == 422


# --- Outstanding list ----------------------------------------------------------


def test_outstanding_orders_overdue_first_then_deadline(authed):
    paid_row = {
        "agreement_id": str(uuid.uuid4()),
        "job_title": "Paid job",
        "expected_amount": "100.00",
        "received_amount": "100.00",
        "payment_deadline": "2026-12-01",
        "payment_status": "pending",
    }
    overdue_row = {
        "agreement_id": str(uuid.uuid4()),
        "job_title": "Overdue job",
        "expected_amount": "120.00",
        "received_amount": "0.00",
        "payment_deadline": "2026-12-01",
        "payment_status": "pending",
    }
    soon_row = {
        "agreement_id": str(uuid.uuid4()),
        "job_title": "Due soon",
        "expected_amount": "150.00",
        "received_amount": "50.00",
        "payment_deadline": "2026-12-10",
        "payment_status": "pending",
    }
    later_row = {
        "agreement_id": str(uuid.uuid4()),
        "job_title": "Due later",
        "expected_amount": "200.00",
        "received_amount": "0.00",
        "payment_deadline": "2026-12-25",
        "payment_status": "pending",
    }
    with patch("app.api.payments.payments_repo") as mock_payments:
        mock_payments.list_outstanding_payments.return_value = [
            paid_row,
            later_row,
            soon_row,
            overdue_row,
        ]
        r = client.get("/api/v1/payments/outstanding", headers=_auth_header())

    assert r.status_code == 200
    body = r.json()
    titles = [row["job_title"] for row in body]
    # Fully paid row dropped; overdue first, then by deadline.
    assert titles == ["Overdue job", "Due soon", "Due later"]
    assert body[0]["payment_status"] == "overdue"
    assert body[0]["outstanding_amount"] == "120.00"


def test_outstanding_no_auth_401():
    r = client.get("/api/v1/payments/outstanding")
    assert r.status_code == 401
