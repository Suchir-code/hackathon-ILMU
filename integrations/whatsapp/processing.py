"""Turn one inbound WhatsApp message into a NormalisedInput and hand it to the backend.

The backend owns all state. It supplies an IngestHandler; this module never
touches agreement records.
"""

import logging
import threading
from typing import Protocol

from integrations.common import IntegrationError, NormalisedInput
from integrations.image import extract_text_from_image
from integrations.speech import transcribe_audio
from integrations.whatsapp.client import WhatsAppClient
from integrations.whatsapp.models import InboundMessage

logger = logging.getLogger("dahjanji.whatsapp")

MSG_UNSUPPORTED = (
    "Maaf, saya hanya boleh baca teks, gambar skrin dan nota suara. "
    "Sorry, I can only read text, screenshots and voice notes."
)
MSG_FAILED = (
    "Maaf, ada masalah memproses mesej anda. Sila cuba lagi atau guna aplikasi web. "
    "Sorry, something went wrong. Please try again or use the web app."
)


class IngestHandler(Protocol):
    """Implemented by the backend. Returns the reply text to send to the worker."""

    def __call__(self, sender: str, data: NormalisedInput) -> str: ...


class DedupeStore(Protocol):
    def seen_before(self, message_id: str) -> bool:
        """Atomically record message_id; return True if it was already recorded."""


class MemoryDedupeStore:
    """Process-local store. Replace with a DB-backed store for multi-instance deploys."""

    def __init__(self, max_items: int = 10_000):
        self._seen: dict[str, None] = {}
        self._max = max_items
        self._lock = threading.Lock()

    def seen_before(self, message_id: str) -> bool:
        with self._lock:
            if message_id in self._seen:
                return True
            self._seen[message_id] = None
            if len(self._seen) > self._max:
                self._seen.pop(next(iter(self._seen)))
            return False


def process_message(
    msg: InboundMessage,
    *,
    client: WhatsAppClient,
    handler: IngestHandler,
    dedupe: DedupeStore,
) -> None:
    """Process one message end to end. Never raises: failures become a polite reply."""
    if dedupe.seen_before(msg.message_id):
        logger.info("duplicate_event ignored message_id=%s", msg.message_id)
        return
    try:
        reply = _handle(msg, client, handler)
    except IntegrationError as exc:
        logger.error("integration_error kind=%s detail=%s", msg.kind, exc.message)
        reply = exc.message if not exc.retryable else MSG_FAILED
    except Exception:  # noqa: BLE001 - last-resort guard, must not crash the worker
        logger.exception("whatsapp_processing_failed kind=%s", msg.kind)
        reply = MSG_FAILED
    try:
        client.send_text(msg.sender, reply)
    except IntegrationError as exc:
        logger.error("reply_failed detail=%s", exc.message)


def _handle(msg: InboundMessage, client: WhatsAppClient, handler: IngestHandler) -> str:
    if msg.kind == "text" and msg.text:
        data = NormalisedInput(source_type="text", normalised_text=msg.text, provider="whatsapp")
    elif msg.kind == "image" and msg.media_id:
        raw, _ = client.download_media(msg.media_id)
        data = extract_text_from_image(raw)
    elif msg.kind == "audio" and msg.media_id:
        raw, mime = client.download_media(msg.media_id)
        data = transcribe_audio(raw, mime=mime)
    else:
        return MSG_UNSUPPORTED
    return handler(msg.sender, data)
