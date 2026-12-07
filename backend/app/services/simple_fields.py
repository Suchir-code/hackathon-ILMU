"""Read the simple, clearly stated job details with fixed code.

Pay ("RM120 sehari"), working hours ("10 pagi sampai 6 petang", "10am-6pm"),
clear dates ("Jumaat ni", "esok") and payment method ("cash", "bank in").
Each value is returned only when the message states exactly one; anything
ambiguous is left to the AI. Used to check the AI's answer and as a fallback
when the AI is unavailable.
"""

import re
from datetime import date, time
from decimal import Decimal
from typing import Optional

from app.services import relative_dates

# "RM120", "RM 1,800.50", "120 ringgit"
_AMOUNT = re.compile(
    r"\bRM\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?(?!\d)"
    r"|(?<![\d.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?\s*ringgit\b",
    re.I,
)
# "Bayar hari sama": the payment is due on the work date.
_SAME_DAY_PAY = re.compile(
    r"\b(?:(?:pada\s+)?hari\s+(?:yang\s+)?sama|same\s+day|on\s+the\s+spot|on\s+the\s+day)\b", re.I
)
# Money the worker is asked to pay, not their pay.
_NOT_PAY = re.compile(
    r"\b(?:deposit|fee|yuran|modal|caj|charge|top\s?up|beli|buy|denda|pinjam|loan)\b", re.I
)
_UNITS = [
    ("hour", r"sejam|se\s?jam|per\s?(?:hour|hr|jam)|an\s+hour|/\s?(?:hr|hour|jam)|hourly"),
    ("day", r"sehari|se\s?hari|per\s?(?:day|hari)|a\s+day|/\s?(?:day|hari)|daily|setiap\s+hari"),
    ("week", r"seminggu|per\s?week|a\s+week|/\s?week|weekly"),
    ("month", r"sebulan|per\s?month|a\s+month|/\s?month|monthly"),
    ("job", r"per\s+(?:job|trip|task)|setiap\s+(?:trip|job)|satu\s+job"),
]
_TIME = (
    r"(?<![\d.:])(\d{1,2})(?:[:.](\d{2}))?\s*"
    r"(am|a\.m\.|pm|p\.m\.|pagi|pg|petang|ptg|malam|mlm|tengah\s?hari|tgh\s?hari)?(?![\d%])"
)
_RANGE = re.compile(
    rf"{_TIME}\s*(?:-|–|to|sampai|smpai|sampai\s+ke|hingga|till|until)\s*{_TIME}", re.I
)
_METHODS = [
    ("cash", r"\b(?:cash|tunai)\b"),
    ("bank_transfer", r"\b(?:bank\s?in|bank\s+transfer|transfer|online\s+banking|ibg|duitnow)\b"),
    ("ewallet", r"\b(?:e-?wallet|tng|touch\s?n\s?go|grabpay|boost\s+app)\b"),
]


def _amount(text: str) -> tuple[Optional[Decimal], Optional[str], Optional[re.Match]]:
    if _NOT_PAY.search(text):
        return None, None, None
    matches = list(_AMOUNT.finditer(text))
    values = {
        Decimal(
            (m.group(1) or m.group(3)).replace(",", "")
            + "."
            + (m.group(2) or m.group(4) or "0").ljust(2, "0")
        )
        for m in matches
    }
    if len(values) != 1:
        return None, None, None
    match = matches[0]
    after = text[match.end() : match.end() + 16]
    unit = next((u for u, p in _UNITS if re.match(rf"\s*(?:{p})\b", after, re.I)), None)
    return values.pop(), unit, match


def _clock(hour: str, minute: Optional[str], period: Optional[str]) -> Optional[tuple[int, int]]:
    h, m = int(hour), int(minute or 0)
    p = (period or "").lower().replace(".", "").replace(" ", "")
    if p in ("am", "pagi", "pg"):
        h = 0 if h == 12 else h
    elif p in ("pm", "petang", "ptg"):
        h = h if h == 12 else h + 12
    elif p in ("malam", "mlm"):
        h = 0 if h == 12 else (h + 12 if h < 12 else h)
    elif p in ("tengahhari", "tghhari"):
        h = h if h >= 11 else h + 12
    return (h, m) if 0 <= h <= 23 and 0 <= m <= 59 else None


def _hours(text: str) -> tuple[Optional[time], Optional[time], Optional[re.Match]]:
    matches = list(_RANGE.finditer(text))
    if len(matches) != 1:
        return None, None, None
    match = matches[0]
    h1, m1, p1, h2, m2, p2 = match.groups()
    if not p1 and not p2 and not (m1 and m2):
        return None, None, None  # "1-2" could be anything
    end = _clock(h2, m2, p2)
    if end is None:
        return None, None, None
    if p1:
        start = _clock(h1, m1, p1)
    else:
        # "10-6pm": same half of the day as the end, unless that is after it.
        start = _clock(h1, m1, p2)
        if start is not None and start > end and p2:
            start = _clock(h1, m1, "am")
    if p1 and not p2 and not (m1 and m2):
        # "10 pagi sampai 6": the end is later in the day than the start.
        end = _clock(h2, m2, None)
        if end is not None and start is not None and end <= start and end[0] < 12:
            end = (end[0] + 12, end[1])
    if start is None or end is None:
        return None, None, None
    return time(*start), time(*end), match


def _method(text: str) -> tuple[Optional[str], Optional[re.Match]]:
    found = [(name, re.search(p, text, re.I)) for name, p in _METHODS]
    found = [(name, m) for name, m in found if m]
    return found[0] if len(found) == 1 else (None, None)


# Words a message needs before it can propose a change to the agreed terms.
_TERM_WORDS = re.compile(
    r"\b(?:tukar|ubah|change|jadi|instead|tambah|kurang|add|extra|lebih|less|more|lewat|awal"
    r"|late|early|cancel|batal|postpone|tangguh|pindah|move|bayar|upah|gaji|pay|salary|rate|rm"
    r"|lokasi|location|tempat|venue|alamat|address|tarikh|date|hari|day|jam|hour|pukul|masa"
    r"|time|shift|mula|start|habis|tamat|end|finish|sampai|until|till|kerja|work|job|tugas|task"
    r"|bawa|bring|pakai|wear|makan|meal|transport|minyak|elaun|allowance|cash|transfer|esok"
    r"|lusa|tomorrow|today|week|minggu|bulan|month|pagi|petang|malam|am|pm|"
    + "|".join(relative_dates._DAYS)
    + r")",
    re.I,
)


def may_change_terms(text: str) -> bool:
    """False only for replies like "ok see you" that cannot alter any term."""
    return bool(re.search(r"\d", text) or _TERM_WORDS.search(text))


def pays_same_day(text: str) -> bool:
    """True when the message says payment is made on the day of the work."""
    return bool(_SAME_DAY_PAY.search(text))


def mentions_duration(text: str) -> bool:
    """True when the message states a length of time, e.g. "8 jam", "4 hours"."""
    return bool(re.search(r"\d+(?:\.\d+)?\s*(?:jam|hours?|hrs?)\b", text, re.I))


def read(text: str, today: Optional[date] = None) -> dict:
    """JobFields values (and their quotes) that the text states clearly."""
    values: dict = {}
    quotes: dict[str, str] = {}
    amount, unit, match = _amount(text)
    if amount is not None:
        values["payment_amount"] = amount
        quotes["payment_amount"] = match.group(0)
        if unit:
            values["payment_unit"] = unit
    start, end, match = _hours(text)
    if start is not None:
        values["start_time"], values["end_time"] = start, end
        quotes["start_time"] = quotes["end_time"] = match.group(0).strip()
    if today is not None:
        work_date = relative_dates.resolve(text, today)
        if work_date is not None:
            values["work_date"] = work_date
            if pays_same_day(text):
                values["payment_deadline"] = work_date
    method, match = _method(text)
    if method:
        values["payment_method"] = method
        quotes["payment_method"] = match.group(0)
    if quotes:
        values["source_quotes"] = quotes
    return values
