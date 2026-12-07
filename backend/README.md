# Dah Janji — Backend

FastAPI + Supabase. "Sah dulu, baru kerja."

The backend turns a job offer (pasted text, screenshot, voice note, or
WhatsApp message) into a structured job card with a risk check, tracks the
agreement through confirmation and revisions, and records payments.
The SRS is the source of truth; the API contract lives at the repo root in
`docs/api-contract.md`.

## Local setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill in your Supabase keys
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for the interactive API docs. All routes are
prefixed with `/api/v1`. `main.py` prepends the repo root to `sys.path`, so
launching from `backend/` or the repo root both work (`integrations/` and
later `ai_engine/` import either way).

## Database migrations

Apply in order in the **Supabase SQL Editor** (SQL Editor → New query →
paste → Run). All migrations are idempotent and safe to re-run.

| File | What it adds |
|---|---|
| `migrations/001_initial_schema.sql` | All 8 tables, indexes, lock trigger, RLS policies, `auth.users` → `users` trigger |
| `migrations/002_profile_routing.sql` | `users.via_platform`, `service_category`, `work_region` (legal routing scope) |
| `migrations/003_whatsapp_phone.sql` | `users.whatsapp_phone` (unique when present, normalised digits) |

If `001` was applied before `extracted_fields` existed, also run:
`alter table public.job_submissions add column if not exists extracted_fields jsonb;`

## Environment variables

| Variable | Purpose | Secret? |
|---|---|---|
| `SUPABASE_URL` | Supabase project URL | no |
| `SUPABASE_ANON_KEY` | Public anon key (frontend also uses it; smoke test auth) | no |
| `SUPABASE_SERVICE_ROLE_KEY` | Bypasses RLS — backend only, never in frontend code | **yes** |
| `CORS_ORIGINS` | Comma-separated frontend URLs allowed to call the API | no |
| `FRONTEND_BASE_URL` | Builds confirmation links and WhatsApp reply links | no |
| `USE_MOCK_AI` | `true` = backend's fixed mock extractor (default) | no |
| `AI_ENGINE_PROVIDER` | ai_engine provider selection (`mock` / `ilmu`) | no |
| `AI_ENGINE_ILMU_API_KEY` | ILMU provider key (ai_engine reads it) | **yes** |
| `OCR_BASE_URL` / `OCR_API_KEY` / `OCR_MODEL` | Vision OCR for image upload (integrations reads them) | key is **secret** |
| `STT_*` | Speech-to-text for audio upload | key is **secret** |
| `WHATSAPP_TOKEN` / `WHATSAPP_VERIFY_TOKEN` / `WHATSAPP_PHONE_NUMBER_ID` | WhatsApp sending + webhook verification | token is **secret** |
| `TEST_EMAIL` / `TEST_PASSWORD` | Smoke test user 1 | keep private |
| `TEST_EMAIL_2` / `TEST_PASSWORD_2` | Smoke test user 2 (cross-user check) | keep private |

`.env` is git-ignored; `.env.example` documents every variable without real
values.

## API documentation

- Interactive: http://localhost:8000/docs (OpenAPI/Swagger, generated)
- Human contract: `docs/api-contract.md` at the repo root — the source of
  truth for request/response shapes, error formats, and endpoint semantics
- Machine-readable: `contracts/schemas/` (JSON Schema, regenerate with
  `python scripts/export_schemas.py`) and `contracts/examples/` (real
  response shapes)

## Testing

```bash
pytest                              # backend, fully offline (conftest guard)
python -m pytest -q integrations    # from the repo root
ruff check .                        # lint (ruff.toml: line length 100)
python scripts/smoke_test.py        # e2e against a running server + Supabase
python scripts/smoke_test.py --base-url https://dahjanji-backend.onrender.com
python scripts/check_masking.py     # audit stored text for unmasked ICs
```

See `docs/testing.md` for the full strategy, E2E scenario mapping, known
limitations, and current results (351 backend + 21 integration tests, ruff
clean, local smoke 47/47).

## Deployment notes (Render)

Deployment is defined by `render.yaml` + `infrastructure/docker/Dockerfile.backend`
(owned by infrastructure). Key points for backend developers:

- The Docker build context is the **repo root** so `integrations/` ships in
  the image; `PYTHONPATH=/srv` makes both `app` and `integrations` importable
  (locally `main.py` does the equivalent `sys.path` insert).
- Secrets (`SUPABASE_*`, keys) are entered in the Render dashboard
  (`sync: false` in `render.yaml`) — never committed.
- `CORS_ORIGINS` must list the deployed frontend origin, and
  `FRONTEND_BASE_URL` must point at it (confirmation links and WhatsApp
  replies are built from it).
- Without `OCR_*` / `STT_*` set, `/jobs/upload` returns 503 by design.
- Without `AI_ENGINE_*` + `USE_MOCK_AI=false`, extraction uses the mock.
- Health check: `/api/v1/health`; readiness (Supabase connectivity):
  `/api/v1/ready`.
- Free instances sleep when idle (30–60 s cold start).

## Security notes

- `SUPABASE_SERVICE_ROLE_KEY` bypasses Row Level Security and lives in the
  backend only. RLS is still enabled on every table as defense in depth, but
  **every repository query filters by `user_id` explicitly** because the
  service key is what actually protects us.
- **Masking**: all text is masked (IC → `[IC]`, bank numbers → `[BANK]`)
  before storage, extraction, or risk analysis. Phone numbers, amounts and
  dates are preserved. `scripts/check_masking.py` audits stored rows.
- **Confirmation tokens** are random 32-byte values returned once in the
  link; only their SHA-256 hash is stored. Paths are redacted in logs
  (`/confirm/[token]`), and phone numbers are masked to the last 4 digits.
- Rate limiting on the public confirm endpoints: 20 req/min/IP (in-memory,
  single process).
