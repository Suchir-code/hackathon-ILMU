# Testing (SRS 14)

How the Dah Janji backend is tested, current results, and how our tests map
to the SRS end-to-end scenarios (SRS 14.3) and user-acceptance plan (SRS 14.4).

## Running the tests

### Backend unit tests (offline)

```bash
cd backend
pytest
```

The suite is **fully offline**. `tests/conftest.py` installs an autouse guard
that patches `get_supabase` in `app.core.db` **and every `app.repositories.*`
module** (they import it by name), so any test that reaches the real Supabase
client without mocking it fails loudly instead of silently depending on
`.env` credentials and network access. This is verified in CI by running the
suite with no Supabase keys at all.

### Integration tests (WhatsApp/OCR/STT adapters)

```bash
# from the repo root
python -m pytest -q integrations
```

Covers the integrations package: webhook parsing, signature verification,
de-duplication, and adapter error handling.

### Lint

```bash
cd backend
ruff check .        # config in ruff.toml (line length 100)
ruff format .       # canonical formatter
```

### Smoke test (real server + real Supabase)

```bash
cd backend
uvicorn app.main:app --reload                          # terminal 1
python scripts/smoke_test.py                           # terminal 2, defaults to http://localhost:8000
python scripts/smoke_test.py --base-url https://dahjanji-backend.onrender.com
```

The target can also be set with the `BASE_URL` or `SMOKE_BASE_URL`
environment variable (`--base-url` wins). Requires `TEST_EMAIL` /
`TEST_PASSWORD` (and `TEST_EMAIL_2` / `TEST_PASSWORD_2` for the cross-user
isolation check) in `backend/.env`; the test users are created on the fly if
they don't exist. Never prints tokens, passwords, or full response bodies.

The smoke test walks the whole product flow: analyse (with an IC-masking
check against the stored row), job fetch, agreement create → edit draft →
confirmation link → public confirm → acknowledge → locked-version 409 →
change detection → revision accept → payments (partial, outstanding, full) →
profile → authed rights → upload → cross-user isolation.

### Masking audit (ad-hoc)

```bash
cd backend
python scripts/check_masking.py
```

Reads every `job_submissions.normalised_text` row with the service-role
client and reports (counts and row ids only, never the text) how many contain
an unmasked IC-like pattern or a 13–17 digit run. Last run: 14 rows scanned,
0 hits.

## Current results

| Suite | Result |
|---|---|
| Backend unit tests | 351 passed, fully offline |
| Integration tests | 21 passed |
| ruff check | clean |
| Local smoke test | 47/47 steps |
| Deployed smoke test | blocked — the Render deployment rejects valid Supabase tokens (auth 401); environment issue, not code |

## E2E scenario coverage (SRS 14.3)

| SRS scenario | Unit tests | Smoke test | Notes |
|---|---|---|---|
| E2E-001 Submit complete job offer | ✅ `test_jobs_endpoints` happy path | ✅ analyse step | |
| E2E-002 Submit incomplete job offer | ✅ `test_required_fields` (all required-field cases) | ✅ missing_fields asserted | |
| E2E-003 Submit suspicious job offer | ✅ `test_risk_rules` (all 5 rule groups) | ✅ scam text step | |
| E2E-004 Correct extracted payment | ✅ `test_agreements_endpoints` PATCH draft | ✅ PATCH draft step (payment_amount 120.00 → 150.00) | |
| E2E-005 Create agreement | ✅ POST /agreements tests | ✅ agreement created as v1 draft | |
| E2E-006 Employer acknowledges | ✅ confirm flow tests (acknowledge path) | ✅ acknowledge + status confirmation_recorded | |
| E2E-007 Employer proposes lower payment | ✅ `test_change_detection` payment_decrease −RM30.00 | ✅ changes/analyse step | |
| E2E-008 Employer adds working hours | ✅ `test_change_detection` hours (6→9, delta 9.0) | ✅ same step | |
| E2E-009 Submit unrelated message | ✅ omitted/repeated fields → no change | ✅ (mock extractor returns identical fields → 0 changes) | Real detection needs the ILMU provider |
| E2E-010 Approve revised terms | ✅ accept creates v+1, confirmed v1 untouched | ✅ revisions accept step | |
| E2E-011 Retrieve previous agreement | ✅ GET versions (newest first, v1 locked) | ✅ versions steps | |
| E2E-012 Access another user's agreement | ✅ cross-user 404 tests on every endpoint | ✅ second-user 404 check | |
| E2E-013 Invalid confirmation token | ✅ wrong/expired/used token → same 404 | ✅ used-token 404 step | |
| E2E-014 AI provider unavailable | ✅ adapter 503/502/422 mapping + nothing saved | ✅ upload 503 (OCR not configured) | |
| E2E-015 WhatsApp unavailable | ✅ webhook unmounts cleanly (import guard test) | ✅ web endpoints all pass while WhatsApp is not configured | |
| E2E-016 Duplicate webhook event | ✅ `integrations` dedupe tests | — (webhook not exercised by smoke; requires WhatsApp setup) | |
| E2E-017 Record partial payment | ✅ `test_payments` partial/paid/outstanding | ✅ partial + outstanding + full steps | |
| E2E-018 Malicious prompt instructions | ✅ input length caps (10k), validation errors, masking of injected IC/bank numbers | ✅ IC masked in stored text | Prompt-injection hardening of the AI prompt itself lives in ai_engine |

## Known limitations

- **10-digit numbers starting with 01 are treated as phone numbers and not
  masked.** The masking regexes deliberately keep Malaysian phone numbers
  intact, so a 10-digit bank account starting with 01 would survive masking.
- **The rate limit on the public confirm endpoints is in-memory**
  (sliding window per IP, single process). Correct for one backend instance;
  needs Redis or similar before scaling to multiple instances.
- **Some multi-table flows are not wrapped in a single transaction** (job +
  risk assessment save, acknowledge, revision accept). A failure between
  writes can leave partial state; each individual write is idempotent, but
  there is no rollback across tables.
- **Upload returns 503 until `OCR_*` / `STT_*` are configured** — the
  adapters raise "provider not configured" and the endpoint maps that to
  `{"detail": "Could not read the file. Please paste the text instead."}`.
- **AI extraction is a mock** until ai_engine's ILMU provider is integrated
  (`USE_MOCK_AI=true`). All extraction results in the smoke test come from
  the fixed mock, so real extraction quality is untested.
- **Payment `expected_amount` uses the stated rate as-is** for hourly/daily
  jobs — it is not multiplied out to a total. A RM120/day 3-day job records
  `expected_amount` 120.00, not 360.00.
- **Legal rights content is only returned once marked `verified: true`** in
  `app/core/legal_rights.yaml`. All drafted items are currently unverified,
  so `/rights` returns `rights: []` (routing + reason + disclaimer only).

## Real-user testing (6 Dec)

Per SRS 14.4: real users test with genuine job arrangements or consented
historical conversations. **Simulated results below are from automated
tests, not actual product usage** — this table is for the real-user session
only.

| Participant (anonymised) | Scenario | Workflow completed | Difficulties | Incorrect extraction | Usefulness of scam explanation | Clarity of changes | Repeated usage | Result | Feedback | Issue found |
|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | |
