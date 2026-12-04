"""Parse the Meta WhatsApp Cloud API webhook payload (SRS FR-044)."""

from typing import Any, Literal

from pydantic import BaseModel


class InboundMessage(BaseModel):
    message_id: str
    sender: str  # sender phone number (wa_id)
    kind: Literal["text", "image", "audio", "unsupported"]
    text: str | None = None
    media_id: str | None = None
    mime_type: str | None = None


def parse_webhook(payload: dict[str, Any]) -> list[InboundMessage]:
    """Extract messages from a webhook payload. Status updates are ignored.

    Malformed entries are skipped rather than raising, so one bad event never
    blocks the rest of the batch.
    """
    out: list[InboundMessage] = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            for msg in (change.get("value") or {}).get("messages") or []:
                try:
                    out.append(_parse_one(msg))
                except (KeyError, TypeError, AttributeError):
                    continue
    return out


def _parse_one(msg: dict[str, Any]) -> InboundMessage:
    mtype = msg["type"]
    base = {"message_id": msg["id"], "sender": msg["from"]}
    if mtype == "text":
        return InboundMessage(**base, kind="text", text=msg["text"]["body"])
    if mtype in ("image", "audio"):
        media = msg[mtype]
        return InboundMessage(
            **base, kind=mtype, media_id=media["id"], mime_type=media.get("mime_type")
        )
    return InboundMessage(**base, kind="unsupported")
