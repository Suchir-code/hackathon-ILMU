# Dah Janji — Backend

FastAPI + Supabase. "Sah dulu, baru kerja."

The SRS is the source of truth; the API contract lives at the repo root in `docs/api-contract.md`.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then fill in your Supabase keys
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for the interactive API docs. All routes are prefixed with `/api/v1`.

## Test

```bash
pytest
```

Unit tests are fully offline (Supabase is mocked). For an end-to-end check
against a real server and Supabase, set `TEST_EMAIL` / `TEST_PASSWORD` in
`.env`, start the server, then run `python scripts/smoke_test.py`.

## Real-AI mode (ai_engine)

Extraction defaults to the backend's own mock (`USE_MOCK_AI=true`). To use
the AI teammate's engine (branch `feature/ai-engine`):

```bash
git clone <ai-engine-repo> ../ai_engine   # or fetch the feature branch
pip install -e ..                         # from backend/, installs ai_engine in editable mode
```

Then set `USE_MOCK_AI=false` and, in `.env`:

```
AI_ENGINE_PROVIDER=ilmu            # or mock
AI_ENGINE_ILMU_API_KEY=<key>
```

The backend picks the provider via `ai_engine.providers.get_provider()` (the
factory) and falls back to `MockAIProvider` when the factory is absent. If
`ai_engine` isn't installed, the backend returns a controlled error instead
of crashing at import time. AI failures never save anything: extraction runs
before any repository call (422 invalid input / 503 unavailable / 502 invalid
AI response).

## Lint

```bash
ruff check .
```

Configuration lives in `ruff.toml` (line length 100). `ruff format .` is the
canonical formatter.

## Structure

```
app/
  main.py                  FastAPI app, CORS, /api/v1 prefix, error handlers
  api/                     routers: health, rights, mock
  core/                    config (incl. required fields), db, errors, legal_rights.yaml
  schemas/                 Pydantic API schemas: job.py (JobFields, JobCard, ...)
  models/                  DB row models (Supabase tables)
  services/                extract.py (extract_job_information), legal_routing.py
  repositories/            Supabase-backed data access (from 2 Dec)
migrations/                schema.sql goes here (2 Dec)
scripts/export_schemas.py  regenerates ../contracts/schemas/ JSON Schema files
../contracts/              JSON Schema + example payloads shared with other modules
../docs/api-contract.md    shared contract with AI + frontend
tests/
```

## Conventions

- Money fields are `Decimal`, never `float`.
- All errors return `{"detail": "message"}`.
- Logs are structured JSON on stdout.
- Required fields live in `app/core/config.py` (`required_fields`) — a product setting, not a legal rule.
- Legal rights content lives in `app/core/legal_rights.yaml`; only entries with `verified: true` are served, and every rights response carries the disclaimer "General information, not legal advice."

## Security

- `.env` is git-ignored. Never commit keys.
- `SUPABASE_SERVICE_ROLE_KEY` is for the backend only. The frontend uses the anon key.
