# Dah Janji — Backend

FastAPI + Supabase. "Sah dulu, baru kerja."

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then fill in your Supabase keys
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for the interactive API docs.

## Test

```bash
pytest
```

## Structure

```
app/
  main.py            FastAPI app, CORS, routers
  config.py          settings from .env
  db.py              Supabase client (service_role, backend only)
  models.py          JobFields, JobCard, required fields
  services/extract.py  mock / real AI extractor
  routers/mock.py    temporary sample job card for the frontend
docs/API_CONTRACT.md shared contract with AI + frontend
supabase/            schema.sql goes here (2 Dec)
tests/
```

## Security

- `.env` is git-ignored. Never commit keys.
- `SUPABASE_SERVICE_ROLE_KEY` is for the backend only. The frontend uses the anon key.
