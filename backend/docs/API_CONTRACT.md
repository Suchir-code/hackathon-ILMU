# Dah Janji — API Contract (v0.1, 1 Dec)

Please read and reply in the group if anything should change. Once we agree, we all follow this.

---

## Part A — For the AI teammate: `extract(text) -> JobFields`

**Input:** one string. This is the chat / job post text, **already masked** by the backend (IC and bank numbers replaced with `[IC]` and `[BANK]`).

**Output:** one JSON object with exactly these keys.

| Field | Type | Example | Notes |
|---|---|---|---|
| `client_name` | string or null | `"Encik Faiz (Faiz Events)"` | Person or company giving the job |
| `worker_name` | string or null | `"Aina"` | |
| `service_description` | string or null | `"Event crew for a wedding"` | Short, 1 line |
| `location` | string or null | `"Dewan Seri Kembangan"` | |
| `start_date` | string or null | `"2026-12-13"` | **Always `YYYY-MM-DD`** |
| `end_date` | string or null | `"2026-12-13"` | Same format |
| `work_hours` | string or null | `"8am - 6pm"` | Free text |
| `rate_amount` | number or null | `120` | **Number only, MYR.** No `"RM"`, no commas |
| `rate_unit` | one of `hour` `day` `week` `month` `job`, or null | `"day"` | `job` = fixed price for whole job |
| `total_amount` | number or null | `120` | Only if stated or obvious |
| `currency` | string | `"MYR"` | Always `"MYR"` for now |
| `payment_method` | one of `bank_transfer` `cash` `ewallet` `other`, or null | `"bank_transfer"` | TNG / GrabPay / DuitNow QR = `ewallet` |
| `payment_due_date` | string or null | `"2026-12-20"` | `YYYY-MM-DD`. Only if a real date can be worked out |
| `payment_terms_text` | string or null | `"bayar lepas event"` | Original wording about payment |
| `deliverables` | list of strings | `["10 edited photos"]` | Empty list `[]` if none |
| `obligations` | string or null | `"Wear black shirt"` | What the worker must do or bring |
| `benefits` | string or null | `"Lunch provided"` | Meals, transport, insurance, etc. |
| `revisions_allowed` | integer or null | `2` | Mostly for freelancers |
| `cancellation_terms` | string or null | `"Cancel 3 days before, no charge"` | |
| `source_quotes` | object | `{"rate_amount": "RM120 sehari"}` | Field name → short quote from the chat that supports it |
| `uncertain_fields` | list of strings | `["payment_due_date"]` | Fields you filled but are not sure about |

### Rules

1. **If it is not in the text, return `null`. Never guess.** For example, "bayar lepas event" → `payment_due_date: null`, `payment_terms_text: "bayar lepas event"`.
2. Return only JSON. No markdown, no explanation.
3. Bahasa Melayu, English, Manglish, and mixed text must all work.
4. Relative dates ("Sabtu ni", "next Friday") need a reference date. The backend will send today's date as a second argument later: `extract(text, today="2026-12-01")`.
5. **Do not** calculate `missing_fields`. The backend does that.
6. The backend validates your output with Pydantic. Wrong types (e.g. `"RM120"` in `rate_amount`) will be rejected.

### Full example

Input:
```
Hi Aina, Sabtu 13 Dis ada wedding kat Dewan Seri Kembangan. Crew 8am-6pm, RM120 sehari.
Pakai baju hitam, datang 7.45. Bayar lepas event, transfer bank.
```

Output:
```json
{
  "client_name": null,
  "worker_name": "Aina",
  "service_description": "Event crew for a wedding",
  "location": "Dewan Seri Kembangan",
  "start_date": "2026-12-13",
  "end_date": "2026-12-13",
  "work_hours": "8am - 6pm",
  "rate_amount": 120,
  "rate_unit": "day",
  "total_amount": 120,
  "currency": "MYR",
  "payment_method": "bank_transfer",
  "payment_due_date": null,
  "payment_terms_text": "bayar lepas event",
  "deliverables": [],
  "obligations": "Wear black shirt, arrive 7:45am",
  "benefits": null,
  "revisions_allowed": null,
  "cancellation_terms": null,
  "source_quotes": {"rate_amount": "RM120 sehari", "payment_terms_text": "Bayar lepas event"},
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
  "missing_fields": ["client_name", "payment_due_date", "benefits"],
  "scam_flags": [],
  "confirm_url": null,
  "created_at": "2026-12-01T14:30:00Z",
  "confirmed_at": null
}
```

| Key | Meaning |
|---|---|
| `agreement_id` | UUID. Use in URLs like `/agreements/{id}` |
| `version` | Starts at 1. Goes up each time a change is accepted |
| `status` | `draft` → `pending_confirmation` → `confirmed` → (`change_pending`) → `completed` |
| `fields` | The job details (Part A) |
| `missing_fields` | Field names to highlight in red ("Belum dinyatakan") |
| `scam_flags` | Short warning strings, e.g. `"Asks for upfront deposit"`. Empty = no flags |
| `confirm_url` | Link to send to the client. Only set when status is `pending_confirmation` |
| `created_at`, `confirmed_at` | ISO 8601, UTC. Convert to Malaysia time for display |

### Display tips

- Money: show `rate_amount` as `RM120.00 / hari` using `rate_unit`.
- Dates: show `2026-12-13` as `13 Dis 2026`.
- Once `status` is `confirmed`, the card is **read-only**. Edits create a new version.

### Required fields (used to compute `missing_fields`)

`client_name`, `service_description`, `start_date`, `rate_amount`, `rate_unit`, `payment_method`, `payment_due_date`, `benefits`

These are based on the mandatory terms in the Gig Workers Act 2025.

### Errors

All errors look like `{"detail": "message"}` with the usual HTTP codes (400, 401, 404, 422).

### Available now

- `GET /health` → `{"status": "ok"}`
- `GET /mock/job-card` → a sample Job Card so you can build the UI today

Endpoints coming next (2–3 Dec): `POST /inputs`, `GET /agreements`, `GET /agreements/{id}`, `PATCH /agreements/{id}`, `POST /agreements/{id}/confirmations`, `GET/POST /confirm/{token}`.
