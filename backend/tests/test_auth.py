"""Auth dependency tests with the Supabase call mocked — no network, no real tokens."""
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.auth import get_current_user

app = FastAPI()


@app.get("/whoami")
def whoami(user_id: str = Depends(get_current_user)) -> dict:
    return {"user_id": user_id}


client = TestClient(app)


def _user_response(user_id=None):
    if user_id is None:
        return SimpleNamespace(user=None)
    return SimpleNamespace(user=SimpleNamespace(id=user_id))


def test_valid_token_returns_user_id():
    user_id = str(uuid.uuid4())
    with patch("app.core.auth.get_supabase") as mock_sb:
        mock_sb.return_value.auth.get_user.return_value = _user_response(user_id)
        r = client.get("/whoami", headers={"Authorization": f"Bearer {user_id}"})
    assert r.status_code == 200
    assert r.json() == {"user_id": user_id}
    mock_sb.return_value.auth.get_user.assert_called_once()


def test_missing_header():
    r = client.get("/whoami")
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated."}


def test_header_without_bearer_prefix():
    r = client.get("/whoami", headers={"Authorization": "Basic abc123"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated."}


def test_empty_bearer_token():
    r = client.get("/whoami", headers={"Authorization": "Bearer "})
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated."}


def test_invalid_token_supabase_rejects():
    with patch("app.core.auth.get_supabase") as mock_sb:
        mock_sb.return_value.auth.get_user.return_value = _user_response(None)
        r = client.get("/whoami", headers={"Authorization": "Bearer not-a-real-jwt"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated."}


def test_invalid_token_supabase_raises():
    with patch("app.core.auth.get_supabase") as mock_sb:
        mock_sb.return_value.auth.get_user.side_effect = Exception("bad jwt")
        r = client.get("/whoami", headers={"Authorization": "Bearer not-a-real-jwt"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated."}


def test_token_never_logged(caplog):
    secret = "super-secret-jwt-value"
    with patch("app.core.auth.get_supabase") as mock_sb:
        mock_sb.return_value.auth.get_user.side_effect = Exception("bad jwt")
        with caplog.at_level("WARNING"):
            client.get("/whoami", headers={"Authorization": f"Bearer {secret}"})
    for record in caplog.records:
        assert secret not in record.getMessage()
