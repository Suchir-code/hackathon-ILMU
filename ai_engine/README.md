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

Settings use the `AI_ENGINE_` prefix. Timeout is a total operation budget, greater than 0 and at most 18 seconds (default 15), leaving margin under the backend adapter's 20-second join timeout. Retries are limited to 0-3 (default 2) and share that budget. Backoff is capped at two seconds; if ILMU's `Retry-After` exceeds the cap or remaining budget, the adapter stops rather than retrying early. Retried conditions are timeouts/network failures, HTTP 500/503, and 429 responses explicitly marked `x-ilmu-error-code: rate_limit.exceeded`. Authentication failures, quota exhaustion, invalid requests, and unavailable models are not retried. Response bodies and credentials are omitted from raised provider messages.

Requests send `X-ILMU-No-Capture: true`, following ILMU's per-request privacy control. ILMU still retains usage metadata (model, status, latency, token counts and timestamp); content capture is disabled for the request.

## Provider usage

```python
from ai_engine.providers import get_provider

provider = get_provider()
fields = provider.extract_job_information(masked_text, today="2026-12-01")
payload = fields.as_backend_payload()
```

`JobFields` mirrors the backend types, including `Decimal`, date/time values, enum values, source quotes, and uncertainty fields. Every provider response must include the complete schema and is validated before return. The backend should continue computing `missing_fields`; this package does not implement it.

`get_provider(settings=None, *, require_real=False)` is the backend-compatible factory entry point. It delegates to the existing `create_provider()` implementation. Call with `require_real=True` when the caller has explicitly disabled mock mode; it raises `ProviderConfigurationError` if `AI_ENGINE_PROVIDER=mock`, and ILMU selection without a key also raises a controlled configuration error. The current backend adapter calls the factory without that flag, so it needs the separate one-line integration correction described in the handoff. The AI package does not change backend modules or persistence. ILMU user messages are treated as untrusted data in the system prompt; the engine does not execute model output.

`as_backend_payload()` emits money as a two-decimal string and times as `HH:MM`, matching the backend's serializers and checked-in JSON Schema.

## Contextual agreement-change extraction

The backend's current `POST /agreements/{id}/changes/analyse` flow extracts a partial `JobFields` value and passes it to `detect_changes(confirmed, new_fields)`. The AI method therefore accepts the confirmed fields as context and returns a partial `JobFields`; backend comparison, explanations, persistence, revision history and acceptance remain backend responsibilities.

```python
from ai_engine import extract_proposed_changes

proposed = extract_proposed_changes(
    confirmed_fields,          # backend or AI Pydantic JobFields, or a matching mapping
    masked_employer_message,
    today="2026-12-01",
    require_real=True,         # fail if AI_ENGINE_PROVIDER is mock
)
changes = detect_changes(confirmed_fields, proposed)
```

The call is synchronous. It raises `InvalidInputError` for invalid inputs, configuration/provider errors for unavailable inference, and `ProviderResponseError` for malformed or unsupported model output. It sends the existing agreement and new message as untrusted contextual data through the same ILMU HTTP client, credentials, privacy header and bounded retry budget as ordinary extraction. It does not log either text.

The internal validated model response contains `changes` and `ambiguous_fields`. A change identifies a `JobFields` field, operation (`set`, `increase`, `decrease`, or `append`), value or adjustment, exact supporting quote, and a duration unit when relevant. The public result is still `JobFields` for the backend comparator:

- Absolute values are parsed and validated against the field's actual type and enum.
- Relative payment adjustments use `Decimal` and the confirmed payment unit. Currency/unit changes combined with a relative amount are left uncertain. Values more precise than the backend's two-decimal currency precision are omitted and marked uncertain instead of rounded.
- Relative duration adjustments use deterministic arithmetic on a parseable confirmed hours/minutes value. Unsupported existing duration text is left uncertain.
- Added responsibilities are appended to the confirmed text; an explicit complete replacement uses `set`.
- Omitted fields remain unset. Because `currency` is non-null with a `MYR` default in the shared schema, the confirmed currency is carried through so an omitted currency cannot become a false change.
- Ambiguous operations are excluded from field values and recorded in `uncertain_fields`.

Example: if confirmed pay is `150.00` per day and duration is `6 hours`, the message `Stay lagi 3 jam, upah kurang RM30.` can yield `working_duration="9 hours"` and `payment_amount=Decimal("120.00")`; all other terms stay unset. The backend then performs its existing deterministic comparison.

The current backend comparator ignores `uncertain_fields`, and its response has no unresolved-fields member. An ambiguity-only message can therefore appear as “no changes.” The backend/API should expose `new_fields.uncertain_fields` to the worker (for example, an `unresolved_fields: list[str] = []` response member). Explicit removals are also not representable by partial `JobFields`: `None` means “not stated” and the comparator skips it. Supporting removal requires a coordinated backend representation such as explicit `clear_fields`, which the comparator, revision application and API must handle. This implementation conservatively returns such cases as uncertain; it never clears a term automatically.

`MockAIProvider.extract_proposed_changes()` validates inputs and returns no interpreted changes. It is only a deterministic stub and must not be presented as real change understanding.

## Synthetic evaluation set

`ai_engine/evaluations/agreement_change_cases.json` contains 34 synthetic labelled cases spanning Malay, English and mixed-language absolute/relative changes, multiple fields, omissions, no-change messages, ambiguity, conflicts, removals and prompt-injection text. The expected values are development labels, not measured model accuracy.

An optional live evaluation makes one inference request per selected case and is never part of pytest:

```powershell
$env:AI_ENGINE_PROVIDER = "ilmu"
$env:AI_ENGINE_ILMU_API_KEY = "<runtime inference key>"
python -m ai_engine.evaluate_changes --live --limit 5
```

The CLI requires `--live`, caps selection to the dataset size and reports only case IDs and match counts. It compares exact outputs to synthetic labels; this small set is not a validated benchmark.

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
