"""Agreement change detection (SRS 9.2, FR-032 to FR-038, E2E-007 to E2E-011).

Compares a newly extracted message against the latest CONFIRMED version of
an agreement, and reports what actually changed.

Key rule (E2E-009): only fields the new extraction actually filled (non-null)
participate. A message that omits or merely repeats agreed terms never counts
as a change.

Comparison is deterministic:
  * money as Decimal
  * dates/times as values
  * strings trimmed and case-insensitive

Each change carries a machine type, old/new values, and plain-language BM +
EN explanations built only from the actual values — never invented.
"""

from datetime import date, time
from decimal import Decimal
from typing import Optional

from app.schemas.job import JobFields

# (field, change type) for single-field classification.
FIELD_TYPES = {
    "payment_amount": "payment_change",
    "payment_deadline": "payment_deadline_change",
    "work_location": "location_change",
    "responsibilities": "responsibilities_added",
    "working_duration": "working_hours_change",
    "start_time": "working_hours_change",
    "end_time": "working_hours_change",
}

# Fields whose changes are classified by value comparison, not field name.
MONEY_FIELDS = {"payment_amount"}

# Labels used in the explanations (BM, EN).
FIELD_LABELS = {
    "payment_amount": ("bayaran", "payment"),
    "payment_deadline": ("tarikh akhir bayaran", "payment deadline"),
    "work_location": ("lokasi kerja", "work location"),
    "responsibilities": ("tanggungjawab", "responsibilities"),
    "working_duration": ("tempoh kerja", "working duration"),
    "start_time": ("masa mula", "start time"),
    "end_time": ("masa tamat", "end time"),
    "job_title": ("tajuk kerja", "job title"),
    "job_description": ("penerangan kerja", "job description"),
    "hiring_party": ("majikan", "hiring party"),
    "worker_name": ("nama pekerja", "worker name"),
    "work_date": ("tarikh kerja", "work date"),
    "payment_unit": ("unit bayaran", "payment unit"),
    "currency": ("mata wang", "currency"),
    "payment_method": ("cara bayaran", "payment method"),
    "additional_terms": ("terma tambahan", "additional terms"),
    "benefits": ("faedah", "benefits"),
}

# Every JobFields field eligible for comparison (all of them; participation
# is decided by the new extraction filling them, per E2E-009).
COMPARABLE_FIELDS = [
    "job_title",
    "job_description",
    "hiring_party",
    "worker_name",
    "work_date",
    "start_time",
    "end_time",
    "working_duration",
    "work_location",
    "responsibilities",
    "payment_amount",
    "payment_unit",
    "currency",
    "payment_method",
    "payment_deadline",
    "additional_terms",
    "benefits",
]


def _normalise(field: str, value) -> object:
    """Normalised form for comparison. Money -> Decimal; strings -> trimmed
    lowercase; dates/times stay as values."""
    if field in MONEY_FIELDS:
        return Decimal(str(value))
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _format(field: str, value) -> str:
    """Human display form for explanations."""
    if field in MONEY_FIELDS:
        return f"RM{Decimal(str(value)):.2f}"
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _field_label(field: str) -> tuple[str, str]:
    return FIELD_LABELS.get(field, (field, field))


def _hours_between(start: Optional[time], end: Optional[time]) -> Optional[float]:
    """Hour difference when both times exist (E2E-010); None otherwise."""
    if start is None or end is None:
        return None
    start_minutes = start.hour * 60 + start.minute
    end_minutes = end.hour * 60 + end.minute
    if end_minutes <= start_minutes:
        return None
    return round((end_minutes - start_minutes) / 60, 2)


def _classify(field: str, old, new) -> str:
    if field == "payment_amount":
        old_d, new_d = Decimal(str(old)), Decimal(str(new))
        return "payment_decrease" if new_d < old_d else "payment_increase"
    base = FIELD_TYPES.get(field, "other_change")
    return base


def _explain(
    field: str, change_type: str, old, new, hours_delta: Optional[float]
) -> tuple[str, str]:
    """(BM, EN) explanations built from the actual old/new values only."""
    label_bm, label_en = _field_label(field)
    if old is None:
        new_s = _format(field, new)
        return (
            f"{label_bm.capitalize()} ditetapkan: {new_s} (sebelum ini tidak dinyatakan)",
            f"{label_en.capitalize()} set to {new_s} (not stated before)",
        )
    old_s, new_s = _format(field, old), _format(field, new)

    if change_type in ("payment_decrease", "payment_increase"):
        diff = Decimal(str(new)) - Decimal(str(old))
        sign = "-" if diff < 0 else "+"
        diff_s = f"{sign}RM{abs(diff):.2f}"
        bm = (
            f"Bayaran dikurangkan dari {old_s} ke {new_s} ({diff_s})"
            if change_type == "payment_decrease"
            else f"Bayaran ditambah dari {old_s} ke {new_s} ({diff_s})"
        )
        en = (
            f"Payment decreased from {old_s} to {new_s} ({diff_s})"
            if change_type == "payment_decrease"
            else f"Payment increased from {old_s} to {new_s} ({diff_s})"
        )
        return bm, en

    if change_type == "working_hours_change" and hours_delta is not None:
        amount = f"{hours_delta:.2f}" if hours_delta >= 0 else f"{abs(hours_delta):.2f}"
        if hours_delta >= 0:
            bm = f"Tempoh kerja berubah: {label_bm} dari {old_s} ke {new_s} (jumlah {amount} jam)"
            en = f"Working hours changed: {label_en} from {old_s} to {new_s} (total {amount} hours)"
        else:
            bm = f"Tempoh kerja berubah: {label_bm} dari {old_s} ke {new_s} (kurang {amount} jam)"
            en = f"Working hours changed: {label_en} from {old_s} to {new_s} ({amount} fewer hours)"
        return bm, en

    bm = f"{label_bm.capitalize()} berubah dari {old_s} ke {new_s}"
    en = f"{label_en.capitalize()} changed from {old_s} to {new_s}"
    return bm, en


def detect_changes(confirmed: JobFields, new_message_fields: JobFields) -> list[dict]:
    """Compare the new extraction against the confirmed fields.

    Returns a list of change dicts: {field, type, old, new, explanation_bm,
    explanation_en, hours_delta?}. Empty list when nothing changed.
    """
    changes: list[dict] = []
    for field in COMPARABLE_FIELDS:
        new_value = getattr(new_message_fields, field)
        if new_value is None or (isinstance(new_value, str) and not new_value.strip()):
            # E2E-009: the new message didn't state this field — not a change.
            continue
        old_value = getattr(confirmed, field)
        if old_value is None or (isinstance(old_value, str) and not old_value.strip()):
            # Confirmed version never stated it; the new value is new info,
            # reported as a change so the worker can accept it explicitly.
            change_type = (
                "responsibilities_added" if field == "responsibilities" else "other_change"
            )
            changes.append(_build_change(field, change_type, None, new_value, None))
            continue
        if _normalise(field, old_value) == _normalise(field, new_value):
            continue  # identical (after normalisation) — not a change
        changes.append(
            _build_change(field, _classify(field, old_value, new_value), old_value, new_value, None)
        )
    return _annotate_hours(changes, confirmed, new_message_fields)


def _build_change(field: str, change_type: str, old, new, hours_delta: Optional[float]) -> dict:
    bm, en = _explain(field, change_type, old, new, hours_delta)
    change = {
        "field": field,
        "type": change_type,
        "old": None if old is None else _wire(field, old),
        "new": _wire(field, new),
        "explanation_bm": bm,
        "explanation_en": en,
    }
    if hours_delta is not None:
        change["hours_delta"] = hours_delta
    return change


def _wire(field: str, value) -> object:
    """JSON-safe form for storage in changed_fields jsonb."""
    if field in MONEY_FIELDS:
        return f"{Decimal(str(value)):.2f}"
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return value


def _annotate_hours(changes: list[dict], confirmed: JobFields, new_fields: JobFields) -> list[dict]:
    """When start/end times changed, attach the hour difference (E2E-010)."""
    has_time_change = any(c["field"] in ("start_time", "end_time") for c in changes)
    if not has_time_change:
        return changes
    start = new_fields.start_time if new_fields.start_time is not None else confirmed.start_time
    end = new_fields.end_time if new_fields.end_time is not None else confirmed.end_time
    hours = _hours_between(start, end)
    if hours is not None:
        for c in changes:
            if c["field"] in ("start_time", "end_time"):
                c["hours_delta"] = hours
                bm, en = _explain(c["field"], c["type"], c["old"], c["new"], hours)
                c["explanation_bm"], c["explanation_en"] = bm, en
    return changes


def hours_for_display(new_fields: JobFields) -> Optional[float]:
    """Helper for callers: total hours implied by the new message's times."""
    return _hours_between(new_fields.start_time, new_fields.end_time)
