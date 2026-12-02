"""Clarification request templates (FR-016 / FR-017).

Builds a polite, editable message the worker can send to the hiring party to
fill in the job's missing fields. Template only — we never invent values.
TODO: delegate to ai_engine.generate_clarification once the AI teammate
ships it; the field list and "never invent values" rule stay the same.
"""

from typing import Optional

from app.schemas.job import JobFields, compute_missing_fields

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
