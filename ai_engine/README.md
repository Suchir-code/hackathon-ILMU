# Dah Janji AI Engine

Independent Python package for Dah Janji's AI provider. It has no database access and does not create a service or HTTP API. The deterministic mock is for local integration only; it does not extract facts from input.

## Local setup

From the repository root:

```powershell
python -m pip install -e ".[dev]"
python -m pytest ai_engine/tests
python -m ruff check ai_engine
python -m ruff format --check ai_engine
```

Copy `ai_engine/.env.example` to a local `.env` in the repository root. `AI_ENGINE_PROVIDER` defaults to `mock`; no key is needed in mock mode. To use ILMU, set `AI_ENGINE_PROVIDER=ilmu` and provide an ILMU Console runtime API key using `AI_ENGINE_ILMU_API_KEY`. The configured defaults are `https://api.ilmu.ai/v1` and `ilmu-mini-v3.3`. `ilmu-v3.1` is also selectable with `AI_ENGINE_MODEL`. The model catalogue is public, but model access depends on the account and plan; it is not implied by ILMUcode access.

Settings use the `AI_ENGINE_` prefix. Timeout is greater than 0 and at most 180 seconds (default 30); retries are limited to 0-3 (default 2). Backoff is capped at two seconds; if ILMU's `Retry-After` exceeds that cap, the adapter stops rather than retrying early. Retried conditions are timeouts/network failures, HTTP 500/503, and 429 responses explicitly marked `x-ilmu-error-code: rate_limit.exceeded`. Authentication failures, quota exhaustion, invalid requests, and unavailable models are not retried. Response bodies and credentials are omitted from raised provider messages.

Requests send `X-ILMU-No-Capture: true`, following ILMU's per-request privacy control. ILMU still retains usage metadata (model, status, latency, token counts and timestamp); content capture is disabled for the request.

## Provider usage

```python
from ai_engine.factory import create_provider

provider = create_provider()
fields = provider.extract_job_information(masked_text, today="2026-12-01")
payload = fields.as_backend_payload()
```

`JobFields` mirrors the backend types, including `Decimal`, date/time values, enum values, source quotes, and uncertainty fields. Every provider response must include the complete schema and is validated before return. The backend should continue computing `missing_fields`; this package does not implement it.

The current backend imports its own `app.schemas.job.JobFields` and `app.services.extract.extract_job_information(text)`. Integration requires a coordinated backend change to call `create_provider()` and accept an optional `today` argument. The AI package does not change backend modules or persistence. ILMU user messages are treated as untrusted data in the system prompt; the engine does not execute model output.

## Opt-in live smoke test

This sends synthetic, non-sensitive text and is not part of pytest:

```powershell
$env:AI_ENGINE_PROVIDER = "ilmu"
$env:AI_ENGINE_ILMU_API_KEY = "<your ILMU Console API key>"
python -m ai_engine.smoke_test
```

Obtain runtime inference credentials from ILMU Console. ILMUcode coding credentials are separate. Do not commit credentials; `.env` is ignored. The live request was not run during implementation because no API key was configured.

## Official API documentation checked

- [ILMU API overview](https://docs.ilmu.ai/docs/getting-started/overview): API base URL, models and account access notes.
- [Authentication](https://docs.ilmu.ai/docs/getting-started/authentication): bearer API keys and secret handling.
- [Chat Completions](https://docs.ilmu.ai/docs/api/chat-completions): endpoint, roles, request and response shape.
- [Structured Outputs](https://docs.ilmu.ai/docs/api/structured-outputs): JSON mode and explicit JSON prompting.
- [Error Handling](https://docs.ilmu.ai/docs/platform/error-handling) and [Rate Limits](https://docs.ilmu.ai/docs/platform/rate-limits): error schema, retry handling, and quota distinctions.
- [Request Logging](https://docs.ilmu.ai/docs/platform/request-logging): per-request `X-ILMU-No-Capture` header and retained usage metadata.
- [SDKs](https://docs.ilmu.ai/docs/getting-started/sdks): OpenAI SDK compatibility; this package uses `httpx` to keep dependencies lightweight.
