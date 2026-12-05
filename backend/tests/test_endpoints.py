"""Endpoint tests via TestClient."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services import legal_routing

client = TestClient(app)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "legal_rights.yaml"
PRODUCTION_PATH = Path(legal_routing.__file__).parent.parent / "core" / "legal_rights.yaml"


def _use_fixture_rights(monkeypatch):
    monkeypatch.setattr(legal_routing, "LEGAL_RIGHTS_PATH", FIXTURE_PATH)
    legal_routing._load_rights_config.cache_clear()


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
    assert body["fields"]["payment_amount"] == "120.00"  # Decimal as string, 2 decimals
    assert body["fields"]["work_date"] == "2026-12-13"
    # start_time etc. are optional fields now; the mock still fills them
    assert body["fields"]["start_time"] == "08:00"
    # payment_deadline is now required and the mock leaves it null
    assert body["missing_fields"] == ["payment_deadline"]
    # scam_flags is gone, replaced by risk_assessment
    assert "scam_flags" not in body
    assert body["risk_assessment"]["assessment_status"] == "no_warning_signs_identified"
    assert body["risk_assessment"]["indicators"] == []


def test_mock_job_card_uses_srs_field_names():
    r = client.get("/api/v1/mock/job-card")
    fields = r.json()["fields"]
    for name in [
        "job_title",
        "job_description",
        "hiring_party",
        "worker_name",
        "work_date",
        "start_time",
        "end_time",
        "working_duration",
        "work_location",
        "responsibilities",
        "payment_amount",
        "payment_unit",
        "currency",
        "payment_method",
        "payment_deadline",
        "additional_terms",
        "benefits",
        "source_quotes",
        "uncertain_fields",
    ]:
        assert name in fields, f"missing SRS field {name}"
    for old in [
        "client_name",
        "service_description",
        "location",
        "start_date",
        "end_date",
        "work_hours",
        "rate_amount",
        "rate_unit",
        "total_amount",
        "payment_due_date",
        "payment_terms_text",
        "deliverables",
        "obligations",
        "revisions_allowed",
        "cancellation_terms",
    ]:
        assert old not in fields, f"legacy field {old} should be removed"


def test_rights_citizen_per_job_platform(monkeypatch):
    _use_fixture_rights(monkeypatch)
    r = client.get(
        "/api/v1/rights",
        params={"is_citizen_pr": "true", "worker_type": "per_job", "via_platform": "true"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["routing"] == "gig_workers_act"
    assert body["disclaimer"] == "General information, not legal advice."
    assert body["reason"]
    assert len(body["rights"]) == 1  # unverified fixture item filtered out
    assert body["rights"][0]["verified"] is True
    assert body["rights"][0]["law"] == "Gig Workers Act (test)"


def test_rights_part_time_employee(monkeypatch):
    _use_fixture_rights(monkeypatch)
    # Employment Act 1955 covers Peninsular Malaysia and Labuan only.
    params = {"worker_type": "part_time_employee", "work_region": "peninsular_labuan"}
    r = client.get("/api/v1/rights", params=params)
    assert r.status_code == 200
    body = r.json()
    assert body["routing"] == "employment_act"
    assert body["rights"][0]["law"] == "Employment Act (test)"


def test_rights_part_time_sabah_is_general(monkeypatch):
    _use_fixture_rights(monkeypatch)
    r = client.get(
        "/api/v1/rights", params={"worker_type": "part_time_employee", "work_region": "sabah"}
    )
    assert r.status_code == 200
    assert r.json()["routing"] == "general"


def test_rights_general_fallback(monkeypatch):
    _use_fixture_rights(monkeypatch)
    r = client.get("/api/v1/rights")
    assert r.status_code == 200
    body = r.json()
    assert body["routing"] == "general"
    assert body["rights"][0]["law"] == "General information (test)"


def test_rights_verified_production_yaml_returns_content(monkeypatch):
    # The production YAML is now verified: rights must be non-empty for each
    # route, with every item carrying a complete source citation.
    monkeypatch.setattr(legal_routing, "LEGAL_RIGHTS_PATH", PRODUCTION_PATH)
    legal_routing._load_rights_config.cache_clear()
    profiles = [
        {"is_citizen_pr": "true", "worker_type": "per_job", "via_platform": "true"},
        {"worker_type": "part_time_employee", "work_region": "peninsular_labuan"},
        {},
    ]
    for params in profiles:
        r = client.get("/api/v1/rights", params=params)
        assert r.status_code == 200
        body = r.json()
        assert body["routing"] in ("gig_workers_act", "employment_act", "general")
        assert body["rights"], f"no rights returned for {params}"
        for item in body["rights"]:
            assert item["law"]
            assert item["title"]
            assert item["summary"]
            assert item["source_name"]
            assert item["source_url"].startswith("https://")
        assert body["disclaimer"] == "General information, not legal advice."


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
