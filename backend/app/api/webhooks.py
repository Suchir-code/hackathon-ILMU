"""WhatsApp webhook mount (SRS 9.5, FR-043 to FR-047).

The integrations package does the parsing, signature check and de-duplication.
The backend supplies the handler, so state changes stay in the backend.
If the package is not importable the route is simply not mounted; the web app
is unaffected.

Ingest (FR-043 to FR-046):
  * unknown number -> BM/English reply asking them to register and add their
    number in the web app
  * known user -> run the standard job pipeline on the (already converted)
    text, then reply with a short summary and a link to the job

Privacy: message text and phone numbers are never logged in full — phones
are masked to the last 4 digits, and no message content is logged at all.
"""

import logging
from typing import Optional
from uuid import UUID

from fastapi import APIRouter

from app.core.config import get_settings
from app.repositories import users as users_repo
from app.services.job_pipeline import analyse_and_store
from app.services.phone import mask_phone, normalise_phone

logger = logging.getLogger("dahjanji.webhooks")

router = APIRouter()

try:
    from integrations.common import NormalisedInput
    from integrations.whatsapp import MemoryDedupeStore, create_whatsapp_router
except ImportError:  # pragma: no cover - depends on how the app is launched
    logger.warning("integrations package not found; WhatsApp webhook disabled")
else:

    def _summary_reply(payload: dict) -> str:
        """Short BM/English summary: job title, pay, missing count, risk, link."""
        fields = payload["fields"]
        missing = payload["missing_fields"]
        risk = payload["risk_assessment"]
        base = get_settings().frontend_base_url.rstrip("/")
        job_url = f"{base}/jobs/{payload['job_id']}"

        title = fields.job_title or "Kerja baru / New job"
        pay = (
            f"RM{fields.payment_amount:.2f}"
            if fields.payment_amount is not None
            else "RM? / not stated"
        )
        risk_line = (
            "⚠ Mungkin ada tanda bahaya / possible warning signs"
            if risk.indicators
            else "Tiada tanda bahaya dikesan / no warning signs detected"
        )
        return (
            f"{title}\n"
            f"Bayaran / Pay: {pay}\n"
            f"Butiran kurang / Missing details: {len(missing)}\n"
            f"Risiko / Risk: {risk_line}\n\n"
            f"Semak & sahkan di / Review & confirm at: {job_url}"
        )

    def ingest(sender: str, data: NormalisedInput) -> str:
        """Handle one normalised WhatsApp message; returns the reply text.

        Never logs message text or full phone numbers.
        """
        phone = normalise_phone(sender)
        logger.info(
            "whatsapp_ingest sender=%s source=%s chars=%d",
            mask_phone(sender),
            data.source_type,
            len(data.normalised_text),
        )

        user: Optional[dict] = users_repo.get_user_by_whatsapp_phone(phone)
        if user is None:
            logger.info("whatsapp_unknown_number sender=%s", mask_phone(sender))
            return (
                "Nombor ini belum berdaftar dengan Dah Janji. Sila daftar di aplikasi web "
                "dan tambah nombor WhatsApp anda dalam profil. / This number isn't "
                "registered with Dah Janji yet. Please register on the web app and add "
                "your WhatsApp number in your profile."
            )

        # Map the adapter's source to the job_submissions check values. Text
        # arrives from WhatsApp as source_type "text" -> stored as "whatsapp";
        # images/audio are converted by integrations and keep their type.
        source_type = "whatsapp" if data.source_type == "text" else data.source_type

        payload = analyse_and_store(
            user_id=UUID(user["id"]),
            text=data.normalised_text,
            source_type=source_type,
        )
        logger.info(
            "whatsapp_job_created job_id=%s sender=%s source=%s",
            payload["job_id"],
            mask_phone(sender),
            source_type,
        )
        return _summary_reply(payload)

    router.include_router(create_whatsapp_router(handler=ingest, dedupe=MemoryDedupeStore()))
