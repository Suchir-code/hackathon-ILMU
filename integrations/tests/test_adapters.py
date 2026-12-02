"""Image and speech adapter tests, plus retry behaviour. Providers are faked."""

import pytest

from integrations.common import IntegrationError, with_retries
from integrations.image import extract_text_from_image
from integrations.speech import transcribe_audio

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


class FakeOcr:
    name = "fake-ocr"

    def __init__(self, text="Upah RM150, Sabtu ini"):
        self.text = text

    def read(self, data, mime):
        return self.text, 0.9


class FakeStt:
    name = "fake-stt"

    def transcribe(self, data, filename, mime):
        return "upah seratus lima puluh ringgit"


def test_image_to_normalised_input():
    out = extract_text_from_image(PNG, adapter=FakeOcr())
    assert out.source_type == "image"
    assert "RM150" in out.normalised_text
    assert out.provider == "fake-ocr"
    assert any("check amounts" in w for w in out.warnings)


def test_image_rejects_unsupported_format():
    with pytest.raises(IntegrationError, match="Unsupported image format"):
        extract_text_from_image(b"GIF89a....", adapter=FakeOcr())


def test_image_rejects_empty_and_oversized():
    with pytest.raises(IntegrationError, match="empty"):
        extract_text_from_image(b"", adapter=FakeOcr())
    with pytest.raises(IntegrationError, match="too large"):
        extract_text_from_image(PNG + b"0" * (8 * 1024 * 1024), adapter=FakeOcr())


def test_image_with_little_text_warns():
    out = extract_text_from_image(PNG, adapter=FakeOcr(text="hi"))
    assert any("Very little text" in w for w in out.warnings)


def test_unconfigured_ocr_is_controlled_error(monkeypatch):
    for var in ("OCR_BASE_URL", "OCR_API_KEY", "OCR_MODEL"):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(IntegrationError, match="not configured"):
        extract_text_from_image(PNG)


def test_audio_to_normalised_input_always_warns():
    out = transcribe_audio(b"audio-bytes", adapter=FakeStt())
    assert out.source_type == "audio"
    assert out.normalised_text.startswith("upah")
    assert any("may contain errors" in w for w in out.warnings)


def test_audio_rejects_empty():
    with pytest.raises(IntegrationError, match="empty"):
        transcribe_audio(b"", adapter=FakeStt())


def test_retries_only_retryable_errors():
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise IntegrationError("503", retryable=True)
        return "ok"

    assert with_retries(flaky, sleep=lambda s: None) == "ok"
    assert calls["n"] == 3


def test_non_retryable_error_not_retried():
    calls = {"n": 0}

    def bad():
        calls["n"] += 1
        raise IntegrationError("400", retryable=False)

    with pytest.raises(IntegrationError):
        with_retries(bad, sleep=lambda s: None)
    assert calls["n"] == 1


def test_retries_give_up_after_limit():
    calls = {"n": 0}

    def down():
        calls["n"] += 1
        raise IntegrationError("503", retryable=True)

    with pytest.raises(IntegrationError):
        with_retries(down, attempts=3, sleep=lambda s: None)
    assert calls["n"] == 3
