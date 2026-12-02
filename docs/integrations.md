# External integrations

Owner: Yap Wen Min. Code: `integrations/`. All adapters return the same `NormalisedInput`:

```json
{ "source_type": "text|image|audio", "normalised_text": "...", "confidence": 0.9,
  "warnings": ["..."], "provider": "vision-api" }
```

Integrations never write agreement records (SRS 11). The backend passes an `IngestHandler` to the WhatsApp router and decides what happens with the text. The current handler in `backend/app/api/webhooks.py` is a placeholder that replies with a pointer to the web app; **backend owner: replace it with a call to the job-analysis service.**

## WhatsApp Cloud API (P1)

Endpoints: `GET/POST /api/v1/webhooks/whatsapp`.

Behaviour
- GET: answers Meta's challenge only when `hub.verify_token` equals `WHATSAPP_VERIFY_TOKEN`.
- POST: rejects anything without a valid `X-Hub-Signature-256` (HMAC-SHA256 of the raw body with `WHATSAPP_APP_SECRET`), returns 200 immediately and processes in the background.
- Duplicate `message.id`s are ignored (E2E-016). The store is in-memory: fine for one instance, but replace it with a DB-backed `DedupeStore` for multiple instances or restarts.
- Text, image and audio are handled. Other types get a polite "text, screenshot or voice note only" reply.
- Failures become a polite reply; the webhook always returns 200 for authenticated requests.

Setup
1. developers.facebook.com -> Create app (Business) -> add WhatsApp.
2. WhatsApp -> API Setup: note the temporary token, phone number ID, and add test recipient numbers.
3. App settings -> Basic: copy the App Secret into `WHATSAPP_APP_SECRET`.
4. WhatsApp -> Configuration: callback URL `https://<backend>/api/v1/webhooks/whatsapp`, verify token = `WHATSAPP_VERIFY_TOKEN`; subscribe to `messages`.

Known limits (verify against Meta's current docs before relying on them)
- The test number can only message a small list of pre-registered recipients.
- The temporary token expires (about 24 h); use a System User token for anything longer.
- Messages sent outside the 24-hour customer-service window need an approved template. We only reply to inbound messages, so replies stay within the window.
- Going to production needs a verified Meta Business account and a real number. If this is not ready by 5 Dec, the documented-feasibility outcome in the SRS applies and the web app stays the primary channel.

## Image / OCR (feeds P0 screenshot upload)

`integrations/image/`: validates type by magic bytes (PNG, JPEG, WebP), max 8 MB, then calls an OpenAI-compatible vision endpoint (`OCR_BASE_URL`, `OCR_API_KEY`, `OCR_MODEL`). The provider is an interface (`OcrAdapter`), so ILMU vision, Google Vision or Tesseract can be dropped in. Output always includes the warning to check amounts and dates.

Not done: automatic rotation fixes and pre-processing of blurry images. Unclear screenshots are reported through the "very little text" warning.

Backend hook: for `POST /jobs/upload`, call `extract_text_from_image(bytes)` and pass `.normalised_text` to the existing analysis flow. Catch `IntegrationError` and return its `message` as `{"detail": ...}`.

## Speech-to-text (P1)

`integrations/speech/`: OpenAI-compatible `/audio/transcriptions` (`STT_BASE_URL`, `STT_API_KEY`, `STT_MODEL`, `STT_LANGUAGE=ms`), max 16 MB. Output always carries a warning that amounts, dates and times must be checked.

Limitations to record after testing with real clips: dialect speech, Manglish code-switching, spoken numbers ("seratus lima puluh") and background noise. No accuracy claim is made until it is measured on real samples.

## Reliability rules

- Every HTTP call has a timeout; 429 and 5xx are retried up to 3 times with backoff, other errors are not.
- All failures surface as `IntegrationError` with a user-safe message (no keys, no provider internals).
- WhatsApp or provider outages must not affect the web workflow (E2E-015).
