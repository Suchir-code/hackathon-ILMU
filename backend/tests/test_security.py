"""Security regression tests: tokens never reach the logs, and the rate limit
key cannot be reset by spoofing X-Forwarded-For."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import confirmation as confirmation_service

client = TestClient(app)

SECRET_TOKEN = "super-secret-confirmation-token-value"


@pytest.fixture(autouse=True)
def clean_rate_limit():
    confirmation_service.reset_rate_limiter()
    yield
    confirmation_service.reset_rate_limiter()


# --- Token redaction in logs -------------------------------------------------


def test_404_on_confirm_token_never_logs_secret(caplog):
    # A token that doesn't exist -> 404, and the http_error handler logs the
    # (redacted) path. Repo mocked so no real Supabase call happens.
    with (
        caplog.at_level("WARNING"),
        patch(
            "app.api.confirmations.confirmations_repo.get_active_by_token_hash", return_value=None
        ),
    ):
        r = client.get(f"/api/v1/confirm/{SECRET_TOKEN}")
    assert r.status_code == 404
    assert SECRET_TOKEN not in caplog.text
    assert "/confirm/[token]" in caplog.text


def test_validation_error_on_confirm_token_never_logs_secret(caplog):
    # Invalid body on POST /confirm/{token} -> 422, logged by the
    # validation_error handler with the path.
    with caplog.at_level("WARNING"):
        r = client.post(f"/api/v1/confirm/{SECRET_TOKEN}", json={"action": "bogus"})
    assert r.status_code == 422
    assert SECRET_TOKEN not in caplog.text


def test_unhandled_error_on_confirm_token_never_logs_secret(caplog):
    # A 500 after an unexpected exception logs via unhandled_error; the
    # traceback includes frames with request in scope, so redaction of the
    # path argument matters there too.
    def _boom():
        raise RuntimeError("unexpected")

    with (
        caplog.at_level("ERROR"),
        patch(
            "app.api.confirmations.confirmations_repo.get_active_by_token_hash", side_effect=_boom
        ),
        pytest.MonkeyPatch.context() as _mp,
    ):
        from fastapi.testclient import TestClient as _TC

        no_raise = _TC(app, raise_server_exceptions=False)
        r = no_raise.get(f"/api/v1/confirm/{SECRET_TOKEN}")
    assert r.status_code == 500
    assert SECRET_TOKEN not in caplog.text


def test_redact_path_variants():
    from app.core.errors import redact_path

    assert redact_path("/api/v1/confirm/abc123") == "/api/v1/confirm/[token]"
    assert redact_path("/api/v1/confirm/abc123?x=1") == "/api/v1/confirm/[token]?x=1"
    assert redact_path("/api/v1/confirm/") == "/api/v1/confirm/"
    assert redact_path("/api/v1/health") == "/api/v1/health"
    assert redact_path("/api/v1/agreements/123/draft") == "/api/v1/agreements/123/draft"


def test_auth_failure_on_confirm_token_not_applicable_but_paths_redacted(caplog):
    # /confirm is public, but the redaction helper is shared: any path with
    # /confirm/ is masked wherever it's logged. Repo mocked to stay offline.
    with (
        caplog.at_level("WARNING"),
        patch(
            "app.api.confirmations.confirmations_repo.get_active_by_token_hash", return_value=None
        ),
    ):
        client.get(f"/api/v1/confirm/{SECRET_TOKEN}")
    for record in caplog.records:
        assert SECRET_TOKEN not in record.getMessage()


# --- Rate limit client-IP hardening ------------------------------------------


def _mock_request(xff=None, host="203.0.113.7"):
    from types import SimpleNamespace

    headers = {}
    if xff is not None:
        headers["x-forwarded-for"] = xff
    peer = SimpleNamespace(host=host)
    return SimpleNamespace(headers=headers, client=peer)


def test_spoofed_leading_xff_does_not_reset_limit():
    """The first X-Forwarded-For entry is client-controlled. If it were the
    rate-limit key, an attacker could rotate fake entries to bypass the
    limit. The last entry (appended by our proxy) must be the key instead."""
    limiter = confirmation_service.RateLimiter(max_requests=2, window_seconds=60)
    for i in range(5):
        # Attacker spoofs a new leading IP on every request; the proxy's
        # appended entry stays the same.
        req = _mock_request(xff=f"198.51.100.{i}, 203.0.113.7")
        allowed = limiter.check(confirmation_service.client_ip(req))
        if i < 2:
            assert allowed, f"request {i} should be within the limit"
        else:
            assert not allowed, f"request {i} should be over the limit"


def test_xff_last_entry_is_the_key():
    req = _mock_request(xff="1.1.1.1, 2.2.2.2, 203.0.113.7")
    assert confirmation_service.client_ip(req) == "203.0.113.7"


def test_no_xff_falls_back_to_socket_peer():
    req = _mock_request(xff=None, host="192.0.2.9")
    assert confirmation_service.client_ip(req) == "192.0.2.9"


def test_empty_xff_falls_back_to_socket_peer():
    req = _mock_request(xff="", host="192.0.2.9")
    assert confirmation_service.client_ip(req) == "192.0.2.9"


def test_spoofed_header_bypass_over_http():
    """End-to-end: hammering the endpoint with a rotating spoofed leading IP
    still trips the 429 (the proxy-appended entry is constant). Repo mocked
    so no real Supabase call happens."""
    from fastapi.testclient import TestClient

    c = TestClient(app)
    statuses = []
    with patch(
        "app.api.confirmations.confirmations_repo.get_active_by_token_hash", return_value=None
    ):
        for i in range(25):
            r = c.get(
                "/api/v1/confirm/some-token",
                headers={"x-forwarded-for": f"198.51.100.{i}, 203.0.113.7"},
            )
            statuses.append(r.status_code)
    assert 429 in statuses
    # The 429s started appearing before request 20+ (limit is 20/min).
    assert statuses.index(429) < 22
