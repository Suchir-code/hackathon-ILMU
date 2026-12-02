"""Screenshot -> normalised text.

The OCR provider is an interface so it can be swapped (multimodal model, Google
Vision, Tesseract). The default provider speaks the OpenAI-compatible
chat-completions format with image input; configure via OCR_* env vars.
"""

import base64
import os
from typing import Protocol

import httpx

from integrations.common import IntegrationError, NormalisedInput, http_call, with_retries

MAX_IMAGE_BYTES = 8 * 1024 * 1024


def sniff_mime(data: bytes) -> str | None:
    """Identify PNG/JPEG/WebP from magic bytes (never trust the file extension)."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class OcrAdapter(Protocol):
    name: str

    def read(self, data: bytes, mime: str) -> tuple[str, float | None]: ...


class VisionApiOcr:
    name = "vision-api"
    PROMPT = (
        "Transcribe all text in this chat screenshot or job advertisement exactly as "
        "written, preserving amounts (RM), dates, times and names. Output only the "
        "transcription. Do not add, infer or translate anything."
    )

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float = 30.0,
    ):
        self.base_url = (base_url or os.getenv("OCR_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.getenv("OCR_API_KEY", "")
        self.model = model or os.getenv("OCR_MODEL", "")
        self.timeout = timeout

    def read(self, data: bytes, mime: str) -> tuple[str, float | None]:
        if not (self.base_url and self.api_key and self.model):
            raise IntegrationError("OCR provider is not configured.")
        b64 = base64.b64encode(data).decode()
        body = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": self.PROMPT},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                }
            ],
            "temperature": 0,
        }

        def call() -> httpx.Response:
            return httpx.post(
                f"{self.base_url}/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.timeout,
            )

        resp = with_retries(lambda: http_call(call, "OCR service"))
        try:
            return resp.json()["choices"][0]["message"]["content"].strip(), None
        except (KeyError, IndexError, ValueError, AttributeError) as exc:
            raise IntegrationError("OCR service returned an unexpected response.") from exc


def extract_text_from_image(data: bytes, adapter: OcrAdapter | None = None) -> NormalisedInput:
    """Validate an image and convert it to normalised text. Raises IntegrationError."""
    if not data:
        raise IntegrationError("The image file is empty.")
    if len(data) > MAX_IMAGE_BYTES:
        raise IntegrationError("The image is too large (max 8 MB).")
    mime = sniff_mime(data)
    if mime is None:
        raise IntegrationError("Unsupported image format. Please upload a PNG, JPEG or WebP.")
    adapter = adapter or VisionApiOcr()
    text, confidence = adapter.read(data, mime)
    warnings: list[str] = []
    if len(text) < 10:
        warnings.append("Very little text was found. Please check the screenshot is clear.")
    warnings.append("Text was read automatically. Please check amounts and dates before using it.")
    return NormalisedInput(
        source_type="image",
        normalised_text=text,
        confidence=confidence,
        warnings=warnings,
        provider=adapter.name,
    )
