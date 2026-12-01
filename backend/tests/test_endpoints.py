"""Endpoint tests via TestClient."""
from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_old_health_path_is_gone():
    assert client.get("/health").status_code == 404


def test_ready_returns_503_without_supabase(monkeypatch):
    # No Supabase credentials in test env, so the connection check must fail.
    from app.api import health as health_api

    monkeypatch.setattr(health_api, "check_supabase_connection", lambda: False)
    r = client.get("/api/v1/ready")
    assert r.status_code == 503
    body = r.json()
    assert "detail" in body


def test_ready_returns_200_when_connected(monkeypatch):
    from app.api import health as health_api

    monkeypatch.setattr(health_api, "check_supabase_connection", lambda: True)
    r = client.get("/api/v1/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready"}


def test_mock_job_card_shape():
    r = client.get("/api/v1/mock/job-card")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "draft"
    assert body["fields"]["payment_amount"] == "120"  # Decimal serialized as string
    assert body["fields"]["work_date"] == "2026-12-13"
    assert body["fields"]["start_time"] == "08:00:00"
    assert body["missing_fields"] == []
    # scam_flags is gone, replaced by risk_assessment
    assert "scam_flags" not in body
    assert body["risk_assessment"]["assessment_status"] == "no_warning_signs_identified"
    assert body["risk_assessment"]["indicators"] == []


def test_mock_job_card_uses_srs_field_names():
    r = client.get("/api/v1/mock/job-card")
    fields = r.json()["fields"]
    for name in [
        "job_title", "job_description", "hiring_party", "worker_name", "work_date",
        "start_time", "end_time", "working_duration", "work_location", "responsibilities",
        "payment_amount", "payment_unit", "currency", "payment_method",
        "payment_deadline", "additional_terms", "benefits",
        "source_quotes", "uncertain_fields",
    ]:
        assert name in fields, f"missing SRS field {name}"
    for old in ["client_name", "service_description", "location", "start_date",
                "end_date", "work_hours", "rate_amount", "rate_unit", "total_amount",
                "payment_due_date", "payment_terms_text", "deliverables",
                "obligations", "revisions_allowed", "cancellation_terms"]:
        assert old not in fields, f"legacy field {old} should be removed"


def test_rights_citizen_per_job():
    r = client.get("/api/v1/rights", params={"is_citizen_pr": "true", "worker_type": "per_job"})
    assert r.status_code == 200
    body = r.json()
    assert body["routing"] == "gig_workers_act"
    assert body["disclaimer"] == "General information, not legal advice."
    assert body["rights"]["law"]


def test_rights_part_time_employee():
    for citizen in ("true", "false", None):
        params = {"worker_type": "part_time_employee"}
        if citizen is not None:
            params["is_citizen_pr"] = citizen
        r = client.get("/api/v1/rights", params=params)
        assert r.status_code == 200
        assert r.json()["routing"] == "employment_act"


def test_rights_general_fallback():
    r = client.get("/api/v1/rights")
    assert r.status_code == 200
    assert r.json()["routing"] == "general"


def test_rights_invalid_worker_type_rejected():
    r = client.get("/api/v1/rights", params={"worker_type": "full_time"})
    assert r.status_code == 422
    body = r.json()
    # consistent {"detail": ...} error shape, not FastAPI's default list
    assert isinstance(body.get("detail"), str)


def test_not_found_error_shape():
    r = client.get("/api/v1/nope")
    assert r.status_code == 404
    assert isinstance(r.json().get("detail"), str)
