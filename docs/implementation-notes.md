# Implementation notes — deviations from the SRS

*Updated 7 December 2026.*

Written so each item can be pasted straight into the SRS. The SRS remains
the source of truth for intent; these notes record where the running system
differs, with the reason.

## 1. Missing-field detection and scam indicators (SRS Section 10.3)

**SRS Section 10.3 assigns** `identify_missing_fields()` and
`assess_scam_risk()` **to the AI module** — our implementation differs.
The split below is agreed by the team. As implemented:

- Missing-field detection uses a configurable required-field list in the
  backend (`required_fields` in `app/core/config.py`).
- Explicit scam indicators are deterministic rules in the backend
  (`app/services/risk.py`).
- Change analysis uses `ai_engine.extract_proposed_changes` to understand
  which fields a message proposes (relative edits such as "tambah 1 jam"
  resolved to absolute values), while the backend's `detect_changes` does
  all comparison, classification and money maths.
- Clarification and negotiation messages use
  `ai_engine.generate_clarification` / `generate_negotiation_message`
  (`mode` field on `POST /jobs/{id}/clarification`). In real mode,
  clarification falls back to the deterministic template on AI failure and
  negotiation returns 503.
- The AI engine owns extraction and AI-assisted analysis, and is called only
  through the AI service adapter (`services/ai_adapter.py`).

## 2. Legal routing implemented, verified-content-only (FR-049)

Legal routing is fully implemented (`app/services/legal_routing.py` +
`GET /api/v1/rights`), but **only content marked `verified: true` in
`app/core/legal_rights.yaml` is returned** — all 8 items were verified on 4
December 2026 against official sources (Act 872, the KESUMA FAQ, Employment
Act 1955 and the Part-Time Regulations), so `/rights` returns real content;
routing, reason and disclaimer are always included. Scope has been refined from the SRS:

- **Gig Workers Act 2025 (Act 872)** applies to platform work, or
  non-platform work only when the service category is in the Act's Schedule
  (acting, film production, music, aesthetic, translation, journalism,
  prenatal/postnatal care, elderly/palliative/rehab care,
  photography/videography — "other" is accepted as a profile value but is
  **not** in the Schedule and never routes to gig_workers_act).
- **Employment Act 1955** applies to Peninsular Malaysia and Labuan only —
  Sabah and Sarawak route to general.

## 3. Data model additions beyond SRS section 8

| Addition | Purpose |
|---|---|
| `job_submissions.extracted_fields` (jsonb) | Stores the extractor output so `GET /jobs/{id}` can rebuild the response without re-running the AI |
| `users.via_platform` (bool) | Act 872 platform-work routing input |
| `users.service_category` (text) | Act 872 Schedule routing input |
| `users.work_region` (text: `peninsular_labuan`/`sabah`/`sarawak`) | Employment Act 1955 territorial scope |
| `users.whatsapp_phone` (text, unique when present) | Links WhatsApp messages to the account (normalised digits-only) |

Applied via `migrations/002_profile_routing.sql` and
`migrations/003_whatsapp_phone.sql`.

## 4. API additions beyond SRS section 9

| Endpoint | Purpose | Why beyond SRS 9 |
|---|---|---|
| `GET/PATCH /api/v1/me` | User profile (routing inputs + WhatsApp number) | Needed to drive routing without query params |
| `GET /api/v1/rights` | Legal routing + rights content | SRS lists the routing rules; the endpoint is the realisation |
| `GET /api/v1/agreements/{id}/changes` | List detected changes | SRS 9.2 defines change detection but not the list endpoint |
| `POST /api/v1/agreements/{id}/acknowledgements` | Worker-recorded acknowledgement (`user_submitted`) | Distinct from platform-link confirmation (SRS 9.3) |
| `GET /api/v1/payments/outstanding` | Cross-agreement outstanding list | SRS 9.4 lists per-agreement payments only |
| `GET /api/v1/mock/job-card` | Sample job card for frontend development | Temporary, removed once flows are live |

All routes carry the `/api/v1` prefix per the agreed contract.

## 5. Field naming

The API uses these names throughout (see `docs/api-contract.md`):
`additional_terms` (original payment/other wording, e.g. "bayar lepas
event"), `payment_unit` (hour|day|week|month|job), `source_quotes`
(field → supporting quote), `uncertain_fields`. Money serialises as a
string with exactly two decimals (`"120.00"`); times as `HH:MM`.

## 6. Personalised legal classification kept outside core processing (SRS 10.2 H)

SRS 10.2 H requires personalised legal classification to stay outside the
core processing workflow. **Satisfied:** `/rights` is a separate endpoint
that the job pipeline never calls — routing inputs are read from the profile
(query params override) only when a user or the frontend explicitly requests
rights information, and no analysis or persistence step consults legal
routing.
