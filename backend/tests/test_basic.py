from fastapi.testclient import TestClient

from app.main import app
from app.models import JobFields, compute_missing_fields

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_mock_job_card_shape():
    r = client.get("/mock/job-card")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "draft"
    assert body["fields"]["rate_amount"] == 120.0
    assert body["fields"]["start_date"] == "2026-12-13"
    assert "payment_due_date" in body["missing_fields"]
    assert "benefits" in body["missing_fields"]


def test_missing_fields_empty_input():
    assert "client_name" in compute_missing_fields(JobFields())


def test_blank_string_counts_as_missing():
    assert "client_name" in compute_missing_fields(JobFields(client_name="   "))
