"""WhatsApp webhook mount (SRS 9.5, FR-043 to FR-047).

The integrations package does the parsing, signature check and de-duplication.
The backend supplies the handler, so state changes stay in the backend.
If the package is not importable (e.g. running uvicorn from backend/ without the
repo root on PYTHONPATH) the route is simply not mounted; the web app is unaffected.
"""

import logging

from fastapi import APIRouter

logger = logging.getLogger("dahjanji.webhooks")

router = APIRouter()

try:
    from integrations.common import NormalisedInput
    from integrations.whatsapp import MemoryDedupeStore, create_whatsapp_router
except ImportError:  # pragma: no cover - depends on how the app is launched
    logger.warning("integrations package not found; WhatsApp webhook disabled")
else:

    def ingest(sender: str, data: NormalisedInput) -> str:
        """Placeholder hand-off to the backend.

        TODO(backend): look up the worker by phone number, run the job-analysis
        service on data.normalised_text and return a short summary. Until then,
        point the worker to the web app. Never log data.normalised_text.
        """
        logger.info(
            "whatsapp_ingest source=%s chars=%d", data.source_type, len(data.normalised_text)
        )
        return (
            "Terima kasih! Mesej anda diterima. Sila buka aplikasi web Dah Janji untuk "
            "semak butiran kerja. / Thanks! Please open the Dah Janji web app to review the job."
        )

    router.include_router(create_whatsapp_router(handler=ingest, dedupe=MemoryDedupeStore()))
