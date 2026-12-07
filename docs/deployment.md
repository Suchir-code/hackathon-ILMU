# Deployment and operations

Owner: Yap Wen Min (SRS 10.4). The web app must work without WhatsApp (FR-047).

## Architecture

| Part | Host | Source |
|---|---|---|
| Frontend (React/Vite) | Vercel | `frontend/` |
| Backend (FastAPI + `integrations/`) | Render, Docker | `infrastructure/docker/Dockerfile.backend`, `render.yaml` |
| Database + Auth | Supabase | `backend/migrations/001_initial_schema.sql` |
| WhatsApp | Meta Cloud API -> `POST /api/v1/webhooks/whatsapp` | `integrations/whatsapp/` |

The Docker build context is the repo root, so the backend image contains both `app/` and `integrations/`.

## One-time setup

### 1. Supabase
1. Create a project. Run `backend/migrations/001_initial_schema.sql` in the SQL editor.
2. Project Settings -> API: copy the URL, `anon` key and `service_role` key.
3. Authentication -> URL Configuration: add the Vercel URL as Site URL.

### 2. Backend on Render
1. Render -> New -> Blueprint -> pick this repo. It reads `render.yaml`.
2. Fill every `sync: false` variable (list below). Set `CORS_ORIGINS` and `FRONTEND_BASE_URL` to the Vercel URL.
3. Check `https://<backend>.onrender.com/api/v1/health` returns `{"status":"ok"}` and `/api/v1/ready` returns 200.

Free Render instances sleep after idle (30-60 s wake-up), which can break the demo and make Meta retry webhooks. `render.yaml` uses `starter`; if you must use free, ping `/api/v1/health` every 10 minutes (e.g. UptimeRobot) and warm it up before the demo.

### 3. Frontend on Vercel
1. Import the repo. Root Directory: `frontend`. Framework: Vite.
2. Environment variables:
   - `VITE_API_BASE_URL` = `https://<backend>.onrender.com/api/v1`
   - `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`
   - `VITE_DEMO_MODE` = `false` for the real app
3. `frontend/vercel.json` rewrites all paths to `index.html`, so `/confirm/<token>` works on refresh.

### 4. GitHub
- Branch protection on `main` and `develop`: require the **CI** checks and one review.
- No repository secrets are needed for CI. Deploys use Render and Vercel's own auto-deploy from `main`.

## Environment variables

Source of truth: `.env.example`. Real values go only into Render, Vercel and local `.env` files. Never commit them. Never put `SUPABASE_SERVICE_ROLE_KEY` in Vercel.

## AI provider

| Variable | Live value |
|---|---|
| `USE_MOCK_AI` | `false` |
| `AI_ENGINE_PROVIDER` | `ilmu` |
| `AI_ENGINE_ILMU_API_KEY` | secret, Render only |

Optional: `AI_ENGINE_MODEL` and `AI_ENGINE_BASE_URL` (defaults in `ai_engine/config.py`). A service created by hand in Render does not read `render.yaml`; set these in its Environment tab. ILMU is used for field extraction (job analysis and change analysis). Clarification messages, risk rules and change comparison do not call it.

## CI

`.github/workflows/ci.yml` runs on every PR and push to `main`/`develop`: backend ruff + pytest, integrations ruff + pytest, AI engine, frontend test + build, and a Docker build.

## Run locally

```bash
cp .env.example .env            # fill in values
docker compose up --build       # backend on http://localhost:8000
# or without Docker:
cd backend && PYTHONPATH=.. uvicorn app.main:app --reload
```

## Rollback

- Render: Service -> Events -> pick the previous successful deploy -> Rollback.
- Vercel: Deployments -> previous production deployment -> Promote to Production.
- Database changes are not rolled back automatically. Migrations are additive; fix forward.

## Observability

Logs are JSON lines on stdout (view in the Render dashboard). Message text, tokens and phone numbers must not be logged; confirmation tokens are redacted by `redact_path`. Failed integration calls log `integration_error` / `reply_failed`. Readiness: `/api/v1/ready`.
