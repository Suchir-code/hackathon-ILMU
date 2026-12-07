> Historical record from Phase 2. Superseded by docs/implementation-notes.md and docs/api-contract.md; most open items below have since been resolved.

# AI Engine Foundation — Backend Findings

Inspection baseline: latest locally available `origin/backend` commit `7059a15` (`chore(repo): align directory structure with SRS`) during Phase 2 review. No backend-owned files were modified.

## Existing contracts and implementation

- `docs/api-contract.md` Part A defines `extract_job_information(text) -> JobFields`; `text` is already masked by the backend. `today="YYYY-MM-DD"` is planned as a second argument for relative dates, but is explicitly described as coming later.
- The schema now lives at `backend/app/schemas/job.py` (moved from `backend/app/schemas/models.py`); it retains the 19 `JobFields` keys and same types. `currency` defaults to `MYR`; `source_quotes` and `uncertain_fields` default to empty containers. Unknown facts must remain null; no `missing_fields` calculation belongs in extraction.
- Date/time and money types in `backend/app/schemas/job.py` are `date`, `time`, and `Decimal`. Payment unit and method use the backend's `PaymentUnit` and `PaymentMethod` enums.
- Product-required fields, configured in `backend/app/core/config.py`, are `job_title`, `job_description`, `hiring_party`, `work_date`, `payment_amount`, `payment_unit`, `payment_method`, and `payment_deadline`. `start_time`, `end_time`, and `work_location` are explicitly optional; other optionality follows the schema.
- Risk data is `RiskAssessment(assessment_status, indicators)` with statuses `warning_signs_detected`, `more_information_required`, and `no_warning_signs_identified`. Each indicator requires `type` and `explanation`, with nullable `evidence`.
- The current `backend/app/services/extract.py` still exposes `mock_extract(text)` and `extract_job_information(text)`. The latter chooses the mock from `USE_MOCK_AI`; otherwise it raises `NotImplementedError`. Its mock now includes `hiring_party="Encik Faiz (Faiz Events)"` and `uncertain_fields=["payment_deadline"]`; the Phase 2 package mock has been aligned to this fixture.
- `/api/v1/mock/job-card` constructs the backend's own `JobCard`, computes missing fields, and emits an empty no-warning risk assessment. Existing validation/tests are in `backend/tests/test_required_fields.py` and `backend/tests/test_risk_assessment.py`.
- Backend Python dependencies currently include FastAPI, Pydantic 2, pydantic-settings, Supabase, dotenv, PyYAML, pytest, and httpx. Its README uses `pytest`; money is always `Decimal`.

## Expected integration points and boundaries

The backend owns routes, persistence, privacy masking, required-field calculation, and API error conversion. The AI package supplies provider selection and schema-validated extraction output only. No database client, missing-field logic, risk engine, or API service is duplicated here. The package's `JobFields.as_backend_payload()` emits JSON-compatible values that the existing backend Pydantic model can validate.

## Compatibility decisions and open items

1. This package mirrors the `JobFields` field names, enum values, default `MYR`, and Python value types to stay compatible. It uses `extra="forbid"` at the provider boundary so malformed model output is caught early; the backend model remains unchanged.
2. API contract says serialized `payment_amount` as a string for exactness, while its example shows a JSON number and backend Pydantic expects `Decimal`. The package holds `Decimal` internally and Pydantic JSON serialization emits it as a string, matching the prose but not the example. Team should confirm the intended wire encoding; backend validation accepts a decimal-compatible number or string.
3. Contract says unknown fields are null and “exactly these keys”; package defaults make `model_dump()` include all 19 fields.
4. Relative dates cannot be interpreted reliably until the backend passes a reference date. Coordinate a compatible optional `today: str | None = None` argument on the backend service instead of changing the existing call sites unilaterally.
5. Risk assessment exists in the backend contract but no risk input/output service contract is yet specified for the AI component. This phase does not implement it; deterministic, explainable rules should be agreed before any risk integration.
6. Official ILMU API docs verify OpenAI-compatible `POST https://api.ilmu.ai/v1/chat/completions`, bearer API key, `system`/`user` messages, JSON mode, and identifiers `ilmu-v3.1` and `ilmu-mini-v3.3`. Access remains account/plan dependent. Runtime keys from ILMU Console are separate from ILMUcode coding credentials. See `ai_engine/README.md` for official source links.

## Phase-one package layout

`ai_engine` contains environment settings, controlled exceptions, the provider ABC, deterministic credential-free mock, and the contract-compatible `JobFields` model. Tests cover import, config, interface, deterministic output, schema rejection, invalid input, and expected provider errors. It is an importable package, not a separate deployed service.
