"""Thin WhatsApp Cloud API client: send replies and download media (SRS FR-045, FR-046)."""

import os

import httpx

from integrations.common import IntegrationError, http_call, with_retries

GRAPH_BASE = "https://graph.facebook.com"
MAX_MEDIA_BYTES = 16 * 1024 * 1024


class WhatsAppClient:
    def __init__(
        self,
        token: str | None = None,
        phone_number_id: str | None = None,
        api_version: str | None = None,
        timeout: float = 20.0,
    ):
        self.token = token or os.getenv("WHATSAPP_TOKEN", "")
        self.phone_number_id = phone_number_id or os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
        self.version = api_version or os.getenv("WHATSAPP_API_VERSION", "v21.0")
        self.timeout = timeout

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def _require_config(self) -> None:
        if not (self.token and self.phone_number_id):
            raise IntegrationError("WhatsApp is not configured.")

    def send_text(self, to: str, body: str) -> None:
        self._require_config()
        url = f"{GRAPH_BASE}/{self.version}/{self.phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body[:4096], "preview_url": False},
        }
        with_retries(
            lambda: http_call(
                lambda: httpx.post(url, json=payload, headers=self._headers, timeout=self.timeout),
                "WhatsApp send",
            )
        )

    def download_media(self, media_id: str) -> tuple[bytes, str]:
        """Two-step fetch: resolve the media URL, then download. Returns (bytes, mime)."""
        self._require_config()
        meta_url = f"{GRAPH_BASE}/{self.version}/{media_id}"
        meta = with_retries(
            lambda: http_call(
                lambda: httpx.get(meta_url, headers=self._headers, timeout=self.timeout),
                "WhatsApp media lookup",
            )
        ).json()
        url, mime = meta.get("url"), meta.get("mime_type", "application/octet-stream")
        if not url:
            raise IntegrationError("WhatsApp media lookup returned no URL.")
        size = meta.get("file_size")
        if isinstance(size, int) and size > MAX_MEDIA_BYTES:
            raise IntegrationError("The attachment is too large.")
        data = with_retries(
            lambda: http_call(
                lambda: httpx.get(url, headers=self._headers, timeout=self.timeout),
                "WhatsApp media download",
            )
        ).content
        if len(data) > MAX_MEDIA_BYTES:
            raise IntegrationError("The attachment is too large.")
        return data, mime
