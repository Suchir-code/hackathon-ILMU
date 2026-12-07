"""AI adapter tests — fully offline.

ai_engine is not installed in this environment, so these tests inject a stub
package into sys.modules to exercise the adapter's lazy-import logic: the
factory path, the MockAIProvider fallback, the error mapping, and the
not-installed path (stub removed -> ImportError).
"""

import sys
import types
from unittest.mock import patch

import pytest
from fastapi import HTTPException


class _StubJobFields:
    """Shape-compatible stand-in for ai_engine.schemas.JobFields."""

    def __init__(self, payload):
        self._payload = payload

    def as_backend_payload(self):
        return self._payload


def _set_mock_mode(monkeypatch, value: bool):
    """Patch the *cached* Settings instance (get_settings is lru_cached)."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "use_mock_ai", value, raising=False)


def _install_ai_engine(monkeypatch, factory=None, provider=None, exceptions=None):
    """Install a stub ai_engine package into sys.modules.

    factory: callable placed at ai_engine.providers.get_provider (or None to omit)
    provider: the instance the factory (or fallback) should produce
    exceptions: dict of class names -> classes to register in ai_engine.exceptions
    """
    exceptions = exceptions or {}
    provider = provider or _FailingProvider()

    providers_mod = types.ModuleType("ai_engine.providers")
    providers_mod.MockAIProvider = _FallbackProvider
    if factory is not None:
        providers_mod.get_provider = factory
    if provider is not None:
        providers_mod._instance = provider

    exceptions_mod = types.ModuleType("ai_engine.exceptions")
    for name, cls in exceptions.items():
        setattr(exceptions_mod, name, cls)

    ai_engine_mod = types.ModuleType("ai_engine")
    ai_engine_mod.providers = providers_mod
    ai_engine_mod.exceptions = exceptions_mod

    monkeypatch.setitem(sys.modules, "ai_engine", ai_engine_mod)
    monkeypatch.setitem(sys.modules, "ai_engine.providers", providers_mod)
    monkeypatch.setitem(sys.modules, "ai_engine.exceptions", exceptions_mod)
    return provider


class InvalidInputError(Exception):
    pass


class ProviderError(Exception):
    pass


class _FailingProvider:
    def extract_job_information(self, text, today=None):
        raise AssertionError("stub provider was called unexpectedly")


class _FallbackProvider:
    def extract_job_information(self, text, today=None):
        return _StubJobFields({"job_title": "from fallback"})


def _valid_payload():
    return {
        "job_title": "Event crew",
        "job_description": "Setup",
        "hiring_party": "Faiz Events",
        "payment_amount": "120.00",
        "payment_unit": "day",
        "payment_method": "bank_transfer",
        "currency": "MYR",
    }


# --- Mock mode ---------------------------------------------------------------


def test_mock_mode_never_touches_ai_engine(monkeypatch):
    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, True)
    # Even with no ai_engine module and no provider, extract works.
    result = ai_adapter.extract("any text")
    assert result.job_title == "Event crew for a wedding"


def test_get_provider_returns_none_in_mock_mode(monkeypatch):
    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, True)
    assert ai_adapter.get_provider() is None


# --- Provider selection ------------------------------------------------------


def test_factory_used_when_present(monkeypatch):
    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, False)
    calls = {"count": 0}

    class _Provider:
        def extract_job_information(self, text, today=None):
            calls["count"] += 1
            return _StubJobFields(_valid_payload())

    provider = _Provider()
    factory_kwargs = {}

    def factory(**kwargs):
        factory_kwargs.update(kwargs)
        return provider

    _install_ai_engine(monkeypatch, factory=factory, provider=provider)
    assert ai_adapter.get_provider() is provider
    # The factory is asked for a REAL provider (fail closed on mock config).
    assert factory_kwargs == {"require_real": True}
    result = ai_adapter.extract("some job text")
    assert result.job_title == "Event crew"
    assert calls["count"] == 1


def test_missing_factory_raises_ai_engine_not_installed(monkeypatch):
    """No get_provider on ai_engine.providers -> AIEngineNotInstalled (no
    MockAIProvider fallback). extract() maps it to 503."""
    from fastapi import HTTPException as _HTTPException

    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, False)
    _install_ai_engine(monkeypatch, factory=None)  # no get_provider attribute
    with pytest.raises(ai_adapter.AIEngineNotInstalled):
        ai_adapter.get_provider()
    with pytest.raises(_HTTPException) as exc_info:
        ai_adapter.extract("some job text")
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "AI service is unavailable. Please try again."


def test_ai_engine_not_installed_is_controlled(monkeypatch):
    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, False)
    # Ensure ai_engine is genuinely unimportable.
    monkeypatch.setitem(sys.modules, "ai_engine", None)
    with pytest.raises(ai_adapter.AIEngineNotInstalled):
        ai_adapter.get_provider()


# --- Error mapping -----------------------------------------------------------


def _adapter_with_provider(monkeypatch, provider):
    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, False)
    _install_ai_engine(
        monkeypatch,
        factory=lambda **_kwargs: provider,
        provider=provider,
        exceptions={"InvalidInputError": InvalidInputError, "ProviderError": ProviderError},
    )
    return ai_adapter


def test_invalid_input_error_maps_to_422(monkeypatch):
    class _Provider:
        def extract_job_information(self, text, today=None):
            raise InvalidInputError("text is empty")

    adapter = _adapter_with_provider(monkeypatch, _Provider())
    with pytest.raises(HTTPException) as exc_info:
        adapter.extract("job text")
    assert exc_info.value.status_code == 422
    assert "text is empty" in exc_info.value.detail


def test_provider_error_maps_to_503(monkeypatch):
    class _Provider:
        def extract_job_information(self, text, today=None):
            raise ProviderError("engine down")

    adapter = _adapter_with_provider(monkeypatch, _Provider())
    with pytest.raises(HTTPException) as exc_info:
        adapter.extract("job text")
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "AI service is unavailable. Please try again."


def test_timeout_maps_to_503(monkeypatch):
    import threading

    class _HangingProvider:
        def extract_job_information(self, text, today=None):
            threading.Event().wait(5)  # longer than the test timeout below
            return _StubJobFields(_valid_payload())

    adapter = _adapter_with_provider(monkeypatch, _HangingProvider())
    with (
        patch.object(adapter, "PROVIDER_TIMEOUT_SECONDS", 0.2),
        pytest.raises(HTTPException) as exc_info,
    ):
        adapter.extract("job text")
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "AI service is unavailable. Please try again."


def test_invalid_output_maps_to_502(monkeypatch):
    class _Provider:
        def extract_job_information(self, text, today=None):
            return _StubJobFields({"job_title": "ok", "payment_amount": "not-a-number"})

    adapter = _adapter_with_provider(monkeypatch, _Provider())
    with pytest.raises(HTTPException) as exc_info:
        adapter.extract("job text")
    assert exc_info.value.status_code == 502
    assert exc_info.value.detail == "AI returned an invalid response."


def test_non_dict_payload_without_as_backend_payload_maps_to_502(monkeypatch):
    class _Provider:
        def extract_job_information(self, text, today=None):
            return "just a string"  # neither dict nor as_backend_payload()

    adapter = _adapter_with_provider(monkeypatch, _Provider())
    with pytest.raises(HTTPException) as exc_info:
        adapter.extract("job text")
    assert exc_info.value.status_code == 502


def test_unknown_exception_maps_to_503(monkeypatch):
    class _Provider:
        def extract_job_information(self, text, today=None):
            raise RuntimeError("surprise")

    adapter = _adapter_with_provider(monkeypatch, _Provider())
    with pytest.raises(HTTPException) as exc_info:
        adapter.extract("job text")
    assert exc_info.value.status_code == 503


# --- today passthrough -------------------------------------------------------


def test_today_is_passed_to_provider(monkeypatch):
    seen = {}

    class _Provider:
        def extract_job_information(self, text, today=None):
            seen["today"] = today
            return _StubJobFields(_valid_payload())

    adapter = _adapter_with_provider(monkeypatch, _Provider())
    adapter.extract("job text", today="2026-12-03")
    assert seen["today"] == "2026-12-03"


def test_today_kuala_lumpur_format():
    from app.services.ai_adapter import today_kuala_lumpur

    value = today_kuala_lumpur()
    import re

    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)


def test_ai_engine_not_installed_in_extract_maps_to_503(monkeypatch, caplog):
    """get_provider() raising AIEngineNotInstalled must surface as 503, not 500."""
    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, False)
    monkeypatch.setitem(sys.modules, "ai_engine", None)  # unimportable

    with caplog.at_level("ERROR"), pytest.raises(HTTPException) as exc_info:
        ai_adapter.extract("job text")

    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "AI service is unavailable. Please try again."
    assert "ai_engine not installed" in caplog.text
    assert "USE_MOCK_AI=true or install ai_engine" in caplog.text


# --- Fail-closed: real AI required but provider is mock ------------------------


class ProviderConfigurationError(ProviderError):
    """ai_engine raises this (a ProviderError subclass) when a mock provider
    is configured but real AI was requested."""


def test_provider_configuration_error_maps_to_503(monkeypatch):
    """USE_MOCK_AI=false + AI_ENGINE_PROVIDER=mock: the factory raises
    ProviderConfigurationError during get_provider(); extract() must map it
    to 503, never silently return mock data."""
    from fastapi import HTTPException as _HTTPException

    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, False)

    def factory(**_kwargs):
        raise ProviderConfigurationError(
            "AI_ENGINE_PROVIDER is 'mock' but a real provider is required"
        )

    _install_ai_engine(
        monkeypatch,
        factory=factory,
        exceptions={"InvalidInputError": InvalidInputError, "ProviderError": ProviderError},
    )
    with pytest.raises(_HTTPException) as exc_info:
        ai_adapter.extract("job text")
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "AI service is unavailable. Please try again."


def test_provider_configuration_error_never_leaks_key(monkeypatch, caplog):
    """The log line records the error type only, never the message (which
    could echo a mis-pasted API key)."""
    from fastapi import HTTPException as _HTTPException

    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, False)
    secret_fragment = "sk-ILMU-super-secret-value"

    def factory(**_kwargs):
        raise ProviderConfigurationError(f"bad key {secret_fragment}")

    _install_ai_engine(
        monkeypatch,
        factory=factory,
        exceptions={"InvalidInputError": InvalidInputError, "ProviderError": ProviderError},
    )
    with caplog.at_level("WARNING"), pytest.raises(_HTTPException):
        ai_adapter.extract("job text")
    for record in caplog.records:
        assert secret_fragment not in record.getMessage()


def test_get_provider_passes_require_real(monkeypatch):
    """The factory must be called with require_real=True so ai_engine can
    fail closed on a mock provider configuration."""
    from app.services import ai_adapter

    _set_mock_mode(monkeypatch, False)
    seen = {}

    class _Provider:
        def extract_job_information(self, text, today=None):
            return _StubJobFields(_valid_payload())

    provider = _Provider()

    def factory(**kwargs):
        seen.update(kwargs)
        return provider

    _install_ai_engine(monkeypatch, factory=factory, provider=provider)
    built = ai_adapter.get_provider()
    assert built is provider
    assert seen == {"require_real": True}


def test_provider_error_logs_type_and_status_only(monkeypatch, caplog):
    """A 503 must be diagnosable from the logs without echoing the message."""

    class _Rejecting:
        def extract_job_information(self, text, today=None):
            raise ProviderError("ILMU request failed with HTTP 404. secret-detail")

    ai_adapter = _adapter_with_provider(monkeypatch, _Rejecting())
    with caplog.at_level("WARNING"), pytest.raises(HTTPException):
        ai_adapter.extract("Upah RM85")

    assert "ai_provider_error type=ProviderError upstream_status=404" in caplog.text
    assert "secret-detail" not in caplog.text


def test_rejected_ai_reply_logs_stage_and_codes(monkeypatch, caplog):
    class _Rejected(ProviderError):
        failure_stage = "response_schema_validation"
        validation_codes = ("pydantic_validation",)

    class _Provider:
        def extract_job_information(self, text, today=None):
            raise _Rejected("bad reply")

    adapter = _adapter_with_provider(monkeypatch, _Provider())
    with caplog.at_level("WARNING"), pytest.raises(HTTPException):
        adapter.extract("job text")

    expected = "ai_rejected_reply stage=response_schema_validation codes=pydantic_validation"
    assert expected in caplog.text
