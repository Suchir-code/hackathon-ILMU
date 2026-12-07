# Dah Janji

An AI assistant that helps workers keep a clear record of what was promised for a job.
Built by Chicken Developers for the ILMUcode Jom Bina Hackathon 2026.

## Live

| | Link |
|---|---|
| Web app | https://dahjanji.vercel.app |
| API docs | https://dahjanji-backend.onrender.com/docs |
| Health check | https://dahjanji-backend.onrender.com/api/v1/health |

The backend runs on a free instance, so the first request after a quiet period can take up to a minute.

## What it does

1. Paste a job message in Malay, English or a mix.
2. Review the extracted details, missing information and warning signs.
3. Create an agreement and share a confirmation link with the hirer.
4. Check later messages for changes, and keep the history and payments.

ILMU extracts job details from messages, understands which terms a later message proposes to change, and drafts clarification and negotiation messages. Warning-sign rules, missing-field checks and the change comparison itself (old vs new values, money maths) are deterministic code. If the AI is unavailable, clarification falls back to a fixed template.

WhatsApp: the webhook is built, but the web app is the supported way to use Dah Janji and does not
depend on it. See [docs/integrations.md](docs/integrations.md).

## Repository

| Folder | Contents |
|---|---|
| `frontend/` | React, TypeScript, Vite |
| `backend/` | FastAPI, Supabase migrations |
| `ai_engine/` | ILMU and mock AI providers |
| `integrations/` | WhatsApp, image and speech adapters |
| `docs/` | Requirements, architecture, API contract, testing, deployment |

## Run locally

Setup, environment variables and deployment steps are in [docs/deployment.md](docs/deployment.md).

```bash
cp .env.example .env            # fill in values
docker compose up --build       # backend on http://localhost:8000
cd frontend && npm ci && npm run dev
```

## Team

| Member | Area |
|---|---|
| Eunice Chan | Frontend and UI |
| Chin Wen Hui | Backend and database |
| Suchir Ganesh | AI engineering |
| Yap Wen Min | Deployment and external API integration |
