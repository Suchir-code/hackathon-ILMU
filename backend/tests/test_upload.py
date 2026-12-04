"""File upload endpoint tests (FR-007, FR-010) — adapters and repositories
mocked, fully offline."""

import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.auth import get_current_user
from app.main import app

client = TestClient(app)

USER_ID = str(uuid.uuid4())

PNG_HEADER = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
OGG_HEADER = b"OggS" + b"\x00" * 64


@pytest.fixture
def authed():
    app.dependency_overrides[get_current_user] = lambda: USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


def _auth_header():
    return {"Authorization": f"Bearer valid-token-{USER_ID}"}


def _normalised(source_type: str = "image", text: str = "Kerja event crew RM120 sehari"):
    from integrations.common import NormalisedInput

    return NormalisedInput(
        source_type=source_type,
        normalised_text=text,
        confidence=None,
        warnings=["check"],
        provider="test",
    )


def _upload(filename, content, content_type):
    return client.post(
        "/api/v1/jobs/upload",
        headers=_auth_header(),
        files={"file": (filename, content, content_type)},
    )


def _mock_pipeline_result():
    from app.schemas.job import JobFields, RiskAssessment

    return {
        "job_id": str(uuid.uuid4()),
        "fields": JobFields(job_title="Event crew"),
        "missing_fields": ["payment_deadline"],
        "risk_assessment": RiskAssessment(),
    }


# --- Happy paths ---------------------------------------------------------------


def test_upload_image_happy_path(authed):
    result = _mock_pipeline_result()
    with (
        patch("integrations.image.extract_text_from_image") as mock_ocr,
        patch("app.api.jobs.analyse_and_store", return_value=result) as mock_pipeline,
    ):
        mock_ocr.return_value = _normalised("image")
        r = _upload("screenshot.png", PNG_HEADER, "image/png")

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["job_id"]
    assert body["warnings"] == ["check"]
    # The OCR output went through the pipeline untouched.
    assert mock_pipeline.call_args.kwargs["source_type"] == "image"
    assert mock_pipeline.call_args.kwargs["text"] == "Kerja event crew RM120 sehari"


def test_upload_audio_happy_path(authed):
    result = _mock_pipeline_result()
    with (
        patch("integrations.speech.transcribe_audio") as mock_stt,
        patch("app.api.jobs.analyse_and_store", return_value=result) as mock_pipeline,
    ):
        mock_stt.return_value = _normalised("audio", "kerja Sabtu RM150")
        r = _upload("voice.ogg", OGG_HEADER, "audio/ogg")

    assert r.status_code == 200
    assert mock_pipeline.call_args.kwargs["source_type"] == "audio"
    kwargs = mock_stt.call_args.kwargs
    assert kwargs["filename"] == "voice.ogg"
    assert kwargs["mime"] == "audio/ogg"


@pytest.mark.parametrize("mime", ["image/png", "image/jpeg", "image/webp"])
def test_upload_accepts_all_image_types(authed, mime):
    result = _mock_pipeline_result()
    with (
        patch("integrations.image.extract_text_from_image") as mock_ocr,
        patch("app.api.jobs.analyse_and_store", return_value=result),
    ):
        mock_ocr.return_value = _normalised("image")
        r = _upload("f.bin", PNG_HEADER, mime)
    assert r.status_code == 200


@pytest.mark.parametrize("mime", ["audio/ogg", "audio/mpeg", "audio/mp4", "audio/wav"])
def test_upload_accepts_all_audio_types(authed, mime):
    result = _mock_pipeline_result()
    with (
        patch("integrations.speech.transcribe_audio") as mock_stt,
        patch("app.api.jobs.analyse_and_store", return_value=result),
    ):
        mock_stt.return_value = _normalised("audio")
        r = _upload("f.bin", OGG_HEADER, mime)
    assert r.status_code == 200


# --- Guards --------------------------------------------------------------------


def test_upload_wrong_type_415(authed):
    r = _upload("doc.pdf", b"%PDF-1.4", "application/pdf")
    assert r.status_code == 415
    assert "Unsupported file type" in r.json()["detail"]


def test_upload_image_too_big_413(authed):
    big = PNG_HEADER + b"\x00" * (5 * 1024 * 1024 + 10)
    r = _upload("big.png", big, "image/png")
    assert r.status_code == 413


def test_upload_audio_too_big_413(authed):
    big = OGG_HEADER + b"\x00" * (10 * 1024 * 1024 + 10)
    r = _upload("big.ogg", big, "audio/ogg")
    assert r.status_code == 413


def test_upload_no_auth_401():
    r = client.post(
        "/api/v1/jobs/upload",
        files={"file": ("f.png", PNG_HEADER, "image/png")},
    )
    assert r.status_code == 401


# --- Provider failures ---------------------------------------------------------


def test_upload_provider_failure_503_saves_nothing(authed):
    from integrations.common import IntegrationError

    with (
        patch(
            "integrations.image.extract_text_from_image",
            side_effect=IntegrationError("OCR provider is not configured."),
        ),
        patch("app.api.jobs.analyse_and_store") as mock_pipeline,
    ):
        r = _upload("screenshot.png", PNG_HEADER, "image/png")

    assert r.status_code == 503
    assert r.json() == {"detail": "Could not read the file. Please paste the text instead."}
    # Nothing reached the pipeline (so nothing was saved).
    mock_pipeline.assert_not_called()


def test_upload_empty_transcription_503(authed):
    result = _mock_pipeline_result()
    with (
        patch("integrations.speech.transcribe_audio") as mock_stt,
        patch("app.api.jobs.analyse_and_store", return_value=result) as mock_pipeline,
    ):
        mock_stt.return_value = _normalised("audio", text="   ")
        r = _upload("voice.ogg", OGG_HEADER, "audio/ogg")

    assert r.status_code == 503
    mock_pipeline.assert_not_called()
