"""WhatsApp webhook tests: signature, verification, duplicates, failures (E2E-016, E2E-015).

No network: the WhatsApp client and ingest handler are fakes.
"""

import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from integrations.common import IntegrationError, NormalisedInput
from integrations.whatsapp import MemoryDedupeStore, create_whatsapp_router
from integrations.whatsapp.security import sign

SECRET = "test-app-secret"
VERIFY = "test-verify-token"


class FakeClient:
    def __init__(self, fail_send=False):
        self.sent: list[tuple[str, str]] = []
        self.fail_send = fail_send

    def send_text(self, to, body):
        if self.fail_send:
            raise IntegrationError("WhatsApp send returned HTTP 500", retryable=True)
        self.sent.append((to, body))

    def download_media(self, media_id):
        return b"not-an-image", "image/png"


def _payload(message_id="wamid.1", text="Sabtu ni boleh setup event? Upah RM150"):
    return {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {
                                    "id": message_id,
                                    "from": "60123456789",
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ]
                        }
                    }
                ]
            }
        ]
    }


def _build(handler=None, client=None):
    calls: list[NormalisedInput] = []

    def default_handler(sender, data):
        calls.append(data)
        return "ok"

    client = client or FakeClient()
    app = FastAPI()
    app.include_router(
        create_whatsapp_router(
            handler=handler or default_handler,
            dedupe=MemoryDedupeStore(),
            client=client,
            app_secret=SECRET,
            verify_token=VERIFY,
        ),
        prefix="/api/v1",
    )
    return TestClient(app), client, calls


def _post(tc, payload, secret=SECRET):
    body = json.dumps(payload).encode()
    return tc.post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={"X-Hub-Signature-256": sign(secret, body), "Content-Type": "application/json"},
    )


def test_verification_challenge_returned():
    tc, _, _ = _build()
    r = tc.get(
        "/api/v1/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": VERIFY, "hub.challenge": "12345"},
    )
    assert r.status_code == 200
    assert r.text == "12345"


def test_verification_rejects_wrong_token():
    tc, _, _ = _build()
    r = tc.get(
        "/api/v1/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "nope", "hub.challenge": "1"},
    )
    assert r.status_code == 403


def test_bad_signature_rejected_and_not_processed():
    tc, client, calls = _build()
    r = _post(tc, _payload(), secret="wrong-secret")
    assert r.status_code == 403
    assert calls == []
    assert client.sent == []


def test_missing_signature_rejected():
    tc, _, calls = _build()
    r = tc.post("/api/v1/webhooks/whatsapp", json=_payload())
    assert r.status_code == 403
    assert calls == []


def test_text_message_is_handled_and_replied():
    tc, client, calls = _build()
    r = _post(tc, _payload())
    assert r.status_code == 200
    assert len(calls) == 1
    assert calls[0].source_type == "text"
    assert "RM150" in calls[0].normalised_text
    assert client.sent == [("60123456789", "ok")]


def test_duplicate_event_processed_once():
    tc, client, calls = _build()
    _post(tc, _payload(message_id="wamid.dup"))
    _post(tc, _payload(message_id="wamid.dup"))
    assert len(calls) == 1
    assert len(client.sent) == 1


def test_status_updates_and_malformed_entries_ignored():
    tc, client, calls = _build()
    payload = {"entry": [{"changes": [{"value": {"statuses": [{"id": "x"}]}}, {"value": None}]}]}
    assert _post(tc, payload).status_code == 200
    assert calls == [] and client.sent == []


def test_handler_crash_returns_polite_reply_not_500():
    def boom(sender, data):
        raise RuntimeError("backend down")

    tc, client, _ = _build(handler=boom)
    r = _post(tc, _payload())
    assert r.status_code == 200
    assert len(client.sent) == 1
    assert "Maaf" in client.sent[0][1]


def test_invalid_image_gets_clear_reply():
    payload = _payload()
    payload["entry"][0]["changes"][0]["value"]["messages"][0] = {
        "id": "wamid.img",
        "from": "60123456789",
        "type": "image",
        "image": {"id": "media-1", "mime_type": "image/png"},
    }
    tc, client, calls = _build()
    assert _post(tc, payload).status_code == 200
    assert calls == []
    assert "Unsupported image format" in client.sent[0][1]


def test_unsupported_message_type_gets_reply():
    payload = _payload()
    payload["entry"][0]["changes"][0]["value"]["messages"][0] = {
        "id": "wamid.sticker",
        "from": "60123456789",
        "type": "sticker",
    }
    tc, client, calls = _build()
    _post(tc, payload)
    assert calls == []
    assert "Maaf" in client.sent[0][1]


def test_send_failure_does_not_break_webhook():
    tc, _, calls = _build(client=FakeClient(fail_send=True))
    assert _post(tc, _payload()).status_code == 200
    assert len(calls) == 1
