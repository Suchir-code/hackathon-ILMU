# Dah Janji

An AI assistant that helps workers keep a clear record of what was promised for a job.
Built by Chicken Developers for the ILMUcode Jom Bina Hackathon 2026.

## The problem

Part-timers and freelancers in Malaysia often agree on jobs over WhatsApp or by voice. When the pay, hours or payment date change later, or payment is late, there is no clear record of what was promised. Dah Janji turns those chats into a confirmed agreement, flags what is missing or suspicious, and tracks every later change.

The Gig Workers Act 2025 (Act 872) came into force on 31 March 2026, and KESUMA estimates about 1.64 million people work in Malaysia's gig economy ([KESUMA FAQ](https://www.mohr.gov.my/aktapekerjagig2025/assets/documents/faq.pdf)). Most still agree on jobs informally, so the new protections are hard to use without a clear record.

## Live

| | Link |
|---|---|
| Web app | https://hackathon-ilmu.vercel.app |
| Demo video | _coming soon_ |
| API docs | https://dahjanji-backend.onrender.com/docs |
| Health check | https://dahjanji-backend.onrender.com/api/v1/health |

The backend runs on a free instance, so the first request after a quiet period can take up to a minute.

## What it does

1. Paste a job message in Malay, English or a mix.
2. Review the extracted details, missing information and warning signs.
3. Create an agreement and share a confirmation link with the hirer.
4. Check later messages for changes, and keep the history and payments.

## Highlights

- **Catches unfair changes.** If a hirer writes "kerja sampai 8 malam, bayaran sama RM120", Dah Janji shows the end time moving from 18:00 to 20:00 and the new total working hours, for the same pay.
- **Spots common scam signs**, such as an upfront deposit or a request for an IC photo, and explains why they matter.
- **Understands how Malaysians write**: Malay, English and Manglish, including phrases like "Sabtu ni" and "tambah 1 jam".
- **Knows which law applies.** Rights information is routed by work type and region: Act 872 for gig work, the Employment Act 1955 for part-time employees in Peninsular Malaysia and Labuan, and general guidance otherwise. Every item is verified against official sources.

<!-- Screenshots: add docs/screenshots/extraction.png, change-detection.png, scam-warning.png and reference them here. -->

ILMU extracts job details from messages, understands which terms a later message proposes to change, and drafts clarification and negotiation messages. Warning-sign rules, missing-field checks and the change comparison itself (old vs new values, money maths) are deterministic code. If the AI is unavailable, clarification falls back to a fixed template.

WhatsApp: the webhook is built, but the web app is the supported way to use Dah Janji and does not
depend on it. See [docs/integrations.md](docs/integrations.md).

## Built with ILMU

- **Developed with ILMUcode** (ILMU-GLM-5.3): the backend and AI engine were written and refactored with ILMUcode.
- **Powered by the ILMU API** (ilmu-mini-v3.3): the live app uses ILMU to extract job details from Malay, English and Manglish chats, understand which terms a later message proposes to change, and draft clarification and negotiation messages.

**Our own models run beside ILMU.** A scam-message classifier and a job-detail tagger (job title, place, hiring business) were written and trained by us and run on our own server, together with rules that read pay, hours and dates. They handle what they can confidently, so less text depends on the AI. See [docs/own-extractor.md](docs/own-extractor.md) and [docs/scam-model.md](docs/scam-model.md).

To save ILMU credit, the app skips the AI when the answer is already known or cannot change: the same message analysed again by the same worker on the same day, the same clarification requested again, and replies such as "ok see you" that mention no term.

## Privacy and safety

- Personal identifiers such as IC and bank account numbers are masked before text is stored or sent to the AI.
- Phone numbers and email addresses are also hidden from the AI when it reads a message.
- Names and street addresses are sent to the AI as stand-ins (for example "Encik PERSON_A") and swapped back in its answer. Detection is rule-based, so some names, such as a bare first name, can still reach the AI.
- Supabase row-level security and backend user checks keep each worker's agreements private.
- Confirmed agreement versions are locked; changes create a new version that needs confirmation again.
- If the AI is unavailable, the app still shows warning signs and the details our own code can read clearly (pay, hours, simple dates, payment method), and leaves the rest blank. With nothing readable it returns a clear error. Nothing is made up.
- Legal information shows only content verified against official sources, with a general-information disclaimer.

## Quality

- About 500 automated tests across the backend and AI engine, all runnable offline without real keys.
- The AI is never trusted for numbers: pay, working hours and simple dates stated clearly in a message are read by our own code and override the AI; comparisons and money maths are deterministic code.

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

## Known limitations

- The backend runs on a free Render instance, so the first request after a quiet period can take up to a minute.
- Email confirmation is turned off for the hackathon so reviewers can sign in immediately. In production it would be on, with a custom SMTP provider.
- WhatsApp ingestion is built, but the web app is the supported way to use Dah Janji.
- Legal information is general guidance, not legal advice.

## Team

| Member | Area |
|---|---|
| Eunice Chan | Frontend and UI |
| Chin Wen Hui | Backend and database |
| Suchir Ganesh | AI engineering |
| Yap Wen Min | Deployment and external API integration |
