"""WhatsApp ingest tests (FR-043 to FR-046) — repos and pipeline mocked,
fully offline. Also: phone normalisation formats, log masking, and the
webhook route registration."""

import uuid
from unittest.mock import patch

import pytest

from app.main import app
from app.services.phone import mask_phone, normalise_phone

SENDER = "60123456789"  # Meta format: digits, no "+"


def _normalised(source_type="text", text="Kerja event crew RM120 sehari Sabtu ni"):
    from integrations.common import NormalisedInput

    return NormalisedInput(
        source_type=source_type, normalised_text=text, confidence=None, warnings=[], provider="test"
    )


def _pipeline_payload():
    from decimal import Decimal

    from app.schemas.job import JobFields, RiskAssessment

    return {
        "job_id": str(uuid.uuid4()),
        "fields": JobFields(job_title="Event crew", payment_amount=Decimal("120.00")),
        "missing_fields": ["payment_deadline"],
        "risk_assessment": RiskAssessment(),
    }


def _user_row():
    return {"id": str(uuid.uuid4()), "display_name": "Aina", "whatsapp_phone": SENDER}


def _get_ingest():
    from app.api import webhooks

    # The ingest function only exists when integrations imported successfully.
    assert hasattr(webhooks, "ingest"), "webhooks.ingest missing — integrations not importable"
    return webhooks.ingest


# --- Phone normalisation --------------------------------------------------------


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("+60 12-345 6789", "60123456789"),
        ("+60123456789", "60123456789"),
        ("60123456789", "60123456789"),
        ("0123456789", "60123456789"),  # local 01... -> 60...
        ("012-345 6789", "60123456789"),
        ("60 12-345 6789", "60123456789"),
    ],
)
def test_normalise_phone_formats(raw, expected):
    assert normalise_phone(raw) == expected


def test_mask_phone_keeps_last_4():
    assert mask_phone("60123456789") == "*******6789"
    assert mask_phone("+60 12-345 6789") == "*******6789"
    assert mask_phone("1234") == "1234"
    assert mask_phone("") == ""


# --- Webhook mounting ------------------------------------------------------------


def test_webhook_route_registered():
    """The WhatsApp webhook must be mounted regardless of launch directory
    (main.py prepends the repo root to sys.path)."""
    schema = app.openapi()
    assert "/api/v1/webhooks/whatsapp" in schema["paths"]


# --- Ingest: unknown number ------------------------------------------------------


def test_unknown_number_reply_asks_to_register():
    ingest = _get_ingest()
    with (
        patch("app.api.webhooks.users_repo") as mock_users,
        patch("app.api.webhooks.analyse_and_store") as mock_pipeline,
    ):
        mock_users.get_user_by_whatsapp_phone.return_value = None
        reply = ingest(SENDER, _normalised())

    assert "belum berdaftar" in reply or "isn't registered" in reply
    assert "60123456789" not in reply
    mock_pipeline.assert_not_called()  # nothing analysed for unknown senders


# --- Ingest: known user -----------------------------------------------------------


def test_known_number_creates_job_and_replies_with_summary():
    ingest = _get_ingest()
    user = _user_row()
    payload = _pipeline_payload()
    with (
        patch("app.api.webhooks.users_repo") as mock_users,
        patch("app.api.webhooks.analyse_and_store", return_value=payload) as mock_pipeline,
    ):
        mock_users.get_user_by_whatsapp_phone.return_value = user
        reply = ingest(SENDER, _normalised())

    # The pipeline ran for the right user with source_type whatsapp
    # (WhatsApp text -> stored as whatsapp).
    call = mock_pipeline.call_args
    assert str(call.kwargs["user_id"]) == user["id"]
    assert call.kwargs["source_type"] == "whatsapp"
    # Reply contains the summary pieces and the link.
    assert "Event crew" in reply
    assert "RM120.00" in reply
    assert "1" in reply  # missing count
    assert f"/jobs/{payload['job_id']}" in reply
    assert "no warning signs" in reply or "Tiada tanda bahaya" in reply


def test_known_number_audio_source_keeps_audio_type():
    ingest = _get_ingest()
    with (
        patch("app.api.webhooks.users_repo") as mock_users,
        patch(
            "app.api.webhooks.analyse_and_store", return_value=_pipeline_payload()
        ) as mock_pipeline,
    ):
        mock_users.get_user_by_whatsapp_phone.return_value = _user_row()
        ingest(SENDER, _normalised(source_type="audio"))
    # integrations already converted it; the type is kept as audio.
    assert mock_pipeline.call_args.kwargs["source_type"] == "audio"


def test_known_number_image_source_keeps_image_type():
    ingest = _get_ingest()
    with (
        patch("app.api.webhooks.users_repo") as mock_users,
        patch(
            "app.api.webhooks.analyse_and_store", return_value=_pipeline_payload()
        ) as mock_pipeline,
    ):
        mock_users.get_user_by_whatsapp_phone.return_value = _user_row()
        ingest(SENDER, _normalised(source_type="image"))
    assert mock_pipeline.call_args.kwargs["source_type"] == "image"


def test_warning_signs_flagged_in_reply():
    ingest = _get_ingest()
    from app.schemas.job import AssessmentStatus, RiskAssessment, RiskIndicator

    payload = _pipeline_payload()
    payload["risk_assessment"] = RiskAssessment(
        assessment_status=AssessmentStatus.warning_signs_detected,
        indicators=[RiskIndicator(type="upfront_payment_request", explanation="deposit")],
    )
    with (
        patch("app.api.webhooks.users_repo") as mock_users,
        patch("app.api.webhooks.analyse_and_store", return_value=payload),
    ):
        mock_users.get_user_by_whatsapp_phone.return_value = _user_row()
        reply = ingest(SENDER, _normalised())
    assert "warning signs" in reply or "tanda bahaya" in reply


# --- Log masking -------------------------------------------------------------------


def test_ingest_never_logs_full_phone_or_text(caplog):
    ingest = _get_ingest()
    message_text = "SECRET job text with IC 990101-14-5678 should not appear"
    with (
        caplog.at_level("INFO"),
        patch("app.api.webhooks.users_repo") as mock_users,
        patch("app.api.webhooks.analyse_and_store", return_value=_pipeline_payload()),
    ):
        mock_users.get_user_by_whatsapp_phone.return_value = _user_row()
        ingest(SENDER, _normalised(text=message_text))

    for record in caplog.records:
        assert "60123456789" not in record.getMessage()
        assert "6012345" not in record.getMessage()
        assert message_text not in record.getMessage()
        assert "SECRET" not in record.getMessage()


def test_unknown_number_log_is_masked(caplog):
    ingest = _get_ingest()
    with (
        caplog.at_level("INFO"),
        patch("app.api.webhooks.users_repo") as mock_users,
        patch("app.api.webhooks.analyse_and_store"),
    ):
        mock_users.get_user_by_whatsapp_phone.return_value = None
        ingest(SENDER, _normalised())
    for record in caplog.records:
        assert "60123456789" not in record.getMessage()
        assert "6789" in record.getMessage() or record.getMessage() == ""
