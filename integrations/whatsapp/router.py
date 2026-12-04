"""FastAPI router for /webhooks/whatsapp (SRS 9.5, FR-043 to FR-046), mounted by the backend."""

import hmac
import json
import logging
import os

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from integrations.whatsapp.client import WhatsAppClient
from integrations.whatsapp.models import parse_webhook
from integrations.whatsapp.processing import DedupeStore, IngestHandler, process_message
from integrations.whatsapp.security import verify_signature

logger = logging.getLogger("dahjanji.whatsapp")


def create_whatsapp_router(
    *,
    handler: IngestHandler,
    dedupe: DedupeStore,
    client: WhatsAppClient | None = None,
    app_secret: str | None = None,
    verify_token: str | None = None,
) -> APIRouter:
    """Build the router. Secrets are read from env at request time if not given."""
    router = APIRouter(tags=["webhooks"])
    wa = client or WhatsAppClient()

    def secret() -> str:
        return app_secret if app_secret is not None else os.getenv("WHATSAPP_APP_SECRET", "")

    def vtoken() -> str:
        return verify_token if verify_token is not None else os.getenv("WHATSAPP_VERIFY_TOKEN", "")

    @router.get("/webhooks/whatsapp", response_class=PlainTextResponse)
    def verify(
        mode: str = Query("", alias="hub.mode"),
        token: str = Query("", alias="hub.verify_token"),
        challenge: str = Query("", alias="hub.challenge"),
    ) -> str:
        expected = vtoken()
        if mode == "subscribe" and expected and hmac.compare_digest(token, expected):
            return challenge
        raise HTTPException(status_code=403, detail="Verification failed.")

    @router.post("/webhooks/whatsapp")
    async def receive(request: Request, background: BackgroundTasks) -> dict:
        body = await request.body()
        if not verify_signature(secret(), body, request.headers.get("X-Hub-Signature-256")):
            logger.warning("webhook rejected: bad signature")
            raise HTTPException(status_code=403, detail="Invalid signature.")
        try:
            payload = json.loads(body)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid JSON.") from None
        # Return 200 fast; Meta retries (and duplicates) if we are slow.
        for msg in parse_webhook(payload):
            background.add_task(process_message, msg, client=wa, handler=handler, dedupe=dedupe)
        return {"status": "received"}

    return router
