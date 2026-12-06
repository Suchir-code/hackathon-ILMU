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
    confirmed_fields,  # backend or AI Pydantic JobFields, or a matching mapping
    masked_employer_message,
    today="2026-12-01",
    require_real=True,  # fail if AI_ENGINE_PROVIDER is mock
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

## Clarification and negotiation messages

Public synchronous APIs:

```python
from ai_engine import generate_clarification, generate_negotiation_message

# missing_fields must come from the backend's compute_missing_fields().
message = generate_clarification(fields, missing_fields, language="ms", require_real=True)

# The worker supplies the goal; no counteroffer is fabricated when no amount is given.
message = generate_negotiation_message(
    confirmed_fields,
    "Keep the original RM150 payment",
    language="en",
    require_real=True,
)
```

`generate_clarification(fields, missing_fields, language="ms", *, require_real=False) -> str` accepts the AI or backend Pydantic `JobFields` (or a mapping), a backend-computed sequence of missing field names, and `ms`, `en`, or `manglish`. Empty/unknown missing fields and unsupported languages raise `InvalidInputError`. It never runs missing-field validation itself.

`generate_negotiation_message(fields, intention, language="ms", *, proposed_terms=None, require_real=False) -> str` requires a nonblank worker-specified goal. Optional `proposed_terms` creates a change-clarification request with confirmed and proposed values represented separately. Both APIs return a validated non-empty string no longer than 1,200 characters. Provider/schema failures raise the existing controlled `ProviderError` subclasses. `require_real=True` prevents use of the development mock.

Providers expose `AIProvider.generate_message(request: MessageGenerationRequest) -> str`. The request carries a purpose (`clarification`, `change_clarification`, or `negotiation`), language, relevant job terms, backend-supplied missing names, worker intention, and optional proposed fields. Identity and source-quote fields are removed before provider submission. ILMU uses the existing HTTP client, JSON mode, privacy header, timeout, retries and response validation; no second transport is created. The deterministic mock provides shape-compatible examples only and is not semantically evaluated as an AI model.

### Backend contract and integration handoff

The latest inspected `origin/develop` and `origin/backend` both point to `92f087c`. Its `ClarificationRequest` accepts only `language: Literal["ms", "en"] = "ms"`; the endpoint response remains `{job_id, language, message, missing_fields}`. `backend/app/services/clarification.py` currently owns `build_clarification(fields, language)` and calls `compute_missing_fields()` itself. There is no negotiation route or backend request contract. Therefore this AI extension does not change or claim to replace the current API.

Minimal backend-owned route change after installing the package:

```python
from app.core.config import get_settings
from ai_engine import generate_clarification
from ai_engine.exceptions import ProviderError

missing_fields = compute_missing_fields(fields)
if get_settings().use_mock_ai:
    message = build_clarification(fields, body.language)  # existing explicit dev path
else:
    try:
        message = generate_clarification(fields, missing_fields, body.language, require_real=True)
    except ProviderError:
        logger.warning("clarification_provider_error")  # no conversation or credential data
        raise HTTPException(
            status_code=503, detail="AI service is unavailable. Please try again."
        ) from None
```

Add `get_settings` to the existing config import; `HTTPException` and `logger` are already present in `backend/app/api/jobs.py`. Keep the response shape unchanged. This handoff preserves the current template in explicit mock mode and returns 503 on real-provider failure rather than silently substituting a template. If product chooses fallback instead, the backend must explicitly configure and communicate it. Negotiation needs a separately agreed backend request/response contract before it can be exposed; this package function only returns a suggested message and never sends it or changes agreement state.

The current backend `ai_adapter.extract()` only adapts job extraction and has no message-generation adapter. It also creates a provider with `get_provider()` without `require_real=True`; its own `USE_MOCK_AI=false` setting alone does not prevent `AI_ENGINE_PROVIDER=mock`. Any real-inference backend path must pass the explicit real requirement or validate that setting combination at startup.

## Synthetic evaluation set

`ai_engine/evaluations/agreement_change_cases.json` contains 34 synthetic labelled cases spanning Malay, English and mixed-language absolute/relative changes, multiple fields, omissions, no-change messages, ambiguity, conflicts, removals and prompt-injection text. The expected values are development labels, not measured model accuracy.

An optional live evaluation makes one inference request per selected case and is never part of pytest:

```powershell
$env:AI_ENGINE_PROVIDER = "ilmu"
$env:AI_ENGINE_ILMU_API_KEY = "<runtime inference key>"
python -m ai_engine.evaluate_changes --live --limit 5
```

The CLI requires `--live`, caps selection to the dataset size and reports only case IDs and match counts. It compares exact outputs to synthetic labels; this small set is not a validated benchmark.

To inspect the first synthetic agreement-change failure without printing response values, run:

```powershell
python -m ai_engine.evaluate_changes --live --diagnose --limit 1
```

The diagnostic reports the response-validation stage, expected and actual structures by type, field locations and error types, or a value-free semantic error code. It stops at the selected failing case. This still sends the first synthetic dataset case to ILMU.

`ai_engine/evaluations/message_generation_cases.json` contains 20 synthetic multilingual clarification and negotiation cases with explicit semantic criteria. Run a small opt-in live sample after setting the ILMU runtime credentials:

```powershell
$env:AI_ENGINE_PROVIDER = "ilmu"
$env:AI_ENGINE_ILMU_API_KEY = "<runtime inference key>"
python -m ai_engine.evaluate_messages --live --kind clarification --limit 5
python -m ai_engine.evaluate_messages --live --kind negotiation --limit 5
```

Use `--kind change_clarification` to evaluate proposed-agreement message cases, or omit `--kind` for the dataset order. The evaluator prints the generated text and review criteria; automated checks screen for internal field identifiers, questions outside the supplied intention, an explicit missing value repeated as confirmed, repeated unrelated clarification terms, omitted explicit amounts, unauthorized acceptance wording, empty/unusable output, and known injection strings. These checks do not establish semantic quality. Human review is still required for naturalness, completeness and factual consistency. No live request is run by pytest.

## Opt-in live smoke test

This sends synthetic, non-sensitive text and is not part of pytest:

```powershell
$env:AI_ENGINE_PROVIDER = "ilmu"
$env:AI_ENGINE_ILMU_API_KEY = "<your ILMU Console API key>"
python -m ai_engine.smoke_test
```

If the synthetic smoke test fails with a schema-validation error, rerun it with `python -m ai_engine.smoke_test --diagnose-schema`. This opt-in mode reports Pydantic locations/error types, expected and actual field types, missing/unexpected names, and a value-free response shape. It does not print response values, conversations, or credentials. It is limited to the smoke test's hard-coded synthetic prompt; normal backend errors remain sanitized.

Obtain runtime inference credentials from ILMU Console. ILMUcode coding credentials are separate. Do not commit credentials; `.env` is ignored. A successful smoke test confirms connectivity and schema-valid output, not model accuracy.

## Official API documentation checked

- [ILMU API overview](https://docs.ilmu.ai/docs/getting-started/overview): API base URL, models and account access notes.
- [Authentication](https://docs.ilmu.ai/docs/getting-started/authentication): bearer API keys and secret handling.
- [Chat Completions](https://docs.ilmu.ai/docs/api/chat-completions): endpoint, roles, request and response shape.
- [Structured Outputs](https://docs.ilmu.ai/docs/api/structured-outputs): JSON mode and explicit JSON prompting.
- [Error Handling](https://docs.ilmu.ai/docs/platform/error-handling) and [Rate Limits](https://docs.ilmu.ai/docs/platform/rate-limits): error schema, retry handling, and quota distinctions.
- [Request Logging](https://docs.ilmu.ai/docs/platform/request-logging): per-request `X-ILMU-No-Capture` header and retained usage metadata.
- [SDKs](https://docs.ilmu.ai/docs/getting-started/sdks): OpenAI SDK compatibility; this package uses `httpx` to keep dependencies lightweight.
