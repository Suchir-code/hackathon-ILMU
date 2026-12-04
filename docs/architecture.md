# Architecture

How the modules fit together and how data flows between them.

## Backend (FastAPI + Supabase)

```mermaid
flowchart TD
    FE[Web frontend] -->|JWT + JSON / multipart| API[FastAPI app.main]
    WA[WhatsApp] -->|webhook POST| WB[api/webhooks.py]
    WB --> IG[integrations/ whatsapp parsing, signature, dedupe, OCR/STT]
    IG -->|NormalisedInput text| WB

    API --> AUTH[core/auth.py: get_current_user verifies Supabase JWT]
    API --> EP[api/jobs, agreements, changes, confirmations, payments, profile, rights]

    EP --> PIPE[services/job_pipeline.py]
    PIPE --> MASK[services/masking.py: IC -> [IC], bank -> [BANK]]
    PIPE --> ADAPT[services/ai_adapter.py]
    ADAPT -->|USE_MOCK_AI=false| AIE[ai_engine providers lazy import]
    ADAPT -->|USE_MOCK_AI=true| MOCK[extract.py mock]
    PIPE --> RISK[services/risk.py: rule-based warning signs]
    PIPE --> REPO[repositories/ jobs, agreements, confirmations, risk, payments, users]
    REPO -->|service_role + explicit user_id filter| DB[(Supabase Postgres)]

    EP --> CONFIRM[confirmations: token hash + link]
    CONFIRM -->|public /confirm token| HP[Hiring party, no auth, rate-limited]
```

### Request flow

Every request enters `app/main.py` (which prepends the repo root to
`sys.path` so `integrations/` and later `ai_engine/` import regardless of
launch directory), passes CORS, and hits a router under `app/api/`.
Authenticated endpoints depend on `core/auth.py:get_current_user`, which
verifies the Supabase JWT via `auth.get_user(token)` and returns the user id;
`optional_current_user` does the same without rejecting (for `/rights`).
Routers orchestrate; business rules live in `app/services/`; all database
access goes through `app/repositories/`, which use the service-role client
with **explicit `user_id` filters** on every user-data query (the service key
bypasses RLS, so the filter is the real protection).

### The shared job pipeline

`services/job_pipeline.py` is the one path every job takes — whether it
arrived as pasted text (`POST /jobs/analyse`), an upload
(`POST /jobs/upload`, converted to text by the integrations OCR/STT
adapters), or a WhatsApp message (the webhook ingest):

1. `mask_sensitive()` — only masked text is ever stored or extracted
2. `extract_job_information()` — AI extraction (see below); failure means
   nothing is saved
3. `compute_missing_fields()` — against the configurable required list
4. `assess_risk()` — rule-based warning signs on the masked text
5. persist `job_submissions` + `risk_assessments`

### Where AI plugs in

`services/ai_adapter.py` is the single seam to the teammate's `ai_engine`
package. It imports lazily (the app never crashes when the package is
absent), picks the provider via `ai_engine.providers.get_provider()`
(factory, reads `AI_ENGINE_PROVIDER`) with a `MockAIProvider` fallback, and
maps failures to HTTP shapes: `InvalidInputError` → 422, provider error or
>20 s → 503, invalid output → 502. With `USE_MOCK_AI=true` the backend's own
mock is used and `ai_engine` is never imported.

### Confirmation flow

The worker generates a link (`POST /agreements/{id}/confirmation`): a
32-byte random token is returned **once** in the URL, only its SHA-256 hash
is stored with a 7-day expiry, and the agreement moves to
`awaiting_confirmation`. The hiring party opens `GET /confirm/{token}`
(public, rate-limited, limited field set, identical 404 for
missing/expired/used) and either acknowledges (version locked,
`latest_confirmed_version_id` set, status `confirmation_recorded`) or
requests a correction (note saved, status `revision_pending`). The worker can
also record their own acknowledgement (`user_submitted`, distinct from
platform confirmation).

### Change detection and versioning

`POST /agreements/{id}/changes/analyse` extracts the new message and
compares it against the latest **confirmed** version — only fields the new
message actually states participate, so omitted or repeated terms never
count as changes. Differences are classified (payment decrease/increase,
working-hours change, …) with bilingual explanations built from the actual
values. Accepting a change creates version N+1 (built on the current
accepted revision when one exists, so consecutive accepts stack; unlocked —
it needs a fresh confirmation link); the confirmed version stays locked and
unchanged (enforced by a Postgres trigger). Status transitions are validated
by `services/agreement_status.py`.

## Frontend

TODO(frontend owner): React app structure, routing, state, Supabase client
usage, deployment on Vercel.

## AI engine

TODO(ai_engine owner): package layout, providers (mock / ILMU), prompt
design, `extract_job_information` contract, error taxonomy, planned
`generate_clarification` / `extract_proposed_changes`.

## Integrations

TODO(integrations owner): WhatsApp webhook (parsing, signature, dedupe),
image OCR and speech adapters, `NormalisedInput` contract, retry policy,
provider configuration via `OCR_*` / `STT_*` / `WHATSAPP_*`.
