# Dah Janji AI Engine

Independent Python foundation for the AI teammate. It has no database access and does not create a service or HTTP API. The mock provider is deterministic and exists to exercise integration and schema handling; it does not extract facts from its input.

## Local setup

From the repository root:

```powershell
python -m pip install -e ".[dev]"
python -m pytest ai_engine/tests
python -m ruff check ai_engine
python -m ruff format --check ai_engine
```

Copy `ai_engine/.env.example` to a local `.env` in the repository root if you need local settings. `AI_ENGINE_PROVIDER` defaults to `mock`. Do not commit credentials. No ILMU endpoint, model ID, or authentication protocol is assumed yet.

## Integration surface

```python
from ai_engine.providers import MockAIProvider

fields = MockAIProvider().extract_job_information(masked_text, today="2026-12-01")
payload = fields.as_backend_payload()
```

`JobFields` mirrors the backend contract types, including `Decimal`, date/time fields, enumerated payment values, source quotes, and uncertainty fields. `as_backend_payload()` converts date, time, decimal, and enum values to JSON-compatible values. The backend should continue computing `missing_fields`; this package does not implement it.

The backend currently imports its own `app.schemas.models.JobFields` and `app.services.extract.extract_job_information(text)`. To integrate an actual provider, the backend owner should construct/choose an `AIProvider`, validate the returned object against its own `JobFields` model (or accept the compatibility payload), then preserve its existing missing-field and API behavior. The interface supports the contract's planned `today` argument, but the backend function needs a coordinated compatible signature extension before relative dates can be resolved.

## Error and configuration behavior

Blank or non-string text raises `InvalidInputError`. `ProviderError` is the controlled base for expected adapter failures. Configuration uses `AI_ENGINE_` environment variables and `SecretStr` for the reserved API-key setting; secrets should never be logged. The ILMU provider is intentionally not implemented until its official runtime documentation and credentials protocol are supplied.
