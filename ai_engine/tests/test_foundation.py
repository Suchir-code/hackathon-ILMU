"""Offline tests for the AI engine foundation."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from ai_engine import JobFields, MockAIProvider
from ai_engine.config import AISettings
from ai_engine.exceptions import InvalidInputError, ProviderConfigurationError, ProviderError
from ai_engine.providers import get_provider
from ai_engine.providers.base import AIProvider
from ai_engine.schemas import PaymentMethod, PaymentUnit


def test_package_imports_and_provider_implements_interface():
    provider = MockAIProvider()
    assert isinstance(provider, AIProvider)


def test_configuration_loads_environment_and_keeps_key_secret(monkeypatch):
    monkeypatch.setenv("AI_ENGINE_PROVIDER", "mock")
    monkeypatch.setenv("AI_ENGINE_ILMU_API_KEY", "do-not-print")
    settings = AISettings(_env_file=None)
    assert settings.provider == "mock"
    assert settings.ilmu_api_key is not None
    assert "do-not-print" not in str(settings)


def test_mock_provider_is_deterministic_and_has_backend_fields():
    provider = MockAIProvider()
    first = provider.extract_job_information("some job text", today="2026-12-01")
    second = provider.extract_job_information("different text")
    assert first == second
    assert first.payment_amount == Decimal("120")
    assert first.payment_unit is PaymentUnit.day
    assert first.payment_method is PaymentMethod.bank_transfer
    assert first.hiring_party == "Encik Faiz (Faiz Events)"
    assert first.uncertain_fields == ["payment_deadline"]
    payload = first.as_backend_payload()
    assert set(payload) == set(JobFields.model_fields)
    assert payload["payment_amount"] == "120.00"
    assert payload["start_time"] == "08:00"
    assert payload["end_time"] == "18:00"
    assert payload["work_date"] == "2026-12-13"
    assert payload["payment_deadline"] is None


def test_backend_provider_entry_point_uses_configured_factory(monkeypatch):
    monkeypatch.setattr(
        "ai_engine.providers.get_settings",
        lambda: AISettings(_env_file=None, provider="mock"),
    )
    provider = get_provider()
    assert isinstance(provider, MockAIProvider)
    # The backend passes the optional reference date positionally.
    result = provider.extract_job_information("job text", "2026-12-01")
    assert isinstance(result, JobFields)


def test_real_inference_request_cannot_use_mock_provider():
    with pytest.raises(ProviderConfigurationError, match="(?i)real AI inference"):
        get_provider(AISettings(_env_file=None, provider="mock"), require_real=True)


def test_schema_validates_values_and_rejects_invalid_contract_values():
    fields = JobFields.model_validate({"payment_amount": "120.50", "payment_unit": "day"})
    assert fields.payment_amount == Decimal("120.50")
    assert fields.payment_unit is PaymentUnit.day
    with pytest.raises(ValidationError):
        JobFields.model_validate({"payment_amount": "RM120"})
    with pytest.raises(ValidationError):
        JobFields.model_validate({"unexpected": "value"})


@pytest.mark.parametrize("value", ["", "  ", None, 12])
def test_mock_provider_rejects_invalid_input(value):
    with pytest.raises(InvalidInputError):
        MockAIProvider().extract_job_information(value)  # type: ignore[arg-type]


def test_provider_errors_have_controlled_base_class():
    class FailingProvider(AIProvider):
        def extract_job_information(self, text: str, today: str | None = None) -> JobFields:
            raise ProviderError("Provider unavailable.")

    with pytest.raises(ProviderError, match="Provider unavailable"):
        FailingProvider().extract_job_information("valid input")
