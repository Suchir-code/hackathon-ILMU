"""Clarification and negotiation messages (FR-016 / FR-017 / FR-021).

Two modes:
  * clarification — a polite, editable message asking the hiring party for
    the missing fields.
  * negotiation — the worker asks for better terms (e.g. higher pay).

Real-AI mode delegates to ai_engine's generate_clarification /
generate_negotiation_message through the adapter; on AI failure the
clarification mode falls back to the deterministic template below.
Mock mode (USE_MOCK_AI=true) always uses the template. In every mode the
rule is the same: never invent values.
"""

import logging
from collections import OrderedDict
from typing import Optional

from app.schemas.job import JobFields, compute_missing_fields

logger = logging.getLogger("dahjanji.clarification")

# Human-readable labels for every field that can appear in missing_fields.
FIELD_LABELS = {
    "job_title": ("Tajuk kerja", "Job title"),
    "job_description": ("Penerangan kerja", "Job description"),
    "hiring_party": ("Nama majikan / syarikat", "Hiring party (person or company)"),
    "work_date": ("Tarikh kerja", "Work date"),
    "payment_amount": ("Jumlah bayaran (RM)", "Payment amount (RM)"),
    "payment_unit": (
        "Unit bayaran (sejam / sehari / seminggu / sebulan / sekerja)",
        "Payment unit (hour/day/week/month/job)",
    ),
    "payment_method": (
        "Cara bayaran (bank / tunai / e-wallet)",
        "Payment method (bank transfer/cash/e-wallet)",
    ),
    "payment_deadline": ("Tarikh akhir bayaran", "Payment deadline"),
    "start_time": ("Masa mula", "Start time"),
    "end_time": ("Masa tamat", "End time"),
    "work_location": ("Lokasi kerja", "Work location"),
    "worker_name": ("Nama pekerja", "Worker name"),
    "responsibilities": ("Tanggungjawab", "Responsibilities"),
    "benefits": ("Faedah (makanan / pengangkutan)", "Benefits (meals/transport)"),
    "currency": ("Mata wang", "Currency"),
    "additional_terms": ("Terma tambahan", "Additional terms"),
}

GREETINGS = {
    "ms": "Assalamualaikum / selamat sejahtera. Terima kasih atas tawaran kerja ini.",
    "en": "Hello, thank you for offering me this job.",
}

OPENINGS = {
    "ms": "Sebelum saya mula, boleh saya tanya beberapa butiran yang belum dinyatakan:",
    "en": "Before I start, may I ask for a few details that haven't been mentioned yet:",
}

# Clarification drafts already paid for, kept in memory (lost on restart).
_DRAFTS: "OrderedDict[tuple, str]" = OrderedDict()
_MAX_DRAFTS = 500

NOTHING_MISSING = {
    "ms": "Terima kasih atas tawaran kerja ini. Butiran utama sudah lengkap. "
    "Boleh sahkan terma ini sebelum saya mula?",
    "en": "Thank you for offering me this job. The main details are all there. "
    "Could you confirm these terms before I start?",
}

CLOSINGS = {
    "ms": "Terima kasih! Setelah saya ada maklumat ni, saya boleh sahkan terus.",
    "en": "Thank you! Once I have these details, I can confirm right away.",
}


def _labels_for(missing: list[str], language: str) -> list[str]:
    index = 0 if language == "ms" else 1
    labels = []
    for name in missing:
        pair = FIELD_LABELS.get(name)
        if pair is None:
            # Unknown field name: fall back to the raw name rather than guess
            # a label (or crash) — the worker can still edit it.
            labels.append(name)
        else:
            labels.append(pair[index])
    return labels


def build_clarification(
    fields: JobFields, language: str, required: Optional[list[str]] = None
) -> str:
    """A polite, editable clarification request listing the missing fields.

    Only field labels and fixed phrases — no values are ever invented.
    """
    missing = compute_missing_fields(fields, required=required)
    if not missing:
        return NOTHING_MISSING[language]
    lines = [
        GREETINGS[language],
        "",
        OPENINGS[language],
        "",
    ]
    for label in _labels_for(missing, language):
        lines.append(f"- {label}:")
    lines += [
        "",
        CLOSINGS[language],
    ]
    return "\n".join(lines)


def _negotiation_intention(fields: JobFields, language: str) -> str:
    """Build the worker's intention from the job's OWN fields — never invent
    values. Stated plainly so the AI (and the message) can only reference
    what the job actually says."""
    parts = []
    if fields.payment_amount is not None:
        amount = f"{fields.payment_amount:.2f}"
        unit = f" per {fields.payment_unit.value}" if fields.payment_unit else ""
        parts.append(f"current agreed pay RM{amount}{unit}")
    else:
        parts.append("no pay agreed yet")
    if fields.work_date is not None:
        parts.append(f"work date {fields.work_date.isoformat()}")
    if fields.work_location:
        parts.append(f"location {fields.work_location}")
    if language == "ms":
        return "Saya mahu runding syarat kerja ini (" + "; ".join(parts) + ")."
    return "I want to negotiate the terms of this job (" + "; ".join(parts) + ")."


def build_message(
    fields: JobFields,
    language: str,
    mode: str = "clarification",
    required: Optional[list[str]] = None,
) -> str:
    """Generate a message: real AI when available, deterministic template
    otherwise.

    clarification: AI failure (or mock mode) falls back to the template.
    negotiation: AI failure raises (mapped 503 by the caller) — there is no
    deterministic negotiation template.
    """
    missing = compute_missing_fields(fields, required=required)

    if mode == "negotiation":
        try:
            from app.services.ai_adapter import generate_message

            return generate_message(
                fields,
                missing,
                language,
                mode="negotiation",
                intention=_negotiation_intention(fields, language),
            )
        except Exception as exc:
            # No template exists for negotiation: re-raise as a 503.
            from fastapi import HTTPException

            logger.warning("negotiation_ai_failed type=%s", type(exc).__name__)
            if isinstance(exc, HTTPException):
                raise
            raise HTTPException(
                status_code=503, detail="AI service is unavailable. Please try again."
            ) from None

    # clarification: try the AI, fall back to the deterministic template.
    if not missing:
        return NOTHING_MISSING[language]
    key = (fields.model_dump_json(), tuple(missing), language)
    if key in _DRAFTS:
        logger.info("ai_call_skipped reason=same_clarification")
        _DRAFTS.move_to_end(key)
        return _DRAFTS[key]
    try:
        from app.services.ai_adapter import generate_message

        message = generate_message(fields, missing, language, mode="clarification")
        _DRAFTS[key] = message
        if len(_DRAFTS) > _MAX_DRAFTS:
            _DRAFTS.popitem(last=False)
        return message
    except Exception as exc:
        # Mock mode (no key) or an AI failure: use the template, still 200.
        logger.warning("clarification_ai_fallback type=%s", type(exc).__name__)
        return build_clarification(fields, language, required=required)
