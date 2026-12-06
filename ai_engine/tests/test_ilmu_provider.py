"""Offline tests for ILMU transport, validation, and provider selection."""

import json
from decimal import Decimal

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from ai_engine.config import AISettings
from ai_engine.exceptions import (
    AuthenticationError,
    ProviderConfigurationError,
    ProviderRequestError,
    ProviderResponseError,
    ProviderTimeoutError,
    RateLimitError,
)
from ai_engine.factory import create_provider
from ai_engine.providers import get_provider
from ai_engine.providers.base import AIProvider
from ai_engine.providers.ilmu import IlmuProvider
from ai_engine.providers.mock import MockAIProvider
from ai_engine.schemas import JobFields


@pytest.fixture(autouse=True)
def isolate_proxy_environment(monkeypatch):
    """Keep local provider-construction tests independent of workstation proxies."""
    for name in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    ):
        monkeypatch.delenv(name, raising=False)


def settings(**overrides) -> AISettings:
    base = {
        "provider": "ilmu",
        "ilmu_api_key": SecretStr("sk-test-secret"),
        "max_retries": 1,
    }
    return AISettings(_env_file=None, **(base | overrides))


def job_fields_json() -> str:
    fields = JobFields(
        job_title="Crew",
        payment_amount=Decimal("120.50"),
        payment_unit="day",
        source_quotes={"payment_amount": "RM120.50 sehari"},
    )
    return fields.model_dump_json()


def completion_response(content: str, status_code: int = 200, headers=None) -> httpx.Response:
    body = {"choices": [{"message": {"role": "assistant", "content": content}}]}
    return httpx.Response(status_code, json=body, headers=headers)


def make_provider(handler, config: AISettings | None = None) -> IlmuProvider:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return IlmuProvider(config or settings(), client)


def test_factory_selects_both_providers_and_preserves_shared_interface():
    assert isinstance(create_provider(AISettings(_env_file=None)), MockAIProvider)
    live = create_provider(settings())
    assert isinstance(live, IlmuProvider)
    assert isinstance(live, AIProvider)


def test_factory_rejects_ilmu_without_credentials():
    with pytest.raises(ProviderConfigurationError, match="AI_ENGINE_ILMU_API_KEY"):
        create_provider(AISettings(_env_file=None, provider="ilmu"))


def test_public_provider_entry_point_selects_ilmu_and_fails_without_key():
    configured = settings()
    assert isinstance(get_provider(configured, require_real=True), IlmuProvider)
    with pytest.raises(ProviderConfigurationError, match="AI_ENGINE_ILMU_API_KEY"):
        get_provider(AISettings(_env_file=None, provider="ilmu"), require_real=True)


def test_success_parses_contract_and_constructs_documented_request():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["Authorization"]
        seen["no_capture"] = request.headers["X-ILMU-No-Capture"]
        seen["payload"] = json.loads(request.content)
        return completion_response(job_fields_json())

    result = make_provider(handler).extract_job_information("Masked job post", today="2026-12-01")
    assert result.payment_amount == Decimal("120.50")
    assert seen["url"] == "https://api.ilmu.ai/v1/chat/completions"
    assert seen["auth"] == "Bearer sk-test-secret"
    assert seen["no_capture"] == "true"
    assert seen["payload"]["model"] == "ilmu-mini-v3.3"
    assert seen["payload"]["response_format"] == {"type": "json_object"}
    assert seen["payload"]["messages"][-1]["content"] == "Masked job post"
    assert seen["payload"]["messages"][1]["content"] == "Reference date: 2026-12-01."


@pytest.mark.parametrize(
    "quotes",
    [
        {"payment_amount": "RM150 per day", "start_time": "9 pagi"},
        {},
    ],
)
def test_source_quotes_dictionary_is_valid_and_associations_are_preserved(quotes):
    payload = JobFields(source_quotes=quotes).model_dump_json()
    provider = make_provider(lambda request: completion_response(payload))

    result = provider.extract_job_information("synthetic input")

    assert result.source_quotes == quotes


def test_extraction_prompt_requires_source_quotes_object_not_array():
    captured = {}
    provider = make_provider(
        lambda request: (
            captured.update(json.loads(request.content)),
            completion_response(job_fields_json()),
        )[1]
    )

    provider.extract_job_information("synthetic input")
    prompt = captured["messages"][0]["content"]

    assert "source_quotes MUST be a JSON" in prompt
    assert "never an array" in prompt
    assert '"source_quotes":{"payment_amount":"RM150 per day"' in prompt
    assert 'return {"source_quotes":{}}' in prompt


def test_actual_source_quotes_array_failure_is_rejected_without_repair_or_retry():
    invalid = JobFields().model_dump(mode="json")
    invalid["source_quotes"] = ["RM150 per day", "9 pagi"]
    calls = []
    provider = make_provider(
        lambda request: (calls.append(request), completion_response(json.dumps(invalid)))[1]
    )

    with pytest.raises(ProviderResponseError, match="failed JobFields validation") as exc_info:
        provider.extract_job_information("synthetic input")

    assert len(calls) == 1
    assert "RM150 per day" not in str(exc_info.value)
    assert "9 pagi" not in str(exc_info.value)

    diagnostic_provider = make_provider(lambda request: completion_response(json.dumps(invalid)))
    with pytest.raises(ProviderResponseError) as diagnostic_error:
        diagnostic_provider.extract_job_information("synthetic input", diagnostic=True)
    diagnostic = str(diagnostic_error.value)
    assert '"loc": ["source_quotes"]' in diagnostic
    assert '"type": "dict_type"' in diagnostic
    assert '"expected_field_type": "dict[str, str]"' in diagnostic
    assert '"source_quotes": "array"' in diagnostic
    assert "RM150 per day" not in diagnostic
    assert "9 pagi" not in diagnostic


def test_markdown_wrapped_json_is_accepted():
    fenced_json = f"```json\n{job_fields_json()}\n```"
    provider = make_provider(lambda request: completion_response(fenced_json))
    assert provider.extract_job_information("input").job_title == "Crew"


def test_auth_failure_is_sanitized_and_not_retried():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(401, json={"error": {"message": "secret sk-test-secret"}})

    with pytest.raises(AuthenticationError) as exc:
        make_provider(handler).extract_job_information("input")
    assert len(requests) == 1
    assert "sk-test-secret" not in str(exc.value)


def test_retryable_rate_limit_retries_but_quota_limit_does_not(monkeypatch):
    monkeypatch.setattr("ai_engine.providers.ilmu.time.sleep", lambda delay: None)
    retry_responses = iter(
        [
            httpx.Response(429, headers={"x-ilmu-error-code": "rate_limit.exceeded"}),
            completion_response(job_fields_json()),
        ]
    )
    calls = []
    provider = make_provider(lambda request: (calls.append(request), next(retry_responses))[1])
    assert provider.extract_job_information("input").job_title == "Crew"
    assert len(calls) == 2

    quota_provider = make_provider(
        lambda request: httpx.Response(
            429, headers={"x-ilmu-error-code": "billing.token_quota_exhausted"}
        )
    )
    with pytest.raises(RateLimitError):
        quota_provider.extract_job_information("input")

    long_wait_calls = []
    long_wait = make_provider(
        lambda request: (
            long_wait_calls.append(request),
            httpx.Response(
                429,
                headers={"x-ilmu-error-code": "rate_limit.exceeded", "Retry-After": "15"},
            ),
        )[1]
    )
    with pytest.raises(
        RateLimitError,
        match="configured backoff cap or remaining time budget",
    ):
        long_wait.extract_job_information("input")
    assert len(long_wait_calls) == 1


def test_transient_server_error_retries_with_bounded_attempts(monkeypatch):
    monkeypatch.setattr("ai_engine.providers.ilmu.time.sleep", lambda delay: None)
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) < 3:
            return httpx.Response(503)
        return completion_response(job_fields_json())

    provider = make_provider(handler, settings(max_retries=2))
    assert provider.extract_job_information("input").job_title == "Crew"
    assert len(calls) == 3

    exhausted = make_provider(lambda request: httpx.Response(500), settings(max_retries=1))
    with pytest.raises(ProviderRequestError, match="HTTP 500"):
        exhausted.extract_job_information("input")

    delayed = make_provider(
        lambda request: httpx.Response(503, headers={"Retry-After": "15"}),
        settings(max_retries=1),
    )
    with pytest.raises(ProviderRequestError, match="retry delay exceeds"):
        delayed.extract_job_information("input")


def test_timeout_is_retried_only_within_configured_limit(monkeypatch):
    monkeypatch.setattr("ai_engine.providers.ilmu.time.sleep", lambda delay: None)
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("secret-free timeout")

    provider = make_provider(handler, settings(max_retries=2))
    with pytest.raises(ProviderTimeoutError):
        provider.extract_job_information("input")
    assert len(calls) == 3


@pytest.mark.parametrize(
    "content",
    ["", "not json", "[]", '{"job_title":"only one field"}'],
)
def test_empty_malformed_or_incomplete_model_output_is_rejected(content):
    provider = make_provider(lambda request: completion_response(content))
    with pytest.raises(ProviderResponseError):
        provider.extract_job_information("input")


def test_missing_response_envelope_and_wrong_field_type_are_rejected():
    missing = make_provider(lambda request: httpx.Response(200, json={"choices": []}))
    with pytest.raises(ProviderResponseError, match="missing completion"):
        missing.extract_job_information("input")

    invalid = JobFields().model_dump(mode="json")
    invalid["payment_amount"] = "RM120"
    typed = make_provider(lambda request: completion_response(json.dumps(invalid)))
    with pytest.raises(ProviderResponseError, match="failed JobFields validation"):
        typed.extract_job_information("input")


def test_opt_in_schema_diagnostic_reports_types_and_locations_without_values():
    invalid = JobFields().model_dump(mode="json")
    invalid["payment_method"] = "cash_like"
    invalid["work_date"] = "next Friday"
    provider = make_provider(lambda request: completion_response(json.dumps(invalid)))

    with pytest.raises(ProviderResponseError) as exc_info:
        provider.extract_job_information("synthetic diagnostic only", diagnostic=True)

    message = str(exc_info.value)
    assert "payment_method" in message
    assert "work_date" in message
    assert "enum" in message
    assert "date_from_datetime_parsing" in message
    assert '"actual_field_types"' in message
    assert '"expected_field_types"' in message
    assert '"sanitized_structure"' in message
    assert "cash_like" not in message
    assert "next Friday" not in message
    assert "synthetic diagnostic only" not in message
    assert "sk-test-secret" not in message


def test_opt_in_schema_diagnostic_reports_missing_and_unexpected_keys_without_values():
    payload = JobFields().model_dump(mode="json")
    payload.pop("benefits")
    payload["unexpected_field"] = "must-not-appear"
    provider = make_provider(lambda request: completion_response(json.dumps(payload)))

    with pytest.raises(ProviderResponseError) as exc_info:
        provider.extract_job_information("synthetic input", diagnostic=True)

    message = str(exc_info.value)
    assert '"benefits"' in message
    assert '"unexpected_field"' in message
    assert "must-not-appear" not in message

    with pytest.raises(ProviderResponseError) as normal_error:
        provider.extract_job_information("synthetic input")
    assert "Safe schema diagnostic" not in str(normal_error.value)
    assert "must-not-appear" not in str(normal_error.value)


def test_secret_is_not_in_settings_representation_or_provider_errors():
    config = settings()
    provider = make_provider(lambda request: httpx.Response(500), config)
    assert "sk-test-secret" not in repr(config)
    assert "sk-test-secret" not in str(config)
    with pytest.raises(ProviderRequestError) as exc:
        provider.extract_job_information("input")
    assert "sk-test-secret" not in str(exc.value)


def test_custom_endpoint_model_timeout_and_no_silent_mock_fallback():
    captured = {}

    def handler(request):
        captured["url"] = str(request.url)
        captured["timeout"] = request.extensions.get("timeout")
        captured["model"] = json.loads(request.content)["model"]
        return completion_response(job_fields_json())

    config = settings(
        base_url="https://example.test/api/v1/",
        model="ilmu-v3.1",
        request_timeout_seconds=7,
    )
    assert isinstance(create_provider(config), IlmuProvider)
    assert make_provider(handler, config).extract_job_information("input").job_title == "Crew"
    assert captured["url"] == "https://example.test/api/v1/chat/completions"
    assert captured["model"] == "ilmu-v3.1"
    assert 0 < captured["timeout"]["read"] <= 7


def test_backend_payload_uses_contract_money_and_time_wire_formats():
    fields = JobFields.model_validate(
        {
            "payment_amount": "120.50",
            "start_time": "08:05",
            "end_time": "18:30",
            "payment_unit": "day",
        }
    )
    payload = fields.as_backend_payload()
    assert payload["payment_amount"] == "120.50"
    assert payload["start_time"] == "08:05"
    assert payload["end_time"] == "18:30"
    assert payload["currency"] == "MYR"
    assert payload["payment_deadline"] is None


def test_settings_validate_provider_retry_and_timeout_values():
    with pytest.raises(ValidationError):
        AISettings(_env_file=None, provider="ilmu-code")
    with pytest.raises(ValidationError):
        AISettings(_env_file=None, max_retries=10)
    with pytest.raises(ValidationError):
        AISettings(_env_file=None, request_timeout_seconds=0)
    with pytest.raises(ValidationError):
        AISettings(_env_file=None, base_url="http://api.ilmu.ai/v1")
