"""Voice note -> normalised text via an OpenAI-compatible /audio/transcriptions API.

Known limitation: dialect speech and code-switching (Manglish) can be transcribed
wrongly, especially amounts and times. Output always carries a review warning.
"""

import os
from typing import Protocol

import httpx

from integrations.common import IntegrationError, NormalisedInput, http_call, with_retries

MAX_AUDIO_BYTES = 16 * 1024 * 1024


class SpeechAdapter(Protocol):
    name: str

    def transcribe(self, data: bytes, filename: str, mime: str) -> str: ...


class WhisperApiSpeech:
    name = "whisper-api"

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        language: str | None = None,
        timeout: float = 60.0,
    ):
        self.base_url = (base_url or os.getenv("STT_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.getenv("STT_API_KEY", "")
        self.model = model or os.getenv("STT_MODEL", "")
        self.language = language or os.getenv("STT_LANGUAGE", "ms")
        self.timeout = timeout

    def transcribe(self, data: bytes, filename: str, mime: str) -> str:
        if not (self.base_url and self.api_key and self.model):
            raise IntegrationError("Speech-to-text provider is not configured.")

        def call() -> httpx.Response:
            return httpx.post(
                f"{self.base_url}/audio/transcriptions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                data={"model": self.model, "language": self.language},
                files={"file": (filename, data, mime)},
                timeout=self.timeout,
            )

        resp = with_retries(lambda: http_call(call, "Speech service"))
        try:
            return resp.json()["text"].strip()
        except (KeyError, ValueError, AttributeError) as exc:
            raise IntegrationError("Speech service returned an unexpected response.") from exc


def transcribe_audio(
    data: bytes,
    filename: str = "voice.ogg",
    mime: str = "audio/ogg",
    adapter: SpeechAdapter | None = None,
) -> NormalisedInput:
    if not data:
        raise IntegrationError("The audio file is empty.")
    if len(data) > MAX_AUDIO_BYTES:
        raise IntegrationError("The audio is too long (max 16 MB).")
    adapter = adapter or WhisperApiSpeech()
    text = adapter.transcribe(data, filename, mime)
    warnings = [
        "Voice was transcribed automatically and may contain errors. "
        "Check amounts, dates and times before using it."
    ]
    if not text:
        warnings.append("No speech was detected.")
    return NormalisedInput(
        source_type="audio",
        normalised_text=text,
        confidence=None,
        warnings=warnings,
        provider=adapter.name,
    )
