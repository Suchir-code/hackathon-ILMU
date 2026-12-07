# Dah Janji — API Contract (v0.2, 1 Dec)

The SRS is the source of truth; this contract mirrors it. Please read and reply in the group if anything should change. Once we agree, we all follow this.

All routes are prefixed with **`/api/v1`**.

---

## Part A — For the AI teammate: `extract_job_information(text) -> JobFields`

**Input:** one string. This is the chat / job post text, **already masked** by the backend (IC and bank numbers replaced with `[IC]` and `[BANK]`).

**Output:** one JSON object with exactly these keys. Unknown = `null`. Never guess.

| Field | Type | Example | Notes |
|---|---|---|---|
| `job_title` | string or null | `"Event crew for a wedding"` | Short, 1 line |
| `job_description` | string or null | `"Setup, usher, and cleanup"` | |
| `hiring_party` | string or null | `"Encik Faiz (Faiz Events)"` | Person or company giving the job |
| `worker_name` | string or null | `"Aina"` | |
| `work_date` | string or null | `"2026-12-13"` | **Always `YYYY-MM-DD`** |
| `start_time` | string or null | `"08:00"` | **Always `HH:MM`** (24h) |
| `end_time` | string or null | `"18:00"` | Same format |
| `working_duration` | string or null | `"10 hours"` | Free text |
| `work_location` | string or null | `"Dewan Seri Kembangan"` | |
| `responsibilities` | string or null | `"Wear black shirt, arrive 7:45am"` | What the worker must do / bring |
| `payment_amount` | string or null | `"120.00"` | **Exactly 2 decimal places, no `"RM"`, no commas.** The backend stores it as `Decimal` and serializes as a string — never send a float |
| `payment_unit` | one of `hour` `day` `week` `month` `job`, or null | `"day"` | `job` = fixed price for whole job |
| `currency` | string | `"MYR"` | Always `"MYR"` for now |
| `payment_method` | one of `bank_transfer` `cash` `ewallet` `other`, or null | `"bank_transfer"` | TNG / GrabPay / DuitNow QR = `ewallet` |
| `payment_deadline` | string or null | `"2026-12-20"` | `YYYY-MM-DD`. Only if a real date can be worked out |
| `additional_terms` | string or null | `"bayar lepas event"` | Original wording about payment or other terms |
| `benefits` | string or null | `"Lunch provided"` | Meals, transport, insurance, etc. |
| `source_quotes` | object | `{"payment_amount": "RM120 sehari"}` | Field name → short quote from the chat that supports it |
| `uncertain_fields` | list of strings | `["payment_deadline"]` | Fields you filled but are not sure about |

### Rules

1. **If it is not in the text, return `null`. Never guess.** For example, "bayar lepas event" → `payment_deadline: null`, `additional_terms: "bayar lepas event"`.
2. Money fields are handled as `Decimal` on the backend and serialized with exactly 2 decimal places (`"120.00"`) — never send floats with rounding artifacts (e.g. `120.00000001`).
3. `start_time` / `end_time` are serialized as `"HH:MM"` (24h, no seconds), e.g. `"08:00"`, `"18:30"`.
4. Machine-readable versions of these shapes live in `contracts/schemas/` (JSON Schema, regenerated with `backend/scripts/export_schemas.py`); example payloads live in `contracts/examples/`.
5. Return only JSON. No markdown, no explanation.
6. Bahasa Melayu, English, Manglish, and mixed text must all work.
7. Relative dates ("Sabtu ni", "next Friday") need a reference date. The backend will send today's date as a second argument later: `extract_job_information(text, today="2026-12-01")`.
8. **Do not** calculate `missing_fields`. The backend does that.
9. The backend validates your output with Pydantic. Wrong types (e.g. `"RM120"` in `payment_amount`) will be rejected.

### Full example

Input:
```
Hi Aina, Sabtu 13 Dis ada wedding kat Dewan Seri Kembangan. Crew 8am-6pm, RM120 sehari.
Pakai baju hitam, datang 7.45. Bayar lepas event, transfer bank.
```

Output:
```json
{
  "job_title": "Event crew for a wedding",
  "job_description": "Setup, usher, and cleanup for a wedding reception",
  "hiring_party": null,
  "worker_name": "Aina",
  "work_date": "2026-12-13",
  "start_time": "08:00",
  "end_time": "18:00",
  "working_duration": "10 hours",
  "work_location": "Dewan Seri Kembangan",
  "responsibilities": "Wear black shirt, arrive 7:45am",
  "payment_amount": "120.00",
  "payment_unit": "day",
  "currency": "MYR",
  "payment_method": "bank_transfer",
  "payment_deadline": null,
  "additional_terms": "bayar lepas event",
  "benefits": null,
  "source_quotes": {"payment_amount": "RM120 sehari", "additional_terms": "Bayar lepas event"},
  "uncertain_fields": []
}
```

---

## Part B — For the frontend teammate: the Job Card

Every agreement endpoint returns this object.

```json
{
  "agreement_id": "6b1f2c1e-4c1a-4f57-9a8e-2d3c5b7e9f10",
  "version": 1,
  "status": "draft",
  "fields": { "...": "same JobFields object as Part A" },
  "missing_fields": [],
  "risk_assessment": {
    "assessment_status": "no_warning_signs_identified",
    "indicators": []
  },
  "confirm_url": null,
  "created_at": "2026-12-01T14:30:00Z",
  "confirmed_at": null
}
```

| Key | Meaning |
|---|---|
| `agreement_id` | UUID. Use in URLs like `/api/v1/agreements/{id}` |
| `version` | Starts at 1. Goes up each time a change is accepted |
| `status` | One of: `draft`, `awaiting_confirmation`, `confirmation_recorded`, `acknowledgement_submitted`, `revision_pending`, `cancelled` |
| `fields` | The job details (Part A) |
| `missing_fields` | Field names to highlight in red ("Belum dinyatakan") |
| `risk_assessment` | Risk summary (below); replaces the old `scam_flags` |
| `confirm_url` | Link to send to the hiring party. Only set when status is `awaiting_confirmation` |
| `created_at`, `confirmed_at` | ISO 8601, UTC. Convert to Malaysia time for display |

### Risk assessment

```json
{
  "assessment_status": "warning_signs_detected",
  "indicators": [
    {
      "type": "upfront_payment_request",
      "explanation": "The hiring party asks the worker to pay before starting.",
      "evidence": "\"Deposit RM50 dulu sebelum confirm\""
    }
  ]
}
```

- `assessment_status` is one of `warning_signs_detected`, `more_information_required`, `no_warning_signs_identified` (default: `no_warning_signs_identified`). Any other value is rejected with 422.
- `indicators` is a list of `{type, explanation, evidence}` objects; `explanation` is required, `evidence` is optional (null when there is no quote). Empty list when there is nothing to report. An indicator without `explanation` is rejected with 422.

### Display tips

- Money: show `payment_amount` as `RM120.00 / hari` using `payment_unit`.
- Dates: show `2026-12-13` as `13 Dis 2026`.
- Once `status` is `confirmation_recorded`, the card is **read-only**. Edits create a new version.

### Required fields (used to compute `missing_fields`)

`job_title`, `job_description`, `hiring_party`, `work_date`, `payment_amount`, `payment_unit`, `payment_method`, `payment_deadline`

`start_time`, `end_time`, and `work_location` are optional fields — the extractor still fills them when present in the text, but they don't count toward `missing_fields`.

This list is configurable in `backend/app/core/config.py` (`required_fields`). It reflects what our product asks the worker to confirm before proceeding — it is **not** a claim about any law's mandatory terms.

### Errors

All errors use the same shape, `{"detail": "message"}`, with the usual HTTP codes (400, 401, 404, 422, 500, 503). Validation errors are collapsed into a single readable string, never FastAPI's default array.

### Authentication

Private endpoints (agreements, submissions — everything except `/health`, `/ready`, `/rights`, and the public confirm page) require a Supabase JWT:

```
Authorization: Bearer <supabase-access-token>
```

A missing or invalid token returns `401 {"detail": "Not authenticated."}`. Tokens are never logged. Public endpoints stay open so the hiring party's confirm page and the health probes work without a login.

### Privacy

Before text is stored or sent to the AI, the backend masks Malaysian IC numbers as `[IC]` and bank account numbers as `[BANK]`. Phone numbers, money amounts, and dates are left untouched.

---

## Part C — Legal rights routing

`GET /api/v1/rights?is_citizen_pr=&worker_type=&via_platform=&service_category=&work_region=`

- `is_citizen_pr`: `true` / `false` / omitted
- `worker_type`: `per_job` / `part_time_employee` / omitted
- `via_platform`: `true` / `false` / omitted
- `service_category`: one of the Act 872 Schedule categories / omitted
- `work_region`: `peninsular_labuan` / `sabah` / `sarawak` / omitted

**When authenticated** (Bearer token) and a param is omitted, the saved profile value (from `PATCH /api/v1/me`) is used; explicit params always override. Without auth the endpoint stays public and omitted params count as unanswered.

Routing is rule-based (no AI). Scope rules: Act 872 (Gig Workers Act 2025) covers platform work, or non-platform work only in its Schedule; the Employment Act 1955 covers Peninsular Malaysia and Labuan only:

| Condition | Routing result |
|---|---|
| `part_time_employee` **and** `work_region = peninsular_labuan` | `employment_act` |
| `part_time_employee` **and** `work_region` in `sabah`/`sarawak`/unknown | `general` |
| `per_job` + citizen/PR + (`via_platform = true` **or** `service_category` in the Schedule) | `gig_workers_act` |
| everything else, including unknown/null answers | `general` |

Act 872 Schedule categories: `acting`, `film_production`, `music`, `aesthetic`, `translation`, `journalism`, `prenatal_postnatal_care`, `elderly_palliative_rehab_care`, `photography_videography`, `other`.

Response:

```json
{
  "routing": "gig_workers_act",
  "reason": "Platform work by a citizen or PR falls under the Gig Workers Act.",
  "rights": [
    {
      "law": "Gig Workers Act",
      "title": "…",
      "summary": "…",
      "source_name": "…",
      "source_url": "…",
      "verified": true
    }
  ],
  "disclaimer": "General information, not legal advice."
}
```

The rights content lives in `backend/app/core/legal_rights.yaml`, where each routing key maps to a list of items. **Only items with `verified: true` are returned** — so `rights` is an empty list `[]` for now, since every item is a placeholder pending verification against its official source. The routing result, the reason, and the disclaimer are always included.

### GET / PATCH /api/v1/me (**auth**)

The profile that drives routing. Fields: `display_name` (≤100), `preferred_language` (`ms`|`en`), `is_citizen_pr`, `worker_type` (`per_job`|`part_time_employee`), `via_platform`, `service_category` (Schedule categories above), `work_region`, `whatsapp_phone`. Only these fields — PATCH ignores anything else, and no email or ids are ever returned.

`whatsapp_phone` accepts `+60...`, `60...` or `01...` forms and is normalised to digits-only with the 60 country code (e.g. `+60 12-345 6789` → `60123456789`); it links WhatsApp messages to the account.

---

## Part D — Job analysis (SRS 9.1)

**Auth required** for these endpoints (`Authorization: Bearer <supabase-access-token>`).

### POST /api/v1/jobs/analyse

Body:

```json
{
  "text": "Hi Aina, Sabtu 13 Dis ada wedding... RM120 sehari, bayar lepas event.",
  "source_type": "text"
}
```

- `text`: required, 1–10,000 characters (whitespace-only is rejected with 422). Only `"text"` is accepted for now.
- The pipeline: mask IC/bank numbers → extract fields → compute `missing_fields` → run the rule-based risk check → save the submission and the risk assessment.
- Only **masked** text is ever stored or sent to the AI extractor (`[IC]` / `[BANK]`).
- If the AI extraction fails, **nothing is saved** (500 `{"detail": "Internal server error."}`).

Response (`200`):

```json
{
  "job_id": "6b1f2c1e-4c1a-4f57-9a8e-2d3c5b7e9f10",
  "fields": { "...": "same JobFields object as Part A" },
  "missing_fields": ["payment_deadline"],
  "risk_assessment": { "...": "as Part B" }
}
```

Risk rules (rule-based, no AI): upfront payment / deposit / "yuran pendaftaran" requests, OTP or bank login requests, suspicious links (shortened URLs), unrealistic pay claims, requests for IC photos. Each hit produces one indicator with a human explanation and the masked evidence snippet.

### POST /api/v1/jobs/upload (FR-007, FR-010)

Multipart file upload (`multipart/form-data`, field name `file`). Images: PNG, JPEG, WebP (max 5 MB). Audio: OGG, MP3, M4A, WAV (max 10 MB). Other types → `415`; too large → `413`.

The file is converted to text by the OCR/STT adapters, then runs **exactly the same pipeline** as `/jobs/analyse` (mask → extract → missing fields → risk → save, with `source_type` `"image"` or `"audio"`). The **raw file is never stored** — only the masked, converted text.

When the OCR/STT provider is not configured or fails: `503 {"detail": "Could not read the file. Please paste the text instead."}` and nothing is saved.

Response: the analyse response plus `warnings` from the adapter (e.g. "Voice was transcribed automatically and may contain errors").

### GET /api/v1/jobs/{job_id}

Returns the same shape as the analyse response. `404 {"detail": "Job not found."}` when the job doesn't exist **or belongs to another user** (no way to probe other users' job ids).

### POST /api/v1/jobs/{job_id}/clarification (**auth**)

Generates an editable message the worker can send to the hiring party. Body:

```json
{"language": "ms" | "en", "mode": "clarification" | "negotiation"}
```

`language` defaults to `ms`; `mode` defaults to `"clarification"` (FR-021 — existing callers sending no mode keep the clarification behavior; `"negotiation"` asks for better terms using only the job's own stated values, never invented ones).

```json
{
  "job_id": "...",
  "language": "ms",
  "mode": "clarification",
  "message": "Assalamualaikum ... \n- Tarikh akhir bayaran:\n...",
  "missing_fields": ["payment_deadline"]
}
```

Behavior by mode (real-AI mode generates the message via ai_engine; mock mode uses the deterministic template):

- **clarification**: AI failure falls back to the deterministic template — still `200`. The message lists only missing-field labels; it never invents values.
- **negotiation**: AI failure → `503 {"detail": "AI service is unavailable. Please try again."}` (there is no deterministic negotiation template). In mock mode (`USE_MOCK_AI=true`) negotiation is always `503` — it needs a real AI key.

`404` for missing or other users' jobs.

### AI integration notes

The backend delegates to the `ai_engine` package (`USE_MOCK_AI=false`), passing `today` (Asia/Kuala_Lumpur, `YYYY-MM-DD`) so relative phrases like "Sabtu ni" resolve. This covers job extraction, **change-message understanding** (`extract_proposed_changes`: the AI decides which fields the message proposes and resolves relative edits like "tambah 1 jam" to absolute values — the backend's deterministic comparator still computes all differences and classifications), and **clarification/negotiation messages**. AI failures map to: `422` invalid input, `503 {"detail": "AI service is unavailable. Please try again."}` (provider error, misconfiguration, or >20s timeout), `502 {"detail": "AI returned an invalid response."}` (output failed validation). On any AI failure in the analysis pipeline nothing is saved.

---

## Part E — Agreements (SRS 9.2)

**Auth required** for every endpoint in this part. Every request verifies ownership: a missing agreement *or one belonging to another user* returns `404 {"detail": "Agreement not found."}` (E2E-012 — job/agreement ids cannot be probed).

### POST /api/v1/agreements

Body:

```json
{
  "job_id": "7c2d3e4f-...",
  "fields": { "...": "JobFields as Part A, after the worker reviewed them" }
}
```

Creates the agreement (`status: draft`) and version 1 from the worker-reviewed fields, then sets `current_version_id`. `404 {"detail": "Job not found."}` when the job is missing or someone else's. If the version insert fails, the agreement row is rolled back — no orphans. Response: the Job Card (Part B).

### GET /api/v1/agreements

The user's agreements, newest first. Rows carry just enough for a list view:

```json
[
  {
    "id": "6b1f2c1e-...",
    "job_title": "Event crew for a wedding",
    "hiring_party": "Encik Faiz (Faiz Events)",
    "status": "draft",
    "updated_at": "2026-12-02T14:30:00Z"
  }
]
```

### GET /api/v1/agreements/{id}

The full Job Card (Part B) for the current version.

### PATCH /api/v1/agreements/{id}/draft

Body: `{"fields": {...}}` — the full replacement of the draft's JobFields. Allowed only while the agreement is still `draft` **and** the current version is not locked. Otherwise `409 {"detail": "Agreement is no longer a draft."}`. Response: the updated Job Card.

### GET /api/v1/agreements/{id}/versions

All versions, newest first (proposed changes are stored separately, not as versions):

```json
[
  { "id": "...", "version_number": 2, "is_locked": false, "created_at": "..." },
  { "id": "...", "version_number": 1, "is_locked": true, "created_at": "..." }
]
```

### Status transitions

Validated by `backend/app/services/agreement_status.py`:

- `draft` → `awaiting_confirmation` → `confirmation_recorded` / `revision_pending`
- `revision_pending` → `awaiting_confirmation`
- `confirmation_recorded` → `acknowledgement_submitted` / `revision_pending`
- any non-cancelled status → `cancelled`
- everything else (skipping steps, no-ops, reviving a cancelled agreement) → `409 {"detail": "..."}`

---

## Part F — Confirmation (SRS 9.2, 9.3)

**Important framing:** a confirmation records that a link was acknowledged, or that the worker recorded an acknowledgement themselves. It is **not** a verified identity check and does **not** make the agreement legally enforceable.

### POST /api/v1/agreements/{id}/confirmation (**auth**)

Only from `draft` or `revision_pending`. Generates a one-time link token (`secrets.token_urlsafe(32)`), stores **only its SHA-256 hash** plus a 7-day expiry, linked to the current version, and moves the agreement to `awaiting_confirmation`.

Response:

```json
{
  "confirm_url": "https://<frontend>/confirm/<raw-token>",
  "expires_at": "2026-12-09T14:30:00Z",
  "confirmation_method": "platform_link"
}
```

The raw token appears exactly this once, in `confirm_url`. It is never stored or logged. `409` when the agreement is not in a confirmable state.

### GET /api/v1/confirm/{token} (**public**, rate-limited 20/min/IP)

The hiring party's preview of the agreement. Missing, expired, or already-used tokens all return `404 {"detail": "This link is invalid or has expired."}` — the three cases are indistinguishable so link state can't be probed.

Returns **only** these fields: `job_title`, `job_description`, `hiring_party`, `work_date`, `start_time`, `end_time`, `work_location`, `responsibilities`, `payment_amount`, `payment_unit`, `payment_method`, `payment_deadline`, `version_number`. No worker name, no user id, no agreement id.

### POST /api/v1/confirm/{token} (**public**, rate-limited)

Body:

```json
{"action": "acknowledge"}
{"action": "request_correction", "note": "payment should be RM150"}
```

- `note` is optional, max 1,000 chars.
- **acknowledge**: locks the version (`is_locked`), sets `latest_confirmed_version_id`, moves status to `confirmation_recorded`, consumes the token.
- **request_correction**: saves the note, moves status to `revision_pending`, consumes the token.
- Both return `409` if the agreement is no longer `awaiting_confirmation` (e.g. the link was already used).
- Responses: `{"result": "confirmed"}` or `{"result": "correction_requested"}`.

### POST /api/v1/agreements/{id}/acknowledgements (**auth**)

The **worker's own record** of the hiring party's acknowledgement (e.g. a WhatsApp reply or screenshot). Distinct from the platform link: the response is labelled `"confirmation_method": "user_submitted"`.

Body: `{"text": "...", "evidence_reference": "..."}` — at least one required.

Allowed from `awaiting_confirmation` or `confirmation_recorded`; moves status to `acknowledgement_submitted`.

### Rate limiting

The two public `/confirm/{token}` endpoints allow 20 requests per minute per IP; excess returns `429 {"detail": "Too many requests. Try again in a minute."}`.

---

## Part G — Change detection and revisions (SRS 9.2, FR-032 to FR-038)

**Auth required** everywhere; ownership checked (404 for others' agreements).

### POST /api/v1/agreements/{id}/changes/analyse

Body: `{"text": "..."}` (1–10,000 chars) — a new message from the hiring party that may revise the agreed terms. Requires a confirmed version; otherwise `409 {"detail": "No confirmed version to compare against."}`.

The pipeline: mask → **AI understanding** (ai_engine's `extract_proposed_changes`: which fields the message proposes, with relative edits like "tambah 1 jam" resolved to absolute values) → **deterministic comparison** against the latest confirmed version (the backend computes all differences, classifications and money math — the AI is never trusted for numbers). **Only fields the message actually states participate** — omitted or repeated terms are never changes (E2E-009). Money compares as Decimal, strings trimmed and case-insensitive. AI failure → `503`/`502` with nothing saved (see AI integration notes).

Response when changes exist:

```json
{
  "change_id": "...",
  "changes": [
    {
      "field": "payment_amount",
      "type": "payment_decrease",
      "old": "150.00",
      "new": "120.00",
      "explanation_bm": "Bayaran dikurangkan dari RM150.00 ke RM120.00 (-RM30.00)",
      "explanation_en": "Payment decreased from RM150.00 to RM120.00 (-RM30.00)"
    }
  ],
  "message": "1 change(s) detected. Review and accept or reject each one."
}
```

Change types: `payment_decrease`, `payment_increase`, `working_hours_change` (with `hours_delta` when both times exist), `responsibilities_added`, `payment_deadline_change`, `location_change`, `other_change`. Explanations use only actual values — nothing invented. When changes exist, the agreement moves to `revision_pending` and the change is saved with `review_status: pending`.

When nothing changed, **nothing is saved** and the response is `{"change_id": null, "changes": [], "message": "No changes to the agreed terms were found."}`.

### POST /api/v1/agreements/{id}/revisions

Body: `{"change_id": "...", "decision": "accept" | "reject"}`.

- **accept**: creates version N+1 = latest confirmed fields + the accepted new values (unlocked — it needs a fresh confirmation link), sets `current_version_id`, marks the change `accepted` with its `proposed_version_id`. The old confirmed version stays locked and unchanged. Response includes the new `version`.
- **reject**: marks the change `rejected`; nothing else changes. When no other pending changes remain, the agreement returns to its previously confirmed state.
- `409` when the change was already reviewed; `404` for missing/other-user changes.

### GET /api/v1/agreements/{id}/changes

The change list, newest first: `{id, changed_fields, review_status, proposed_version_id, created_at}`.

---

## Part H — Payments (SRS 9.4, FR-039 to FR-042, E2E-017)

**Auth required** everywhere; ownership checked (404 for others' agreements).

### GET /api/v1/agreements/{id}/payments

Returns the payment record, creating it on first access from the latest confirmed version (or the current version when nothing is confirmed): `expected_amount` = the version's `payment_amount`, plus `payment_unit` so the UI can show "per day/hour". `409 {"detail": "Payment amount is not set for this agreement."}` when no version carries an amount.

```json
{
  "agreement_id": "…",
  "expected_amount": "120.00",
  "payment_unit": "day",
  "received_amount": "50.00",
  "outstanding_amount": "70.00",
  "payment_deadline": "2026-12-20",
  "payment_status": "partially_paid",
  "last_updated_at": "2026-12-03T12:00:00Z"
}
```

`payment_status` is always **computed**, never stored as truth: `paid` when received ≥ expected, `partially_paid` when 0 < received < expected, `overdue` when not fully paid and the deadline is before today (Asia/Kuala_Lumpur), else `pending`.

### POST /api/v1/agreements/{id}/payments

The worker manually confirms money received (FR-042) — a screenshot alone never marks payment as received. Body:

```json
{"amount_received": "50.00", "note": "deposit received"}
```

`amount_received` must be > 0 with at most 2 decimal places; `note` is optional (≤500 chars). Adds to `received_amount` and recomputes the status. Amounts that would push received above 10× expected are rejected with `422` (almost surely an error). Response: the updated record.

### GET /api/v1/payments/outstanding

The user's agreements with `outstanding_amount > 0`, **overdue first**, then by `payment_deadline` (none last):

```json
[
  {
    "agreement_id": "…",
    "job_title": "Event crew for a wedding",
    "expected_amount": "120.00",
    "received_amount": "0.00",
    "outstanding_amount": "120.00",
    "payment_deadline": "2026-12-01",
    "payment_status": "overdue"
  }
]
```

---

## Part I — WhatsApp ingest (SRS 9.5, FR-043 to FR-046)

`POST /api/v1/webhooks/whatsapp` (**public**; Meta-verifies the token and the integrations package checks the signature). The webhook is mounted automatically when `integrations/` is importable — the backend prepends the repo root to `sys.path` at startup, so it works regardless of the launch directory (a startup log line reports whether `integrations` and `ai_engine` were found).

Flow per message (text, screenshot, or voice note — integrations converts images/audio to text first):

- **Unknown number** (not linked to any account via `whatsapp_phone`): a BM/English reply asking the worker to register on the web app and add their WhatsApp number in their profile. Nothing is analysed.
- **Known user**: the converted text runs the standard job pipeline (mask → extract → missing fields → risk → save). Text from WhatsApp is stored with `source_type "whatsapp"`; converted images/audio keep `"image"`/`"audio"`. The reply is a short BM/English summary — job title, pay, number of missing details, risk status — plus a link `FRONTEND_BASE_URL/jobs/{job_id}`.

Privacy: phone numbers are never logged in full (only the last 4 digits visible), and message text is never logged at all.

---

## Available now

- `GET /api/v1/health` → `{"status": "ok"}`
- `GET /api/v1/ready` → `{"status": "ready"}`, or `503` `{"detail": "Supabase connection unavailable."}` when the database check fails
- `GET /api/v1/rights` → legal routing (Part C, public; profile fallback when authed)
- `GET / PATCH /api/v1/me` → user profile (Part C, **auth required**)
- `POST /api/v1/jobs/analyse` → analyse a job post (Part D, **auth required**)
- `POST /api/v1/jobs/upload` → upload a screenshot or voice note (Part D, **auth required**)
- `POST /api/v1/jobs/{job_id}/clarification` → clarification template (Part D, **auth required**)
- `GET /api/v1/jobs/{job_id}` → fetch a previous analysis (Part D, **auth required**)
- `POST /api/v1/agreements` → create an agreement from a job (Part E, **auth required**)
- `GET /api/v1/agreements` → list agreements (Part E, **auth required**)
- `GET /api/v1/agreements/{id}` → full Job Card (Part E, **auth required**)
- `PATCH /api/v1/agreements/{id}/draft` → edit a draft (Part E, **auth required**)
- `GET /api/v1/agreements/{id}/versions` → version history (Part E, **auth required**)
- `POST /api/v1/agreements/{id}/confirmation` → generate a confirmation link (Part F, **auth required**)
- `GET /api/v1/confirm/{token}` → public confirm view (Part F, **public**)
- `POST /api/v1/confirm/{token}` → public acknowledge / request correction (Part F, **public**)
- `POST /api/v1/agreements/{id}/acknowledgements` → record the worker's own acknowledgement (Part F, **auth required**)
- `POST /api/v1/agreements/{id}/changes/analyse` → detect changes (Part G, **auth required**)
- `POST /api/v1/agreements/{id}/revisions` → accept/reject a change (Part G, **auth required**)
- `GET /api/v1/agreements/{id}/changes` → change list (Part G, **auth required**)
- `GET /api/v1/agreements/{id}/payments` → payment record (Part H, **auth required**)
- `POST /api/v1/agreements/{id}/payments` → record money received (Part H, **auth required**)
- `GET /api/v1/payments/outstanding` → outstanding payments (Part H, **auth required**)
- `POST /api/v1/webhooks/whatsapp` → WhatsApp ingest (Part I, **public**)
- `GET /api/v1/mock/job-card` → a sample Job Card so you can build the UI today
